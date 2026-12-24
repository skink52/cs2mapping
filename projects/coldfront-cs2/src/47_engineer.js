// ------------------------------------------------------------------ 47_engineer: SUPPORT's rockets and mines, repair by hand (plan section 5.7, r6)
// He carries CONFIG.ENGINEER rockets and mines a life. Rockets: E at his own crate or at a rocket rack. A mine: hold E while he looks at the
// ground. Every man repairs: hold E at the rear half of an own damaged tank;
// a short E there gets in, as everywhere round the hull.
/** @type {any[]} */
const mines = [];                                // { id, k: prop, pos, team, by, until, hp, due }
let mineSeq = 0;
// what is left of this life's rockets and mines
function enStock(p) { return p.eng || (p.eng = { rockets: CONFIG.ENGINEER.ROCKETS, mines: CONFIG.ENGINEER.MINES, near: 0 }); }
function enTake(p, pawn) {
  const s = enStock(p); if (p.held || laFixed() || !classOf(p.cls).engineer || s.rockets <= 0 || !laGive(p, pawn, "at", "class", s.rockets)) return false;
  s.rockets = 0;
  return true;
}

// ------------------------------------------------------------------ mines
const mineProp = (m) => ent("cf_mine_" + m.k);
// AHEAD u in front of him on the ground; "" or why not
function mineSpot(p, pawn, r) {
  const M = CONFIG.MINE, yaw = eyeOf(pawn).yaw * D2R, f = v3(Math.cos(yaw), Math.sin(yaw), 0), from = v3(r.pos.x, r.pos.y, r.pos.z + 24), to = vadd(from, f, M.AHEAD);
  const tr = trace("gun", { start: from, end: to, ignoreEntity: ignoreFor(from, to, pawn), ignorePlayers: true }); if (tr && tr.didHit) return null;
  const a = v3(to.x, to.y, r.pos.z + 40), b = v3(to.x, to.y, r.pos.z - 80), dn = trace("gun", { start: a, end: b, ignoreEntity: ignoreFor(a, b), ignorePlayers: true }); if (!dn || !dn.didHit || dn.startedInSolid || Math.abs(dn.end.z - r.pos.z) > M.STEP) return null;
  return dn.end;
}
function mineAllowed(p, pos) {
  const M = CONFIG.MINE; if (outOfMap(pos.x, pos.y, 0) || inSafe(T, pos) || inSafe(CT, pos)) return false;
  for (const m of mines) if (dist3(m.pos, pos) < M.GAP) return false;
  for (const a of LAYOUT.tanks || []) if (dist2(arr3(a.at), pos) < M.PARK) return false;
  return !vehHit(v3(pos.x, pos.y, pos.z + 60), v3(pos.x, pos.y, pos.z + 1), { team: 0, r: M.PAD + 4 });
}
function enMine(p, pawn) {
  const M = CONFIG.MINE, r = rosterAt[p.slot], s = enStock(p); if (!r || p.seat || p.held || !p.deployed || !classOf(p.cls).engineer || s.mines <= 0 || game.phase !== "battle") return false;
  const pos = mineSpot(p, pawn, r); if (!pos || !mineAllowed(p, pos)) { toast(p, "NOT HERE", 1.2); return false; }
  const own = mines.filter((m) => m.by === p.slot); if (own.length >= M.ALIVE) mineEnd(own[0]);
  const side = mines.filter((m) => m.team === p.team); if (side.length >= M.SIDE_MAX) mineEnd(side.find((m) => m.orphan) || side[0]);
  let k = 1; while (mines.some((m) => m.k === k)) k++;
  if (k > CONFIG.POOL.MINE) return false;
  const m = { id: ++mineSeq, k, pos, team: p.team, by: p.slot, until: TNOW + M.LIFE, hp: 1, due: 0, orphan: false }, e = mineProp(m);
  if (e) { fireEnt(e, "Skin", p.team === T ? 1 : 0); try { e.Teleport({ position: pos, angles: { pitch: 0, yaw: (m.id * 77) % 360, roll: 0 } }); } catch (err) {} }
  mines.push(m); s.mines--; bump("mines");
  return true;
}
function mineEnd(m) { const i = mines.indexOf(m); if (i < 0) return; mines.splice(i, 1); parkEnt(mineProp(m), 110 + m.k); }
function mineBoom(m, v) {
  const M = CONFIG.MINE; if (!mines.includes(m)) return;
  mineEnd(m); fxBoom(m.pos); sndAt("boomat", m.pos); bump(v ? "minesHit" : "minesShot");
  if (v) { tkHurtBy(v, "mine", "", m.by); if (vehAlive(v)) tkDisable(v, M.STOP, "mine"); }
  else for (const q of vehs) if (q.open && q.kind === "tank" && vehAlive(q) && vehFoe(q, m.team) && Math.min(...vehBoxes(q).map((b) => boxDist(b, m.pos))) < M.R0) tkHurtBy(q, "mine", "", m.by);      // one set off beside a tank that is stuck and given up
  blast({ pos: m.pos, r0: M.R0, r1: M.R1, dmg: M.DMG, edge: M.EDGE, by: m.by, team: m.team, src: "mine" });
}
// a blast sets off the mines inside its core, a moment later: a chain, never a pile of calls in one tick
function enBlast(pos, r0) { for (const m of mines) if (!m.due && dist3(m.pos, pos) < r0) m.due = TNOW + CONFIG.MINE.CHAIN; }
// plan distance from the mine to the hull's box, and near its height: no engine call
function mineUnder(m, v) {
  const b = vehBoxes(v)[0]; if (!b) return false;
  const q = toLocal(b.o, b.B, m.pos), P = CONFIG.MINE.PAD; return Math.abs(q[0]) < b.h[0] + P && Math.abs(q[1]) < b.h[1] + P && Math.abs(q[2]) < b.h[2] + 40;
}
function tickMines() {
  for (let i = mines.length - 1; i >= 0; i--) {
    const m = mines[i]; if (!m) continue;
    if (m.due && TNOW >= m.due) { mineBoom(m, null); continue; }
    if (TNOW >= m.until) { mineEnd(m); continue; }
    for (const v of vehs) {
      if (v.kind !== "tank" || !vehFoe(v, m.team) || !vehAlive(v)) continue;
      const dx = v.pose.pos.x - m.pos.x, dy = v.pose.pos.y - m.pos.y; if (dx * dx + dy * dy > 40000 || (!v.open && v.vel.x * v.vel.x + v.vel.y * v.vel.y < CONFIG.MINE.SPEED ** 2) || !mineUnder(m, v)) continue;
      mineBoom(m, v); break;
    }
  }
}

