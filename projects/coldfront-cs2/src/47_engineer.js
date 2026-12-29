// ------------------------------------------------------------------ 47_engineer: SUPPORT's rockets, mines and blowtorch, repair by hand (plan section 5.7, r6)
// He carries CONFIG.ENGINEER rockets and mines a life. Rockets: E at his own crate or at a rocket rack. A mine: hold E while he looks at the
// ground. Every man repairs: hold E at the rear half of an own damaged tank, SUPPORT much faster with the torch;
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

// ------------------------------------------------------------------ the torch in his hands: SUPPORT only, and only while he works (CONFIG.TORCH, docs/SCRIPT_WEAPONS.md "Torch")
// The class decides the speed, not what he holds: whatever a server does to the weapon, he repairs. His own knife, pistol and gun stay where they are.
// p.torch = { at: last tick of work, from: the torch came (or the work began), w: the weapon, mine: the script gave it, tried, gone: thrown away, prev: what he had in his hands, lit: rounds last written,
//   shot: he fired his gun, fired: he fired the torch }
const toHas = (p) => CONFIG.TORCH.ON && !!classOf(p.cls).engineer;
const toShoots = (p) => !!p.torch && TNOW - p.torch.shot < CONFIG.TORCH.SHOT;      // a man who fires his gun does not weld
function toWork(p, pawn, burn) {
  const K = CONFIG.TORCH; if (!p.torch) p.torch = { at: TNOW, from: TNOW, w: undefined, mine: false, tried: false, gone: false, prev: undefined, lit: -1, shot: -9, fired: 0 };
  const t = p.torch; t.at = TNOW; if (!K.HANDS || t.gone) return;
  if (t.fired) {                                 // one real Zeus shot: it is put away, never loaded again, and comes back when there is work for it
    if (t.w) toPut(p, pawn, t); if (!burn || TNOW - t.fired < K.SHOT) return;
    t.fired = 0; t.tried = t.mine = false; t.lit = -1;
  }
  if (!t.w) {
    if (!t.tried) {                              // only once there is work: under fire he keeps his own gun in his hands. One he has already (a server's) is used and stays his
      if (!burn) return; t.tried = true; t.from = TNOW; try { t.prev = pawn.GetActiveWeapon(); } catch (e) { t.prev = undefined; }
      t.w = laFind(pawn, K.WEAPON); if (!t.w) { t.mine = true; give(pawn, K.WEAPON, true); }
    }
    if (!t.w && TNOW - t.from < 1) t.w = laFind(pawn, K.WEAPON);      // it may come some ticks later
    if (t.w) { bump("torches"); try { pawn.SwitchToWeapon(t.w); } catch (e) {} }      // once: if he takes another weapon himself, he is left alone
    else if (TNOW - t.from >= 1) { t.gone = true; bump("torchesMissing"); logOnce("torch", "the torch did not arrive, the repair goes on without it: mp_weapons_allow_zeus?"); }
  }
  if (!t.w) return;
  const want = burn && TNOW - t.from >= K.LIGHT && laInHand(pawn) === K.WEAPON ? K.LIT : K.OUT, look = ((TICK + p.slot) & 15) === 0; if (want === t.lit && !look) return;      // no flame on his belt
  try { const c = t.w.GetClipAmmo(); if (c !== want && !(want === t.lit && c < want)) t.w.SetClipAmmo(want); t.lit = want; } catch (e) { t.w = undefined; t.gone = true; }      // fewer than written = he shot it: not loaded again
}
// what he had comes back into his hands, then the torch goes. Only a weapon the script gave is taken
function toPut(p, pawn, t) {
  const w = live(t.w), up = isAlive(pawn); t.w = undefined; if (up && laInHand(pawn) === CONFIG.TORCH.WEAPON) toHand(p, pawn, live(t.prev));
  if (!w) return; if (!t.mine) { try { w.SetClipAmmo(CONFIG.TORCH.OUT); } catch (e) {} return; }
  try { if (up) pawn.DestroyWeapon(w); else w.Remove(); } catch (e) {}
}
// work is over, or he is gone
function toEnd(p, pawn) { const t = p.torch; p.torch = null; if (t && t.w) toPut(p, pawn, t); }
// prev may lie on the ground by now: only what he still has counts. His knife cannot be dropped, and its class may have a name of its own
function toHand(p, pawn, prev) {
  const c = classNameOf(prev), back = (c && laFind(pawn, c)) || (/knife|bayonet/.test(c) ? prev : undefined) || laMainOf(pawn) || laFind(pawn, CONFIG.PISTOL[p.team]); if (back) { try { pawn.SwitchToWeapon(back); } catch (e) {} }
}
// G: it never lies about, whoever drops one. He gets none again before he lets go of E for a moment
function toDropped(p, weapon, c) {
  if (!CONFIG.TORCH.ON || c !== CONFIG.TORCH.WEAPON) return false;
  if (p && p.torch) { p.torch.w = undefined; p.torch.gone = true; } try { weapon.Remove(); } catch (e) {}
  return true;
}
// one that another class got from somewhere (a plugin): on this map it is SUPPORT's
function toStrip(p, pawn) { const w = CONFIG.TORCH.ON ? laFind(pawn, CONFIG.TORCH.WEAPON) : undefined; if (!w) return; if (laInHand(pawn) === CONFIG.TORCH.WEAPON) toHand(p, pawn); laStrip(pawn, CONFIG.TORCH.WEAPON); bump("torchesTaken"); }

