// ------------------------------------------------------------------ 27_server: the MonsoonMode plugin bridge (overhaul 6, S1)
// MAP CONTRACT with plugin/MonsoonMode (Core/Protocol.cs): docs/SCRIPT.md "Server plugin bridge". Add, never rename.
// map -> plugin: `echo mv_evt <slot> <op> [args]` (echo is on Valve's Workshop allow list; cs_script-notes "Talking to a server plugin")
// plugin -> map: RunScriptInput mv_srv_on / mv_srv on this point_script; the payload is the name of the entity passed as the input's
//                activator and caller ("mv_mail.<seq>.<payload>"). An input that brings neither: the newest unread mailbox (by its
//                sequence number) among the info_targets, else the last one seen if it has a new payload; a payload already read
//                is dropped (stale), never applied twice.
// With the plugin ("server mode", srv.on) the plugin owns the HUMANS' points and unlocks (p.rq / p.unlocks mirror its answers), the
// class limits it sets, the ammo-crate rule and (flag 1) the skins: the script asks, the plugin decides. Bots stay local. No answer to
// hello, or a request or a ping (every PING_EVERY s) left unanswered for ANSWER_WAIT s: everything is local again, exactly as before.
const srv = { on: false, skins: false, ver: "", proto: 0, helloAt: -99, hellos: 0, sent: 0, got: 0, bad: 0, lost: 0, tick: -1, lines: 0,
              queue: [], limits: null, costs: null, pend: new Map(), mailEnt: undefined, onAt: -99, pingAt: -99, pings: 0,
              seq: 0, stale: 0, scans: 0, noMail: 0, noMailAt: -99 };
const crateLocal = new Map();
/** @type {{ granted: ((p: any) => void) | null }} */
const crateHooks = { granted: null };  // 28_crate.js sets granted = crateDrop (put his crate down)

function srvHuman(p) { return srv.on && !!p && !p.bot; }
function srvWord(x) { return String(x).replace(/[^A-Za-z0-9_./-]/g, "").slice(0, 160) || "0"; }
function srvSend(slot, op, args) {
  if (!CONFIG.SERVER.ON) return;
  srv.queue.push("echo " + CONFIG.SERVER.CMD + " " + slot + " " + op + (args && args.length ? " " + args.map(srvWord).join(" ") : ""));
  if (srv.queue.length > 600) srv.queue.splice(0, srv.queue.length - 600);
  srvFlush();
}
function srvFlush() {
  if (srv.tick !== tickNo) { srv.tick = tickNo; srv.lines = 0; }
  while (srv.queue.length && srv.lines < CONFIG.SERVER.LINES_PER_TICK) {
    const line = srv.queue.shift(); srv.lines++; srv.sent++;
    try { Console.ServerCommand(line); } catch (e) { logErr("server line", e); }
  }
}
function srvHello(why) {
  srv.helloAt = TNOW; srv.hellos++;
  const R = CONFIG.REQ;
  // (S3) arguments 5 and 6: the life unlocks ("pilot") and the grants ("capture-pilot"), the plugin's Economy.MapRules
  const life = (R.LIFE_UNLOCKS || []).join("-") || "0", grant = Object.entries(R.GRANT_ON || {}).map(([w, id]) => w + "-" + id).join(".") || "0";
  srvSend(-1, "hello", [CONFIG.SERVER.PROTOCOL, String(VERSION).split(" ")[0], R.CAP, R.CARRY, R.KEEP, life, grant]);
  if (srv.hellos === 1) log("server bridge: hello (" + why + ")");
}
// OnActivate: a fresh start (a script reload keeps nothing of the bridge: the plugin sends everyone's state again)
function srvInit() { srv.on = false; srv.skins = false; srv.hellos = 0; srv.lost = 0; srv.pend.clear(); srv.queue.length = 0; srv.limits = null; srv.costs = null; crateLocal.clear(); srvHello("activate"); }
// a new round of the script (resetRound): the plugin ends the unlocks and carries the points, as reqNewRound does here
function srvRound() {
  crateLocal.clear();
  if (srv.on) srvSend(-1, "round", [stats.rounds]);
  else if (srv.lost < CONFIG.SERVER.LOST_MAX) { srv.hellos = 0; srvHello("round"); }
}
function srvJoin(p) { if (srvHuman(p)) srvSend(p.slot, "join"); }
// every tick (90_main think): the queue, the hellos, the unanswered requests
function srvTick() {
  if (srv.queue.length) srvFlush();
  const S = CONFIG.SERVER;
  if (!srv.on && S.ON && srv.hellos < S.HELLO_MAX && TNOW - srv.helloAt >= S.HELLO_EVERY) srvHello("retry");
  // (review S1-R2) a ping: a plugin that went away while nobody bought anything is noticed too (earn / skin / round lines get no answer)
  if (srv.on && TNOW - srv.pingAt >= S.PING_EVERY && !srv.pend.has("-1:ping")) {
    srv.pingAt = TNOW; srv.pings++; srv.pend.set("-1:ping", { kind: "ping", slot: -1, at: TNOW }); srvSend(-1, "ping");
  }
  if (srv.pend.size) for (const [k, q] of srv.pend) if (TNOW - q.at > S.ANSWER_WAIT) { srvLost("no answer to " + k); break; }
}
// the plugin stopped answering (unloaded, crashed, the map changed under it): everything local again; the requests in flight finish here
function srvLost(why) {
  if (!srv.on) return;
  srv.on = false; srv.skins = false; srv.lost++; srv.helloAt = TNOW; srv.limits = null; srv.costs = null;
  // (review S1-R6) a plugin that keeps coming back and going (its payloads unreadable, a crash loop): after LOST_MAX, no more hellos
  srv.hellos = srv.lost >= CONFIG.SERVER.LOST_MAX ? CONFIG.SERVER.HELLO_MAX : 0;
  log("server bridge: plugin lost (" + why + "): points, unlocks, limits and skins are the script's again");
  const pend = [...srv.pend.values()]; srv.pend.clear();
  for (const q of pend) {
    const p = players.get(q.slot); if (!p) continue;
    if (q.kind === "buy") reqBuy(p, q.id, pawnOf(p.slot), q.atRack, q.pick);
    else if (q.kind === "crate") crateRequest(p, q.replace);
  }
  for (const p of players.values()) p.uniformDone = false;     // the next skin check sets the model itself
}

