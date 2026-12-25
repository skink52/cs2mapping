// ------------------------------------------------------------------ 47_wire: barbed wire that slows and cuts, ropes that swing (playtest 10)
// CONFIG.WIRE (09_cfg_wire.js), LAYOUT.wire = { runs: [[[x, y, ground z], ...], ...], half, h, ropes: [{ n, x, y, z0, z1, yaw }] }. Called once a tick from 62_spawnsafe
// tickSpawnSafe. Cost: one table look-up per man and tick (64 u cells); only who stands in a cell with wire is measured against the wire's own line.
// No trigger brushes: the three runs bend with the hill, that would be about 60 entities whose touches the engine tests all the time. Simulated only (test/wire.mjs).
let wireCells = null;                             // Map: cell -> [ax, ay, az, bx, by, bz, ...] of the pieces within reach of it
function wireBuild() {
  wireCells = new Map();
  const W = LAYOUT.wire; if (!W || !Array.isArray(W.runs)) return;
  const reach = (W.half || 26) + 46;
  for (const run of W.runs) for (let i = 0; i + 1 < run.length; i++) {
    const a = run[i], b = run[i + 1], n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 32)), seen = new Set();
    for (let k = 0; k <= n; k++) for (let ox = -1; ox <= 1; ox++) for (let oy = -1; oy <= 1; oy++) {
      const x = a[0] + (b[0] - a[0]) * k / n + ox * reach, y = a[1] + (b[1] - a[1]) * k / n + oy * reach, c = cellOf(x, y);
      if (c < 0 || seen.has(c)) continue;
      seen.add(c); const L = wireCells.get(c); if (L) L.push(a[0], a[1], a[2], b[0], b[1], b[2]); else wireCells.set(c, [a[0], a[1], a[2], b[0], b[1], b[2]]);
    }
  }
}
// is a man with his feet at pos in the wire?
function inWire(pos) {
  if (!wireCells) wireBuild();
  const L = wireCells.size ? wireCells.get(cellOf(pos.x, pos.y)) : undefined;
  if (!L) return false;
  const R = LAYOUT.wire.half || 26, H = LAYOUT.wire.h || 78;
  for (let i = 0; i < L.length; i += 6) {
    const dx = L[i + 3] - L[i], dy = L[i + 4] - L[i + 1], t = clampN(((pos.x - L[i]) * dx + (pos.y - L[i + 1]) * dy) / Math.max(1, dx * dx + dy * dy), 0, 1);
    if (Math.hypot(pos.x - L[i] - dx * t, pos.y - L[i + 1] - dy * t) > R) continue;
    const g = L[i + 2] + (L[i + 5] - L[i + 2]) * t;
    if (pos.z > g - 40 && pos.z < g + H - 10) return true;
  }
  return false;
}
function tickWire() {
  const C = CONFIG.WIRE; if (!C || !C.ON) return;
  for (const r of roster) {
    const p = r.p, pos = r.pos;
    if (!r.alive || !p || !pos || !r.pawn || !p.deployed || p.heli || p.mount >= 0 || p.board || !inWire(pos)) { if (p && p.wireIn) p.wireIn = false; continue; }
    if (!p.wireIn) {
      p.wireIn = true; stats.wireIn = (stats.wireIn || 0) + 1; p.wireAt = Math.max(p.wireAt || 0, TNOW + C.FIRST);      // (out and in again does not bring the next cut forward)
      if (!p.bot && !(TNOW - (p.wireTold || -99) < 8)) { p.wireTold = TNOW; toast(p, C.TOAST, 1.5); }
    }
    let v = null; try { v = r.pawn.GetAbsVelocity(); } catch (e) {}
    if (v && Number.isFinite(v.x)) {
      let ground = true; try { ground = !!r.pawn.GetGroundEntity(); } catch (e) {}
      const s = Math.hypot(v.x, v.y), cap = ground ? C.SPEED : C.AIR, k = s > cap ? cap / s : 1, vz = Math.min(v.z, C.RISE);
      if (k < 1 || vz < v.z) { try { r.pawn.Teleport({ velocity: v3(v.x * k, v.y * k, vz) }); } catch (e) {} }
    }
    if (TNOW >= p.wireAt) { p.wireAt = TNOW + C.EVERY; stats.wireCuts = (stats.wireCuts || 0) + 1; hurt(r.pawn, C.DAMAGE, undefined, CSDamageTypes.SLASH, "wire"); }
  }
}
// a hanging rope: its model sways by itself (idle); whoever brushes past makes it swing his way
const ropeAt = new Map();
function tickRopes() {
  const R = CONFIG.WIRE && CONFIG.WIRE.ROPE, L = LAYOUT.wire && LAYOUT.wire.ropes;
  if (!R || !R.ON || !L || !L.length || tickNo % R.EVERY) return;
  for (const q of L) {
    if (TNOW < (ropeAt.get(q.n) || 0)) continue;
    for (const r of roster) {
      const pos = r.pos; if (!r.alive || !pos || Math.abs(pos.x - q.x) > R.R || Math.abs(pos.y - q.y) > R.R || pos.z > q.z1 || pos.z + 92 < q.z0) continue;
      let v = null; try { v = r.pawn.GetAbsVelocity(); } catch (e) {}
      if (!v || Math.hypot(v.x, v.y) < R.MIN) continue;
      const a = q.yaw * Math.PI / 180; ropeAt.set(q.n, TNOW + R.COOL); stats.ropes = (stats.ropes || 0) + 1;
      fire(q.n, "SetAnimationNotLooping", v.x * Math.cos(a) + v.y * Math.sin(a) >= 0 ? "push_a" : "push_b"); break;
    }
  }
}
