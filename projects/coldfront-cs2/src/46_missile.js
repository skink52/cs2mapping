// ------------------------------------------------------------------ 46_missile: lock-on, homing and flares (plan section 5.7, g2)
// The law is monsoon's steerMissile (30_heli.js, 57bb96aa): turn toward a led point, limited in degrees a second and in side pull. Here the
// target flies a known circle, so the lead is gsPose() of the time the missile needs. A beaten missile cannot hit any more.
// p.ms = { state, frac, pip, t, badAt, at, clip }: only while a tube with a missile is in his hands
const MS_OFF = { state: "off", frac: 0, pip: null };
const msWarn = { lock: 0, fly: 0, lockUntil: 0 };
function msLock(p) { return p.ms || MS_OFF; }
function msDrop(p) { p.ms = null; }
const msFor = (team) => (gsNow && gsNow.team !== team ? gsNow : null);
// may one more fly at it: room in the air, and the gunship's own limit of hits for one sortie
const msHurts = () => typeof gsMissileOk !== "function" || gsMissileOk();
const msOpen = () => pjCount("missile") < PJ.cap.missile && msHurts();
// the man at its guns, if any: the gunship may be a vehicle with seats or a plain record with `by`
function msGunner() { const v = gsNow, s = v && (v.seats && v.seats[0] ? v.seats[0].slot : v.by); return s >= 0 ? players.get(s) : undefined; }
// 0 nothing | 1 somebody is locking | 2 a missile is on its way: for the gunner's card
function msThreat() { return PJ.list.some((q) => q.kind === "missile" && !q.noAir && !q.cosmetic) ? 2 : TNOW < msWarn.lockUntil ? 1 : 0; }

// a man with a missile tube, every 4th tick: is it in the cone, near enough, in sight, and for how long
function msFoot(p, pawn, r) {
  const C = CONFIG.MISSILE; if (((TICK + p.slot) % C.SIGHT_EVERY) !== 0) return;
  const h = p.held, v = msHurts() ? msFor(p.team) : null, M = p.ms || (p.ms = { state: "off", frac: 0, pip: null, t: 0, badAt: 0, at: TNOW, see: false });
  const dt = Math.min(0.2, TNOW - M.at), was = M.state; M.at = TNOW;
  if (!v) { M.state = "off"; M.t = 0; M.frac = 0; M.pip = null; M.see = false; if (was === "lock" && !h.fixed) laClip(p, pawn, 0); if (p.hudp.sightOn) drawSight(p, null); return; }
  const e = eyeOf(pawn), eye = v3(r.pos.x, r.pos.y, r.pos.z + 62), at = gsPose(TNOW).pos, d = vsub(at, eye), n = vlen(d) || 1, near = n <= C.RANGE && n >= C.MIN && vdot(d, dirOf(e)) / n >= MS_COS;
  if (near && ((TICK + p.slot) % C.EVERY) < C.SIGHT_EVERY) { const tr = glTrace("ai", { start: eye, end: at, ignoreEntity: ignoreFor(eye, at), ignorePlayers: true }); if (tr) M.see = !tr.didHit || tr.fraction > 0.97; } else if (!near) M.see = false;
  if (near && M.see) { M.badAt = 0; M.t = Math.min(C.LOCK, M.t + dt); M.state = M.t >= C.LOCK - 1e-6 ? "lock" : "seek"; }
  else if (M.state !== "off") { if (!M.badAt) M.badAt = TNOW; if (TNOW - M.badAt >= C.LOSE) { M.state = "off"; M.t = 0; } }
  M.frac = M.t / C.LOCK; M.pip = at;
  if (M.state !== was && !h.fixed && (M.state === "lock" || was === "lock")) laClip(p, pawn, M.state === "lock" ? 1 : 0);
  if (M.state === "lock" && was !== "lock") bump("locks");
  if (M.state !== "off") {
    if (TNOW >= (M.beep || 0)) { M.beep = TNOW + (M.state === "lock" ? 0.25 : 0.5); sndTo(p, "lock"); }
    msWarn.lockUntil = TNOW + 0.6;
    const g = msGunner(); if (g && TNOW >= msWarn.lock) { msWarn.lock = TNOW + 0.5; sndTo(g, "lock"); }
  }
  drawSight(p, { cam: { pos: eye, ang: e, focal: CONFIG.HUD.SIGHT.FOCAL }, xhair: "tube", lock: M, pips: {} });
}
const MS_COS = Math.cos(CONFIG.MISSILE.CONE * D2R);

