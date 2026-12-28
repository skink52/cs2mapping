// ------------------------------------------------------------------ 27_server: WarfareMode plugin bridge, contract 1.1 (plan section 10)
// map -> plugin `echo cf_evt <slot> <op> [args]`; plugin -> map inputs cf_srv_on / cf_srv, the payload is the name of the caller entity.
// The map does three things only (DECISIONS): it reports what happened, asks what a man wears, puts on skins the plugin announces. For the tank also paint and
// a driver's upgrade levels (34_tank_up.js, docs/SERVER_TANK.md; those only when `on` names `upgrades`). No plugin = class
// uniforms, everything else is the same. It knows no amount, price, balance or SteamID. Based on monsoon's 27_server.js (39209ce5).
/** @type {any} */
const srv = { on: false, wear: false, skins: false, credits: false, ups: false, ver: "", helloAt: -99, hellos: 0, sent: 0, got: 0, bad: 0, lost: 0,
  queue: [], mailEnt: undefined, pingAt: -99, asked: 0, seq: 0, stale: 0, noMailAt: -99, evs: 0, as: "" };
const SRV_OFF = { on: false, wear: false, skins: false, credits: false, ups: false, asked: 0 };
const srvWord = (x) => String(x).replace(/[^A-Za-z0-9_./-]/g, "").slice(0, 160) || "0";
function srvSend(slot, op, args) {
  if (!CONFIG.SERVER.ON) return;
  srv.queue.push("echo " + CONFIG.SERVER.CMD + " " + slot + " " + op + (args && args.length ? " " + args.map(srvWord).join(" ") : ""));
  if (srv.queue.length > 600) srv.queue.splice(0, srv.queue.length - 600);
}
function srvFlush() {
  for (let n = 0; srv.queue.length && n < CONFIG.SERVER.LINES_PER_TICK; n++) { srv.sent++; try { Console.ServerCommand(srv.queue.shift()); } catch (e) { logErr("server line", e); } }
}
// arguments 3 to 7 belong to an economy this map has not; the last one = "I speak the skin lines"
function srvHello() { srv.helloAt = TNOW; srv.hellos++; srvSend(-1, "hello", [CONFIG.SERVER.PROTOCOL, VERSION, 0, 0, 0, 0, 0, 1]); }
function srvInit() { Object.assign(srv, SRV_OFF, { hellos: 0, lost: 0 }); srv.queue.length = 0; srvHello(); }
function srvRound() {
  if (srv.on) { if (srv.credits) srvSend(-1, "round", [stats.rounds]); }
  else if (srv.lost < CONFIG.SERVER.LOST_MAX) { srv.hellos = 0; srvHello(); }
}
function srvJoin(p) { if (srv.on && !p.bot && onSide(p)) wearAsk(p, true); }
function srvTick() {
  const S = CONFIG.SERVER;
  if (!srv.on && S.ON && srv.hellos < S.HELLO_MAX && TNOW - srv.helloAt >= S.HELLO_EVERY) srvHello();
  if (srv.on && !srv.asked && TNOW - srv.pingAt >= S.PING_EVERY) { srv.pingAt = srv.asked = TNOW; srvSend(-1, "ping"); }
  if (srv.on && srv.asked && TNOW - srv.asked > S.ANSWER_WAIT) srvLost();
  if (srv.queue.length) srvFlush();
}
function srvLost() {
  Object.assign(srv, SRV_OFF, { helloAt: TNOW }); srv.lost++; srv.hellos = srv.lost >= CONFIG.SERVER.LOST_MAX ? CONFIG.SERVER.HELLO_MAX : 0; srv.queue.length = 0;
  log("server plugin lost (no answer to a ping): class uniforms, no events"); skinsForget(); tuForget();
}
// something happened that a server may pay credits for; n = how often (1 to 20). Dropped when nobody asked for it. how, cls: only a kill has them (srvKill)
function srvEvent(p, name, n, how, cls) {
  if (!srv.on || !srv.credits || !p || p.bot || !onSide(p) || !CONFIG.SERVER.EVENTS.includes(name)) return;
  if (game.phase !== "battle" && name !== "roundwon") return;
  srv.evs++; srvSend(p.slot, "ev", how ? [name, 1, how, cls] : n > 1 ? [name, clampN(Math.round(n), 1, 20)] : [name]);
}
// a kill: what he killed with, and as what, two more words on its line for the server's statistics. The words are the same on every map (WarfareMode
// docs/CONTRACT.md section 19); a new one needs no change there, and an older plugin does not read them. src = the script's own source, "" for CS2's weapons
const STAT_HOW = { rifle: "small", gun: "small", mg: "small", g25: "gunship", g40: "gunship", g105: "gunship", tankshell: "tankgun", roofmg: "tankmg", coax: "tankmg", run: "runover", aa: "aagun", rocket: "launcher", missile: "launcher", he: "grenade", script: "other" };
const STAT_CREW = ["gunship", "tankgun", "tankmg", "runover"], STAT_SNIPER = ["weapon_ssg08", "weapon_awp", "weapon_scar20", "weapon_g3sg1"];
function statGun(weapon, inflictor) {      // "other": the game named nothing that says it
  const w = classNameOf(weapon); if (/grenade|molotov|inferno|flashbang|decoy/.test(w + " " + classNameOf(inflictor))) return "grenade";
  return !w ? "other" : /knife|bayonet/.test(w) ? "knife" : STAT_SNIPER.includes(w) ? "sniper" : "small";
}
// the class: what the weapon says (its round may land when he is something else by now), else what he is
function srvKill(p, name, src, weapon, inflictor) {
  if (srv.as) src = srv.as;                      // 30_vehicle: the crew of a vehicle that somebody else's round finished
  const how = src ? STAT_HOW[src] || src : statGun(weapon, inflictor);
  srvEvent(p, name, 1, how, STAT_CREW.includes(how) ? "crew" : how === "mine" ? "support" : srvCls(p.cls));
}
function srvRoundWon(winner) {
  if (winner !== T && winner !== CT) return;
  for (const p of players.values()) if (p.team === winner && !p.afk && TNOW - p.teamAt >= CONFIG.SERVER.WIN_SECS) srvEvent(p, "roundwon");
}
// words joined by "-", at most 9 in an argument and 2 arguments in a line (contract section 5)
function srvList(op, ids) {
  /** @type {string[]} */
  const parts = []; for (let i = 0; i < ids.length; i += 9) parts.push(ids.slice(i, i + 9).join("-"));
  for (let i = 0; i < parts.length; i += 2) srvSend(-1, op, parts.slice(i, i + 2));
}

