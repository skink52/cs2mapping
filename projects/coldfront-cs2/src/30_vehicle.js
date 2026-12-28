// ------------------------------------------------------------------ 30_vehicle: what a tank and a gunship share (plan section 5.4)
// Seats, cameras, exits, damage, wreck and respawn, box hits. The movement of a hull is its kind's own drive() and apply().
// Written by base from the plan's signatures; from here on the tank part owns this file. No engine call in the box maths.
/** @typedef {{ key: string, slot: number, since: number, exposed: boolean, cam: any, body: (v: any) => { pos: V, ang: A } }} Seat */
/** @type {{ [kind: string]: any }} */
const VK = {};
/** @type {any[]} */
const vehs = [];
/** @type {{ p: any, pawn: any, v: any, i: number, why: string, pts: V[], k: number }[]} */
const vehExits = [];
/** @type {{ p: any, tries: number }[]} */
const camOff = [];                               // seat cameras still to be switched off (retried once)
const FLOOR_UNDER = 40;                          // hidden men ride this far under the hull's floor

// kind: { kind, make(team, n) -> Veh | null, count, canEnter, onEnter, onLeave, boxes, exits, onDeath, onRespawn, home(v) -> { pos, ang },
//         clear(v, home) -> may it stand there now (optional), spared(v) -> takes no damage now (optional),
//         reach (u round the pose that holds every box), face(hit, box, dir) -> plate (optional), leaveKey: false when the kind reads USE itself, pay: { event, assist } }
function vehKind(def) { VK[def.kind] = def; }
function vehNew(kind, id, team, hp, seats) {
  return { id, kind, team, state: "none", pose: { pos: v3(0, 0, -99999), ang: { pitch: 0, yaw: 0, roll: 0 }, B: angleBasis({ pitch: 0, yaw: 0, roll: 0 }) }, vel: v3(0, 0, 0), w: 0,
    hp, hpMax: hp, hitAt: -99, hitFrom: null, dmgBy: new Map(), last: { slot: -1, src: "", at: -99 }, crewedAt: -99,
    seats: seats.map((s) => Object.assign({ slot: -1, since: 0, exposed: false }, s)), timers: { spawnAt: 0, wreckAt: 0 }, ent: {}, data: null, boxAt: -1, box: [] };
}
function vehLoad() {
  vehs.length = 0; vehExits.length = 0; camOff.length = 0;
  for (const k of Object.values(VK)) for (const team of TEAMS) for (let n = 1; n <= (k.count || 1); n++) { const v = k.make(team, n); if (v) vehs.push(v); }
}
const vehAlive = (v) => v.state === "ready" || v.state === "live";
const vehDef = (v) => VK[v.kind];
function vehCrew(v) { const q = v.seats; let n = 0; for (let i = 0; i < q.length; i++) if (q[i].slot >= 0) n++; return n; }

