// ------------------------------------------------------------------ 20_players: state, roles, kits, spawn flow, uniforms
const players = new Map();   // slot -> P
const ROLE_NAME = { infantry: "INFANTRY", artillery: "ARTILLERY", air: "AIRCREW" };
function P(slot) {
  let p = players.get(slot);
  if (!p) {
    p = { slot, ctl: null, bot: false, team: 0, role: null, pref: "", waitRole: "", kit: "rifle", deployed: false, deployAt: 0, first: true, spawnSel: "base",
          hud: new Map(), toastUntil: 0, bannerUntil: 0, infoUntil: 0, prevKeys: 0, kills: 0, merit: 0, flown: 0, scripted: false,
          seenAt: 0, hudReady: false, hudBlockUntil: 0, hudErr: 0, hudDirty: false, helpAt: -99, hints: 0, gunNote: 0, seatHelpAt: -99,     // playtest 1: HUD readiness, chat hints, first flag visit
          // seats: helicopter (heli + seat index), emplaced gun, battery crew / board
          heli: null, seat: -1, cam: null, camParent: undefined, camKind: "", camBack: 0, camSentBack: 0, camSentAt: -99, camLift: 0, camSentLift: 0, camClip: 1, camCache: null, ringOutAt: 0, hidden: false, moveNone: false,
          mount: -1, crew: -1, board: false, u: 0.5, v: 0.5, msnSel: -1, carrying: "", carryEnt: -1, shellSel: 0,
          holdT: 0, holdKind: "", holdShow: false, atReadyAt: 0, atGiveAt: 0, ropeUntil: 0, noFallUntil: 0,
          uniformAt: 0, uniformDone: false, noUniform: false, stockModel: "", skinKey: "", skinModel: "", aidAt: -999, aidBotAt: 0, kitNext: "", protectUntil: 0, sane: false,
          afk: false, afkAt: 0, afkEye: 0, afkPos: null, afkCheck: 0, statusAt: 0,
          fired: 0, hits: 0, missions: 0, here: "",
          // requisition and the armory (25_weapons): points, this round's unlocks, damage taken per enemy (assists), the card, grenades held
          name: "", rq: 0, unlocks: new Set(), dmgBy: new Map(), rqGain: 0, rqGainUntil: 0, rqDrawAt: 0, armory: false, armSel: 0, nadesHeld: [], stowed: false,
          // bots
          aiRole: "", aiGun: null, goal: "", leashAt: 0, leashPos: null, leashMoved: 0, lastCombat: -99, deployedAt: 0,
          // overhaul 1: class (CONFIG.GAME.CLASSES; clsPick = chosen in the briefing room, so it carries its grant), the unlocks a class
          // granted (not bought), this round's kills / captures / defences / deaths (win screen), the MG bipod, the gun sight, render alpha
          cls: "rifleman", clsPick: false, granted: new Set(), rk: 0, caps: 0, defs: 0, rdeaths: 0, bipod: false, bipodT: 0, sightOn: false,
          endShown: false, tint: 255, lobbyAt: 0, helpChatAt: -99, hintAt: 0, rtoToastAt: -99 };
    players.set(slot, p);
  }
  return p;
}
function teamCount(team, pred) { let n = 0; for (const q of players.values()) if (q.team === team && (!pred || pred(q))) n++; return n; }
function humansOn(team) { return teamCount(team, (q) => !q.bot && !q.afk); }     // AFK humans do not keep the AI out of the seats
// overhaul 4 (OVERHAUL_4 R1): the ONLY pilot test. A human is a pilot by class (PILOT), a bot by the AI director's role.
function isPilot(p) { return !!p && (p.bot ? p.aiRole === "pilot" : p.cls === "pilot"); }
function atBase(p, pos) { const c = LAYOUT[tagOf(p.team)].centre; return !!pos && Math.hypot(pos.x - c[0], pos.y - c[1]) < CONFIG.BASE_RADIUS; }

