// ------------------------------------------------------------------ 50_mounted: the two neutral anti-air guns (DECISIONS, plan section 5.7)
// The first man on a gun has it; a bot gives it up to a human. The rounds fly 5,000 u/s against gsPose(t + d), worked out at the trigger;
// every 3rd round is also traced: against men, with the damage of three, and for a roof or wall that takes this round and the next two.
// The camera sits in the view's own frame at the model's sight (behind and above the breech), so the sight's marks and the picture agree at 85 deg too.
/** @type {any[]} */
const mounts = [];
const AA_KINDS = ["zu23", "rh202"];
function loadMounts() {
  mounts.length = 0;
  (LAYOUT.aa || []).forEach((a, i) => {
    const M = LAYOUT.models && LAYOUT.models[a.kind === "zu23" ? "aa_e" : "aa_w"] || {}, A = CONFIG.AA, pos = arr3(a.at), n = i + 1;
    const m = { id: a.id || "aa" + n, n, kind: AA_KINDS.includes(a.kind) ? a.kind : "zu23", pos, yaw0: a.yaw || 0, slot: -1, since: 0, yaw: a.yaw || 0, pitch: -10, sentYaw: 999, sentPitch: 999, standYaw: a.yaw || 0,
      st: gunFresh(), pivot: v3(pos.x, pos.y, pos.z + (M.trunnion ? M.trunnion[2] : A.PIVOT)), muzzle: M.muzzle ? M.muzzle[0] : A.MUZZLE, twin: M.muzzles ? M.muzzles.map((q) => q[1]) : [0], sight: M.sight || [-A.CAM_BACK, 0, A.CAM_UP], stand: M.seat ? Math.max(30, Math.hypot(M.seat[0], M.seat[1])) : A.STAND,
      base: ent("cf_aa_" + n + "_base"), mount: ent("cf_aa_" + n + "_mount"), guns: ent("cf_aa_" + n + "_guns"), blocked: false, ai: { off: null } };
    mounts.push(m); mountTurn(m, true);
    prAdd({ id: "aa" + n, kind: "aa", pos, r: m.stand + A.USE_R, prio: 70, solid: 90, can: (p) => (mountFree(m, p) ? "AA GUN" : ""), use: (p, pawn) => mountTake(p, pawn, m) });
  });
}
function mountStand(m) { const a = m.standYaw * D2R; return v3(m.pos.x - Math.cos(a) * m.stand, m.pos.y - Math.sin(a) * m.stand, m.pos.z); }
// behind the gun, or the next place round it where nobody stands (gotcha g-500a05)
function mountRoom(m, slot) { for (const d of [0, 45, -45, 90, -90, 135, -135, 180]) { m.standYaw = wrap180(m.yaw + d); const q = mountStand(m); if (!takenAt(q.x, q.y, q.z, slot)) return; } }
function mountFree(m, p) { if (m.slot < 0) return true; const q = players.get(m.slot); return !p.bot && !!q && q.bot; }
function mountTake(p, pawn, m) {
  if (!mountFree(m, p) || p.seat) return false;
  if (m.slot >= 0) { const q = players.get(m.slot); if (q) mountLeave(q, pawnOf(q.slot), "yield"); }
  if (p.held) laDrop(p, pawn, "seat");
  holdStop(p); p.pt = null; p.ptText = "";
  m.slot = p.slot; m.since = TNOW; mountRoom(m, p.slot); p.seat = { mount: m }; stow(p, pawn);
  try {
    pawn.SetMoveType(CSMoveType.NONE); pawn.Teleport({ position: mountStand(m), angles: { pitch: 0, yaw: m.yaw, roll: 0 }, velocity: v3(0, 0, 0) }); pawn.SetEyeAngles({ pitch: m.pitch, yaw: m.yaw, roll: 0 });
    const cam = p.bot ? undefined : pawn.GetCustomCamera(), e = m.base || m.mount;
    if (cam && e) { cam.SetFollowConfig({ followEntity: e, followOffset: v3(0, 0, m.pivot.z - m.pos.z), cameraOffset: arr3(m.sight), clipCameraOffset: false }); cam.SetMode(CustomCameraMode.FOLLOW_POSITION); p.cam = cam; }
  } catch (e) { logErr("gun seat", e); }
  bump("mountUses");
  return true;
}
function mountLeave(p, pawn, why) {
  const S = p.seat; if (!S || !S.mount) return;
  const m = S.mount; p.seat = null; inEat(p); if (m.slot === p.slot) m.slot = -1;
  camStop(p, pawn); drawSight(p, null);
  if (isAlive(pawn) && why !== "deploy" && why !== "round") { try { const at = mountStand(m); if (takenAt(at.x, at.y, at.z, p.slot)) mountRoom(m, p.slot); pawn.SetMoveType(CSMoveType.WALK); pawn.Teleport({ position: vadd(mountStand(m), v3(0, 0, 1), 2), velocity: v3(0, 0, 0) }); } catch (e) {} unstow(p, pawn); }
  else { p.stowed = null; if (pawn) { try { pawn.SetMoveType(CSMoveType.WALK); } catch (e) {} } }
}
function mountTurn(m, snap) {
  if (!snap && Math.abs(wrap180(m.yaw - m.sentYaw)) < 0.2 && Math.abs(m.pitch - m.sentPitch) < 0.2) return;
  const turned = snap || Math.abs(wrap180(m.yaw - m.sentYaw)) >= 0.2;
  m.sentYaw = m.yaw; m.sentPitch = m.pitch;
  try {
    if (m.mount && turned) m.mount.Move({ angles: { pitch: 0, yaw: m.yaw, roll: 0 } });
    if (m.guns) m.guns.Move({ angles: { pitch: m.pitch, yaw: m.yaw, roll: 0 } });
  } catch (e) {}
}
// where the gunship will be when a round fired from pos now gets there; null when there is none in range
function aaLead(pos) {
  const v = gsNow; if (!v) return null;
  let d = 0, at = gsPose(TNOW).pos;
  for (let k = 0; k < 4; k++) { d = dist3(pos, at) / CONFIG.AA.V; at = gsPose(TNOW + d).pos; }
  return d * CONFIG.AA.V > CONFIG.AA.RANGE ? null : { at, d };
}
PJ.kind.aa = {
  move: "line", v0: CONFIG.AA.V, life: CONFIG.AA.RANGE / CONFIG.AA.V, men: false, veh: false,
  solve(pj) {
    const L = aaLead(pj.pos); if (!L || !gsNow || gsNow.team === pj.team) return null;
    const A = CONFIG.AA, d0 = Math.max(0, L.d - A.WINDOW), d1 = L.d + A.WINDOW;
    return { at: TNOW + L.d, hit: gsHit(vadd(pj.pos, pj.dir, A.V * d0), vadd(pj.pos, pj.dir, A.V * d1), TNOW + d0, TNOW + d1) };
  },
  onHit(pj) { bump("aaHits"); gsDamage(CONFIG.AA.HIT_AIR, pj.by, "aa"); },
};
function mountFire(m, p, pawn) {
  const A = CONFIG.AA, d0 = dirOf({ pitch: m.pitch, yaw: m.yaw, roll: 0 }), dir = spreadDir(d0, A.SPREAD), pos = vadd(m.pivot, d0, m.muzzle);
  bump("aaRounds"); p.safe.until = -1; p.fightAt = TNOW;
  const enemy = gsNow && gsNow.team !== p.team ? gsNow : null; let len = A.RANGE * 0.6;
  if (m.st.shots % A.TRACE_EVERY === 1) {
    const L = enemy ? aaLead(pos) : null, far = L ? L.d * A.V : 0, range = Math.max(A.MAN_RANGE, far);
    const d = hitscan({ pos, dir, range, by: p.slot, team: p.team, dmg: A.HIT_MAN * A.TRACE_EVERY, src: "aa", ignore: pawn, veh: 0, air: 0 });
    m.blocked = !!L && d < far - 300; if (d < range) len = Math.min(len, d); if (m.blocked) bump("aaBlocked");
  }
  if (enemy && !m.blocked) pjFire({ kind: "aa", pos, dir, by: p.slot, team: p.team });
  // the round itself flies from between the two barrels, flash and tracer come out of one and the other in turn
  if (m.st.shots % 2 === 0) { const a = { pitch: m.pitch, yaw: m.yaw, roll: 0 }, at = vadd(pos, angleBasis(a).l, m.twin[(m.st.shots >> 1) % m.twin.length]); fxMuzzle(at, a); tracer(at, dir, len, CONFIG.TRACER_AA); }
  if (m.st.shots % 3 === 1) sndAt("aafire", pos);
}
function mountAim(m, yaw, pitch, dt) {
  const A = CONFIG.AA, step = A.TURN * dt, arc = Math.min(A.ARC, 180);
  const wy = arc >= 180 ? yaw : m.yaw0 + clampN(wrap180(yaw - m.yaw0), -arc, arc);
  m.yaw = wrap180(m.yaw + clampN(wrap180(wy - m.yaw), -step, step)); m.pitch += clampN(clampN(wrap180(pitch), -A.UP, A.DOWN) - m.pitch, -step, step);
}
// aims where the round will meet it, with an error that wanders: some bursts go wide, some sit
function mountBot(m, I, B, a, slot, dt) {
  if (!I.t0) { I.t0 = TNOW + B.REACT; I.y = I.ty = gauss() * B.ERR; I.p = I.tp = gauss() * B.ERR; }
  if ((TICK + slot) % B.DRIFT === 0) { I.ty = gauss() * B.ERR / Math.max(0.3, Math.cos(a.pitch * D2R)); I.tp = gauss() * B.ERR; }
  const k = 2 * dt; I.y += (I.ty - I.y) * k; I.p += (I.tp - I.p) * k;
  mountAim(m, a.yaw + I.y, a.pitch + I.p, dt);
  const el = TNOW - I.t0; return el >= 0 && el % (B.BURST + B.PAUSE) < B.BURST && Math.abs(wrap180(a.yaw + I.y - m.yaw)) < 3 && m.st.heat < 0.9;
}
function tickMounts(dt) {
  for (const m of mounts) {
    if (m.slot < 0) { if (m.st.heat > 0) gunTick(m.st, CONFIG.AA, false, dt); continue; }
    const p = players.get(m.slot), r = rosterAt[m.slot];
    if (!p || !p.seat || p.seat.mount !== m || !r || !r.alive || !r.pawn) { m.slot = -1; continue; }
    let firing = false;
    if (p.bot) {
      const L = aaLead(m.pivot), B = CONFIG.AA.BOT, I = m.ai; if (L && gsNow && gsNow.team !== p.team) firing = mountBot(m, I, B, angOf(vnorm(vsub(L.at, m.pivot))), p.slot, dt); else I.t0 = 0;
    } else {
      const e = eyeOf(r.pawn); if (inPressed(p, IN.USE) && TNOW - m.since > 0.3) { mountLeave(p, r.pawn, "key"); continue; }
      mountAim(m, e.yaw, e.pitch, dt); afkLook(p, e); firing = inHeld(p, IN.ATTACK);
      if (((TICK + p.slot) % CONFIG.AA.SIGHT_EVERY) === 0) {
        const L = aaLead(m.pivot), A = CONFIG.AA, B = angleBasis({ pitch: e.pitch, yaw: e.yaw, roll: 0 }), out = wrap180(e.pitch) > A.DOWN + 1 || wrap180(e.pitch) < -A.UP - 1;
        drawSight(p, { cam: { pos: local(m.pivot, B, m.sight), ang: e, focal: CONFIG.HUD.SIGHT.FOCAL }, xhair: m.st.locked ? "hot" : out ? "limit" : "show", heat: m.st.heat, pips: { gun: vadd(m.pivot, dirOf({ pitch: m.pitch, yaw: m.yaw, roll: 0 }), 3000), lead: L && gsNow && gsNow.team !== p.team ? L.at : null } });
      }
    }
    mountTurn(m, false);
    if (Math.abs(wrap180(m.yaw - m.standYaw)) > 25) { const was = m.standYaw; m.standYaw = m.yaw; const at = mountStand(m); if (takenAt(at.x, at.y, at.z, p.slot)) m.standYaw = was; else { try { r.pawn.Teleport({ position: at, velocity: v3(0, 0, 0) }); } catch (e) {} r.pos = at; } }
    if (gunTick(m.st, CONFIG.AA, firing, dt)) mountFire(m, p, r.pawn);
  }
}
mod({
  name: "mounted", order: 30, load: loadMounts, shoot: tickMounts,
  reset() { for (const m of mounts) { const p = m.slot >= 0 ? players.get(m.slot) : undefined; if (p) mountLeave(p, pawnOf(p.slot), "round"); m.slot = -1; m.st = gunFresh(); m.blocked = false; } },
  leave(p, pawn, why) { mountLeave(p, pawn, why); },
  // bots man the guns only while an enemy gunship is up
  aiRoles(team) {
    if (!gsNow || gsNow.team === team) return [];
    return mounts.map((m) => ({ key: "aa" + m.n, need: m.slot < 0 || (players.get(m.slot) || {}).aiRole === "aa" + m.n ? 1 : 0, near: m.pos, take: (p, pawn) => mountTake(p, pawn, m), release: (p) => mountLeave(p, pawnOf(p.slot), "key") }));
  },
  counts() { return { guns: mounts.filter((m) => m.slot >= 0).length }; },
});