// ------------------------------------------------------------------ plugin -> map
const SEQ_WRAP = 1000000;      // plugin Protocol.SeqWrap
// a mailbox's name -> { seq, pl } (seq 0: an old-style name without the number), or null when it is no mailbox
function srvName(ent) {
  let name = ""; try { name = String(ent.GetEntityName() || ""); } catch (err) { return null; }
  const M = CONFIG.SERVER.MAIL;
  if (name.indexOf(M) !== 0) return null;
  const rest = name.slice(M.length), m = /^(\d+)\.(.+)$/.exec(rest);
  return m ? { seq: +m[1], pl: m[2] } : { seq: 0, pl: rest };
}
// how far seq is past the last one read (1 = the next; 0 or more than half the wrap = old)
function srvAhead(seq) { return srv.seq ? (seq - srv.seq + SEQ_WRAP) % SEQ_WRAP : Math.max(1, Math.min(seq, SEQ_WRAP / 2 - 1)); }
function srvTake(ent, n) { srv.mailEnt = ent; if (n.seq) srv.seq = n.seq; return n.pl; }
// e = the input's caller / activator. With it: that payload, always (a fresh entity). Without: see the header.
function srvRead(e, on) {
  const ent = live(e);
  if (ent) { const n = srvName(ent); return n ? srvTake(ent, n) : ""; }
  let best = null, bestEnt, bestD = SEQ_WRAP;
  const consider = (x) => {
    const n = x && srvName(x); if (!n) return;
    // mv_srv_on with no entity: the newest "on" (a reloaded plugin starts its numbers again)
    const d = on ? (n.pl.indexOf("on.") === 0 ? SEQ_WRAP - n.seq : SEQ_WRAP) : n.seq ? srvAhead(n.seq) : SEQ_WRAP;
    if (d > 0 && d < (on ? SEQ_WRAP : SEQ_WRAP / 2) && d < bestD) { best = n; bestEnt = x; bestD = d; }
  };
  if (CONFIG.SERVER.MAIL_SCAN) { srv.scans++; let list = []; try { list = Entities.FindByClass("info_target") || []; } catch (err) { list = []; } for (const x of list) consider(live(x)); }
  else consider(live(srv.mailEnt));
  if (best) return srvTake(bestEnt, best);
  if (live(srv.mailEnt)) srv.stale++;                                 // only payloads read already: dropped, not applied twice
  return "";
}
function srvInput(data, on) {
  TNOW = now();
  const st = srv.stale, pl = srvRead((data && (data.caller || data.activator)) || undefined, on);
  if (!pl) {
    if (srv.stale !== st) return;                                     // an old payload again: dropped, not an unreadable one
    srv.bad++;
    // (review S1-R6) an "on" whose payload cannot be read: the plugin is there but nothing it sends would reach us. Stay local (no
    // server mode that only times out) and tell it: in MailMode spawn it tries rename and says "on" again.
    if (on && TNOW - srv.noMailAt > 2) {
      srv.noMail++; srv.noMailAt = TNOW;
      if (srv.noMail <= 3) log("server bridge: the plugin answered but its payload could not be read (no mailbox entity): staying local, asking it to rename");
      srvSend(-1, "nomail");
    }
    return;
  }
  srvMail(pl);
}
// one payload: kind.fields (plugin Core/Protocol.cs)
function srvMail(pl) {
  const f = String(pl).split("."), kind = f[0];
  srv.got++;
  if (kind === "on") {
    const was = srv.on;
    srv.on = !!CONFIG.SERVER.ON; srv.proto = +f[1] || 0; srv.ver = f[2] || ""; srv.skins = ((+f[3] || 0) & 1) !== 0; srv.onAt = TNOW;
    if (!was) {
      log("server bridge: MonsoonMode " + srv.ver + " is here (protocol " + srv.proto + (srv.proto !== CONFIG.SERVER.PROTOCOL ? ", the script speaks " + CONFIG.SERVER.PROTOCOL : "") + ", skins " + (srv.skins ? "the plugin's" : "the script's") + ")");
      if (TNOW - srv.helloAt > 5) srvHello("plugin came up");          // an unasked "on" (the plugin loaded late): it needs our numbers
      if (srv.skins) for (const p of players.values()) p.uniformDone = false;
    }
    return;
  }
  if (!srv.on) return;
  if (kind === "p1") { srv.pend.delete("-1:ping"); return; }
  if (kind === "c1") {
    srv.costs = {};
    for (const w of f.slice(1)) { const m = /^([a-z0-9]+)-(\d+)$/.exec(w); if (m && CONFIG.UNLOCKS[m[1]]) srv.costs[m[1]] = +m[2]; }
    for (const p of players.values()) p.rqDrawAt = 0;
    return;
  }
  const slot = +f[1], p = Number.isInteger(slot) ? players.get(slot) : undefined;
  if (kind === "l1") {
    srv.limits = {};
    for (const w of f.slice(1)) { const m = /^([a-z0-9]+)-(\d+)$/.exec(w); if (m && CONFIG.GAME.CLASSES[m[1]]) srv.limits[m[1]] = +m[2]; }
    return;
  }
  if (!p) return;
  // m1 (the skin) is for bots too: the plugin sets every pawn's model in server mode; the rest is humans only
  if (kind === "m1") { if (f[2] === "1") { const pawn = pawnOf(p.slot); if (pawn) skinRestore(p, pawn); stats.skinSets = (stats.skinSets || 0) + 1; } return; }
  if (p.bot) return;
  if (kind === "s1") { srvState(p, f); return; }
  if (kind === "b1") {
    const id = f[2], code = +f[3], q = srv.pend.get(p.slot + ":buy");
    srv.pend.delete(p.slot + ":buy");
    if (!CONFIG.UNLOCKS[id]) return;
    if (code === 0 || code === 3) { reqBought(p, id, q ? q.atRack : false, code === 0, q ? q.pick : ""); return; }
    stats.reqDenied++;
    const U = CONFIG.UNLOCKS[id], cost = f[4] !== undefined && +f[4] >= 0 ? +f[4] : costOf(p, id);
    toast(p, code === 1 ? U.label + " NEEDS " + cost + " POINTS" : code === 6 ? "ARMORY BUSY" : code === 4 ? "ARMORY CLOSED" : "NO SUCH UPGRADE", 2.5);
    return;
  }
  if (kind === "k1") { srv.pend.delete(p.slot + ":crate"); crateAnswer(p, f[2] === "1", +f[3] || 0); return; }
  srv.bad++;
}
// s1.<slot>.<points>.<unlocks>.<gain>.<why>: the plugin's word on his points and the round's unlocks (a class's free grant stays ours)
function srvState(p, f) {
  const pts = Math.max(0, +f[2] || 0), ids = f[3] && f[3] !== "0" ? f[3].split("-").filter((id) => !!CONFIG.UNLOCKS[id]) : [];
  p.rq = pts;
  for (const id of [...p.unlocks]) if (!p.granted.has(id) && !ids.includes(id)) p.unlocks.delete(id);
  for (const id of ids) p.unlocks.add(id);
  // (S3) the plugin ended a class's unlock (the PILOT seat at his death, a new round): the class goes too once he is out of the seat
  if (!p.heli && classLocked(p, p.cls)) dropLockedClass(p);
  if (CONFIG.KITS[p.kit] && CONFIG.KITS[p.kit].unlock && !kitOpen(p, p.kit)) { const b = classOf(p.cls).kit; p.kitNext = CONFIG.KITS[b] && !CONFIG.KITS[b].unlock ? b : "rifle"; }      // the plugin took it away (round)
  p.rqDrawAt = 0;
}
// (review S1-R1) an upgrade's price for p: the server's (c1) for a human in server mode, else the map's CONFIG.UNLOCKS cost
function costOf(p, id) {
  const U = CONFIG.UNLOCKS[id]; if (!U) return 0;
  return srvHuman(p) && srv.costs && srv.costs[id] !== undefined ? srv.costs[id] : U.cost;
}
// the class limit the server sets (0 = the map's own rule)
function srvLimit(c) { return srv.on && srv.limits && srv.limits[c] > 0 ? srv.limits[c] : 0; }
// the plugin sets this model when the pawn is alive and past its spawn grace (the ClothCrashGuard rule) and answers m1
function srvSkin(p, m) {
  if (p.skinAsk === m && TNOW - (p.skinAskAt || -99) < CONFIG.SERVER.SKIN_RESEND) return;
  p.skinAsk = m; p.skinAskAt = TNOW; stats.skinAsks = (stats.skinAsks || 0) + 1;
  srvSend(p.slot, "skin", [m]);
}
function srvBuy(p, id, cost, atRack, pick) {   // cost = the map's price (the plugin's Costs win there); pick = the kit asked for (S2)
  const k = p.slot + ":buy";
  if (srv.pend.has(k)) { toast(p, "BUYING...", 1.5); return; }
  srv.pend.set(k, { kind: "buy", slot: p.slot, id, atRack: !!atRack, pick: pick || "", at: TNOW });
  srvSend(p.slot, "buy", [id, cost]);
}