// ------------------------------------------------------------------ boxes: no engine calls
// the segment p0 -> p1 against one oriented box, made thicker by pad. t = 0 when it starts inside. axis 0 front/back, 1 side, 2 top
function vehSegBox(p0, p1, b, pad) {
  const q = pad || 0, a = toLocal(b.o, b.B, p0), c = toLocal(b.o, b.B, p1);
  let t0 = 0, t1 = 1, axis = -1, sign = 0;
  for (let k = 0; k < 3; k++) {
    const h = b.h[k] + q, d = c[k] - a[k];
    if (Math.abs(d) < 1e-9) { if (Math.abs(a[k]) > h) return null; continue; }
    let u = (-h - a[k]) / d, w = (h - a[k]) / d, s = -1;
    if (u > w) { const x = u; u = w; w = x; s = 1; }
    if (u > t0) { t0 = u; axis = k; sign = s; }
    if (w < t1) t1 = w;
    if (t0 > t1) return null;
  }
  if (axis < 0) {                                // started inside: the nearest plate
    let m = 1e9; for (let k = 0; k < 3; k++) { const g = b.h[k] + q - Math.abs(a[k]); if (g < m) { m = g; axis = k; sign = a[k] < 0 ? -1 : 1; } }
  }
  return { t: t0, axis, sign };
}
function vehBoxes(v) { if (v.boxAt !== TICK) { v.boxAt = TICK; v.box = vehDef(v).boxes(v) || []; } return v.box; }
// the nearest box on the way, over live vehicles and wrecks. o = { team: only vehicles of this side (0 = all), skip: a vehicle, r: thickness }
function vehHit(p0, p1, o) {
  let best = null, bt = 2;
  for (let i = 0; i < vehs.length; i++) {
    const v = vehs[i]; if (v.state === "none" || v.state === "dying" || v === o.skip || (o.team && v.team !== o.team)) continue;
    const R = (vehDef(v).reach || 260) + (o.r || 0), c = v.pose.pos;
    if (Math.min(p0.x, p1.x) > c.x + R || Math.max(p0.x, p1.x) < c.x - R || Math.min(p0.y, p1.y) > c.y + R || Math.max(p0.y, p1.y) < c.y - R ||
        Math.min(p0.z, p1.z) > c.z + R || Math.max(p0.z, p1.z) < c.z - R) continue;
    const L = vehBoxes(v); for (let j = 0; j < L.length; j++) { const b = L[j], h = vehSegBox(p0, p1, b, o.r || 0); if (h && h.t < bt) { bt = h.t; best = { v, t: h.t, b, axis: h.axis, sign: h.sign }; } }
  }
  if (!best) return null;
  const b = best.b, n = best.axis === 0 ? b.B.f : best.axis === 1 ? b.B.l : b.B.u, d = vsub(p1, p0);
  const K = vehDef(best.v);                      // a kind may name the plate itself (the tank: a flat shot over the roof counts for the plate under it)
  return { v: best.v, t: best.t, part: b.key, point: vadd(p0, d, best.t), normal: vscale(n, best.sign || 1),
    face: K.face ? K.face(best, b, d) : best.axis === 2 ? "top" : best.axis === 1 ? "side" : best.sign > 0 ? "front" : "rear" };
}
function vehPlaceFree(pos, r, skip) {
  for (const q of roster) if (q.alive && dist3(q.pos, pos) < r) return false;
  for (const v of vehs) if (v !== skip && v.state !== "none" && dist2(v.pose.pos, pos) < r + 150 && Math.abs(v.pose.pos.z - pos.z) < 300) return false;
  return true;
}

// ------------------------------------------------------------------ cameras
// what a chase camera hangs on: the anchor that follows softly, or the hull itself (LAB.CAM_ANCHOR)
const vehAnchor = (v) => (CONFIG.LAB.CAM_ANCHOR === "hull" ? v.ent.hull : v.ent.cam || v.ent.hull);
function vehCamera(p, pawn, v, seat) {
  const c = seat.cam; if (!c) return;
  let cam; try { cam = pawn.GetCustomCamera(); } catch (e) {} if (!cam) return;
  try {
    if (c.mode === "chase") {
      const e = c.ent ? ent(c.ent) : vehAnchor(v); if (!e) return;
      cam.SetFollowConfig({ followEntity: e, followOffset: c.pivot, cameraOffset: v3(-c.back, 0, c.lift), clipCameraOffset: true, cameraOffsetReturnStrength: c.ret || 0.15 });
      cam.SetMode(CustomCameraMode.FOLLOW_POSITION);
    } else { cam.SetParent(undefined); cam.Teleport({ position: c.at(v) }); cam.SetMode(CustomCameraMode.CONTROLLED_POSITION); }
    p.cam = cam; p.camMode = c.mode;
  } catch (e) { logErr("seat camera", e); }
}
function camFree(p, pawn) {
  p.camMode = ""; let cam = p.cam; p.cam = null;
  if (!cam) return true;
  try { if (cam.IsValid()) { cam.SetMode(CustomCameraMode.DISABLED); cam.SetParent(undefined); } return true; } catch (e) { return false; }
}
function camStop(p, pawn) { if (!camFree(p, pawn)) camOff.push({ p, tries: 1 }); }
function camRetry() {
  for (const c of camOff.splice(0)) { if (c.p.seat) continue; try { const w = pawnOf(c.p.slot), cam = w && w.GetCustomCamera(); if (cam) { cam.SetMode(CustomCameraMode.DISABLED); cam.SetParent(undefined); } } catch (e) {} }
}

