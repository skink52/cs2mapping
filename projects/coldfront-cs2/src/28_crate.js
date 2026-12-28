// ------------------------------------------------------------------ 28_crate: the ammunition crate of SUPPORT and the health box of the MEDIC (monsoon's 28_crate.js, 39209ce5)
// F on foot puts it down in front of him: one alive a man, 45 s between two, 120 s, 12 refills. A team mate short of ammunition who comes
// near gets his guns filled; the server hears of it once per AGAIN s a man and at most REPORT_ROUND times a round. A new one takes the old one away.
/** @type {any[]} */
const crates = [];
let crateSeq = 0, crateAt = 0;
const crateCfg = (kind) => (kind === "health" ? { ...CONFIG.CRATE, ...CONFIG.HEALTHBOX } : CONFIG.CRATE);
function crateKey(p, pawn, r) {
  const K = CONFIG.CRATE; if (!K.ON || !classOf(p.cls).crate || !p.deployed || p.seat || p.held) return;
  if (TNOW < p.crateNext) { bump("crateDenied"); toast(p, (classOf(p.cls).crate === "health" ? "BOX IN " : "CRATE IN ") + Math.ceil(p.crateNext - TNOW), 2); return; }
  const spot = crateSpot(pawn, r); if (!spot) { toast(p, "NO ROOM", 1.5); return; }
  for (const o of crates.filter((c) => c.slot === p.slot)) crateEnd(o);
  p.crateNext = TNOW + K.COOLDOWN;
  const c = { id: ++crateSeq, kind: classOf(p.cls).crate, slot: p.slot, team: p.team, pos: spot.pos, yaw: spot.yaw, ent: undefined, k: 0, until: TNOW + K.LIFE, left: K.REFILLS, seen: new Map() };
  crateProp(c); crates.push(c); bump("crates");
}
// AHEAD u in front, short of a wall, on the ground there; refused on a big step
function crateSpot(pawn, r) {
  const K = CONFIG.CRATE, o = r.pos, yaw = eyeOf(pawn).yaw, f = v3(Math.cos(yaw * D2R), Math.sin(yaw * D2R), 0), from = v3(o.x, o.y, o.z + 36);
  const tr = trace("gun", { start: from, end: vadd(from, f, K.AHEAD + 20), ignoreEntity: pawn, ignorePlayers: true });
  const d = tr && tr.didHit ? Math.max(0, tr.fraction * (K.AHEAD + 20) - 20) : K.AHEAD; if (d < K.AHEAD * 0.4) return null;
  const q = vadd(o, f, d), a = v3(q.x, q.y, o.z + 60), b = v3(q.x, q.y, o.z - 200), dn = trace("gun", { start: a, end: b, ignoreEntity: ignoreFor(a, b), ignorePlayers: true });
  if (!dn || !dn.didHit || Math.abs(dn.end.z - o.z) > K.STEP) return null;
  return { pos: dn.end, yaw: wrap180(yaw + 90) };
}
// a pooled map prop, else a spawned one, else none (it works all the same)
function crateProp(c) {
  const K = crateCfg(c.kind), at = v3(c.pos.x, c.pos.y, c.pos.z + 2), ang = { pitch: 0, yaw: c.yaw, roll: 0 };
  for (let k = 1; k <= K.POOL_MAX; k++) {
    if (crates.some((x) => x.k === k && x.kind === c.kind)) continue;
    const e = ent(K.POOL + k); if (!e) break;
    try { e.Teleport({ position: at, angles: ang, velocity: v3(0, 0, 0) }); c.ent = e; c.k = k; return; } catch (err) {}
  }
  if (!K.SPAWN || !cachedModels.has(K.MODEL[c.team])) { bump("crateNoProp"); return; }
  try {
    const out = Entities.Spawn([/** @type {any} */ (Object.assign({ classname: K.CLASS, origin: at, angles: ang, model: K.MODEL[c.team], targetname: "cf_crate_s" + c.id }, K.KEYVALUES))]);
    c.ent = Array.isArray(out) ? live(out[0]) : undefined;
  } catch (err) { logErr("crate spawn", err); }
}
function crateEnd(c) {
  const i = crates.indexOf(c); if (i < 0) return; crates.splice(i, 1);
  if (c.ent) { if (c.k) parkEnt(c.ent, (c.kind === "health" ? 72 : 60) + c.k); else { try { if (live(c.ent)) c.ent.Remove(); } catch (e) {} } }
}
function crateClear(slot) { for (const c of crates.slice()) if (slot === undefined || c.slot === slot) crateEnd(c); }
// true when a gun was short. The unit of the reserve (rounds or magazines) is the engine's own, so both rules are asked
function refillAmmo(p, pawn) {
  const K = CONFIG.CRATE; let short = false; p.refillMain = false;
  gunsOf(p, p.team).forEach((n, i) => {
    try {
      const w = findGun(pawn, n); if (!w) return;
      const max = w.GetData().GetMaxReserveAmmo(), res = w.GetReserveAmmo(); if (!(max > 0) || !(res < max)) return;
      if (max - res < K.MIN_ROUNDS && (max - res) / max < K.MIN_FRAC) return;
      w.SetReserveAmmo(max | 0); short = true; if (i === 0) p.refillMain = true;
    } catch (e) {}
  });
  return short;
}
// true when he was hurt enough. Never over his maximum
function healMan(pawn) {
  const H = CONFIG.HEALTHBOX; try { const hp = pawn.GetHealth(), max = pawn.GetMaxHealth(); if (!(hp > 0) || max - hp < H.MIN_MISSING) return false; pawn.SetHealth(Math.min(max, hp + H.HEAL)); return true; } catch (e) { return false; }
}
function tickCrates() {
  const K = CONFIG.CRATE; if (!crates.length || TNOW < crateAt) return; crateAt = TNOW + K.EVERY;
  for (const c of crates.slice()) {
    const owner = players.get(c.slot);
    if (TNOW >= c.until || !owner || owner.team !== c.team) { crateEnd(c); continue; }
    if (c.ent && !c.k) { if (!live(c.ent)) { crateEnd(c); continue; } try { c.pos = c.ent.GetAbsOrigin(); } catch (e) {} }
    for (const r of roster) {
      if (!r.alive || r.team !== c.team || r.p.seat || !r.p.deployed || r.p.held || dist2(r.pos, c.pos) > K.RADIUS || Math.abs(r.pos.z - c.pos.z) > K.Z) continue;
      const last = c.seen.get(r.slot); if (last !== undefined && TNOW - last < K.AGAIN) continue;
      const med = c.kind === "health"; if (!r.pawn || !(med ? healMan(r.pawn) : refillAmmo(r.p, r.pawn))) continue;
      c.seen.set(r.slot, TNOW); c.left--; bump("crateRefills");
      if (!r.p.bot) toast(r.p, med ? "HEALTH" : "AMMO", 1.2);
      const lp = owner.rsSeen.get(r.slot);
      if (r.slot !== c.slot && (med || r.p.refillMain) && (lp === undefined || TNOW - lp >= K.AGAIN) && owner.rsPaid < K.REPORT_ROUND) {
        owner.rsSeen.set(r.slot, TNOW); owner.rsPaid++; bump("resupplies");
        srvEvent(owner, "resupply");
      }
      if (c.left <= 0) { crateEnd(c); break; }
    }
  }
}
mod({
  name: "crate", order: 40, tick: tickCrates, reset() { crateClear(); },
  leave(p, pawn, why) { if (why === "team" || why === "disconnect") crateClear(p.slot); },
  foot(p, pawn) { if (!p.bot && inPressed(p, IN.LOOK_AT_WEAPON)) crateKey(p, pawn, rosterAt[p.slot]); },
});
