// ------------------------------------------------------------------ 27_server: the server plugin bridge (overhaul 6, S1)
// MAP CONTRACT with create/serverplugins/WarfareMode (docs/CONTRACT.md, Core/Protocol.cs): docs/SCRIPT.md "Server plugin bridge". Add, never rename.
// map -> plugin: `echo mv_evt <slot> <op> [args]` (echo is on Valve's Workshop allow list; cs_script-notes "Talking to a server plugin")
// plugin -> map: RunScriptInput mv_srv_on / mv_srv on this point_script; the payload is the name of the entity passed as the input's
//                activator and caller ("mv_mail.<seq>.<payload>"). An input that brings neither: the newest unread mailbox (by its
//                sequence number) among the info_targets, else the last one seen if it has a new payload; a payload already read
//                is dropped (stale), never applied twice.
// With the plugin ("server mode", srv.on) it keeps what its features name: `economy` = the humans' points, prices, purchases and the
// ammo-crate rule (p.rq / p.unlocks / srv.costs are a display copy of its answers; the grenades it sells it hands out itself), the skins (flag 1), the shop (29_shop.js), credits;
// and the class limits it sets. No answer to hello, a feature it does not name, or a request or a ping (every PING_EVERY s) left unanswered
// for ANSWER_WAIT s: no armory (nothing is taken over), and the map's own skins, limits and crate rule.
const srv = { on: false, eco: false, cred: false, skins: false, ver: "", proto: 0, helloAt: -99, asked: 0, hellos: 0, sent: 0, got: 0, bad: 0, lost: 0, tick: -1, lines: 0,
              queue: [], limits: null, costs: null, pays: false, nades: false, heardIn: 0, pend: new Map(), mailEnt: undefined, onAt: -99, pingAt: -99, pings: 0,
              seq: 0, stale: 0, scans: 0, noMail: 0, noMailAt: -99, upAt: -99 };
const crateLocal = new Map();
/** @type {{ granted: ((p: any) => void) | null }} */
const crateHooks = { granted: null };  // 28_crate.js sets granted = crateDrop (put his crate down)