// ------------------------------------------------------------------ getting in and out
// why he may not take this seat; "" = he may
function vehRefuse(p, v, i) {
  const s = v.seats[i]; if (!s || v.team !== p.team || !vehAlive(v) || p.seat || !p.deployed) return "NO";
  if (s.slot >= 0) { const q = players.get(s.slot); if (p.bot || !q || !q.bot) return "TAKEN"; }
  const d = vehDef(v); return d.canEnter ? d.canEnter(v, s, p) || "" : "";
}
function seatSet(p, pawn, v, i) {
  const s = v.seats[i], d = vehDef(v);
  s.slot = p.slot; s.since = TNOW; s.at = null; s.camAt = null; p.seat = { v, i }; v.crewedAt = TNOW; v.state = "live";
  stow(p, pawn, s.knife); setHidden(p, pawn, !s.exposed);
  if (s.exposed) { try { pawn.SetMoveType(CSMoveType.NONE); } catch (e) {} }
  const b = s.body(v); try { pawn.Teleport({ position: s.exposed ? b.pos : vadd(b.pos, v3(0, 0, 1), -FLOOR_UNDER), angles: b.ang, velocity: v3(0, 0, 0) }); pawn.SetEyeAngles({ pitch: b.ang.pitch, yaw: b.ang.yaw, roll: 0 }); } catch (e) {}
  vehCamera(p, pawn, v, s);
  if (d.onEnter) d.onEnter(v, s, p, pawn);
}
function vehEnter(p, pawn, v, i) {
  const why = vehRefuse(p, v, i); if (why) { if (why !== "NO") toast(p, why, 1.5); return false; }
  const s = v.seats[i];
  if (s.slot >= 0) { const q = players.get(s.slot); if (q && !vehLeave(q, pawnOf(q.slot), "yield")) return false; }
  if (p.held) laDrop(p, pawn, "seat");
  holdStop(p); p.pt = null; p.ptText = "";
  seatSet(p, pawn, v, i); bump("seatIn");
  return true;
}
// the seat is empty again and the man has his body, camera and weapons back. No teleport here
function seatClear(p, pawn, why) {
  const S = p.seat; if (!S || !S.v) return;
  const v = S.v, s = v.seats[S.i], d = vehDef(v);
  p.seat = null; inEat(p); if (s.slot === p.slot) s.slot = -1; v.crewedAt = TNOW;
  for (let k = vehExits.length - 1; k >= 0; k--) if (vehExits[k].p === p) vehExits.splice(k, 1);
  camStop(p, pawn); drawVehicle(p, null); drawSight(p, null);
  if (d.onLeave) { try { d.onLeave(v, s, p, why); } catch (e) { logErr("onLeave " + v.kind, e); } }
  const up = isAlive(pawn);
  if (p.hidden || s.exposed) setHidden(p, pawn, false);
  if (up && why !== "deploy" && why !== "round") unstow(p, pawn); else p.stowed = null;
  bump("seatOut");
}
// "key" and "yield" look for a free place beside the hull, over some ticks when the traces are used up: false = not out (yet).
// Every other reason ("death", "disconnect", "team", "round", "deploy", "vehicle") empties the seat at once and moves nobody
function vehLeave(p, pawn, why) {
  const S = p.seat; if (!S || !S.v) return true;
  if (why !== "key" && why !== "yield") { seatClear(p, pawn, why); return true; }
  if (vehExits.some((x) => x.p === p)) return false;
  const v = S.v, from = v.hitFrom && TNOW - v.hitAt < 6 ? v.hitFrom : null;
  const pts = vehDef(v).exits(v, v.seats[S.i]).slice();
  if (from) { const c = v.pose.pos, d = vnorm(v3(from.x - c.x, from.y - c.y, 0)); pts.sort((a, b) => (a.x - c.x) * d.x + (a.y - c.y) * d.y - ((b.x - c.x) * d.x + (b.y - c.y) * d.y)); }
  const x = { p, pawn, v, i: S.i, why, pts, k: 0 };
  vehExits.push(x); exitStep(x);
  return !p.seat;
}
// up to two places a call: is there room for a man, and is it on this side of the wall?
function exitStep(x) {
  const drop = () => { const i = vehExits.indexOf(x); if (i >= 0) vehExits.splice(i, 1); };
  if (!x.p.seat || x.p.seat.v !== x.v) { drop(); return; }
  for (let n = 0; n < 2 && x.k < x.pts.length; n++) {
    const q = x.pts[x.k], at = v3(q.x, q.y, q.z + 3), P = x.v.pose, lies = x.v.data && x.v.data.S && x.v.data.S.rig, top = lies ? vadd(P.pos, P.B.u, 95) : v3(P.pos.x, P.pos.y, P.pos.z + 70);      // out of the hatch, wherever that is now
    if (!vehHit(v3(q.x, q.y, q.z + 8), v3(q.x, q.y, q.z + 64), { team: 0, r: 17 })) {
      const a = trace("exit", { start: at, player: x.pawn }, "player"); if (!a) return;      // the traces are used up: on the next tick
      if (!a.startedInSolid) {
        const to = v3(q.x, q.y, q.z + 40), b = trace("exit", { start: top, end: to, ignoreEntity: ignoreFor(top, to, x.v.ent.hit || x.v.ent.hull), ignorePlayers: true });
        if (!b) return;
        if (!b.didHit) { const p = x.p, pawn = x.pawn; drop(); seatClear(p, pawn, x.why); vehPut(p, pawn, at, x.v); return; }
      }
    }
    x.k++;
  }
  if (x.k >= x.pts.length) { drop(); bump("exitBlocked"); if (x.why === "key") toast(x.p, "BLOCKED", 1.5); }
}
function vehPut(p, pawn, at, v) {
  const yaw = Math.atan2(at.y - v.pose.pos.y, at.x - v.pose.pos.x) * R2D;
  place(p, pawn, { pos: v3(at.x, at.y, at.z - 3), ang: { pitch: 0, yaw, roll: 0 } });
}
function vehSwap(p, pawn, v, i) {
  const S = p.seat, s = v.seats[i]; if (!S || S.v !== v || S.i === i || !s || !vehAlive(v)) return false;
  if (s.slot >= 0) { const q = players.get(s.slot); if (!q || !q.bot || p.bot) { toast(p, "TAKEN", 1.5); return false; } if (!vehLeave(q, pawnOf(q.slot), "yield")) return false; }
  for (let k = vehExits.length - 1; k >= 0; k--) if (vehExits[k].p === p) vehExits.splice(k, 1);      // a way out still being looked for ends here: a change of seats never puts him out
  const old = v.seats[S.i]; old.slot = -1; camStop(p, pawn); drawSight(p, null);
  if (vehDef(v).onLeave) vehDef(v).onLeave(v, old, p, "swap");
  seatSet(p, pawn, v, i); bump("seatSwaps");
  return true;
}
// moves the men aboard and the eye cameras to this tick's pose; the kind calls it once from its apply(). Move keeps the picture smooth on the clients,
// Teleport starts it anew: only for the first tick in a seat and for a jump
const SEAT_JUMP = 100;
function vehBody(v) {
  for (let i = 0; i < v.seats.length; i++) {
    const s = v.seats[i]; if (s.slot < 0) continue;
    const r = rosterAt[s.slot]; if (!r || !r.pawn || !r.alive) continue;
    v.crewedAt = TNOW;
    if (s.exposed || ((TICK + s.slot) & 3) === 0) {
      const b = s.body(v), at = s.exposed ? b.pos : vadd(b.pos, v3(0, 0, 1), -FLOOR_UNDER);
      if (!s.exposed && s.at && dist3(s.at, at) < 4) continue;
      const o = { position: at, velocity: s.exposed ? v.vel : v3(0, 0, 0) }, near = s.at && dist3(s.at, at) < SEAT_JUMP; s.at = at;
      try { if (near) r.pawn.Move(o); else r.pawn.Teleport(o); } catch (e) {}
      r.pos = at; r.vel = v.vel;
    }
    if (s.cam && s.cam.mode === "eye" && r.p.cam) { const at = s.cam.at(v), near = s.camAt && dist3(s.camAt, at) < SEAT_JUMP; s.camAt = at; try { if (near) r.p.cam.Move({ position: at }); else r.p.cam.Teleport({ position: at }); } catch (e) {} }
  }
}