// ------------------------------------------------------------------ sparks, light and hiss where the flame meets the hull: one place a tank, for one man counts there.
// cf_fx_torch_<k> and cf_torch_<k>_snd, k = West 1, 2, East 3, 4. A map without them: he repairs, nothing is seen
/** @type {Map<string, { on: boolean, at: number, from: number, off: number, weld: number, pos: any }>} */ const toFires = new Map();
// where the flame meets the hull: where he looks, else (mid) straight at the middle of it
function toSpot(p, pawn, v, mid) {
  const r = rosterAt[p.slot]; if (!r) return null; const eye = v3(r.pos.x, r.pos.y, r.pos.z + 60);
  let h = mid ? null : vehHit(eye, vadd(eye, dirOf(eyeOf(pawn)), 170), { team: 0, r: 0 }); if (!h || h.v !== v) h = vehHit(eye, vadd(v.pose.pos, v3(0, 0, 1), 45), { team: 0, r: 0 });
  return h && h.v === v ? { eye, pos: vadd(h.point, h.normal, 1.5), normal: h.normal } : null;
}
// is the hull in his sight, or a wall between? undefined = the traces of this tick are used up
function toSees(p, pawn, v) {
  for (const mid of [false, true]) {
    const q = toSpot(p, pawn, v, mid); if (!q) continue; const tr = trace("use", { start: q.eye, end: q.pos, ignoreEntity: v.ent.hull, ignorePlayers: true }); if (!tr) return undefined; if (!tr.didHit) return true;
  }
  return false;
}
const toNo = (id) => (id[0] === "e" ? 2 : 0) + +id.slice(1);
function toFireOn(p, pawn, v) {
  const K = CONFIG.TORCH, f = toFires.get(v.id); if (!f || SHED >= 4 || !p.torch || TNOW - p.torch.from < K.LIGHT) return;
  if (f.on) { f.at = TNOW; if (K.SOUND && TNOW >= f.weld) { f.weld = TNOW + 1.3; sndAt("weld", f.pos); } if (((TICK + p.slot) & 7) !== 0) return; }      // the crackle: a stock sound of 1.3 s that does not loop
  const q = toSpot(p, pawn, v, false); if (!q) return;
  const pos = q.pos; if (f.on && dist3(pos, f.pos) < K.MOVE) return;
  const k = toNo(v.id), e = K.FX ? need("cf_fx_torch_" + k) : undefined, s = K.SOUND && !f.on ? ent("cf_torch_" + k + "_snd") : undefined; f.pos = pos;
  try { if (e) e.Teleport({ position: pos, angles: angOf(q.normal) }); if (s) s.Teleport({ position: pos }); } catch (err) {}
  if (f.on) return;
  f.on = true; f.at = f.from = TNOW; f.weld = 0; bump("torchFires"); if (e) fireEnt(e, "Start", undefined, TNOW - f.off < 0.04 ? 0.04 : 0.02); if (s) sndLoop("torch_" + k, "torch", true);      // a place is only sure to be there a moment later
}
function toFireOff(id) {
  const f = toFires.get(id), k = toNo(id); if (!f || !f.on) return; f.on = false; f.off = TNOW;
  const e = ent("cf_fx_torch_" + k); fireEnt(e, "Stop"); if (TNOW - f.from < 0.08) fireEnt(e, "Stop", undefined, 0.08); sndLoop("torch_" + k, "torch", false);
}