// ------------------------------------------------------------------ repair: v.rep = { slot, at, done: enemy damage already paid for, by: slot -> HP }
function enRepairPoint(v) { return vadd(v.pose.pos, v.pose.B.f, -CONFIG.REPAIR.BACK); }
function repText(p, v) {
  const R = CONFIG.REPAIR; if (!vehAlive(v) || v.team !== p.team || p.held || v.hp >= v.hpMax * R.FULL || vlen(v.vel) > R.MOVE) return "";
  const q = v.rep; return q && q.slot !== p.slot && TNOW - q.at < 0.3 ? "" : "(HOLD)  REPAIR";
}
function repTick(p, v, dt) {
  const R = CONFIG.REPAIR, q = v.rep || (v.rep = { slot: -1, at: -9, done: 0, sum: 0, by: new Map() });
  if (!repText(p, v)) { holdStop(p); return; }
  q.slot = p.slot; q.at = TNOW; q.sum += v.hpMax * R.RATE * dt * (TNOW - v.hitAt < R.SLOW ? R.SLOW_K : 1);
  if (((TICK + p.slot) % R.EVERY) !== 0 || q.sum < 1) return;
  const was = v.hp; tkRepair(v, q.sum); q.sum = 0;
  let hurtBy = 0; for (const d of v.dmgBy.values()) hurtBy += d;
  if (hurtBy < q.done) { q.done = 0; q.by.clear(); }                   // a new tank: its record was cleared
  const paid = clampN(v.hp - was, 0, Math.max(0, hurtBy - q.done)); if (!(paid > 0)) return;
  q.done += paid; bump("repaired", paid);
  const mine = (q.by.get(p.slot) || 0) + paid, full = v.hpMax * R.PAY; q.by.set(p.slot, mine >= full - 0.01 ? mine - full : mine);
  if (mine >= full - 0.01) { bump("repairs"); srvEvent(p, "repair"); }
}