// ------------------------------------------------------------------ roles
function crewOpen(team, human) {
  for (const g of guns[team] || []) {
    if (g.crew.length < CONFIG.ROLES.ARTY_CREW) return true;
    if (human && g.crew.some((s) => { const q = players.get(s); return q && q.bot; })) return true;
  }
  return false;
}
function takeCrew(p, team) {
  const list = guns[team] || [], MAXC = CONFIG.ROLES.ARTY_CREW;
  const humansIn = (g) => g.crew.filter((s) => { const q = players.get(s); return q && !q.bot; }).length;
  let best = null, bestScore = -1;
  for (const g of list) {
    const h = humansIn(g);
    const free = g.crew.length < MAXC || (!p.bot && h < g.crew.length);
    if (!free) continue;
    // pairs form first: a gun with one human is the best seat, then an empty one
    const score = (h === 1 ? 10 : 0) + (g.crew.length === 0 ? 5 : 0) + Math.random();
    if (score > bestScore) { bestScore = score; best = g; }
  }
  if (!best) return false;
  // a bot on the gun gives way to a human: when the gun is full, and also when there is room (review 3: the AI crewman stayed frozen
  // at a gun the human now runs, doing nothing, and the director still counted him as the side's AI crew). Released, he goes back to
  // the infantry and the director may give him an empty gun.
  if (!p.bot) {
    for (const s of best.crew.slice()) { const q = players.get(s); if (q && q.bot) { aiRelease(q, true); stats.crewReleased++; } }
  }
  if (best.crew.length >= MAXC) return false;
  best.crew.push(p.slot); p.crew = best.k;
  return true;
}
function leaveCrew(p) {
  if (p.crew >= 0 && p.team && guns[p.team]) {
    const g = guns[p.team][p.crew];
    if (g) { const i = g.crew.indexOf(p.slot); if (i >= 0) g.crew.splice(i, 1); if (g.aimer === p.slot) g.aimer = -1; }
  }
  dropCarry(p);
  p.crew = -1; p.board = false;
}
function ownHeli(p) { for (const h of helis[p.team] || []) if (h.owner === p.slot) return h; return null; }
function airOpen(team, human) {
  for (const h of helis[team] || []) {
    if (!h.ent) continue;
    if (h.owner < 0) return true;
    const q = players.get(h.owner);
    if (human && q && q.bot) return true;
  }
  return false;
}
// give p a helicopter: a free one, or (for a human) one an AI pilot holds. Returns "ok", "wait" (the AI is bringing it home) or "".
function takeHeli(p, team) {
  const list = (helis[team] || []).filter((h) => h.ent);
  let h = list.find((x) => x.owner === p.slot);
  if (h) return "ok";
  // free ones (and one that was coming home for p whose AI pilot has gone meanwhile: it was locked for the round, review 2);
  // an armed one that is standing on its pad first
  const open = list.filter((x) => x.owner < 0 && (x.yieldTo < 0 || x.yieldTo === p.slot));
  h = open.find((x) => x.state !== "dead" && x.M.ROCKETS > 0) || open.find((x) => x.state !== "dead") || open[0];
  if (h) { h.owner = p.slot; cancelAirWait(p); return "ok"; }
  if (p.bot) return "";
  // one AI helicopter comes home per human: a second !air (or a respawn with the air preference) used to call a second one, and
  // every AI pilot after the first landed and quit for nobody (review 2)
  if (list.some((x) => x.yieldTo === p.slot)) return "wait";
  for (const x of list) {
    const q = players.get(x.owner);
    if (!q || !q.bot) continue;
    if (x.yieldTo >= 0) continue;                                          // already coming home for someone else
    if (x.state === "parked" || x.state === "dead") { aiRelease(q, true); x.owner = p.slot; x.yieldTo = -1; return "ok"; }
    x.yieldTo = p.slot; return "wait";
  }
  return "";
}
// a human who asked for a helicopter the AI was flying and then wants something else: the AI keeps it (it no longer comes home)
function cancelAirWait(p) {
  p.waitRole = "";
  for (const h of helis[p.team] || []) if (h.yieldTo === p.slot) h.yieldTo = -1;
}
function leaveHeliRole(p) { for (const h of helis[p.team] || []) { if (h.owner === p.slot) h.owner = -1; if (h.yieldTo === p.slot) h.yieldTo = -1; } }
function setRole(p, role, team) {
  if (!p.bot && role !== "infantry") role = "infantry";       // overhaul 4: the air and artillery roles are the AI director's (bots) only
  if (p.role === "artillery" && role !== "artillery") leaveCrew(p);
  if (p.role === "air" && role !== "air") leaveHeliRole(p);
  if (role === "artillery" && (p.role !== "artillery" || p.crew < 0)) { if (!takeCrew(p, team)) role = "infantry"; }
  if (role === "air" && takeHeli(p, team) !== "ok") role = "infantry";
  if (role === "air" && p.role !== "air") p.flown++;
  p.role = role;
  if (role !== "infantry") p.waitRole = "";
}
function chooseRole(p, team) {
  // overhaul 4: every human is "infantry" (a PILOT is a class); bots keep the role the AI director gave them
  if (p.bot) { if (!p.aiRole && p.role !== "infantry") setRole(p, "infantry", team); else if (!p.role) setRole(p, "infantry", team); return; }
  setRole(p, "infantry", team);
}
// the old role commands (overhaul 4): !air / !pilot = the PILOT class, !infantry = RIFLEMAN, !artillery = a pointer to the guns (anyone
// may use them). A class picked in the briefing room, or at the base on foot, takes effect at once (a redeploy where he stands: a
// PILOT goes to the pad); out in the field it waits for the next deploy (not a way out of a fight). force = now, wherever he is.
function requestRole(p, role, force) {
  const team = p.team;
  if (team !== T && team !== CT) return;
  if (role === "artillery") { toast(p, "GUNS: WALK TO THE BATTERY", 3); return; }
  const c = role === "air" ? "pilot" : "rifleman";
  if (c !== "pilot") cancelAirWait(p);
  if (p.cls === c && p.clsPick) { if (c === "pilot" && p.deployed && !ownHeli(p) && takeHeli(p, team) === "wait") { p.waitRole = "air"; toast(p, "HELICOPTER COMING HOME", 3); } else toast(p, classOf(c).label + " ALREADY", 2); return; }
  if (!classFree(p, c)) { stats.kitDenied++; toast(p, classOf(c).label + " IS FULL", 2.5); return; }
  if (!changeClass(p, c)) { stats.roleDeferred++; toast(p, classOf(c).label + " AT NEXT DEPLOY", 3); return; }
  const pawn = pawnOf(p.slot);
  let up = false; try { up = !!pawn && pawn.IsAlive(); } catch (e) {}
  if (!up || !p.deployed) { classCard(p, c, ""); return; }
  if (!force && !((!p.heli || p.heli.landed) && atBase(p, pawn.GetAbsOrigin()))) { stats.roleDeferred++; toast(p, classOf(c).label + " AT NEXT DEPLOY", 3); return; }
  unseat(p, pawn, "role");
  deploy(p, pawn);
}
// out of every seat (helicopter, emplaced gun, board); the pawn walks again
function unseat(p, pawn, why) {
  if (p.heli) leaveHeli(p, pawn, why || "");
  if (p.mount >= 0) leaveMount(p, pawn);
  if (p.board) leaveBoard(p, pawn);
  dropCarry(p);
}

