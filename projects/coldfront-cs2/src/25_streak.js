// ------------------------------------------------------------------ 25_streak: rewards earned by play (DECISIONS: no shop, points or prices in the map)
// The streak = enemy kills since his last death; a defence counts 1 more, a flag 2, a crewed vehicle 2. A reward waits for one key (F), bots take theirs at
// once. Everything here ends with death, side change, disconnect and round. The plugin gets the events (27_server), never an amount.
const STK = CONFIG.STREAK;
// due: waits for F; got: taken, so a new issue has it too; token: the gunship seat is his; seatT: s it has been free to take; fAt: F down since
function stkRec() { return { due: [], got: new Set(), had: new Set(), token: false, seatT: 0, seatAt: 0, sayAt: -99, tryAt: 0, fAt: 0 }; }
const hasToken = (p) => p.stk.token;
function stkEnd(p) { p.streak = 0; p.stk = stkRec(); p.kit = classKit(p); }
const stkGun = (p) => p.stk.got.has("gun") && !!classOf(p.cls).up;
// what F gives next. SUPPORT has no better gun: he gets a second load of rockets (skink52, 23 Dec). Any other class without one gets the grenades again
function stkName(p, id) { return id === "gunship" ? "GUNSHIP" : id === "rockets" ? "ROCKETS" : id === "gun" ? CONFIG.KITS[classOf(p.cls).up || p.kit].name[p.team] : "GRENADES"; }
// the reward F gives now: grenades and the gun first, the gunship only while one would come
const STK_ORDER = ["grenades", "gun", "rockets", "gunship"];
function stkPick(p) { const D = p.stk.due; for (const id of STK_ORDER) if (D.includes(id) && (id === "gunship" ? !gsWhy(p) : id !== "grenades" || !stkFull(pawnOf(p.slot)))) return id; return ""; }
// both grenades still in his pouch: a second load would give him nothing, so the reward waits
function stkFull(pawn) { try { return !!pawn && STK.GRENADES.every((c) => findGun(pawn, c)); } catch (e) { return false; } }
// in a seat F does nothing: only the gunship is said there, because its time runs; the rest is said when he is out
function stkSay(p) {
  if (p.seat) { if (p.stk.token && !gsWhy(p)) toast(p, "GET OUT: GUNSHIP", 4); return; }
  const id = stkPick(p); p.stk.sayAt = TNOW; if (id) toast(p, (id === "gunship" ? "F (HOLD)  " : "F  ") + stkName(p, id), 4);
}
function stkDrop(p, id) { p.stk.due = p.stk.due.filter((x) => x !== id); if (id === "gunship") { p.stk.token = false; p.stk.seatT = 0; } }
// may this man get the seat: one a side at a time, and only while a gunship can still come. false = refused, he may earn it again
function stkSeat(p) {
  if (!hasMod("gunship") || p.stk.token || game.phase !== "battle" || TNOW - game.start < STK.SEAT_FROM || gsNever(p.team)) return false;
  for (const q of players.values()) if (q !== p && q.team === p.team && hasToken(q)) return false;
  return true;
}
function stkGrant(p, id) {
  const K = p.stk; if (id === "gunship") { if (!stkSeat(p)) return false; K.token = true; K.seatT = 0; K.seatAt = TNOW; } else if (id === "gun" && !classOf(p.cls).up) id = classOf(p.cls).engineer ? "rockets" : "grenades";
  bump("reward_" + id); if (!K.due.includes(id)) K.due.push(id);
  if (p.bot) stkBot(p); else stkSay(p);
  return true;
}
// 4 times a second for a man with the seat: said once when a gunship can come, over SEAT s later, so that the next one gets it
function stkSeatTick(p) {
  const K = p.stk, dt = Math.min(1, TNOW - K.seatAt); K.seatAt = TNOW;
  if (gsNever(p.team)) { stkDrop(p, "gunship"); return; }
  if (gsWhy(p)) return; const first = K.seatT <= 0; K.seatT += dt; if (first && !p.bot && (p.seat || stkPick(p) === "gunship")) stkSay(p);
  if (K.seatT > STK.SEAT) { stkDrop(p, "gunship"); bump("seatsLapsed"); }
}
// n = what the deed counts
function stkAdd(p, n) {
  if (!STK.ON || !p || !onSide(p) || !(n > 0)) return; p.streak += n;
  for (const r of STK.AT) if (p.streak >= r.at && !p.stk.had.has(r.id) && stkGrant(p, r.id)) p.stk.had.add(r.id);
}
// F: true when it did something, so that the press is used up. id: what to take, else the next one. What cannot be had now stays his and blocks nothing
function stkTake(p, pawn, id) {
  const K = p.stk; if (!K.due.length || !onSide(p)) return false; id = id || stkPick(p); if (!id || !K.due.includes(id)) return false;
  if (id === "gunship") return callGunship(p);
  if (!p.deployed || p.seat || !isAlive(pawn)) return false;
  if (id === "gun") {
    if (p.held) { toast(p, "DROP THE TUBE", 2); return false; }
    const was = gunsOf(p, p.team)[0]; K.got.add("gun"); p.kit = classKit(p); const gun = gunsOf(p, p.team)[0];
    if (gun !== was) { try { const w = findGun(pawn, was); if (w) pawn.DestroyWeapon(w); } catch (e) {} give(pawn, gun, true); }
  } else if (id === "rockets") {      // in his pack, not a tube in the hand: he takes them out like the first ones
    if (!classOf(p.cls).engineer) { stkDrop(p, id); return false; }
    enStock(p).rockets = Math.min(2 * CONFIG.ENGINEER.ROCKETS, enStock(p).rockets + CONFIG.ENGINEER.ROCKETS); toast(p, "+" + CONFIG.ENGINEER.ROCKETS + " ROCKETS", 2.5);
  } else { if (stkFull(pawn)) return false; K.got.add("grenades"); for (const c of STK.GRENADES) give(pawn, c, false); }
  stkDrop(p, id); bump("rewardsTaken"); if (K.due.length) stkSay(p);
  return true;
}
function stkBot(p) {
  const w = pawnOf(p.slot); p.stk.tryAt = TNOW + STK.BOT_TRY;
  for (const id of STK_ORDER) if (p.stk.due.includes(id)) stkTake(p, w, id);
}
// a token is one sortie: spent when the call is answered with yes, or with the seat of a gunship that is up already
function callGunship(p) {
  if (!hasMod("gunship") || !p.stk.token) { toast(p, "NO GUNSHIP", 2); return false; }
  const why = gsSortie(p); if (why) { toast(p, why, 2); return false; }
  stkDrop(p, "gunship"); bump("sorties");
  return true;
}

