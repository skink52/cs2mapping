// ------------------------------------------------------------------ 33_chute: parachutes for a helicopter's gunner and passengers (CONFIG.CHUTE, 09_cfg_chute.js)
// The way out of the seat stays leaveHeli (30_heli): door on the ground, fast-rope low and slow, and higher or faster than that a rider or a gunner
// calls chuteStart instead of falling. Pilots cannot leave in the air (CHUTE.PILOT). While he hangs there his whole tick is tickChute
// (90_main thinkPlayer): one velocity a tick (as the fast-rope: cs_script has no gravity for one player), one Move of the canopy, and every EVERY
// ticks the look ahead. With nobody in the air the script pays one look at an empty list a tick (tickChutes).
// p.chute = { at, z0, gz, open, openAt, k, ent, yaw, px, py, z, zAt, s, pos }: jumped at, height at the jump and of the ground there, pool slot k and its prop, the
// push of wind and neighbours (px, py), the last height he sank through, the size sent, where he was. It ends (chuteEnd) on the ground, in the water,
// on a ledge he does not leave, with his death, a disconnect, a side change, a deploy (dropSeats / unseat) and at a round's end (chuteClear).
const chuteMen = new Set();      // the players with p.chute
const chuteShut = [];            // canopies folding up: { ent, k, at, pos, yaw }
const chuteUsed = [];            // pool slot k -> true