// ------------------------------------------------------------------ classes (overhaul 1: Day of Defeat style, CONFIG.GAME.CLASSES)
// A class is a kit plus, for ASSAULT and SNIPER, the upgrade that kit needs, granted free while the player is that class (the REQ armory
// still sells every upgrade). The kit commands and the racks still work: they set the class the kit belongs to. Picked in the briefing
// room with MOUSE1 / MOUSE2; the grant and the kit are issued at the deploy.
function classOf(c) { return CONFIG.GAME.CLASSES[c] || CONFIG.GAME.CLASSES.rifleman; }
// (overhaul 4) the class change itself (requestRole, !class). A PILOT aboard a helicopter stays a PILOT, with his airframe, until his
// next deploy (p.clsNext); a PILOT on foot who takes another class lets his airframe go at once (it was left owned by a non-pilot).
function changeClass(p, c) {
  if (!p.bot && p.cls === "pilot" && c !== "pilot" && p.heli) { p.clsNext = c; return false; }
  p.cls = c; p.clsPick = true; p.kitNext = classOf(c).kit === p.kit ? "" : classOf(c).kit; stats.classPicks++; p.clsNext = "";
  if (!p.bot && c !== "pilot") { leaveHeliRole(p); cancelAirWait(p); }
  return true;
}
function classLabel(p) { return classOf(p.cls).label; }
function classOfKit(kit, cur) {
  if (kit === "rifle" || kit === "marksman") return cur === "rto" ? "rto" : "rifleman";
  if (kit === "mg") return "support";
  if (kit === "at") return "at";
  if (kit === "carbine" || kit === "shotgun") return "assault";
  if (kit === "sniper") return "sniper";
  if (kit === "pilot") return "pilot";
  return "rifleman";
}
function classLimit(team, c) {
  const C = classOf(c), n = teamCount(team);
  if (C.max === "airframes") return Math.max(1, (CONFIG.HELI && CONFIG.HELI.PER_SIDE) || 1);   // (fix pass: PILOT = one per airframe of the side)
  if (C.max) return C.max;                                   // a fixed limit per side
  if (C.per) return Math.max(1, Math.floor(n / C.per));
  if (C.share) return Math.max(1, Math.floor(n * C.share));
  return kitLimit(team, C.kit);
}
function classFree(p, c) { return teamCount(p.team, (q) => q !== p && q.cls === c && q.role === "infantry" && !q.afk) < classLimit(p.team, c); }
// MOUSE1 / MOUSE2 in the briefing room: the next / previous class with room on this side
function pickClass(p, dir) {
  const order = CONFIG.GAME.CLASS_ORDER, n = order.length, i = Math.max(0, order.indexOf(p.cls));
  for (let k = 1; k < n; k++) {
    const c = order[((i + dir * k) % n + n) % n];
    if (!classFree(p, c)) continue;
    const C = classOf(c);
    p.cls = c; p.clsPick = true; p.kitNext = C.kit === p.kit ? "" : C.kit;
    classCard(p, c, "");
    return true;
  }
  toast(p, "EVERY OTHER CLASS FULL", 2);
  return false;
}
// the class popup (overhaul 2: bottom centre via uiClass; the toast it replaces was cut off). One class: weapon, duty, what it carries free,
// how many the side may have; footer = how to change. note = an extra first line ("At your next deploy").
// overhaul 4 fix pass (R2, "no HUD wall of text"): two short upper-case lines, no footer: the weapon (+ SMOKE when issued), and for the
// PILOT the one rule that differs. The briefing card already says MOUSE1 / MOUSE2 CLASS. note = "NEXT DEPLOY" when changed in the field.
function classCard(p, c, note) {
  if (p.bot) return;
  const C = classOf(c), K = CONFIG.KITS[C.kit], team = p.team;
  const lines = [];
  if (note) lines.push(String(note).toUpperCase());
  lines.push(C.kit === "pilot" ? (K ? K.name[team] : "PISTOL") : (K ? K.name[team] || K.label : C.kit.toUpperCase()) + (C.smoke ? "  + SMOKE" : ""));
  if (C.kit === "pilot") lines.push("E ON HELICOPTER: FLY");
  uiClass(p, C.label, lines, "", CONFIG.GAME.CLASS_POPUP_SECS);
}
// !class with no name (or a full class): every class with its count / limit on this side
function classListPopup(p, title) {
  if (p.bot) return;
  const lines = CONFIG.GAME.CLASS_ORDER.map((c) => {
    const C = classOf(c), n = teamCount(p.team, (q) => q.cls === c && q.role === "infantry" && !q.afk);
    const lim = classLimit(p.team, c);
    return (p.cls === c ? "> " : "   ") + C.label + "  " + n + (lim >= 99 ? "" : "/" + lim) + "   !class " + c;
  });
  uiClass(p, title || "CLASSES", lines, "!class <name>   (in the briefing: MOUSE1 / MOUSE2)", CONFIG.GAME.CLASS_POPUP_SECS + 2);
}
// at the deploy: a grant the class no longer has goes back, the picked class's grant comes in, and its kit is asked for
function applyClass(p) {
  if (p.role !== "infantry") return;
  if (p.clsNext && !p.heli) { const c = p.clsNext; p.clsNext = ""; if (classFree(p, c)) changeClass(p, c); }     // (overhaul 4: a PILOT's change made aboard)
  // the class limit is checked again here (fix pass 16 Dec: it was checked only at the pick, so a team switch or a slot freed and
  // re-taken could put a third SNIPER on a side allowed two)
  if (p.clsPick && p.cls !== "rifleman" && !classFree(p, p.cls)) {
    if (!p.bot) toast(p, classOf(p.cls).label + " FULL: RIFLEMAN", 3);
    p.cls = "rifleman"; p.clsPick = false; stats.classDenied = (stats.classDenied || 0) + 1;
    if (p.kitNext && p.kitNext !== "rifle") p.kitNext = "rifle";
    if (p.kit !== "rifle" && classOfKit(p.kit, "rifleman") !== "rifleman") p.kitNext = "rifle";
  }
  const C = classOf(p.cls);
  if (!p.bot && p.cls !== "pilot") { leaveHeliRole(p); cancelAirWait(p); }      // overhaul 4: no longer a PILOT: the airframe goes back to the side
  for (const id of [...p.granted]) if (id !== C.grant || !p.clsPick) { p.granted.delete(id); p.unlocks.delete(id); }
  if (p.clsPick && C.grant && !p.unlocks.has(C.grant) && CONFIG.UNLOCKS[C.grant]) { p.unlocks.add(C.grant); p.granted.add(C.grant); }
  if (p.clsPick && p.kit !== C.kit && !p.kitNext) p.kitNext = C.kit;
}
// the render alpha of a pawn: 254 = drawn for everyone but not as the local first-person body (cs2-gotchas), 0 = hidden, 255 = normal
function setTint(p, pawn, a) {
  if (!pawn || p.tint === a) return;
  try { pawn.SetColor({ r: 255, g: 255, b: 255, a }); } catch (e) {}
  p.tint = a;
}

