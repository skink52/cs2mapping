// ------------------------------------------------------------------ 85_ai: where bots deploy, who takes the modules' roles, leash, target picking (monsoon's 85_ai.js, 39209ce5)
/** @type {any} */
const aiPlan = { 2: null, 3: null };
let directorAt = 0;
// how far a flag is from the nearest place this side may deploy at
function frontCost(team, f) { let d = dist2(arr3(baseOf(team).at), f.pos); for (const q of flags) if (q !== f && flagOpen(q, team)) d = Math.min(d, dist2(q.pos, f.pos)); return d; }
// a weight per flag: defend a threatened one, take a near one, send more where the enemy arrives first; a side that bleeds pushes harder
function teamPlan(team) {
  const A = CONFIG.DIRECTOR.PLAN, enemy = otherTeam(team), bled = countHeld(enemy) >= bleedFrom();
  /** @type {any} */ const w = {}, hot = {}; let push = null, pc = 1e9;
  for (const f of flags) if (f.active && f.owner === enemy) { const c = frontCost(team, f); if (c < pc) { pc = c; push = f; } }
  for (const f of flags) {
    if (!f.active) { w[f.id] = 0; continue; }
    const ours = frontCost(team, f), pace = Math.pow(clampN(ours / Math.max(1, frontCost(enemy, f)), A.PACE_MIN, A.PACE_MAX), A.PACE);
    if (f.owner === team) w[f.id] = f.n[enemy] > 0 || f.prog > 0 ? A.DEFEND * (1 + f.prog) * pace : A.GARRISON;
    else w[f.id] = Math.max(A.FLOOR, (f.owner ? A.ATTACK : A.NEUTRAL) * Math.exp(-ours / A.REACH) * pace * (f === push ? (bled ? A.BLEED_PUSH : A.PUSH) : 1));
    let n = 0; if (f.owner === team) for (const r of roster) if (r.alive && !r.p.seat && r.p.deployed && dist2(r.pos, f.pos) < A.HOT_R) n += r.team === enemy ? 1 : -1;
    hot[f.id] = n > 0;
  }
  return { w, hot, at: TNOW };
}
function planFor(team) { const q = aiPlan[team]; return q && TNOW - q.at < CONFIG.DIRECTOR.PLAN.EVERY && TNOW >= q.at ? q : (aiPlan[team] = teamPlan(team)); }
// the flag the plan is shortest of men for
function botGoal(p) {
  const w = planFor(p.team).w; /** @type {any} */ const sent = {}; let n = 1, sum = 0;
  for (const f of flags) { sent[f.id] = 0; sum += w[f.id] || 0; }
  for (const r of roster) if (r.p !== p && r.team === p.team && r.p.bot && r.alive && r.p.deployed && sent[r.p.goal] !== undefined) { sent[r.p.goal]++; n++; }
  let best = null, bs = -1e9;
  for (const f of flags) { if (!f.active) continue; const s = (w[f.id] || 0) / Math.max(0.01, sum) * n - sent[f.id] + Math.random() * 0.3; if (s > bs) { bs = s; best = f; } }
  return best;
}
function botSpawnChoice(p) {
  const g = botGoal(p); if (!g) return "base";
  p.goal = g.id; const hot = planFor(p.team).hot; let sel = "base", bd = dist2(arr3(baseOf(p.team).at), g.pos);
  for (const f of flags) { if (!flagOpen(f, p.team) || hot[f.id]) continue; const d = dist2(f.pos, g.pos); if (d < bd) { bd = d; sel = f.id; } }
  return sel;
}
// classes of the bots: most are infantry, one in five supports, one sniper and one medic in ten
function botClass(p) { const k = (p.slot >> 1) % 10, c = k === 3 || k === 7 ? "support" : k === 5 ? "sniper" : k === 9 ? "medic" : "rifleman"; if (p.cls !== c && classFree(p, c)) changeClass(p, c, true); }

