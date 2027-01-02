// ------------------------------------------------------------------ 42_blast: explosion damage to men, vehicles and mines (plan section 5.3)
// blast({ pos, r0, r1, dmg, edge, by, team, src, normal?, cover = 0.4, skip?: slot, vehicle?: { tank: name in CONFIG.TANK.DMG | number, r?, skip?: Veh } })
// Own men and the thrower himself are never hurt; safeFrom() is asked for each man. Men aboard are safe, a man in an open seat is not.
// Returns what was hit at once: { slot, dmg } and { v, done }. Men who had to wait for a trace come a tick later and are not in it.
/** @type {{ o: any, slot: number, pawn: any, from: V, dmg: number }[]} */
const blastWait = [];
let blastTick = -1, blastUsed = 0;
// distance to the nearest part of a standing man: a shell at his feet is a shell at his feet
function manDist(r, pos) { const z = clampN(pos.z, r.pos.z, r.pos.z + 72); return Math.sqrt((pos.x - r.pos.x) ** 2 + (pos.y - r.pos.y) ** 2 + (pos.z - z) ** 2); }
const blastable = (r, o) => r.alive && !!r.pawn && r.p.deployed && r.team !== o.team && r.team >= T && !(r.p.seat && r.p.hidden) && r.slot !== o.skip;
// false = no trace left in this tick
function blastMan(o, r, from, dmg) {
  if (blastTick !== TICK) { blastTick = TICK; blastUsed = 0; }
  if (blastUsed >= CONFIG.BLAST.TRACES) return false;
  const to = v3(r.pos.x, r.pos.y, r.pos.z + 40), tr = glTrace("cover", { start: from, end: to, ignoreEntity: ignoreFor(from, to), ignorePlayers: true }); if (!tr) return false;
  blastUsed++;
  if (tr.didHit && tr.fraction < 0.97) dmg *= o.cover === undefined ? CONFIG.BLAST.COVER : o.cover;
  if (dmg >= 1) hurt(r.pawn, dmg, creditOf(o.by, o.team), CSDamageTypes.BLAST, o.src);
  return true;
}
// which plate looks at the blast: the side of the hull it lies on, or the roof when it is over it
function blastFace(v, pos) {
  const b = vehBoxes(v)[0]; if (!b) return "side";
  const q = toLocal(b.o, b.B, pos), x = Math.abs(q[0]) / b.h[0], y = Math.abs(q[1]) / b.h[1];
  return x <= 1 && y <= 1 && q[2] > b.h[2] ? "top" : x > y ? (q[0] > 0 ? "front" : "rear") : "side";
}
function boxDist(b, pos) { const q = toLocal(b.o, b.B, pos); let s = 0; for (let k = 0; k < 3; k++) { const g = Math.max(0, Math.abs(q[k]) - b.h[k]); s += g * g; } return Math.sqrt(s); }
function blast(o) {
  /** @type {any[]} */ const hits = [];
  const B = CONFIG.BLAST, r0 = o.r0 || 0, r1 = Math.max(o.r1 || 0, r0 + 1), edge = o.edge || 0, n = o.normal || v3(0, 0, 1), from = vadd(o.pos, n, B.LIFT);
  bump("blasts"); glBlast(o.pos, r1); brkBlast(o);
  for (const r of roster) {
    if (!blastable(r, o)) continue;
    const d = manDist(r, o.pos); if (d >= r1 || safeFrom(r.pos, o.src, o.team)) continue;
    const dmg = d <= r0 ? o.dmg : o.dmg + (edge - o.dmg) * (d - r0) / (r1 - r0); if (dmg < 1) continue;
    if ((d > B.NEAR * r1 && blastUsed >= B.TRACES / 2 && blastTick === TICK) || !blastMan(o, r, from, dmg)) { if (blastWait.length < B.QUEUE) blastWait.push({ o, slot: r.slot, pawn: r.pawn, from, dmg }); else bump("blastDropped"); }
    else hits.push({ slot: r.slot, dmg });
  }
  const K = o.vehicle;
  if (K && K.tank !== undefined) for (const v of vehs) {
    if (v.kind !== "tank" || !vehAlive(v) || !vehFoe(v, o.team) || v === K.skip) continue;
    const R = K.r === undefined ? r0 : K.r; if (dist3(v.pose.pos, o.pos) > R + 260) continue;
    let d = 1e9; for (const b of vehBoxes(v)) d = Math.min(d, boxDist(b, o.pos)); if (d > R || safeFrom(v.pose.pos, o.src, o.team)) continue;
    hits.push({ v, done: typeof K.tank === "number" ? vehDamage(v, K.tank, o.by, o.src, o.pos) : tkHurtBy(v, K.tank, blastFace(v, o.pos), o.by) });
  }
  for (const v of vehs) { const B1 = vehDef(v).blast; if (B1 && vehAlive(v)) B1(v, o, hits); }      // motorbikes and the men on them
  if (r0 > 0) enBlast(o.pos, r0);
  return hits;
}
// ------------------------------------------------------------------ what a burst looks and sounds like
// kind: a word of CONFIG.BOOM.KIND. normal = out of the surface that was hit (nothing: up). dir = for "crumble" only: the way the wall is pushed. Damage is blast()'s, not this.
// The effect's z looks out of the surface, so a wall throws its dust into the street
function boomAt(kind, pos, normal, dir) {
  const B = CONFIG.BOOM, K = B.KIND[kind] || B.KIND.rocket, n = normal || v3(0, 0, 1), wall = n.z < B.WALL, pool = K[wall ? 1 : 0], h = Math.hypot(n.x, n.y);
  const ang = dir ? { pitch: 0, yaw: Math.atan2(dir.y, dir.x) * R2D, roll: 0 } : wall ? { pitch: Math.atan2(h, n.z) * R2D, yaw: Math.atan2(n.y, n.x) * R2D, roll: 0 } : { pitch: 0, yaw: Math.random() * 360, roll: 0 };
  if (!fxOwn(pool, vadd(pos, n, dir ? 0 : 4), ang) && kind !== "crumble") fxBoom(pos);
  sndAt(ent("cf_snd_" + K[2]) ? K[2] : B.OLD[kind] || "boom", pos); bump("boom_" + kind);
}
// the next one of a pool of CONFIG.BOOM.FXPOOL, or "" when this map has none (then the caller plays what stock has)
function fxOwn(pool, pos, ang) { if (!ent("cf_fx_" + pool + "_1")) return ""; const F = /** @type {any} */ (fxAt); if (F[pool] === undefined) F[pool] = 0; return fxPoint(pool, CONFIG.BOOM.FXPOOL[pool], pos, ang); }
mod({
  name: "blast", order: 11,
  tick() {                                       // those who waited, oldest first
    let n = 0; for (; n < blastWait.length; n++) { const w = blastWait[n], r = rosterAt[w.slot]; if (r && r.pawn === w.pawn && blastable(r, w.o) && !blastMan(w.o, r, w.from, w.dmg)) break; }
    if (n) blastWait.splice(0, n);
  },
  reset() { blastWait.length = 0; },
});