// ------------------------------------------------------------------ kits
function kitLimit(team, kit) {
  const K = CONFIG.KITS[kit]; if (!K) return 0;
  const n = teamCount(team);
  if (K.per) return Math.max(1, Math.floor(n / K.per));
  if (K.share) return Math.max(1, Math.floor(n * K.share));
  return 99;
}
function kitFree(p, kit) { return teamCount(p.team, (q) => q !== p && q.kit === kit && q.role === "infantry" && !q.afk) < kitLimit(p.team, kit); }
function kitAllowed(p, kit, atFlag) {
  const K = CONFIG.KITS[kit]; if (!K) return false;
  if (K.flagOnly && !atFlag) return false;
  if (K.unlock && !kitOpen(p, kit)) return false;                      // an upgrade kit: only once requisitioned this round
  if (p.kit === kit) return true;
  return kitFree(p, kit);
}
// the kit asked for in the field (p.kitNext) is issued at the next deploy; a limited kit someone else took meanwhile becomes a rifle
function settleKit(p) {
  // bots: one in four carries the MG, one in four is the AT man (he keeps his rifle; the script fires his launcher at helicopters: tickBot)
  if (p.bot && CONFIG.BOT_KITS && p.role === "infantry" && !p.aiRole && p.kit === "rifle") {
    const w = ["rifle", "mg", "rifle", "at"][(p.slot >> 1) % 4];
    if (w === "mg" && kitFree(p, w)) p.kit = w;
    if (w === "at" && kitFree(p, w) && teamCount(p.team, (q) => q.bot && q !== p && q.kit === "at") < CONFIG.AI.AT_BOTS) p.kit = w;
  }
  if (p.bot) {                                 // bots wear the class of their kit; some riflemen carry the radio (RTO)
    p.cls = classOfKit(p.kit, p.cls);
    if (p.cls === "rifleman" && ((p.slot * 37) % 100) / 100 < CONFIG.GAME.BOT_RTO && classFree(p, "rto")) p.cls = "rto";
  }
  if (p.kitNext) { if (kitAllowed(p, p.kitNext, false)) p.kit = p.kitNext; p.kitNext = ""; }
  if (!CONFIG.KITS[p.kit] || !kitOpen(p, p.kit) || (p.kit !== "rifle" && p.role === "infantry" && !kitFree(p, p.kit))) {
    p.kit = "rifle"; stats.kitDenied++;
    // fix pass: the class follows the kit it fell back to (the tag read "SNIPER  AK-47"); a PILOT keeps his class (his kit is the pistol)
    if (!p.bot && p.cls !== "pilot" && classOfKit("rifle", p.cls) !== p.cls) { const was = classOf(p.cls).label; p.cls = classOfKit("rifle", "rifleman"); p.clsPick = false; toast(p, was + " FULL: RIFLEMAN", 3); }
  }
}
function setKit(p, pawn, kit, atFlag) {
  if (!kitAllowed(p, kit, atFlag)) {
    stats.kitDenied++;
    const K = CONFIG.KITS[kit], id = K && K.unlock ? kitUnlockId(kit) : "";
    toast(p, !K ? "NO SUCH KIT" : id && !p.unlocks.has(id) ? K.label + " NEEDS " + CONFIG.UNLOCKS[id].cost + " POINTS" : K.label + ": ALL ISSUED", 3);
    return false;
  }
  const nc = classOfKit(kit, p.cls);                // a kit command or a rack sets the class the kit belongs to
  if (nc !== p.cls && classOf(nc).per && !classFree(p, nc)) {      // (fix pass 16 Dec: a kept grant let a rack hand out a full class)
    stats.kitDenied++; stats.classDenied = (stats.classDenied || 0) + 1;
    toast(p, classOf(nc).label + " FULL (" + classLimit(p.team, nc) + ")", 3);
    return false;
  }
  p.kit = kit; p.kitNext = "";
  if (nc !== p.cls) { p.cls = nc; p.clsPick = !!classOf(nc).grant && p.granted.has(classOf(nc).grant); if (!p.bot && nc !== "pilot") { leaveHeliRole(p); cancelAirWait(p); } }   // (overhaul 4: a PILOT who takes a rack's kit lets his airframe go)
  if (pawn && pawn.IsAlive() && p.deployed && p.role === "infantry" && !p.heli && p.mount < 0 && !p.board) equip(p, pawn, true);
  toast(p, CONFIG.KITS[kit].label + " - " + CONFIG.KITS[kit].name[p.team], 3);
  return true;
}
function nextKit(p, atFlag) {
  const order = CONFIG.KIT_ORDER, i = order.indexOf(p.kit);
  for (let k = 1; k <= order.length; k++) { const kit = order[(i + k) % order.length]; if (kit !== p.kit && kitAllowed(p, kit, atFlag)) return kit; }
  return "";
}
function give(pawn, cls, deployIt) { try { if (!pawn.FindWeapon(cls)) pawn.GiveNamedItem(cls, !!deployIt); } catch (e) {} }
// fresh = a new issue (deploy, kit change at a rack): armour and a loaded launcher. Otherwise the weapons come back as they were
// (leaving a seat does not reload the AT launcher or mend armour). deployIssue: the frag pouch is filled (deploy only, not at every
// kit change: the racks are no grenade refill); otherwise the grenades the player still had come back.
// (overhaul 2: the medi-shot rides along with the grenades: a seat's stow / equip and a kit change at a rack keep it)
const NADES = ["weapon_hegrenade", "weapon_smokegrenade", "weapon_healthshot"];
function nadesOf(pawn) { const out = []; for (const c of NADES) { try { if (pawn.FindWeapon(c)) out.push(c); } catch (e) {} } return out; }
// the side arm: a pilot (role "air") carries the better pistol (overhaul 2, playtest feedback 5: Five-SeveN / Tec-9), the rest the era one
function pistolOf(p, team) { return ((isPilot(p) || p.role === "air") && CONFIG.PILOT_PISTOL && CONFIG.PILOT_PISTOL[team]) || CONFIG.PISTOL[team] || "weapon_p250"; }
function pistolName(p, team) { return ((isPilot(p) || p.role === "air") && CONFIG.PILOT_PISTOL_NAME && CONFIG.PILOT_PISTOL_NAME[team]) || CONFIG.PISTOL_NAME[team] || "PISTOL"; }
function equip(p, pawn, fresh, deployIssue) {
  if (!p.stowed) p.nadesHeld = nadesOf(pawn);
  p.stowed = false;
  try { pawn.DestroyWeapons(); } catch (e) {}
  const team = pawn.GetTeamNumber();
  give(pawn, "weapon_knife", false);
  let kit = p.role === "infantry" ? (CONFIG.KITS[p.kit] ? p.kit : "rifle") : "rifle";
  if (fresh && kit === "at") p.atReadyAt = TNOW + (p.bot ? CONFIG.AI.AT_FIRST : 0);
  if (p.bot && kit === "at") kit = "rifle";
  const atWait = p.role !== "air" && kit === "at" && TNOW < p.atReadyAt;
  const pc = pistolOf(p, team);
  give(pawn, pc, p.role === "air" || atWait);
  if (pc !== CONFIG.PISTOL[team]) { let ok = false; try { ok = !!pawn.FindWeapon(pc); } catch (e) {} if (!ok) give(pawn, CONFIG.PISTOL[team] || "weapon_p250", p.role === "air" || atWait); }   // (a class the server refuses: the era pistol)
  if (p.role !== "air") {
    if (atWait) p.atGiveAt = p.atReadyAt;
    else { give(pawn, CONFIG.KITS[kit].weapon[team], true); if (kit === "at") p.atGiveAt = 0; }
  }
  if (p.role === "infantry") {
    if (deployIssue) { givePerks(p, pawn); if (classOf(p.cls).smoke) give(pawn, "weapon_smokegrenade", false); }     // the class's smoke (ASSAULT, RTO marker)
    else for (const c of p.nadesHeld) give(pawn, c, false);
  } else if (!deployIssue) { for (const c of p.nadesHeld) if (c === aidItem()) give(pawn, c, false); }     // a pilot keeps his medi-shot through the seat
  // overhaul 4 (HUD track, item 11): every soldier deploys with one medi-shot, given and checked (giveAid, 60_conquest: no message;
  // CS2's weapon bar shows it). aidGivenAt: a seat taken in this same tick (the heli deploy) keeps it through stow, seen or not yet.
  if (deployIssue && CONFIG.AID && CONFIG.AID.ON && (CONFIG.AID.DEPLOY || (p.role === "air" && CONFIG.AID.PILOT))) { giveAid(p, pawn, "deploy", undefined, true); p.aidGivenAt = TNOW; stats.aidDeploy = (stats.aidDeploy || 0) + 1; }
  p.nadesHeld = [];
  if (fresh) { try { pawn.SetArmor(CONFIG.INF_ARMOR); pawn.SetHasHelmet(CONFIG.INF_HELMET); } catch (e) {} }
}
// a seat that reads MOUSE1 (helicopter, emplaced gun, plotting board): the pawn's own weapons are put away so they do not fire too
// (the grenades he held are remembered and come back with equip)
function stow(pawn) {
  const p = players.get(slotOfPawn(pawn));
  if (p && !p.stowed) { p.nadesHeld = nadesOf(pawn); p.stowed = true; if (p.aidGivenAt === TNOW && !p.nadesHeld.includes(aidItem())) p.nadesHeld.push(aidItem()); }
  try { pawn.DestroyWeapons(); } catch (e) {} give(pawn, "weapon_knife", false);
}
// the AT kit: the Zeus is only the trigger. OnGunFire (or ATTACK with it in hand) launches the scripted rocket; the Zeus is re-given after RELOAD.
// the launcher of a side: CONFIG.AT with that side's AT_TEAM numbers on top (US M79, NVA RPG-7; docs/WEAPONS.md)
function atCfg(team) { return Object.assign({}, CONFIG.AT, (CONFIG.AT_TEAM || {})[team] || {}); }
function fireAT(p, pawn) {
  const A = atCfg(p.team);
  if (p.kit !== "at" || p.role !== "infantry" || TNOW < p.atReadyAt || p.heli || p.mount >= 0) return false;
  p.atReadyAt = TNOW + A.RELOAD; p.atGiveAt = TNOW + A.RELOAD;
  const eye = eyeOf(pawn), dir = dirOf(eye);
  let from; try { from = pawn.GetEyePosition(); } catch (e) {}
  if (!finiteV(from)) { const o = pawn.GetAbsOrigin(); from = v3(o.x, o.y, o.z + 60); }
  launchRocket({ pos: vadd(from, dir, 40), vel: vscale(dir, A.SPEED), team: p.team, slot: p.slot, grav: A.GRAVITY, blast: A.BLAST, damage: A.DAMAGE,
                 heli: A.HELI, life: A.LIFE, gunRadius: A.GUN_DISABLE, ignore: pawn, src: "at" });
  stats.atShots++;
  toast(p, CONFIG.KITS.at.name[p.team] + " AWAY", 2);
  return true;
}
function tickAT(p, pawn, pressed) {
  if (p.kit !== "at" || p.role !== "infantry") return;
  if (p.atGiveAt && TNOW >= p.atGiveAt) {
    p.atGiveAt = 0;
    try { const w = pawn.FindWeapon("weapon_taser"); if (w) pawn.DestroyWeapon(w); } catch (e) {}
    give(pawn, "weapon_taser", false);
    toast(p, CONFIG.KITS.at.name[p.team] + " RELOADED", 2);
  }
  if ((pressed & CSInputs.ATTACK) && TNOW >= p.atReadyAt) {
    let cls = ""; try { const w = pawn.GetActiveWeapon(); cls = w ? w.GetClassName() : ""; } catch (e) {}
    if (cls === "weapon_taser") fireAT(p, pawn);
  }
}