// ------------------------------------------------------------------ kills and help
function stkDamage(vp, as, dmg) {
  if (as < 0 || as === vp.slot || !(dmg > 0)) return;
  const e = vp.dmgBy.get(as);
  if (e && TNOW - e.at <= STK.ASSIST_TIME) { e.d += dmg; e.at = TNOW; } else vp.dmgBy.set(as, { d: dmg, at: TNOW });
}
// counts = false for a kill far from the own base zone it was made in: no reward, no event
function stkKill(vp, a, counts, src, weapon, inflictor) {
  if (a && counts) { if (!GS_GUNS.includes(src)) stkAdd(a, STK.KILL); srvKill(a, vp.bot ? "killbot" : GS_GUNS.includes(src) ? "gunkill" : "kill", src, weapon, inflictor); }
  if (counts) for (const [s, e] of vp.dmgBy) {
    if ((a && s === a.slot) || TNOW - e.at > STK.ASSIST_TIME || e.d < STK.ASSIST_DMG) continue;
    const q = players.get(s); if (q && onSide(q) && q.team !== vp.team) { bump("assists"); srvEvent(q, "assist"); }
  }
  vp.dmgBy.clear();
}
mod({
  name: "streak", order: 12,
  tick() { for (const r of roster) if (r.p.stk.token && r.alive && r.p.deployed && ((TICK + r.slot) & 15) === 0) stkSeatTick(r.p); },      // seated men too: one seat a side
  foot(p, pawn) {
    const K = p.stk;
    if (p.bot) { if (K.due.length && TNOW >= K.tryAt) stkBot(p); return; }
    const press = inPressed(p, IN.LOOK_AT_WEAPON);
    if (press && !stkPick(p) && gsCancel(p)) { inEat(p); return; }                    // called already: a second F gives the seat back
    if (!K.due.length) { if (K.fAt) { K.fAt = 0; drawHold(p, "", 0); } return; }
    if (K.fAt) {                                                       // the gunship takes him off the field, so it needs more than a touch
      const t = TNOW - K.fAt; if (inHeld(p, IN.LOOK_AT_WEAPON) && t < STK.HOLD) { if ((TICK & 3) === 0) drawHold(p, "GUNSHIP", t / STK.HOLD); return; }
      K.fAt = 0; drawHold(p, "", 0); if (t >= STK.HOLD) stkTake(p, pawn, "gunship"); return;
    }
    if (press) { const id = stkPick(p); if (id === "gunship") { K.fAt = TNOW; inEat(p); } else if (stkTake(p, pawn, id)) inEat(p); else if (!id && K.token) toast(p, gsWhy(p), 2); }
    else if (TNOW - K.sayAt > STK.REMIND && TNOW > p.hudp.toastUntil) stkSay(p);
  },
  // a flag of the enemy: the seat goes to the man who stood in it longest, a bot only when the side has no human in it
  onFlag(f, team, takers) {
    for (const p of takers) stkAdd(p, STK.CAPTURE);
    if (f.prev !== otherTeam(team)) return; const p = takers.find((q) => !q.bot) || takers[0]; if (p) stkGrant(p, "gunship");
  },
  leave(p, pawn, why) { if (why === "death" || why === "team" || why === "disconnect" || why === "round") stkEnd(p); },
});