// ------------------------------------------------------------------ ammo crates (S3 puts them down: crateHooks.granted(p) once it sets it)
// crateRequest(p): may p put a crate down now? The plugin decides for a human in server mode (answer k1 -> crateAnswer); otherwise
// the local rule (CRATES_ALIVE alive per player, CRATE_COOLDOWN s between two). crateGone(p) when his crate is used up or destroyed.
// (S3) replace: his crate alive gives way to the new one once the cooldown allows it ("crate 1" to the plugin; still one alive)
function crateRequest(p, replace) {
  if (!p) return "";
  if (srvHuman(p)) {
    const k = p.slot + ":crate";
    if (!srv.pend.has(k)) { srv.pend.set(k, { kind: "crate", slot: p.slot, at: TNOW, replace: !!replace }); srvSend(p.slot, "crate", replace ? [1] : []); }
    return "asked";
  }
  const S = CONFIG.SERVER, c = crateLocal.get(p.slot) || { at: -1e9, alive: 0 };
  if (TNOW - c.at < S.CRATE_COOLDOWN) { crateAnswer(p, false, Math.ceil(S.CRATE_COOLDOWN - (TNOW - c.at))); return "wait"; }
  if (c.alive >= S.CRATES_ALIVE && !replace) { crateAnswer(p, false, 0); return "alive"; }
  if (c.alive >= S.CRATES_ALIVE) c.alive--;             // the old one is replaced (crateDrop ends it without a crategone)
  c.at = TNOW; c.alive++; crateLocal.set(p.slot, c);
  crateAnswer(p, true, 0);
  return "ok";
}
function crateAnswer(p, ok, wait) {
  if (ok) { stats.crates = (stats.crates || 0) + 1; if (crateHooks.granted) crateHooks.granted(p); return; }
  stats.crateDenied = (stats.crateDenied || 0) + 1;
  toast(p, wait > 0 ? "AMMO CRATE IN " + wait + " S" : "ONE AMMO CRATE AT A TIME", 2.5);
}
function crateGone(p) {
  if (!p) return;
  const c = crateLocal.get(p.slot); if (c && c.alive > 0) c.alive--;
  if (srvHuman(p)) srvSend(p.slot, "crategone");
}

Instance.OnScriptInput("mv_srv_on", (data) => { try { srvInput(data, true); } catch (e) { logErr("mv_srv_on", e); } });
Instance.OnScriptInput("mv_srv", (data) => { try { srvInput(data, false); } catch (e) { logErr("mv_srv", e); } });