// ------------------------------------------------------------------ repair: v.rep = { slot, at, torch, sum: HP to give, track: s of work on the track, burn: HP to take, seen: no wall between, said, told: last words to the driver,
//   done: enemy damage already paid for, by: slot -> HP }
function enRepairPoint(v) { return vadd(v.pose.pos, v.pose.B.f, -CONFIG.REPAIR.BACK); }
// an empty tank of the other side, not in its own base and not fresh on its pad
const repSab = (p, v) => toHas(p) && CONFIG.TORCH.SABOTAGE > 0 && v.team !== p.team && !vehCrew(v) && !safeFrom(v.pose.pos, "torch", p.team) && !vehDef(v).spared?.(v);
const repTrack = (p, v) => toHas(p) && CONFIG.TORCH.TRACK > 0 && CONFIG.TORCH.TRACK < 100 && tkLimp(v);
const repWait = (v) => v.hitAt + CONFIG.REPAIR.PAUSE - TNOW;
function repText(p, v) {
  const R = CONFIG.REPAIR; if (!vehAlive(v) || p.held || vlen(v.vel) > R.MOVE) return "";
  const t = toHas(p), sab = repSab(p, v), q = sab ? v.sab : v.rep; if (!sab && (v.team !== p.team || (v.hp >= v.hpMax * R.FULL && !repTrack(p, v)))) return "";
  if (q && q.slot !== p.slot && TNOW - q.at < 0.3 && (q.torch || !t)) return "";      // one man counts; a torch takes over from a hand, never the other way
  return sab ? "(HOLD)  SABOTAGE" : "(HOLD)  REPAIR";
}
// the word and the bar while he holds E: the tank's health, for the track the time
function repShow(p, v) {
  const f = clampN(v.hp / v.hpMax, 0, 1); if (toShoots(p)) return ["HOLD FIRE", f]; if (repSab(p, v)) return ["SABOTAGE", f];
  if (repTrack(p, v)) return ["TRACK", v.rep && v.rep.slot === p.slot ? clampN(v.rep.track / CONFIG.TORCH.TRACK, 0, 1) : 0];
  return [repWait(v) > 0 ? "UNDER FIRE" : "REPAIR", f];
}
function repTick(p, pawn, v, dt) {
  const R = CONFIG.REPAIR, K = CONFIG.TORCH, foe = repSab(p, v), k = foe ? "sab" : "rep", q = v[k] || (v[k] = { slot: -1, at: -9, torch: false, sum: 0, track: 0, burn: 0, seen: false, said: -99, told: -99, done: 0, by: new Map() });
  if (!repText(p, v)) { holdStop(p); return; }
  const t = toHas(p), track = !foe && repTrack(p, v), wait = !foe && repWait(v) > 0, beat = ((TICK + p.slot) % R.EVERY) === 0;
  if (q.slot !== p.slot || TNOW - q.at > 0.3) { q.track = q.burn = q.sum = 0; q.seen = false; }
  if (foe && (!q.seen || ((TICK + p.slot) & 31) === 0)) {      // not from behind a wall: the prompt itself only looks at walls far from the hull
    const see = toSees(p, pawn, v); if (see === false) { holdStop(p); toast(p, "BLOCKED", 1.5); bump("sabotageWalls"); return; } if (see) q.seen = true; else if (!q.seen) return;
  }
  q.slot = p.slot; q.at = TNOW; q.torch = t;
  const shoots = t && toShoots(p), burn = !shoots && (foe || track || !wait);
  if (t && !p.bot) { toWork(p, pawn, burn); if (burn) toFireOn(p, pawn, v); } if (shoots) return;
  if (foe) {                                     // no name on the damage but the last stroke's: it pays as a destroyed tank, never by the piece
    p.safe.until = -1; q.burn += v.hpMax * K.SABOTAGE * dt; if (!beat || q.burn < 1) return;
    const n = q.burn; q.burn = 0; bump("sabotage", vehDamage(v, n, n >= v.hp ? p.slot : -1, "torch")); return;
  }
  const d = v.seats[0].slot >= 0 ? players.get(v.seats[0].slot) : undefined;
  if (track) {                                   // the tank stands still for it and its driver is told, else he crawls away from the man who frees it
    v.data.stopTill = Math.max(v.data.stopTill, TNOW + 0.3); if (d && TNOW - q.told >= K.SAY) { q.told = TNOW; toast(d, "TRACK  WAIT", 2); }
    q.track += dt; if (q.track >= K.TRACK) { q.track = 0; v.data.stopTill = v.data.limpTill = 0; bump("tracksFixed"); }
  }
  if (wait) return;
  q.sum += v.hpMax * (t ? K.RATE : R.RATE) * dt; if (!beat || q.sum < 1) return;
  if (d && v.hp < v.hpMax * R.FULL && TNOW - q.said >= K.SAY) { q.said = TNOW; toast(d, "REPAIRING", 1.5); }
  const was = v.hp; tkRepair(v, q.sum); q.sum = 0;
  let hurtBy = 0; for (const [s, x] of v.dmgBy) { const m = players.get(s); if (!m || m.team !== v.team) hurtBy += x; }      // what the own side did to a tank that is given up pays nobody
  const paid = clampN(v.hp - was, 0, Math.max(0, hurtBy - q.done)); if (!(paid > 0)) return;
  q.done += paid; bump("repaired", paid); if (t) bump("repairedTorch", paid);
  const mine = (q.by.get(p.slot) || 0) + paid, full = v.hpMax * R.PAY; q.by.set(p.slot, mine >= full - 0.01 ? mine - full : mine);
  if (mine >= full - 0.01) { bump("repairs"); srvEvent(p, "repair"); }
}

