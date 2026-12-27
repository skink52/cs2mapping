// 35_server: the line to the server plugin WarfareMode (docs/SERVER_SHOP.md; the protocol in general: docs/creation/map-server-hooks.md).
// The plugin keeps what players own, sells it and pays credits; this script keeps the world. It says which of the plugin's uniforms
// this build can show, asks what each human wears (36_shop.js) and reports what happened (srvEvent). It never sees a SteamID, a price or an
// amount. Without the plugin (no answer to `hello`) nothing in here does anything: a few console lines, then silence.
//   map -> plugin: Console.ServerCommand("echo tw_evt <slot> <op> [args]"). Never put player text in one of these lines
//   plugin -> map: the inputs tw_srv_on / tw_srv on this point_script. The payload is the NAME of the entity that comes as the input's
//                  activator and caller ("tw_mail.<seq>.<payload>"). An input that brings neither: the newest unread mailbox among the
//                  info_targets, by its number. A payload read before is dropped, never used twice
// These names are in the plugin's profile "trench": add, never rename.

// round: this map's rounds, for the plugin's limits per round (carried over a script reload); asked: when the open ping went out, -1 = none open;
// again: it is the second one in a row
const srv = { on: false, cred: false, ver: "", proto: 0, helloAt: -99, hellos: 0, lost: 0, tick: -1, lines: 0, queue: [], round: 0, pingAt: -99, asked: -1, again: false,
              mailEnt: undefined, seq: 0, sent: 0, got: 0, bad: 0, stale: 0, scans: 0, unknown: 0, noMail: 0, noMailAt: -99 };

function srvWord(x) { return String(x).replace(/[^A-Za-z0-9_./-]/g, "").slice(0, 160) || "0"; }
function srvSend(slot, op, args) {
  if (!CONFIG.SERVER.ON) return;
  srv.queue.push("echo " + CONFIG.SERVER.CMD + " " + slot + " " + op + (args && args.length ? " " + args.map(srvWord).join(" ") : ""));
  if (srv.queue.length > 600) srv.queue.splice(0, srv.queue.length - 600);
  srvFlush();
}
function srvFlush() {
  if (srv.tick !== tickN) { srv.tick = tickN; srv.lines = 0; }
  while (srv.queue.length && srv.lines < CONFIG.SERVER.LINES_PER_TICK) {
    srv.lines++; srv.sent++;
    try { Console.ServerCommand(srv.queue.shift()); } catch (e) { logErr("server line", e); }
  }
}
// hello <protocol> <version> <cap> <carry> <keep> <life> <grants> <shop>: this map has no round economy, so 3 to 7 are 0. The last one is always
// 1: "this script speaks the new lines". Without it the plugin never answers a map like this one, and the credits would go too
function srvHello(why) {
  srv.helloAt = now(); srv.hellos++;
  shop.items.clear(); shop.mail.clear(); shop.no = 0;                // whoever answers a hello announces everything again
  srvSend(-1, "hello", [CONFIG.SERVER.PROTOCOL, CONFIG.SERVER.VERSION, 0, 0, 0, 0, 0, 1]);
  if (srv.hellos === 1) Console.Log("[tw] server: hello (" + why + ")");
}
// map start and script reload: nothing is known yet (a reloaded script has forgotten every answer; the plugin sends everything again)
function srvInit(why) {
  if (!CONFIG.SERVER.ON) return;
  shopOff();
  srv.on = false; srv.cred = false; srv.hellos = 0; srv.lost = 0; srv.asked = -1; srv.queue.length = 0;
  srvHello(why);
}
// a new round: the plugin's limits per round start again. One that starts while nobody listens is told by srvOn. No plugin yet: it is asked
// for again (it may have been loaded since), but not twice in the same moment (the map start is also a round start)
function srvRound() {
  srv.round++;
  if (!CONFIG.SERVER.ON) return;
  if (srv.on) { if (srv.cred) srvSend(-1, "round", [srv.round]); }
  else if (srv.lost < CONFIG.SERVER.LOST_MAX) { srv.hellos = now() - srv.helloAt < 1 ? 1 : 0; if (!srv.hellos) srvHello("round"); }
}
// every tick (90_main think)
function srvTick(t) {
  const S = CONFIG.SERVER;
  if (!S.ON) return;
  if (srv.queue.length) srvFlush();
  if (!srv.on) { if (srv.hellos < S.HELLO_MAX && t - srv.helloAt >= S.HELLO_EVERY) srvHello("retry"); return; }
  if (srv.asked >= 0) {
    if (t - srv.asked > S.ANSWER_WAIT) {                             // one lost ping is no lost plugin: it may be in the middle of a reload
      if (srv.again) { srvLost("no answer to two pings"); return; }
      srv.again = true; srv.asked = t; srvSend(-1, "ping");
    }
  } else if (t - srv.pingAt >= S.PING_EVERY) { srv.pingAt = t; srv.asked = t; srv.again = false; srvSend(-1, "ping"); }
  shopTick(t);
}
// the plugin stopped answering (unloaded, crashed): nobody wears a shop uniform any more, nothing more is reported. A plugin that keeps
// coming and going is not called again after LOST_MAX times (an "on" it sends by itself still counts)
function srvLost(why) {
  shopOff(); srvCredOff();
  srv.on = false; srv.asked = -1; srv.lost++; srv.helloAt = now();
  srv.hellos = srv.lost >= CONFIG.SERVER.LOST_MAX ? CONFIG.SERVER.HELLO_MAX : 0;
  Console.Log("[tw] server: plugin lost (" + why + "): the map's own uniforms, no reports");
}