// ------------------------------------------------------------------ use points: tanks' engine decks, his own crate, the ground in front of him
const enCrates = new Map();                      // crate id -> point id
function enLoad() {
  enCrates.clear();
  for (const v of vehs) if (v.kind === "tank") {
    v.rep = null;
    prAdd({ id: "rep" + v.id, kind: "repair", pos: enRepairPoint(v), r: CONFIG.REPAIR.R, prio: 85, z: 110, solid: 200, can: (p) => repText(p, v), use() {},
      hold: { secs: 0, text: "REPAIR", done() {}, tap: (p, pawn) => { const i = tkSeatFor(v, p, false); if (i !== "") vehEnter(p, pawn, v, +i); }, tick: (p, pawn, dt) => repTick(p, v, dt) } });
  }
}
function enCrateSync() {
  for (const c of crates) {
    const id = "enc" + c.id;
    if (enCrates.has(c.id)) { prMove(id, c.pos); continue; }
    enCrates.set(c.id, id);
    prAdd({ id, kind: "rockets", pos: c.pos, r: CONFIG.LAUNCHER.RACK.R, prio: 45, eyeZ: 20, can: (p) => (p.slot === c.slot && !p.held && !laFixed() && classOf(p.cls).engineer && enStock(p).rockets > 0 ? "ROCKETS" : ""), use: (p, pawn) => enTake(p, pawn) });
  }
  if (enCrates.size > crates.length) for (const [k, id] of enCrates) if (!crates.some((c) => c.id === k)) { prDrop(id); enCrates.delete(k); }
}
// one rocket and one mine come back every REFILL s he spends near a rack or his crate
function enRefill(p, r, secs) {
  const E = CONFIG.ENGINEER, s = enStock(p); if (s.rockets + (p.held && p.held.cls === "class" ? p.held.rounds : 0) >= E.ROCKETS && s.mines >= E.MINES) { s.near = 0; return; }
  if (!crates.some((c) => c.slot === p.slot && dist3(c.pos, r.pos) < E.R) && !laRacks.some((q) => q.kind === "at" && laMayUse(q, p.team) && dist3(q.pos, r.pos) < E.R)) return;
  s.near += secs; if (s.near < E.REFILL) return;
  s.near = 0; if (!(p.held && p.held.cls === "class")) s.rockets = Math.max(s.rockets, Math.min(E.ROCKETS, s.rockets + 1)); s.mines = Math.min(E.MINES, s.mines + 1);
  toast(p, "RESUPPLIED", 1.2);
}
mod({
  name: "engineer", order: 17, load: enLoad,
  foot(p, pawn) {
    if (p.bot || !classOf(p.cls).engineer) return;
    const k = (TICK + p.slot) & 31, id = "mine" + p.slot; if (k === 9) enRefill(p, rosterAt[p.slot], 0.5);
    if ((k & 7) !== 6 || p.hold.kind) return;                          // one tick before his prompt is looked up
    const r = rosterAt[p.slot], down = !p.held && enStock(p).mines > 0 && eyeOf(pawn).pitch >= CONFIG.MINE.LOOK;
    if (!down) { prDrop(id); return; }
    if (prPts.has(id)) prMove(id, r.pos); else prAdd({ id, kind: "mine", pos: r.pos, r: 60, prio: 5, through: true, can: (q) => (q === p && !q.held && enStock(q).mines > 0 ? "(HOLD)  MINE" : ""), use() {}, hold: { secs: CONFIG.MINE.HOLD, text: "MINE", done: (q, w) => { enMine(q, w); prDrop(id); } } });
  },
  tick() {
    if (mines.length) tickMines();
    if ((TICK & 15) === 7) enCrateSync();
    if ((TICK & 3) === 2) for (const v of vehs) if (v.kind === "tank" && vehAlive(v)) prMove("rep" + v.id, enRepairPoint(v));
  },
  onBulletImpact(ev) {
    if (!mines.length || (ev.weapon && laClass[classNameOf(ev.weapon)])) return;
    for (const m of mines) if (dist3(m.pos, ev.pos) < CONFIG.MINE.HIT_R) { mineBoom(m, null); return; }
  },
  leave(p, pawn, why) {
    prDrop("mine" + p.slot); if (why === "key" || why === "vehicle") return;
    p.eng = null;
    for (const m of mines.slice()) if (m.by === p.slot) { if (why === "team" || why === "disconnect") mineEnd(m); else if (why === "death") { m.until = Math.min(m.until, TNOW + CONFIG.MINE.AFTER); m.orphan = true; } }
  },
  reset() { for (const m of mines.slice()) mineEnd(m); for (const p of players.values()) p.eng = null; },
  counts() { return { mines: mines.length }; },
});