// ------------------------------------------------------------------ use points: tanks' engine decks, his own crate, the ground in front of him
const enCrates = new Map();                      // crate id -> point id
function enLoad() {
  enCrates.clear(); toFires.clear();
  for (const v of vehs) if (v.kind === "tank") {
    v.rep = v.sab = null; const k = toNo(v.id); toFires.set(v.id, { on: false, at: -9, from: -9, off: -9, weld: 0, pos: null });
    fire("cf_fx_torch_" + k, "Stop"); fire("cf_torch_" + k + "_snd", "StopSound");      // one that burned over a script reload
    prAdd({ id: "rep" + v.id, kind: "repair", pos: enRepairPoint(v), r: CONFIG.REPAIR.R, prio: 85, z: 110, solid: 200, can: (p) => repText(p, v), use() {},
      hold: { secs: 0, text: "REPAIR", done() {}, tap: (p, pawn) => { const i = tkSeatFor(v, p, false); if (i !== "") vehEnter(p, pawn, v, +i); }, tick: (p, pawn, dt) => repTick(p, pawn, v, dt), show: (p) => repShow(p, v) } });
  }
}
function enCrateSync() {
  for (const c of crates) {
    if (c.kind === "health") continue; const id = "enc" + c.id;
    if (enCrates.has(c.id)) { prMove(id, c.pos); continue; }
    enCrates.set(c.id, id);
    prAdd({ id, kind: "rockets", pos: c.pos, r: CONFIG.LAUNCHER.RACK.R, prio: 45, eyeZ: 20, can: (p) => (p.slot === c.slot && !p.held && !laFixed() && classOf(p.cls).engineer && enStock(p).rockets > 0 ? "ROCKETS" : ""), use: (p, pawn) => enTake(p, pawn) });
  }
  if (enCrates.size > crates.length) for (const [k, id] of enCrates) if (!crates.some((c) => c.id === k)) { prDrop(id); enCrates.delete(k); }
}
// one rocket and one mine come back every REFILL s he spends near a rack or his crate
function enRefill(p, r, secs) {
  const E = CONFIG.ENGINEER, s = enStock(p); if (s.rockets + (p.held && p.held.cls === "class" ? p.held.rounds : 0) >= E.ROCKETS && s.mines >= E.MINES) { s.near = 0; return; }
  if (!crates.some((c) => c.slot === p.slot && c.kind !== "health" && dist3(c.pos, r.pos) < E.R) && !laRacks.some((q) => q.kind === "at" && laMayUse(q, p.team) && dist3(q.pos, r.pos) < E.R)) return;
  s.near += secs; if (s.near < E.REFILL) return;
  s.near = 0; if (!(p.held && p.held.cls === "class")) s.rockets = Math.max(s.rockets, Math.min(E.ROCKETS, s.rockets + 1)); s.mines = Math.min(E.MINES, s.mines + 1);
  toast(p, "RESUPPLIED", 1.2);
}
mod({
  name: "engineer", order: 17, load: enLoad,
  foot(p, pawn) {
    if (p.torch && TNOW - p.torch.at > CONFIG.TORCH.BACK) toEnd(p, pawn);
    if (p.bot) return; if (!classOf(p.cls).engineer) { if (((TICK + p.slot) & 63) === 25) toStrip(p, pawn); return; }
    const k = (TICK + p.slot) & 31, id = "mine" + p.slot; if (k === 9) enRefill(p, rosterAt[p.slot], 0.5);
    const r = rosterAt[p.slot]; if (k === 17 && toHas(p) && !p.held && !p.hudp.hints.has("torch") && tkAll.some((v) => v.team === p.team && vehAlive(v) && v.hp < v.hpMax * CONFIG.REPAIR.FULL && dist3(v.pose.pos, r.pos) < CONFIG.TORCH.TELL)) hintOnce(p, "torch", "E (HOLD)  TORCH");
    if ((k & 7) !== 6 || p.hold.kind) return;                          // one tick before his prompt is looked up
    let down = !p.held && game.phase === "battle" && enStock(p).mines > 0; if (down) { const e = eyeOf(pawn), a = e.yaw * D2R, M = CONFIG.MINE; down = e.pitch >= M.LOOK && mineAllowed(p, v3(r.pos.x + Math.cos(a) * M.AHEAD, r.pos.y + Math.sin(a) * M.AHEAD, r.pos.z)); }      // the word only where one may lie
    if (!down) { prDrop(id); return; }
    if (prPts.has(id)) prMove(id, r.pos); else prAdd({ id, kind: "mine", pos: r.pos, r: 60, prio: 5, through: true, can: (q) => (q === p && !q.held && enStock(q).mines > 0 ? "(HOLD)  MINE" : ""), use() {}, hold: { secs: CONFIG.MINE.HOLD, text: "MINE", done: (q, w) => { enMine(q, w); prDrop(id); } } });
  },
  tick() {
    if (mines.length) tickMines();
    for (const [id, f] of toFires) if (f.on && TNOW - f.at > 0.15) toFireOff(id);
    if ((TICK & 15) === 7) enCrateSync();
    if ((TICK & 3) === 2) for (const v of vehs) if (v.kind === "tank" && vehAlive(v)) prMove("rep" + v.id, enRepairPoint(v));
    if ((TICK & 3) === 2) for (const v of vehs) if (v.rep && v.rep.done && (!vehAlive(v) || !v.dmgBy.size)) { v.rep.done = 0; v.rep.by.clear(); }      // a new tank: what was paid for the last one does not count against it
  },
  // a Zeus on this map hurts nobody, whoever gave it, and its click is no shot
  onGunFire(ev) {
    const t = ev.p.torch; if (ev.cls !== CONFIG.TORCH.WEAPON) { if (t) t.shot = TNOW; return undefined; }
    if (t && t.w && t.lit !== 0) t.fired = TNOW; return true;          // put away on the next tick, not in the middle of its shot
  },
  // CS2 may name the weapon, or only what hit him, or neither: SHOCK is the Zeus and nothing else here, the script itself never uses it
  onDamage(ev) { const c = CONFIG.TORCH.WEAPON; return !ev.src && (((ev.types || 0) & CSDamageTypes.SHOCK) || classNameOf(ev.weapon) === c || classNameOf(ev.inflictor) === c) ? { abort: true } : undefined; },
  onBulletImpact(ev) {
    if (!mines.length || (ev.weapon && laClass[classNameOf(ev.weapon)])) return;
    for (const m of mines) if (dist3(m.pos, ev.pos) < CONFIG.MINE.HIT_R) { mineBoom(m, null); return; }
  },
  leave(p, pawn, why) {
    prDrop("mine" + p.slot); toEnd(p, pawn); if (why === "key" || why === "vehicle") return;
    p.eng = null;
    for (const m of mines.slice()) if (m.by === p.slot) { if (why === "team" || why === "disconnect") mineEnd(m); else if (why === "death") { m.until = Math.min(m.until, TNOW + CONFIG.MINE.AFTER); m.orphan = true; } }
  },
  reset() { for (const id of toFires.keys()) toFireOff(id); for (const m of mines.slice()) mineEnd(m); for (const p of players.values()) p.eng = null; },
  counts() { return { mines: mines.length }; },
});