// the direction cur turned toward want by at most maxDeg
function msTurn(cur, want, maxDeg) {
  const c = clampN(vdot(cur, want), -1, 1), a = Math.acos(c) * R2D; if (a <= maxDeg || a < 1e-4) return want;
  const side = vsub(want, vscale(cur, c)), l = vlen(side), s = l > 1e-6 ? vscale(side, 1 / l) : Math.abs(cur.z) < 0.9 ? vnorm(v3(-cur.y, cur.x, 0)) : v3(1, 0, 0), k = maxDeg * D2R;      // straight behind: any side will do
  return vnorm(vadd(vscale(cur, Math.cos(k)), s, Math.sin(k)));
}
// called by pjTick before the step: turns pj.vel, says when it bursts (pj.burst) or is near enough to go off (pj.prox)
function msSteer(pj, dt) {
  const C = CONFIG.MISSILE, F = pj.flare ? null : gsFlares(), sp = vlen(pj.vel) || 1, cur = vscale(pj.vel, 1 / sp), v = msFor(pj.team);
  if (F && F.active && v) { pj.noAir = true; pj.flare = { pos: F.pos, until: TNOW + C.FLARE.SECS }; bump("missilesBeaten"); }
  if (pj.flare) {
    const L = gsFlares(); if (L && L.active) pj.flare.pos = L.pos;
    const d = vsub(pj.flare.pos, pj.pos), n = vlen(d);
    if (n < Math.max(C.FLARE.R, sp * dt) || TNOW >= pj.flare.until) { pj.burst = true; return; }
    pj.vel = vscale(msTurn(cur, vscale(d, 1 / n), C.FLARE.TURN * dt), sp);
    return;
  }
  if (!v) return;                                // shot down or gone meanwhile: straight on until it ends
  const at = gsPose(TNOW).pos, n = dist3(at, pj.pos), rel = vsub(at, pj.pos);
  const mean = Math.min(C.VMAX, sp + C.ACC * 0.5 * Math.min(n / C.VMAX, (C.VMAX - sp) / C.ACC)), to = gsPose(TNOW + C.LEAD * n / mean).pos;
  pj.vel = vscale(msTurn(cur, vnorm(vsub(to, pj.pos)), Math.min(C.TURN, C.LAT / sp * R2D) * dt), sp);
  // passes by within PROX in this step: counts as a hit of the body
  const k = clampN(vdot(rel, pj.vel) / (sp * sp), 0, dt), miss = vlen(vsub(rel, vscale(pj.vel, k)));
  if (miss < C.PROX) pj.prox = { kind: "gunship", key: "body", pos: vadd(pj.pos, pj.vel, k), normal: vscale(pj.dir, -1) };
  if (TNOW >= msWarn.fly) { msWarn.fly = TNOW + C.WARN; const g = msGunner(); if (g) edgeArcAt(g, pj.pos, "missile", C.WARN + 0.2); }
}
PJ.kind.missile = {
  move: "homing", v0: CONFIG.MISSILE.V, acc: CONFIG.MISSILE.ACC, motor: CONFIG.MISSILE.MOTOR, vmax: CONFIG.MISSILE.VMAX, life: CONFIG.MISSILE.LIFE, r: 2, ents: "cf_missile_", trail: true,
  onHit(pj, h) {
    if (h.kind === "gunship") { bump("missileHits"); gsDamage(CONFIG.MISSILE.DAMAGE, pj.by, "missile"); boomAt("armour", h.pos, h.normal); return; }
    PJ.kind.rocket.onHit(pj, h);                 // a wall, a man, a tank: the warhead is the rocket's
  },
  onEnd(pj, hit) { if (!hit) { boomAt("armour", pj.pos, vscale(pj.dir, -1)); bump("missilesLost"); } },
};
mod({ name: "missile", order: 16, reset() { msWarn.lock = msWarn.fly = msWarn.lockUntil = 0; }, leave(p) { msDrop(p); } });