// ------------------------------------------------------------------ skins and uniforms (only models the map has precached)
// A model is used only when the map holds it (a cache prop mv_cache_N has it as its model, or LAYOUT.precache / LAYOUT.skins lists it):
// SetModel on a model the map never loaded shows the error model. Overhaul 2: CONFIG.SKINS (06_cfg_skins.js) by side and class, PILOT for
// a pilot; an empty list or one with no usable model falls back on CONFIG.UNIFORMS (the overhaul 1 uniforms), then on the agent model.
const cachedModels = new Set();
function loadUniforms() {
  cachedModels.clear();
  for (let i = 1; i <= CONFIG.CACHE_PROPS; i++) {
    const e = /** @type {any} */ (ent("mv_cache_" + i)); if (!e) continue;
    try { const m = e.GetModelName(); if (m) cachedModels.add(m); } catch (err) {}
  }
  // the generator's own list of precached models (world-geo / skins tracks), if it exports one
  const add = (v) => { if (typeof v === "string" && /\.vmdl$/.test(v)) cachedModels.add(v); else if (Array.isArray(v)) v.forEach(add); else if (v && typeof v === "object") Object.values(v).forEach(add); };
  add(LAYOUT.precache); add(LAYOUT.skins);
}
// a model one of the skin / uniform lists names (so it is not the player's own agent model)
function isSkinModel(m) {
  for (const S of Object.values(CONFIG.SKINS || {})) if (S && Object.values(S).some((l) => Array.isArray(l) && l.includes(m))) return true;
  return Object.values(CONFIG.UNIFORMS || {}).some((l) => Array.isArray(l) && l.includes(m));
}
function modelUsable(m) { return typeof m === "string" && cachedModels.has(m); }
// the list a player wears now: "PILOT" for an aircrew pilot (role air) or anyone in a pilot seat, else his class's list
function skinKey(p) {
  if (isPilot(p) || p.role === "air" || (p.heli && p.heli.seats[p.seat] && p.heli.seats[p.seat].kind === "pilot")) return "PILOT";
  if (p.role === "artillery") return "ARTILLERY";
  return (CONFIG.SKIN_KEY || {})[p.cls] || "RIFLEMAN";
}
function skinList(team, key) {
  const S = CONFIG.SKINS && CONFIG.SKINS[team];
  const pick = (k) => (S && Array.isArray(S[k]) ? S[k].filter(modelUsable) : []);
  let list = pick(key);
  if (!list.length && key !== "RIFLEMAN" && key !== "PILOT") list = pick("RIFLEMAN");      // AT, ARTILLERY (no list of their own)
  if (!list.length) list = (CONFIG.UNIFORMS[team] || []).filter(modelUsable);
  return list;
}
// put the right model on p's pawn (spawn, class change, pilot seat in and out): idempotent, SetModel only when the wanted model changes.
// Returns the model set or "" (nothing usable / not yet: UNIFORM_DELAY after a reset).
function applySkin(p, pawnIn) {
  if (!CONFIG.UNIFORMS_ON || p.noUniform || (p.team !== T && p.team !== CT) || TNOW < p.uniformAt) return "";
  const pawn = pawnIn || pawnOf(p.slot); if (!pawn) return "";
  const key = skinKey(p), sk = p.team + ":" + key;
  if (p.uniformDone && p.skinKey === sk) return p.skinModel || "";
  p.uniformDone = true; p.skinKey = sk;
  const list = skinList(p.team, key);
  if (!list.length) { p.skinModel = ""; return ""; }
  const m = list[p.slot % list.length];
  try {
    const cur = pawn.GetModelName();
    // the agent model, for !uniform: taken again at every spawn that shows one (fix pass: it was kept from the first life, so after a team
    // switch !uniform put the old side's agent on; 90_main clears it on a switch)
    if (!list.includes(cur) && !isSkinModel(cur)) p.stockModel = cur;
    if (cur !== m) {
      pawn.SetModel(m); stats.skinSets = (stats.skinSets || 0) + 1;
      // (integration pass, skins track: a model change may reset the render colour and the model scale; put back what the script had
      // set: a seated pawn stays shrunk inside the airframe, a tinted one keeps its tint)
      if (p.hidden) { try { pawn.SetModelScale(0.02); } catch (e) {} }
      if (p.tint >= 0 && p.tint !== 255) { const a = p.tint; p.tint = -1; setTint(p, pawn, a); }
    }
  } catch (e) { log("skin: " + e); return ""; }
  p.skinModel = m;
  return m;
}
// (overhaul 1 name, kept for callers): the uniform is the skin now
function uniform(p, pawn, team) { if (p.team === team) applySkin(p, pawn); }
// a pawn this script has not seen before (new player, a slot that changed hands, the script reloaded in the tools): make sure nothing
// an earlier script state did to it is left (shrunk, frozen, a seat camera)
function sanitise(p, pawn) {
  p.sane = true;
  if (p.heli || p.mount >= 0 || p.board) return;
  try { pawn.SetModelScale(1); pawn.SetMoveType(CSMoveType.WALK); } catch (e) {}
  try { const cam = typeof pawn.GetCustomCamera === "function" ? pawn.GetCustomCamera() : undefined; if (cam) cam.SetMode(CustomCameraMode.DISABLED); } catch (e) {}
  p.hidden = false; p.moveNone = false;
  if (p.tint !== 255) { p.tint = -1; setTint(p, pawn, 255); }
}
// a seated pawn rides inside the model: shrink it rather than touching its render mode (mg_trenchwarfare)
function hidePawn(p, pawn, hide) {
  if (!pawn || p.hidden === hide) return;
  try { pawn.SetModelScale(hide ? 0.02 : 1); } catch (e) {}
  p.hidden = hide;
}
function freeze(p, pawn, on) {
  if (!pawn || p.moveNone === on) return;
  try { pawn.SetMoveType(on ? CSMoveType.NONE : CSMoveType.WALK); } catch (e) {}
  p.moveNone = on;
}