// the plugin keeps the points (an "on" with no feature list is an old MonsoonMode: it always does)
function srvEco() { return srv.on && srv.eco; }
function srvHuman(p) { return srvEco() && !!p && !p.bot; }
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
// a man who leaves: the plugin answers nobody in an empty slot, and that is not the silence of a lost plugin
function srvGone(p) { srv.pend.delete(p.slot + ":buy"); srv.pend.delete(p.slot + ":crate"); }
// ---- events for the server's credits (MAP CONTRACT: WarfareMode docs/CONTRACT.md sections 4 and 13; docs/SCRIPT.md "Server credits")
// The names this build reports, after every "on" that names "credits": 9 names an argument, 2 arguments a line; "0" = none
function srvEvents() {
  const N = CONFIG.SERVER.EVENTS || [], args = [];
  for (let i = 0; i < N.length; i += 9) args.push(N.slice(i, i + 9).join("-"));
  for (let i = 0; i < Math.max(1, args.length); i += 2) srvSend(-1, "events", args.length ? args.slice(i, i + 2) : ["0"]);
}
// a feature has gone: its lines still in the queue go too (nobody would read them)
function srvDrop(ops) { srv.queue = srv.queue.filter((l) => !ops.includes(l.split(" ")[3])); }
function srvCredOff() { if (srv.cred) { srv.cred = false; srvDrop(["ev"]); } }
// he deploys for a side: since when, for "roundwon" (endGame). The other side starts it again
function foughtFor(p, team) { if (p.fought !== team) { p.fought = team; p.foughtAt = TNOW; } }
// p did `name` (count times, 1 to 20). Called beside each `earn` (25_weapons reqEarn), so the same rules hold (a kill from inside the own
// base never gets here), whether or not the plugin keeps points. Humans on a side only, while the round runs
// ("roundwon" is the one that comes after its end). No answer is expected, and no amount is ever sent or shown. how, cls: only a kill has them (srvKill)
function srvEvent(p, name, count, how, cls) {
  if (!srv.cred || !p || p.bot || (p.team !== T && p.team !== CT) || !(CONFIG.SERVER.EVENTS || []).includes(name)) return;
  if (!!game.over !== (name === "roundwon")) return;
  const n = Math.max(1, Math.min(20, Math.round(count || 1)));
  srvSend(p.slot, "ev", how ? [name, n, how, cls] : n > 1 ? [name, n] : [name]);
  const E = stats.srvEvents || (stats.srvEvents = {}); E[name] = (E[name] || 0) + n;
}
// ---- what he killed with, and as what: two more words on the kill's own line, for the server's statistics. The words are the same on every map
// (WarfareMode docs/CONTRACT.md section 19); a new one needs no change there. An older plugin does not read them
const STAT_HOW = { rifle: "small", mg: "small", at: "launcher", mount: "mounted", arty: "artillery", heligun: "airgun", helirocket: "airrocket", helibarrage: "airrocket", helimissile: "airmissile", crate: "other" };
const STAT_SNIPER = ["weapon_ssg08", "weapon_awp", "weapon_scar20", "weapon_g3sg1"];
function statClass(p) { return p ? skinKey(p).toLowerCase() : ""; }
// CS2's own weapons. "other": the game named nothing that says it
function statGun(weapon, inflictor) {
  let w = "", i = ""; try { w = weapon ? weapon.GetClassName() : ""; } catch (e) {} try { i = inflictor ? inflictor.GetClassName() : ""; } catch (e) {}
  if (/grenade|molotov|inferno|flashbang|decoy/.test(w + " " + i)) return "grenade";
  return !w ? "other" : /knife|bayonet/.test(w) ? "knife" : STAT_SNIPER.includes(w) ? "sniper" : "small";
}
// the word for one of the script's own sources; a = who did it (an anti-air gun is a mount like the others)
function statHow(mark, a) {
  const g = mark === "mount" && a ? mounts[a.mount] : undefined;
  return g && g.K && g.K.aa ? "aagun" : STAT_HOW[mark] || mark;
}
// by.now = the script's own source, "" outside its TakeDamage; by.mark = the same, or that of a hit a moment ago (90_main): only when the game names no
// weapon, for it can be another man's
function srvKill(a, vp, by) {
  if (!srv.cred || a.bot) return;
  const gun = statGun(by.weapon, by.inflictor), mark = by.now || (gun === "other" ? by.mark : ""), as = (by.now && dmgAs) || {};
  const how = as.how || (mark ? statHow(mark, a) : gun);
  srvEvent(a, vp && vp.bot ? "killbot" : "kill", 1, how, how === "airrocket" || how === "airmissile" ? "pilot" : as.cls || statClass(a));
}
function srvHello(why) {
  srv.asked = (TNOW - srv.helloAt > 1 ? 0 : srv.asked) + 1;      // hellos that may still be answered (a map start says two)
  srv.helloAt = TNOW; srv.hellos++;
  // arguments 3 to 5 (cap, carry, keep) 0: this map keeps no round-point numbers; 6: the unlocks that end with a life; 7 (grants) 0: the map
  // gives its own PILOT seat for a capture; 8: 1 = this script knows the shop lines (29_shop.js)
  srvSend(-1, "hello", [CONFIG.SERVER.PROTOCOL, String(VERSION).split(" ")[0], 0, 0, 0, (CONFIG.REQ.LIFE_UNLOCKS || []).join("-") || 0, 0, CONFIG.SHOP.ON ? 1 : 0]);
  if (srv.hellos === 1) log("server bridge: hello (" + why + ")");
}
// OnActivate: a fresh start (a script reload keeps nothing of the bridge: the plugin sends everyone's state again)
function srvInit() { shopOff(); srv.on = false; srv.eco = false; srv.cred = false; srv.skins = false; srv.hellos = 0; srv.lost = 0; srv.heardIn = 0; srv.upAt = -99; srv.pend.clear(); srv.queue.length = 0; srv.limits = null; srv.costs = null; crateLocal.clear(); srvHello("activate"); }
// a new round of the script (resetRound): the plugin ends the unlocks and carries the points (its s1 answers)
function srvRound() {
  crateLocal.clear();
  if (srv.on) srvSend(-1, "round", [stats.rounds]);
  else if (srv.lost < CONFIG.SERVER.LOST_MAX) { srv.hellos = 0; srvHello("round"); }
}
function srvJoin(p) { if (srvHuman(p)) srvSend(p.slot, "join"); }          // a new man in a slot: his state comes back (s1)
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
  shopTick();                                                    // (29_shop.js) the shop's questions, once the plugin has named the shop
}
// requests the plugin will not answer any more: a buy ends with one line (nothing is given or charged here), a crate is asked again of
// whoever decides now
function srvSettle() {
  const pend = [...srv.pend.values()]; srv.pend.clear();
  for (const q of pend) {
    const p = players.get(q.slot); if (!p) continue;
    if (q.kind === "buy") toast(p, srvEco() ? "ARMORY BUSY" : "ARMORY CLOSED", 2.5);
    else if (q.kind === "crate") crateRequest(p, q.replace);
  }
}
// the plugin keeps no points (any more): the armory closes, its card, prompt and points go. What a player holds he keeps until the round ends
function srvShut() {
  srv.eco = false; srv.limits = null; srv.costs = null;
  for (const p of players.values()) {
    p.rq = 0; p.armory = false; if (p.infoUntil === p.armCard) p.infoUntil = 0;
    if (!p.bot) hText(p, "mv_st_role", p.team === T || p.team === CT ? classTag(p, p.team) : "");      // (a dead man's class tag is not drawn again before his next deploy)
  }
  srvSettle();
}
// the plugin stopped answering (unloaded, crashed, the map changed under it)
function srvLost(why) {
  if (!srv.on) return;
  shopOff(); srvCredOff();                                       // nobody wears a shop uniform any more, nothing more is reported
  srv.on = false; srv.skins = false; srv.lost++; srv.helloAt = TNOW; srv.asked = 0;      // (fuzz) the next "on" answers no hello of ours
  // (review S1-R6) a plugin that keeps coming back and going (its payloads unreadable, a crash loop): after LOST_MAX, no more hellos
  srv.hellos = srv.lost >= CONFIG.SERVER.LOST_MAX ? CONFIG.SERVER.HELLO_MAX : 0;
  log("server bridge: plugin lost (" + why + "): the armory is closed; limits, crates and skins are the script's again");
  srvShut();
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
// g1.<1|0>: this server runs the map with its own guns, or with CS2's (WarfareMode docs/CONTRACT.md section 21). None ever: our own. The first one decides for the
// whole map load (carried over a script reload); it comes with the answer to the first hello, before anybody deploys. A little later, still in the first round, whoever
// holds one of our classes gets CS2's gun for it; after that round it is too late (a plugin loaded in the middle of the map): the next map load
const mapGuns = { said: /** @type {boolean | null} */ (null) };
function srvGuns(v) {
  if (v !== "0" && v !== "1") return;
  const own = v === "1";
  if (mapGuns.said !== null) { if (mapGuns.said !== own) log("server bridge: g1." + v + " now, but this map load runs with " + (CONFIG.OWN_GUNS.ON ? "its own" : "CS2's") + " guns: from the next one on"); return; }
  if (!own && CONFIG.OWN_GUNS.ON && (game.rounds > 0 || game.over)) { mapGuns.said = true; log("server bridge: g1.0 after the first round: CS2's guns from the next map load on"); return; }
  mapGuns.said = own;
  log("server bridge: " + (own ? "the map's own guns" : "CS2's own guns"));
  if (!own) gunsOff();
}
function gunsOff() {
  if (!CONFIG.OWN_GUNS.ON) return;
  const all = () => new Set(Object.values(CONFIG.KITS).flatMap((K) => Object.values(K.weapon || {}))), ours = [...all()];
  const looks = Object.keys(ownLook);      // (a gun with one side's own model on it goes too, though its class stays)
  ownGunsOff();
  const cs2 = all(), gone = [...ours.filter((c) => !cs2.has(c)), ...looks];
  for (const p of players.values()) {
    p.rqDrawAt = 0; if (!p.bot && p.clsUntil > TNOW) classCard(p, p.cls, "", p.clsUntil - TNOW);
    const pawn = pawnOf(p.slot); if (!pawn || p.stowed) continue;      // (in a seat: he gets his kit on the way out)
    try { if (pawn.IsAlive() && gone.some((c) => pawn.FindWeapon(c))) { equip(p, pawn, false); stats.gunsSwapped = (stats.gunsSwapped || 0) + 1; } } catch (e) { logErr("guns", e); }
  }
}
// one payload: kind.fields (plugin Core/Protocol.cs)
function srvMail(pl) {
  const f = String(pl).split("."), kind = f[0];
  srv.got++;
  if (kind === "on") {
    // unasked: not the answer to a hello (that comes within a few ticks), so from a copy that knows nothing of this map yet: loaded after
    // our hello, or (again) reloaded between two pings
    const was = srv.on, late = srv.asked > 0 && TNOW - srv.helloAt > 1, unasked = !srv.asked || late, again = was && unasked;
    srv.asked = unasked ? 0 : srv.asked - 1;
    srv.on = !!CONFIG.SERVER.ON; srv.proto = +f[1] || 0; srv.ver = f[2] || ""; srv.skins = ((+f[3] || 0) & 1) !== 0; srv.onAt = TNOW;
    // (WarfareMode) the features it runs, joined by "-": economy, skins, shop, credits. No such field = MonsoonMode: the economy alone
    const feat = f[4] ? f[4].split("-") : ["economy"];
    srv.eco = srv.on && feat.includes("economy");
    // before WarfareMode 1.2 a plugin pays only what the map says, and this map says nothing: prices its config may name open no armory
    const v = /^(\d+)x(\d+)/.exec(srv.ver); srv.pays = !!v && (+v[1] > 1 || +v[2] >= 2);
    srv.nades = !!v && (+v[1] > 1 || +v[2] >= 3);                   // (1.2 would take the points for a single grenade and hand out none)
    if (!srv.eco) srvShut(); else if (again) srvSettle();
    if (!was) {
      log("server bridge: plugin " + srv.ver + " is here (" + feat.join(", ") + "; protocol " + srv.proto + (srv.proto !== CONFIG.SERVER.PROTOCOL ? ", the script speaks " + CONFIG.SERVER.PROTOCOL : "") + ", skins " + (srv.skins ? "the plugin's" : "the script's") + (srv.eco && !srv.pays ? ", too old for this map's armory" : "") + ")");
    }
    // everybody's skin is looked at afresh: a model the old copy still held for a player went with it, whoever sets the skins now
    if (!was || again) for (const p of players.values()) { p.uniformDone = false; p.skinAsk = ""; }
    // back after a loss, in another round than it was last heard in: it may be the same copy, with the old round's points, unlocks and credit limits
    if (srv.on && srv.heardIn && srv.heardIn !== stats.rounds) srvSend(-1, "round", [stats.rounds]);
    srv.heardIn = stats.rounds;
    // (the plugin loaded late, or was reloaded) it needs our hello: without it `c1` names no price. Its answer, an `on` like this one, is what
    // the lists below go out for: a hello clears what the plugin had been told
    // (review) not when it may be the late answer to such a hello: a plugin that always takes over a second got one hello after the other, and
    // paid nothing meanwhile. Until the answer no events go out: the plugin has just forgotten their names
    if (srv.on && unasked && !(late && TNOW - srv.upAt < CONFIG.SERVER.HELLO_EVERY)) { srv.upAt = TNOW; srvCredOff(); srvHello("plugin came up"); return; }
    if (srv.on && feat.includes("credits")) { srv.cred = true; srvEvents(); } else srvCredOff();
    shopFeature(srv.on && feat.includes("shop"));
    return;
  }
  if (kind === "g1") { if (CONFIG.SERVER.ON) srvGuns(f[1]); return; }      // (whatever the features are)
  if (!srv.on) return;
  srv.heardIn = stats.rounds;
  if (kind === "p1") { srv.pend.delete("-1:ping"); return; }
  if (kind === "i1") { if (shop.on) shop.inbox.push(f); return; }
  if (!srv.eco && ["c1", "s1", "b1", "k1"].includes(kind)) return;    // a late answer from before it stopped keeping points
  if (kind === "c1") {
    const C = {};                                                  // no price at all (c1.0), or an older plugin: the armory stays closed
    if (srv.pays) for (const w of f.slice(1)) { const m = /^([a-z0-9]+)-(\d+)$/.exec(w); if (m && CONFIG.UNLOCK_ORDER.includes(m[1]) && (srv.nades || !CONFIG.UNLOCKS[m[1]].nade)) C[m[1]] = +m[2]; }
    srv.costs = Object.keys(C).length ? C : null;
    for (const p of players.values()) p.rqDrawAt = 0;
    return;
  }
  const num = (x) => /^\d+$/.test(x || ""), p = num(f[1]) ? players.get(+f[1]) : undefined;      // (an empty field is no slot 0, no 0 points and no "sold")
  if (kind === "l1") {
    srv.limits = {};
    for (const w of f.slice(1)) { const m = /^([a-z0-9]+)-(\d+)$/.exec(w); if (m && CONFIG.GAME.CLASSES[m[1]]) srv.limits[m[1]] = +m[2]; }
    return;
  }
  if (!p) return;
  // m1 (the skin) is for bots too: the plugin sets every pawn's model in server mode; the rest is humans only
  if (kind === "m1") { if (f[2] === "1") { const pawn = pawnOf(p.slot); if (pawn) skinRestore(p, pawn); stats.skinSets = (stats.skinSets || 0) + 1; } return; }
  if (p.bot) return;
  if (kind === "s1") { if (num(f[2]) && f[3]) srvState(p, f); return; }
  if (kind === "w1") { shopWear(p, f); return; }
  if (kind === "b1" && num(f[3])) {
    const id = f[2], code = +f[3], q = srv.pend.get(p.slot + ":buy");
    srv.pend.delete(p.slot + ":buy");
    if (!CONFIG.UNLOCKS[id]) return;
    if (CONFIG.UNLOCKS[id].nade) { nadeAnswer(p, id, code, +f[4] >= 0 ? +f[4] : costOf(id)); return; }
    if (code === 0 || code === 3) { reqBought(p, id, q ? q.atRack : false, code === 0, q ? q.pick : ""); return; }
    stats.reqDenied++;
    const U = CONFIG.UNLOCKS[id], cost = +f[4] >= 0 ? +f[4] : costOf(id);
    toast(p, code === 1 ? U.label + ": " + cost + " POINTS" : code === 6 ? "ARMORY BUSY" : code === 4 ? "ARMORY CLOSED" : "NO SUCH UPGRADE", 2.5);
    return;
  }
  if (kind === "k1") { srv.pend.delete(p.slot + ":crate"); crateAnswer(p, f[2] === "1", +f[3] || 0); return; }
  srv.unknown = (srv.unknown || 0) + 1;                            // a payload from a newer plugin: ignored
}
// s1.<slot>.<points>.<unlocks>.<gain>.<why>: the plugin's word on his points and the round's unlocks (the PILOT seat of a
// flag capture is not among them: p.seatLives, 25_weapons)
function srvState(p, f) {
  const pts = Math.max(0, +f[2] || 0), ids = f[3] && f[3] !== "0" ? f[3].split("-").filter((id) => !!CONFIG.UNLOCKS[id]) : [];
  p.rq = pts;
  if (+f[4] > 0) pointGain(p, Math.round(+f[4]), f[5]);            // (73_points.js) "+2 KILL" beside the points
  if (f[5] === "death" && nadesBought(p)) p.nadeDied = TNOW;       // (the kill event may come after this line: carriesUpgrade)
  p.unlocks.clear(); for (const id of ids) p.unlocks.add(id);
  if (f[5] === "resupply" && +f[4] > 0) toast(p, "+" + (+f[4]) + " RESUPPLY", 1.5);      // (28_crate.js: what the refill paid)
  if (f[5] === "heal" && +f[4] > 0) toast(p, "+" + (+f[4]) + " HEALED", 1.5);              // (... and the health box)
  // (S3) the plugin ended a class's unlock (the PILOT seat at his death, a new round): the class goes too once he is out of the seat
  if (!p.heli && classLocked(p, p.cls)) dropLockedClass(p);
  if (CONFIG.KITS[p.kit] && CONFIG.KITS[p.kit].unlock && !kitOpen(p, p.kit)) { const b = classOf(p.cls).kit; p.kitNext = CONFIG.KITS[b] && !CONFIG.KITS[b].unlock ? b : "rifle"; }      // the plugin took it away (round)
  p.rqDrawAt = 0;
}
// the class limit the server sets (0 = the map's own rule)
function srvLimit(c) { return srv.on && srv.limits && srv.limits[c] > 0 ? srv.limits[c] : 0; }
// the plugin sets this model when the pawn is alive and past its spawn grace (the ClothCrashGuard rule) and answers m1
function srvSkinOther(p, m) { return srv.on && srv.skins && !!p.skinAsk && p.skinAsk !== m; }      // the plugin was last asked for another model
function srvSkin(p, m) {
  if (p.skinAsk === m && TNOW - (p.skinAskAt || -99) < CONFIG.SERVER.SKIN_RESEND) return;
  p.skinAsk = m; p.skinAskAt = TNOW; stats.skinAsks = (stats.skinAsks || 0) + 1;
  srvSend(p.slot, "skin", [m]);
}
function srvBuy(p, id, cost, atRack, pick) {   // cost = the price he was shown (c1); pick = the kit asked for (S2)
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
  const nm = boxName(p.crateKind);
  toast(p, wait > 0 ? nm + " IN " + wait + " S" : (p.crateKind === "health" ? "BOX" : "CRATE") + " ALREADY DOWN", 2.5);
}
function crateGone(p) {
  if (!p) return;
  const c = crateLocal.get(p.slot); if (c && c.alive > 0) c.alive--;
  if (srvHuman(p)) srvSend(p.slot, "crategone");
}

Instance.OnScriptInput("mv_srv_on", (data) => { try { srvInput(data, true); } catch (e) { logErr("mv_srv_on", e); } });
Instance.OnScriptInput("mv_srv", (data) => { try { srvInput(data, false); } catch (e) { logErr("mv_srv", e); } });