// ------------------------------------------------------------------ plugin -> map
const SEQ_WRAP = 1000000;
function srvName(e) {
  let nm = ""; try { nm = String(e.GetEntityName() || ""); } catch (err) { return null; }
  const M = CONFIG.SERVER.MAIL; if (nm.indexOf(M) !== 0) return null;
  const m = /^(\d+)\.(.+)$/.exec(nm.slice(M.length));
  return m ? { seq: +m[1], pl: m[2] } : { seq: 0, pl: nm.slice(M.length) };
}
const srvAhead = (s) => (srv.seq ? (s - srv.seq + SEQ_WRAP) % SEQ_WRAP : Math.max(1, Math.min(s, SEQ_WRAP / 2 - 1)));
// with the caller: that payload. Without: the newest mailbox not read yet; an old one is dropped, never applied twice
function srvRead(e, on) {
  const x = live(e); if (x) { const n = srvName(x); if (!n) return ""; srv.mailEnt = x; if (n.seq) srv.seq = n.seq; return n.pl; }
  /** @type {any} */ let best = null; let bd = SEQ_WRAP;
  /** @type {any[]} */ let list = [];
  if (CONFIG.SERVER.MAIL_SCAN) { try { list = Entities.FindByClass("info_target") || []; } catch (err) {} } else if (srv.mailEnt) list = [srv.mailEnt];
  for (const y of list) {
    const n = live(y) ? srvName(y) : null; if (!n) continue;
    const d = on ? (n.pl.startsWith("on.") ? SEQ_WRAP - n.seq : SEQ_WRAP) : n.seq ? srvAhead(n.seq) : SEQ_WRAP;
    if (d > 0 && d < (on ? SEQ_WRAP : SEQ_WRAP / 2) && d < bd) { best = n; bd = d; srv.mailEnt = y; }
  }
  if (best) { if (best.seq) srv.seq = best.seq; return best.pl; }
  if (live(srv.mailEnt)) srv.stale++;
  return "";
}
function srvInput(data, on) {
  TNOW = now();
  const st = srv.stale, pl = srvRead(data && (data.caller || data.activator), on);
  if (pl) { srvMail(pl); return; }
  if (srv.stale !== st) return;
  srv.bad++;
  if (on && TNOW - srv.noMailAt > 2) { srv.noMailAt = TNOW; log("the plugin answered but its message could not be read"); srvSend(-1, "nomail"); }
}
// every `on` is the whole truth: a feature it no longer names stops. No feature field = an old plugin, which knows neither skins of its own nor credits
function srvOn(f) {
  const was = srv.on, had = srv.wear, fe = f[4] === undefined ? [] : f[4].split("-");
  srv.on = !!CONFIG.SERVER.ON; srv.ver = f[2] || ""; srv.asked = 0;
  srv.skins = ((+f[3] || 0) & 1) !== 0; srv.wear = fe.includes("shop"); srv.credits = fe.includes("credits");
  if (!was) { log("server plugin " + srv.ver + " is here: " + (fe.join(" ") || "old version")); srv.pingAt = TNOW; if (TNOW - srv.helloAt > 5) srvHello(); }
  if (srv.credits) { srvList("events", CONFIG.SERVER.EVENTS); srvSend(-1, "round", [stats.rounds]); }
  if (srv.wear) { skinsHello(); tpHello(); } else if (had) skinsForget();
  srv.ups = CONFIG.TANK.UP.ON && fe.includes("upgrades"); if (srv.ups) tuHello(); else tuForget();      // a tank driver's levels: docs/SERVER_TANK.md
  for (const p of players.values()) { p.skinDone = false; srvJoin(p); }
}
// g1.<1|0>: this server runs the map with its own guns, or with CS2's (contract section 21). Never said: our own. The first one decides for the whole map load (kept over a
// script reload); it comes with the answer to the first hello, before anybody deploys. A little later, still in the first round, who holds one of our classes gets CS2's gun
// for it; after that round it is too late: from the next map load on
const mapGuns = { said: /** @type {boolean | null} */ (null) };
function srvGuns(v) {
  if (v !== "0" && v !== "1") return;
  const own = v === "1", O = CONFIG.OWN_GUNS;
  if (mapGuns.said !== null) { if (mapGuns.said !== own) log("server: g1." + v + " now, but this map load runs with " + (O.ON ? "its own" : "CS2's") + " guns: from the next one on"); return; }
  if (!own && O.ON && (game.rounds > 0 || game.over)) { mapGuns.said = true; log("server: g1.0 after the first round: CS2's guns from the next map load on"); return; }
  mapGuns.said = own; log("server: " + (own ? "the map's own guns" : "CS2's own guns")); if (!own && O.ON) gunsOff();
}
function gunsOff() {
  const list = () => CONFIG.CLASS_ORDER.flatMap((c) => [CONFIG.CLASSES[c].kit, CONFIG.CLASSES[c].up]).filter(Boolean).flatMap((k) => [T, CT].map((t) => CONFIG.KITS[k].weapon[t])), was = list(); ownGunsOff();
  const cs2 = list(), now2 = {}; was.forEach((c, i) => { if (c !== cs2[i]) now2[c] = cs2[i]; }); laMainsRead();
  const saved = (g) => { if (g && now2[g.c]) g.c = now2[g.c]; };
  for (const d of laDue) saved(d.gun);
  for (const p of players.values()) {
    for (const g of p.stowed || []) saved(g); if (p.held) saved(p.held.stored);
    const pawn = pawnOf(p.slot); if (!pawn || !isAlive(pawn)) continue;
    for (const c of Object.keys(now2)) if (laStrip(pawn, c)) { give(pawn, now2[c], true); bump("gunsSwapped"); }
  }
}
function srvMail(pl) {
  const f = String(pl).split("."), kind = f[0]; srv.got++;
  if (kind === "on") { srvOn(f); return; }
  if (!srv.on) return;
  if (kind === "p1") { srv.asked = 0; return; }
  if (kind === "i1") { skinItem(f); return; }
  if (kind === "u1") { tuMail(f); return; }
  if (kind === "g1") { srvGuns(f[1]); return; }
  if (kind !== "m1" && kind !== "w1") return;      // lines of an economy, or newer than this script (contract: ignore them)
  const p = tuMan(f[1]); if (!p) return;      // an empty or odd field is nobody, not slot 0
  if (kind === "m1") { if (f[2] === "1") { const w = pawnOf(p.slot); if (w) skinRestore(p, w); bump("skinSets"); } return; }
  if (f[3] === "vehicle") tpMail(p, f); else if (!p.bot) skinWear(p, f);
}
function srvSkin(p, m) { if (p.skinAsk === m && TNOW - p.skinAskAt < CONFIG.SERVER.SKIN_RESEND) return; p.skinAsk = m; p.skinAskAt = TNOW; srvSend(p.slot, "skin", [m]); }

Instance.OnScriptInput(CONFIG.SERVER.IN_ON, (d) => { try { srvInput(d, true); } catch (e) { logErr("cf_srv_on", e); } });
Instance.OnScriptInput(CONFIG.SERVER.IN_MAIL, (d) => { try { srvInput(d, false); } catch (e) { logErr("cf_srv", e); } });