// ------------------------------------------------------------------ deploy: where, loadout, teleport
let points = null;
function listOf(prefix, max) { const out = []; for (let i = 1; i <= max; i++) { const e = ent(prefix + i); if (e) out.push({ pos: e.GetAbsOrigin(), ang: e.GetAbsAngles(), used: 0 }); } return out; }
function loadPoints() {
  points = { spawn: {}, flagspawn: {}, kit: [], tunnels: listOf("mv_tunnel_", 6) };
  for (const team of TEAMS) {
    const tg = tagOf(team);
    points.spawn[team] = listOf("mv_spawn_" + tg + "_", 16);
    if (!points.spawn[team].length) need("mv_spawn_" + tg + "_1");
    const k = posOf("mv_kit_" + tg); if (k) points.kit.push({ pos: k, team, flag: "" });
  }
  for (const f of LAYOUT.flags) {
    points.flagspawn[f.id] = listOf("mv_flagspawn_" + f.id + "_", 8);
    if (!points.flagspawn[f.id].length) need("mv_flagspawn_" + f.id + "_1");
    const k = posOf("mv_kit_" + f.id); if (k) points.kit.push({ pos: k, team: 0, flag: f.id });
  }
  loadUniforms();
  loadFlags(); loadHelis(); loadGuns(); loadMounts();
  log("points: spawns " + points.spawn[T].length + "/" + points.spawn[CT].length + ", helicopters " + helis[T].length + "/" + helis[CT].length +
      ", guns " + guns[T].length + "/" + guns[CT].length + ", mounts " + mounts.length + ", uniforms cached " + cachedModels.size);
}
function leastCrowded(list, team) {
  let best, bestScore = -1e9;
  for (const s of list) {
    let crowd = 0;
    for (const r of roster) if (r.team === team && r.alive && r.p.deployed) { const d = dist2(r.pos, s.pos); if (d < 200) crowd += 200 - d; }
    const score = -crowd - s.used * 30 + Math.random() * 50;
    if (score > bestScore) { bestScore = score; best = s; }
  }
  if (best) best.used++;
  return best;
}
// a flag is a deploy point for its owner while no enemy stands inside its circle (reinforcements do not appear on top of an attack:
// that froze every capture and no flag ever changed hands twice in the simulations)
function flagOpen(f, team) { return !!f && f.owner === team && !(f.n[otherTeam(team)] > 0) && !!points && points.flagspawn[f.id].length > 0; }
// deploy choices for the lobby prompt: base, every held flag, and a waiting transport
function spawnChoices(p) {
  const out = ["base"];
  for (const f of flags) if (flagOpen(f, p.team)) out.push(f.id);
  if ((helis[p.team] || []).some((h) => h.state === "parked" && !h.engineOut && h.ent && freeSeat(h, false) >= 0 && h.seats[0].slot >= 0)) out.push("heli");
  return out;
}
function spawnLabel(sel) {
  if (sel === "base") return "BASE";
  if (sel === "heli") return "ABOARD A WAITING HELICOPTER";
  const f = flagById(sel); return f ? f.id.toUpperCase() + " " + f.name.toUpperCase() : "BASE";
}
function spawnPoint(p, team) {
  const sel = p.bot ? botSpawnChoice(p, team) : p.spawnSel;
  const f = flagById(sel);
  if (flagOpen(f, team)) { if (!p.bot) stats.flagSpawns++; return leastCrowded(points.flagspawn[f.id], team); }
  if (f && f.owner === team && !p.bot) toast(p, f.id.toUpperCase() + " UNDER ATTACK: BASE", 3);
  return leastCrowded(points.spawn[team], team);
}
function place(pawn, dest, lift) {
  if (!dest) return;
  try {
    pawn.Teleport({ position: v3(dest.pos.x, dest.pos.y, dest.pos.z + (lift === undefined ? 4 : lift)), angles: dest.ang, velocity: v3(0, 0, 0) });
    if (dest.ang) pawn.SetEyeAngles(dest.ang);
  } catch (e) {}
}
function deploy(p, pawn) {
  const team = pawn.GetTeamNumber();
  unseat(p, pawn, "deploy");
  freeze(p, pawn, false); hidePawn(p, pawn, false); setTint(p, pawn, 255);
  applyClass(p);
  settleKit(p);
  botBuy(p, pawn);
  p.stowed = false; p.nadesHeld = []; p.dmgBy.clear(); closeArmory(p);
  equip(p, pawn, true, true);
  p.deployed = true; p.deployedAt = TNOW; p.first = false; p.leashAt = TNOW; p.leashPos = null; p.leashMoved = TNOW;
  p.protectUntil = TNOW + CONFIG.SPAWN_PROTECT; p.afkAt = TNOW; p.afkPos = null;
  if (p.bot && p.aiRole) { place(pawn, leastCrowded(points.spawn[team], team)); aiDeploy(p, pawn); return; }
  if (!p.bot && isPilot(p)) {
    // overhaul 4: a PILOT deploys on foot beside his side's helicopter pad and takes the pilot seat with E (R1). takeHeli gives him a
    // free airframe (owner), or calls one home that an AI pilot flies ("wait": the AI lands and hands it over, 85_ai handHeli).
    const r = takeHeli(p, team);
    if (r === "wait") { p.waitRole = "air"; toast(p, "HELICOPTER COMING HOME", 3); }
    const h = ownHeli(p) || (helis[team] || []).find((x) => x.ent && x.state !== "dead") || (helis[team] || []).find((x) => x.ent);
    if (h) { const B = angleBasis({ pitch: 0, yaw: h.pad.yaw, roll: 0 }); place(pawn, { pos: local(h.pad.pos, B, [0, 190, 0]), ang: { pitch: 0, yaw: h.pad.yaw - 90, roll: 0 } }, 8); }
    else place(pawn, leastCrowded(points.spawn[team], team));
  } else {
    if (!p.bot && p.spawnSel === "heli") {
      const h = (helis[team] || []).find((x) => x.state === "parked" && !x.engineOut && x.ent && freeSeat(x, false) >= 0 && x.seats[0].slot >= 0);
      if (h) { place(pawn, { pos: h.pad.pos, ang: { pitch: 0, yaw: h.pad.yaw, roll: 0 } }, 8); if (enterHeli(p, pawn, h, freeSeat(h, false))) stats.spawnAboard++; }
      else place(pawn, leastCrowded(points.spawn[team], team));
    } else place(pawn, spawnPoint(p, team));
  }
  // the first deploy: where the commands are. A toast on his own screen (overhaul 1: it was a server-wide chat line per player); chat
  // only when his HUD is not up, and then once
  if (!p.bot && p.hints === 0) {
    p.hints = 1;
    if (hudReady(p)) p.hintAt = TNOW + 6.2;      // after "ASSAULT BEGINS" (90_main queues the first-time hints)
    else sayLater("[mv] " + nameOf(p.slot) + ": type !help for the commands, !controls for the keys. Take flags by standing at the pole.");
  }
}