// ------------------------------------------------------------------ what happened, for the server's credits
// a list of names: 9 joined by "-" an argument, 2 arguments a line, more lines as needed; "0" = none
function srvList(op, names, kind) {
  const args = [];
  for (let i = 0; i < names.length; i += 9) args.push(names.slice(i, i + 9).join("-"));
  for (let i = 0; i < Math.max(1, args.length); i += 2) srvSend(-1, op, (kind ? [kind] : []).concat(args.length ? args.slice(i, i + 2) : ["0"]));
}
// no credits any more: reports still in the queue go too
function srvCredOff() { if (srv.cred) { srv.cred = false; srv.queue = srv.queue.filter((l) => l.split(" ")[3] !== "ev"); } }
// p did `name`. Called beside each place that already decides it for the front score, so the same rules hold for both. Humans on a side
// only, not in warmup, while the round runs ("roundwon" is the one that comes after its end). What it is worth is the server's own table
// (its credits.json): no amount is ever sent, shown or known here, and no answer comes. Without the feature the event is gone. how, cls: only a kill
// has them (srvKill)
function srvEvent(p, name, how, cls) {
  if (!srv.cred || !p || p.bot || (p.team !== T && p.team !== CT) || !CONFIG.SERVER.EVENTS.includes(name)) return;
  if (front.over !== (name === "roundwon") || warmup()) return;
  srvSend(p.slot, "ev", how ? [name, 1, how, cls] : [name]);
  stats.srvEvents[name] = (stats.srvEvents[name] || 0) + 1;
}
// a kill: what he killed with, and as what, two more words on its line for the server's statistics. The words are the same on every map (the plugin's
// CONTRACT.md section 19); a new one needs no change there, and an older plugin does not read them. Every rifle of this war is "small": both sides'
// riflemen carry one that is a sniper rifle to CS2
const STAT_HOW = { shot_down: "small", plane_gun: "airgun", mortar: "artillery", bomb: "airbomb", mine: "other" };
const STAT_ROLE = { artillery: "mortar", gas: "mortar", airgun: "air", airbomb: "air", crash: "air" };      // his shell may land when he is something else by now
function statGun(weapon, inflictor) {      // "other": the game named nothing that says it
  let w = "", i = ""; try { w = weapon ? weapon.GetClassName() : ""; } catch (e) {} try { i = inflictor ? inflictor.GetClassName() : ""; } catch (e) {}
  return /grenade|molotov|inferno|flashbang|decoy/.test(w + " " + i) ? "grenade" : !w ? "other" : /knife|bayonet/.test(w) ? "knife" : "small";
}
function srvKill(a, vp, weapon, inflictor) {
  const how = hurtSrc ? STAT_HOW[hurtSrc] || hurtSrc : statGun(weapon, inflictor);
  srvEvent(a, vp.bot ? "killbot" : "kill", how, STAT_ROLE[how] || killRole(a) || "infantry");
}
// he deploys for a side: since when, for "roundwon". Leaving that side starts it again (50_roles leaveTeam)
function foughtFor(p, team) { if (p.fought !== team) { p.fought = team; p.foughtAt = now(); } }
// awake: his own hand moved something lately (90_main tickAfk). p.lastActive is no good for this: every deployment sets it, so a sleeper who
// is shot now and then would count as awake
function srvAwake(p, t) { return t - p.inputAt <= CONFIG.SERVER.AWAKE; }
// a spiked mortar was worth it: someone awake (or a script bot) serves it, or it fired a moment ago
function crewServes(c, t) {
  return t - c.firedAt <= CONFIG.SERVER.GUN_USED || [c.a, c.b].some((s) => { const q = s >= 0 ? players.get(s) : undefined; return !!q && (q.bot || srvAwake(q, t)); });
}
// the winners (80_score endRound): on side w, fighting for it since WIN_SECS, and awake
function srvRoundWon(w, t) {
  if (!w || !srv.cred) return;
  for (const p of players.values())
    if (p.team === w && p.fought === w && t - p.foughtAt >= CONFIG.SERVER.WIN_SECS && srvAwake(p, t)) srvEvent(p, "roundwon");
}