// ------------------------------------------------------------------ damage, death, coming back
// may this side hurt it? The other side's always; its own only while it is stuck and empty (v.open, set by its kind: tkStrand). Whoever destroys his own gets nothing for it
const vehFoe = (v, team) => v.team !== team || (v.open === true && !vehCrew(v));
function vehDamage(v, amount, by, src, at) {
  if (!vehAlive(v) || !(amount > 0)) return 0;
  const q = by >= 0 ? players.get(by) : undefined; if (q && !vehFoe(v, q.team)) return 0;
  const K = vehDef(v); if (K.spared && K.spared(v)) { bump("spared"); return 0; }
  const done = Math.min(v.hp, amount); v.hp -= done; v.hitAt = TNOW; if (at) v.hitFrom = at;
  if (q) { v.dmgBy.set(by, (v.dmgBy.get(by) || 0) + done); v.last = { slot: by, src, at: TNOW }; const r = rosterAt[by]; if (r && r.alive) v.hitFrom = r.pos; }
  if (v.hp <= 0) vehKill(v, by, src);
  return done;
}
function vehKill(v, by, src) {
  if (!vehAlive(v)) return;
  let as = ""; if (!(by >= 0) && TNOW - v.last.at <= 10) { by = v.last.slot; as = v.last.src; }      // as: his own weapon, for the server's statistics; src is another man's
  const K = vehDef(v), a = by >= 0 ? players.get(by) : undefined, crewed = vehCrew(v) > 0 || TNOW - v.crewedAt < 20;
  v.hp = 0; v.state = "wreck"; v.timers.wreckAt = TNOW; bump(v.kind + "Kills");
  if (K.pay && crewed) {
    if (a && a.team && a.team !== v.team) { if (!GS_GUNS.includes(as || src)) stkAdd(a, STK.VEHICLE); srvEvent(a, K.pay.event); }
    for (const [s, d] of v.dmgBy) { const q = players.get(s); if (q && q !== a && q.team !== v.team && d >= v.hpMax * 0.2) srvEvent(q, K.pay.assist); }
  }
  if (K.eject) K.eject(v, by, src);              // a motorbike throws its riders off: nobody is left aboard
  for (const s of v.seats) {
    if (s.slot < 0) continue;
    const p = players.get(s.slot), pawn = pawnOf(s.slot);
    // he rides under the floor: dying there is a black screen. Up to the hatch first, and he sees what is left of it
    if (pawn && isAlive(pawn) && !s.exposed && K.hatch) { try { pawn.Teleport({ position: K.hatch(v), velocity: v3(0, 0, 0) }); pawn.SetEyeAngles({ pitch: 30, yaw: v.pose.ang.yaw, roll: 0 }); } catch (e) {} }
    if (pawn && isAlive(pawn)) { srv.as = as; scriptKill(pawn, a ? creditOf(by, a.team) : undefined, src); srv.as = ""; }
    if (p && p.seat && p.seat.v === v) seatClear(p, pawn, "vehicle");
    s.slot = -1;
  }
  if (K.onDeath) { try { K.onDeath(v); } catch (e) { logErr("onDeath " + v.kind, e); } }
}
// at its home place, when the kind says that it is clear (K.clear(v, home), else free of men and hulls); otherwise asked again soon. force: no question asked
function vehRespawn(v, force) {
  const K = vehDef(v), h = K.home(v);
  if (!force && !(K.clear ? K.clear(v, h) : vehPlaceFree(h.pos, 190, v))) { v.timers.spawnAt = TNOW + 0.5; bump("respawnWaits"); return false; }
  v.hp = v.hpMax; v.state = "ready"; v.dmgBy.clear(); v.last = { slot: -1, src: "", at: -99 }; v.hitAt = -99; v.hitFrom = null; v.crewedAt = -99; v.vel = v3(0, 0, 0);
  v.pose = { pos: h.pos, ang: h.ang, B: angleBasis(h.ang) }; v.boxAt = -1; v.timers.spawnAt = 0; v.timers.wreckAt = 0;
  if (K.onRespawn) K.onRespawn(v);
  bump(v.kind + "Spawns");
  return true;
}
mod({
  name: "vehicle", order: 5, load: vehLoad,
  reset() { for (const v of vehs) { for (const s of v.seats) if (s.slot >= 0) { const p = players.get(s.slot); if (p) seatClear(p, pawnOf(p.slot), "round"); } } },
  drive() {
    if (camOff.length) camRetry();
    for (const x of vehExits.slice()) exitStep(x);
    for (const v of vehs) {
      if (vehDef(v).leaveKey === false) continue;
      for (const s of v.seats) { const p = s.slot >= 0 ? players.get(s.slot) : undefined; if (p && !p.bot && inPressed(p, IN.USE) && TNOW - s.since > 0.3) vehLeave(p, pawnOf(p.slot), "key"); }
    }
  },
  leave(p, pawn, why) { if (p.seat && p.seat.v) vehLeave(p, pawn, why === "key" ? "vehicle" : why); },
  counts() { return { vehicles: vehs.filter(vehAlive).length }; },
});