// ------------------------------------------------------------------ the director: a side short of humans gets bots for the modules' roles
function roleDrop(p) { const m = p.aiMod; p.aiRole = ""; p.aiMod = null; if (m) { try { m.release(p); } catch (e) { logErr("role " + m.key, e); } } }
function tickDirector() {
  const D = CONFIG.DIRECTOR; if (TNOW < directorAt) return; directorAt = TNOW + D.EVERY;
  for (const team of TEAMS) {
    /** @type {any[]} */ let roles = [];
    if (game.phase === "battle" && sideCount(team, (q) => !q.bot && !q.afk) < D.MIN_HUMANS) for (const m of hooksOf("aiRoles")) { try { roles = roles.concat(m.aiRoles(team) || []); } catch (e) { logErr(m.name + ".aiRoles", e); } }
    const mine = roster.filter((r) => r.p.bot && r.team === team), max = Math.floor(mine.length * D.ROLE_SHARE); let used = 0;
    for (const r of mine) {
      if (!r.p.aiRole) continue;
      const q = roles.find((x) => x.key === r.p.aiRole);
      if (!q || q.need <= 0 || !r.alive || !r.p.seat) roleDrop(r.p); else { q.need--; used++; }
    }
    for (const q of roles) while (q.need-- > 0 && used < max) {
      let best = null, bd = 1e9;
      for (const r of mine) if (r.alive && r.pawn && r.p.deployed && !r.p.aiRole && !r.p.seat && !r.p.held) { const d = q.near ? dist2(r.pos, q.near) : r.slot; if (d < bd) { bd = d; best = r; } }
      if (!best) break;
      best.p.aiRole = q.key; best.p.aiMod = q; used++; let ok = false;
      try { ok = q.take(best.p, best.pawn) !== false; } catch (e) { logErr("role " + q.key, e); }
      if (!ok) { best.p.aiRole = ""; best.p.aiMod = null; break; }
      bump("aiRoles");
    }
  }
}
// a bot that stands about or left the map goes back to a deploy point
function tickBot(r) {
  const D = CONFIG.DIRECTOR, p = r.p; if (p.aiRole || p.seat || TNOW - p.aiAt < D.LEASH_CHECK || r.shoveAt === TICK) return;      // a tank pushes him in this very tick: Move is done after a Teleport and would win p.aiAt = TNOW;
  if (!p.leashPos || dist2(r.pos, p.leashPos) > D.LEASH_MOVE) { p.leashPos = r.pos; p.leashMoved = TNOW; }
  const out = outOfMap(r.pos.x, r.pos.y, D.OUT_MARGIN), f = p.here ? flagById(p.here) : null;
  const busy = TNOW - p.fightAt < D.COMBAT_GRACE || (!!f && (f.owner !== p.team || f.prog > 0 || f.state === "contested"));
  if (!out && (busy || TNOW - p.leashMoved <= D.LEASH_IDLE)) return;
  bump("leash"); const g = flagById(botSpawnChoice(p)), at = g && flagOpen(g, p.team) ? flagSpots(g, p.team) : points.spawn[p.team];
  place(p, r.pawn, freeSpot(at, p.slot)); p.leashPos = null; p.leashMoved = TNOW;
}

// ------------------------------------------------------------------ for scripted guns with a bot on them
// the nearest enemy on foot inside the cone, seen by one line; null also when the traces of this tick are used up
function aiPickTarget(origin, yaw, cone, up, down, team, range) {
  let best = null, bd = range || CONFIG.DIRECTOR.GUN_RANGE;
  for (const r of roster) {
    if (!r.alive || r.team === team || r.team < T || !r.p.deployed || r.p.seat || inSafe(r.team, r.pos)) continue;
    const c = v3(r.pos.x, r.pos.y, r.pos.z + 40), d = dist3(origin, c); if (d >= bd || d < 1) continue;
    const a = angOf(vscale(vsub(c, origin), 1 / d)); if (Math.abs(wrap180(a.yaw - yaw)) > cone || a.pitch < -up || a.pitch > down) continue;
    bd = d; best = r;
  }
  if (!best) return null;
  const c = v3(best.pos.x, best.pos.y, best.pos.z + 40), tr = glTrace("ai", { start: origin, end: c, ignoreEntity: ignoreFor(origin, c), ignorePlayers: true });
  return !tr || (tr.didHit && tr.fraction < 0.97) ? null : best;
}
// reaction time after a new target, bursts with pauses. state = any object kept per gun: { next, tgt, since }
function aiGunner(state, origin, yaw, cone, up, down, team) {
  const D = CONFIG.DIRECTOR;
  if (TNOW >= (state.next || 0)) { state.next = TNOW + D.GUN_RETARGET * (SHED >= 3 ? 2 : 1); const t = aiPickTarget(origin, yaw, cone, up, down, team); if (t && t !== state.tgt) state.since = TNOW; state.tgt = t; }
  const t = state.tgt; if (!t || !t.alive) return { dir: dirOf({ pitch: 0, yaw, roll: 0 }), fire: false };
  const el = TNOW - state.since - D.GUN_REACT;
  return { dir: vnorm(vsub(v3(t.pos.x, t.pos.y, t.pos.z + 40), origin)), fire: el >= 0 && el % (D.GUN_BURST + D.GUN_PAUSE) < D.GUN_BURST };
}
mod({
  name: "ai", order: 60,
  tick() { if (!game.bots) return; tickDirector(); const step = SHED >= 3 ? 16 : 8; for (const r of roster) if (r.p.bot && r.alive && r.p.deployed && r.pawn && ((TICK + r.slot) % step) === 0) tickBot(r); },
  reset() { directorAt = 0; aiPlan[T] = null; aiPlan[CT] = null; for (const p of players.values()) { p.aiRole = ""; p.aiMod = null; p.goal = ""; } },
  leave(p) { p.aiRole = ""; p.aiMod = null; },
});