// ------------------------------------------------------------------ plugin -> map
const SEQ_WRAP = 1000000;    // the plugin's Protocol.SeqWrap
// a mailbox's name -> { seq, pl } (seq 0: a name without the number), or null when it is no mailbox
function srvName(ent) {
  let name = ""; try { name = String(ent.GetEntityName() || ""); } catch (e) { return null; }
  if (name.indexOf(CONFIG.SERVER.MAIL) !== 0) return null;
  const rest = name.slice(CONFIG.SERVER.MAIL.length), m = /^(\d+)\.(.+)$/.exec(rest);
  return m ? { seq: +m[1], pl: m[2] } : { seq: 0, pl: rest };
}
// how far seq is past the last one read (1 = the next; 0 or more than half the wrap = old)
function srvAhead(seq) { return srv.seq ? (seq - srv.seq + SEQ_WRAP) % SEQ_WRAP : Math.max(1, Math.min(seq, SEQ_WRAP / 2 - 1)); }
function srvTake(ent, n) { srv.mailEnt = ent; if (n.seq) srv.seq = n.seq; return n.pl; }
// e = the input's caller / activator: that payload, always (a fresh entity). Without one: see the header
function srvRead(e, on) {
  const ent = live(e);
  if (ent) { const n = srvName(ent); return n ? srvTake(ent, n) : ""; }
  let best = null, bestEnt, bestD = SEQ_WRAP;
  const consider = (x) => {
    const n = x && srvName(x); if (!n) return;
    // tw_srv_on with no entity: the newest "on" (a reloaded plugin starts its numbers again)
    const d = on ? (n.pl.indexOf("on.") === 0 ? SEQ_WRAP - n.seq : SEQ_WRAP) : n.seq ? srvAhead(n.seq) : SEQ_WRAP;
    if (d > 0 && d < (on ? SEQ_WRAP : SEQ_WRAP / 2) && d < bestD) { best = n; bestEnt = x; bestD = d; }
  };
  if (CONFIG.SERVER.MAIL_SCAN) {
    srv.scans++;
    let list = []; try { list = Entities.FindByClass("info_target") || []; } catch (err) {}
    for (const x of list) consider(live(x));
  } else consider(live(srv.mailEnt));
  if (best) return srvTake(bestEnt, best);
  if (live(srv.mailEnt)) srv.stale++;
  return "";
}
function srvInput(data, on) {
  const stale = srv.stale, pl = srvRead((data && (data.caller || data.activator)) || undefined, on);
  if (pl) { srvMail(pl); return; }
  if (srv.stale !== stale) return;                                   // an old payload again: dropped, not an unreadable one
  srv.bad++;
  // an "on" that cannot be read: the plugin is there but nothing it sends would reach us. Stay local and tell it: it tries another way
  if (!on || now() - srv.noMailAt <= 2) return;
  srv.noMail++; srv.noMailAt = now();
  if (srv.noMail <= 3) Console.Log("[tw] server: the plugin answered but its payload could not be read (no mailbox entity): staying local, asking it for another way");
  srvSend(-1, "nomail");
}
// one payload: kind.fields. Kinds this map has no use for (the round economy's s1 b1 l1 c1 k1, the plugin-set model's m1) and those of a
// newer plugin are ignored
function srvMail(pl) {
  const f = String(pl).split("."), kind = f[0];
  srv.got++;
  if (kind === "on") { srvOn(f); return; }
  if (kind === "g1") { srvGuns(f[1]); return; }
  if (!srv.on) return;
  if (kind === "p1") srv.asked = -1;
  else if (kind === "i1") { if (shop.on) shop.mail.set(f[1], f); }
  else if (kind === "w1") shopWear(players.get(+f[1]), f);
  else srv.unknown++;
}
// g1.1 / g1.0: the map's own guns, or CS2's (the server's manager decides; WarWeapons). The first one of a map load counts, over rounds and a lost plugin, and only
// until the second round starts: a plugin loaded later counts from the next map on. None at all = our own. Whoever holds a rifle already gets the right one at once
function srvGuns(v) {
  if (!CONFIG.SERVER.ON || (v !== "0" && v !== "1")) return;
  if (srv.guns !== undefined) { if (srv.guns !== v) Console.Log("[tw] server: guns " + v + " asked for, but " + srv.guns + " stays until the next map"); return; }
  if (srv.round > 1) { srv.guns = "1"; if (v === "0") Console.Log("[tw] server: CS2's guns asked for too late, they count from the next map on"); return; }
  srv.guns = v; if (v === "1") return;
  const own = [...Object.values(CONFIG.INF_RIFLE), ...Object.values(CONFIG.UPGRADE)];
  Object.assign(CONFIG, CONFIG.GUNS_CS2);
  Console.Log("[tw] server: CS2's own guns on this map");
  for (const p of players.values()) {
    p.ammo = {}; p.rifle = undefined;                                // kept by class: the old ones mean nothing now
    if (!p.deployed || p.role !== "infantry") continue;              // no weapons in the briefing room; a mortar crew's pistol is the same class in both
    const pawn = pawnOf(p.slot); if (!pawn || !pawn.IsAlive() || !own.some((n) => pawn.FindWeapon(n))) continue;
    try { equip(p, pawn, true); } catch (e) { logErr("guns", e); }
  }
}
// on.<protocol>.<version>.<flags>.<features joined by ->: each one is the whole truth: a feature it no longer names stops. No such field = an
// old plugin that knows only the round economy: nothing for this map. The flag and the word "skins" (the plugin sets the models) are not used
// here: this map changes a model only in the briefing room, before the weapons are handed out (50_roles uniform), and the plugin can't know when
function srvOn(f) {
  if (!CONFIG.SERVER.ON) return;
  const was = srv.on, feat = f[4] ? f[4].split("-") : [];
  srv.on = true; srv.proto = +f[1] || 0; srv.ver = f[2] || "";
  srv.pingAt = now(); srv.asked = -1;                                // as good as an answer to a ping
  if (!was) {
    Console.Log("[tw] server: plugin " + srv.ver + " is here (" + (feat.join(", ") || "no features") + "; protocol " + srv.proto + (srv.proto !== CONFIG.SERVER.PROTOCOL ? ", the script speaks " + CONFIG.SERVER.PROTOCOL : "") + ")");
  }
  if (now() - srv.helloAt > 5) srvHello("plugin came up");           // an "on" nobody asked for (loaded late, or reloaded): it needs our hello
  // the round too: it may have started while nobody listened, and the limits of the last one would go on (the same number again changes nothing)
  if (feat.includes("credits")) { srv.cred = true; srvList("events", CONFIG.SERVER.EVENTS); if (srv.round > 0) srvSend(-1, "round", [srv.round]); } else srvCredOff();
  shopFeature(feat.includes("shop"));
}

Instance.OnScriptInput("tw_srv_on", (data) => { try { srvInput(data, true); } catch (e) { logErr("tw_srv_on", e); } });
Instance.OnScriptInput("tw_srv", (data) => { try { srvInput(data, false); } catch (e) { logErr("tw_srv", e); } });
try { globalThis.__twDebug.srv = srv; } catch (e) {}