// would leaving seat idx now, for this reason, be a jump with the parachute? (also exitSpot's question: how far he drifts)
function chuteFor(h, idx, why) {
  const C = CONFIG.CHUTE, H = CONFIG.HELI, s = h.seats[idx];
  if (!C || !C.ON || !s || (s.kind === "gunner" && !C.GUNNER) || (s.kind === "pilot" && !C.PILOT) || (why !== "use" && why !== "")) return false;      // (a role change, a deploy, a crash, his death: no jump)
  if (h.landed || h.state === "dead" || h.alt < C.MIN_ALT) return false;
  return !(h.alt < H.ROPE_ALT && h.speed < H.ROPE_SPEED && h.state !== "crashing");
}
// how long the airframe's speed still carries him, in seconds of that speed (the free fall and the canopy taking it away)
function chuteDrift() { return CONFIG.CHUTE.OPEN_MAX + CONFIG.CHUTE.TAU; }
// leaveHeli's last branch: out of the door with the airframe's own speed. False: no parachute for him or not here
function chuteStart(p, pawn, h, idx, sp, why) {
  if (!chuteFor(h, idx, why)) return false;
  // two men off opposite seats in one tick: the second a step further out (as at the fast-rope)
  if (manAt(menNear(p.slot, sp, 80), sp.x, sp.y, sp.z, 32)) { const d = Math.hypot(sp.x - h.pos.x, sp.y - h.pos.y) || 1; sp.x += (sp.x - h.pos.x) / d * 24; sp.y += (sp.y - h.pos.y) / d * 24; }
  chuteJump(p, pawn, h, underHull(h, sp));
  return true;
}
// into the air at `at`, clear of the hull, with the airframe's own speed; the canopy opens by itself (31_hull.js: also for a man found inside the hull).
// Out of one that is going down he also jumps to the side (OUT.PUSH): it falls faster than a canopy sinks and would come down on him
function chuteJump(p, pawn, h, at) {
  const sp = at, z = at.z, vel = v3(h.vel.x, h.vel.y, h.vel.z);
  if (h.state === "crashing" || (p.outH && p.outH.tries)) { const d = Math.hypot(sp.x - h.pos.x, sp.y - h.pos.y), a = d > 5 ? Math.atan2(sp.y - h.pos.y, sp.x - h.pos.x) : p.slot; vel.x += Math.cos(a) * CONFIG.HELI.OUT.PUSH; vel.y += Math.sin(a) * CONFIG.HELI.OUT.PUSH; }
  putAt(p, v3(sp.x, sp.y, sp.z));
  pawn.Teleport({ position: v3(sp.x, sp.y, z), velocity: vel });
  p.chute = { at: TNOW, z0: z, gz: h.pos.z - h.alt, open: false, openAt: 0, k: 0, ent: undefined, yaw: h.yaw, px: 0, py: 0, z, zAt: TNOW, s: 0, pos: v3(sp.x, sp.y, z) };
  chuteMen.add(p); p.noFallUntil = TNOW + CONFIG.CHUTE.SAFE;
  stats.jumps++; stats.chutes = (stats.chutes || 0) + 1;
  toast(p, "PARACHUTE", 1.5);
}
function chuteOpen(p, S) {
  const C = CONFIG.CHUTE;
  S.open = true; S.openAt = TNOW; S.z = S.pos.z; S.zAt = TNOW;
  let k = 0;
  for (let i = 1; i <= C.POOL; i++) if (!chuteUsed[i]) { k = i; break; }
  if (!k && chuteShut.length) k = chuteFold(0);                      // every canopy is out: the one that is folding up longest
  if (!k) { stats.chuteNoProp = (stats.chuteNoProp || 0) + 1; return; }
  const e = ent("mv_chute_" + k); if (!e) { stats.chuteNoProp = (stats.chuteNoProp || 0) + 1; return; }
  chuteUsed[k] = true; S.k = k; S.ent = e; S.s = C.S0;
  try { e.SetModelScale(C.S0); e.Teleport({ position: v3(S.pos.x, S.pos.y, S.pos.z + C.UP), angles: { pitch: 0, yaw: S.yaw, roll: 0 } }); } catch (err) {}
  const n = ent("mv_chute_snd_" + k);                               // optional: the crack of the canopy filling
  if (n) { try { n.Teleport({ position: v3(S.pos.x, S.pos.y, S.pos.z + 200) }); } catch (err) {} fire("mv_chute_snd_" + k, "StartSound"); }
}
// a man in the air under his parachute: his whole tick
function tickChute(p, pawn, pos, dt, held) {
  const C = CONFIG.CHUTE, S = p.chute;
  let v, on; try { on = pawn.GetGroundEntity(); v = pawn.GetAbsVelocity(); } catch (e) {}
  if (!finiteV(v) || !finiteV(pos)) { chuteEnd(p, false); return; }
  S.pos = pos;
  // down: on the ground, a roof, a rock or a helicopter; in the river (cs_script cannot ask for water: the map's water level)
  if ((on && TNOW - S.at > 0.1) || pos.z <= WATER_Z + 6) { stats[on ? "chuteLand" : "chuteWater"] = (stats[on ? "chuteLand" : "chuteWater"] || 0) + 1; chuteEnd(p, true); p.noFallUntil = TNOW + 1; return; }
  p.noFallUntil = TNOW + C.SAFE;
  if (!S.open) {
    const t = TNOW - S.at;
    if (t < C.OPEN_MIN || (t < C.OPEN_MAX && S.z0 - pos.z < C.OPEN_DROP && pos.z - S.gz > C.OPEN_LOW)) return;
    chuteOpen(p, S);
  }
  // steering: W A S D in the direction he looks
  const f = ((held & CSInputs.FORWARD) ? 1 : 0) - ((held & CSInputs.BACK) ? 1 : 0), s = ((held & CSInputs.RIGHT) ? 1 : 0) - ((held & CSInputs.LEFT) ? 1 : 0);
  let tx = 0, ty = 0;
  if (f || s) { const a = eyeOf(pawn).yaw * D2R, c = Math.cos(a), n = Math.sin(a), l = C.STEER / Math.hypot(f, s); tx = (c * f + n * s) * l; ty = (n * f - c * s) * l; }
  if ((tickNo + p.slot) % C.EVERY === 0) {
    chutePush(p, S, pos, v);
    if (S.z - pos.z > 6 || v.z > 5) { S.z = pos.z; S.zAt = TNOW; }
    else if (TNOW - S.zAt > C.STUCK) { stats.chuteStuck = (stats.chuteStuck || 0) + 1; chuteEnd(p, true); return; }      // hung up on something that is no ground
  }
  if (S.edge) { tx = S.px; ty = S.py; } else { tx += S.px; ty += S.py; }
  const k = 1 - Math.exp(-dt / C.TAU), vx = v.x + (tx - v.x) * k, vy = v.y + (ty - v.y) * k;
  const vz = v.z >= -C.FALL ? v.z : Math.min(-C.FALL, v.z + C.BRAKE * dt);
  try { pawn.Teleport({ velocity: v3(vx, vy, vz) }); } catch (e) {}
  const e = S.ent; if (!e) return;
  try {
    const g = Math.min(1, (TNOW - S.openAt) / C.GROW), size = C.S0 + (1 - C.S0) * (g < 1 ? 1 - (1 - g) * (1 - g) * (1 - g) : 1);
    if (S.s !== 1 && (size - S.s > 0.04 || g >= 1)) { S.s = g >= 1 ? 1 : size; e.SetModelScale(S.s); }
    // it leans the way it glides, and swings a little
    const c = Math.cos(S.yaw * D2R), n = Math.sin(S.yaw * D2R), L = C.LEAN / C.STEER, w = TNOW - S.openAt;
    e.Move({ position: v3(pos.x, pos.y, pos.z + C.UP), angles: { pitch: clampN((vx * c + vy * n) * L, -14, 14) + 2 * Math.sin(w * 1.7), yaw: S.yaw, roll: clampN((vx * n - vy * c) * L, -14, 14) + 2 * Math.sin(w * 1.3 + 1) } });
  } catch (err) {}
}
// what pushes him: the wind at the edge of the area on foot (then alone, stronger than his steering), else the canopies beside him
function chutePush(p, S, pos, v) {
  const C = CONFIG.CHUTE, R = CONFIG.RING, qx = pos.x + v.x * C.LOOK, qy = pos.y + v.y * C.LOOK;
  S.px = 0; S.py = 0; S.edge = false;
  if (footOut(qx, qy) > -C.EDGE || footOut(pos.x, pos.y) > -C.EDGE || ringOut(qx, qy) > R.OUT_M - 200) {
    const l = Math.hypot(pos.x, pos.y) || 1; S.px = -pos.x / l * C.STEER; S.py = -pos.y / l * C.STEER; S.edge = true; return;
  }
  if (chuteMen.size < 2) return;
  for (const q of chuteMen) {
    if (q === p || !q.chute) continue;
    const o = q.chute.pos, dx = pos.x - o.x, dy = pos.y - o.y, d = Math.hypot(dx, dy);
    if (d >= C.SEP || Math.abs(pos.z - o.z) > C.SEP_Z) continue;
    const a = d > 1 ? Math.atan2(dy, dx) : p.slot;                   // (one exactly over the other: each his own way)
    S.px += Math.cos(a) * C.SEP_V; S.py += Math.sin(a) * C.SEP_V;
  }
}
// the canopy lets go of him. fold: it falls in on itself where it is (SHUT s); else it is gone at once
function chuteEnd(p, fold) {
  const S = p.chute; if (!S) return;
  p.chute = null; chuteMen.delete(p);
  if (!S.ent) return;
  chuteShut.push({ ent: S.ent, k: S.k, at: fold ? TNOW : -99, pos: v3(S.pos.x, S.pos.y, S.pos.z), yaw: S.yaw, s: S.s });
  if (!fold) chuteFold(chuteShut.length - 1);
}
// canopy i of the folding ones to its park spot; returns its pool slot, free again
function chuteFold(i) {
  const q = chuteShut.splice(i, 1)[0];
  chuteUsed[q.k] = false; parkEnt(q.ent, 110 + q.k);
  return q.k;
}
// every tick (90_main think): the folding canopies; nothing to do with none
function tickChutes() {
  if (!chuteShut.length) return;
  const C = CONFIG.CHUTE;
  for (let i = chuteShut.length - 1; i >= 0; i--) {
    const q = chuteShut[i], t = (TNOW - q.at) / C.SHUT;
    if (!(t >= 0 && t < 1)) { chuteFold(i); continue; }
    try {
      if (tickNo % 4 === 0) q.ent.SetModelScale(q.s * (1 - 0.6 * t));
      q.ent.Move({ position: v3(q.pos.x, q.pos.y, q.pos.z + C.UP * (1 - t)), angles: { pitch: 80 * t * t, yaw: q.yaw, roll: 0 } });
    } catch (e) {}
  }
}
// a round's end, a script reload (clearWorld). park: the props are still the same entities
function chuteClear(park) {
  for (const p of [...chuteMen]) { const S = p.chute; p.chute = null; if (S && S.ent && park) parkEnt(S.ent, 110 + S.k); }
  if (park) for (const q of chuteShut) parkEnt(q.ent, 110 + q.k);
  chuteMen.clear(); chuteShut.length = 0; chuteUsed.length = 0;
}
