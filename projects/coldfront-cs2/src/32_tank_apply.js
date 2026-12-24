// ------------------------------------------------------------------ 32_tank_apply: a tank's pose on the map's entities (docs/SCRIPT_PLAN.md section 5.5)
// CONFIG.LAB.ARCH decides, read at every call: "A" = every part is moved to the solved pose, one Move a part and tick, none once it stands still.
// "E" = the hull is a physics body that gets speeds; the parts and the men hang on the pose it really has.
// v.data: S = the solved state, V = the shown one (the same object in A), ang[part] = angles sent last, still / stillT = s without change, camZ, track.
const TA_PARTS = ["hull", "turret", "barrel", "roof_mg", "track_l", "track_r", "wreck", "cam", "dust", "snd", "thin", "dark", "burn", "fire", "death"];
const TA_QUIET = 0.5, TA_OFF = 24, TA_OFF_SECS = 0.3, TA_K = 6, TA_PULL = 150, TA_BLUR = 55, TA_SHARP = 45;
const taTag = (v) => "cf_tank_" + v.id;
// angles continuous from tick to tick: a jump from 180 to -180 would spin the part round
function taMove(v, part, pos, ang) {
  const e = v.ent[part]; if (!e) return; const D = v.data, a = ang ? anglesNear(ang, D.ang[part]) : undefined; if (a) D.ang[part] = a;
  try { e.Move(pos ? (a ? { position: pos, angles: a } : { position: pos }) : { angles: a }); } catch (err) {}
}
function taPut(v, part, pos, ang) { const e = v.ent[part]; if (!e) return; v.data.ang[part] = ang; try { e.Teleport({ position: pos, angles: ang, velocity: v3(0, 0, 0) }); } catch (err) {} }
const taAng = (S) => ({ pitch: S.pitch, yaw: S.yaw, roll: S.roll });
const taPos = (S) => v3(S.x, S.y, S.z);
// the turret with the barrel and the roof gun
function taTurret(v, send, k) {
  const D = v.data, q = TC.parts(D.V), fixed = CONFIG.LAB.TURRET_MOUNT === "parent" && send === taMove, b = k && k.back ? vadd(q.b, TC.muzzle(D.V).dir, -k.back) : q.b;
  send(v, "turret", fixed ? null : q.t, q.ta); send(v, "barrel", fixed ? null : b, q.ba); send(v, "roof_mg", fixed ? null : q.m, D.mg.rest ? q.ta : { pitch: D.mg.pitch, yaw: D.mg.yaw, roll: 0 });
}
// eight texture phases of one link. A step of more than three of them would look like the belt running backwards; faster than that the blurred belt shows
function taTracks(v) {
  const D = v.data, S = D.S, F = CONFIG.TANK.FX; if (CONFIG.LAB.TRACK_ANIM !== "skin" || ((TICK + D.n) % F.TRACK_EVERY) !== 0) return;
  taBelt(v, "track_l", S.distL, D.track[0], F); taBelt(v, "track_r", S.distR, D.track[1], F);
}
const TA_BELT = { base: 0, blur: 8 };               // belt skins of a model that names none; a paint may bring its own (34_tank_up.js)
function taBelt(v, part, dist, T0, F) {
  const run = dist - T0.at; if (Math.abs(run) < 0.2) return; T0.at = dist;
  const speed = Math.abs(run) / (F.TRACK_EVERY / 64); T0.p = (((T0.p + clampN(Math.round(run / F.LINK * 8), -3, 3)) % 8) + 8) % 8;
  const K = v.data.belt || TA_BELT, skin = speed > (T0.skin === K.blur ? TA_SHARP : TA_BLUR) ? K.blur : K.base + T0.p; if (skin !== T0.skin) { T0.skin = skin; fireEnt(v.ent[part], "Skin", skin); }
}
// the hull's middle on the ground: a hull on its side or its roof has its origin up in the air. The pose of the hull while it stands
const taMid = (v) => TC.mid(v.data.V, v.data.S.rig);
// the camera's anchor follows at once in the plane, softly in height, so a kerb does not shake the picture
let taCamDt = -1, taCamK = 0; const TA_LEVEL = { pitch: 0, yaw: 0, roll: 0 };
function taCam(v, dt, snap, k) { const D = v.data, S = taMid(v); D.camX = S.x; D.camY = S.y; D.camT = S.z; if (dt !== taCamDt) { taCamDt = dt; taCamK = 1 - Math.exp(-dt / 0.15); } D.camZ = snap ? S.z : D.camZ + (S.z - D.camZ) * taCamK; if (CONFIG.LAB.CAM_ANCHOR === "hull") return;
  let at = v3(S.x, S.y, D.camZ); const e = v.ent.cam; if (k && k.cam && D.eB && v.seats[0].slot >= 0) at = vadd(at, D.eB.f, -k.cam); if (snap) taPut(v, "cam", at, TA_LEVEL); else if (e) try { e.Move({ position: at, angles: TA_LEVEL }); } catch (err) {} }

// hull and belts have one pose: it is worked out and written down once, then sent to each of them. first = 0 with the hull, 1 = the belts only
const TA_BODY = ["hull", "track_l", "track_r"];
function taBody(v, S, first) {
  const D = v.data, A = D.ang, a = anglesNear(S, A[TA_BODY[first]]), o = { position: taPos(S), angles: a === S ? taAng(S) : a };
  for (let i = first; i < 3; i++) { const e = v.ent[TA_BODY[i]]; if (!e) continue; A[TA_BODY[i]] = o.angles; try { e.Move(o); } catch (err) {} }
}

// The kick of a shot, for the eye only (CONFIG.TANK.FX): the drawn hull leans back and swings out, the barrel runs back at once and comes out slowly, the driver's
// camera is pushed back along his own line of sight, so nothing under the crosshair moves. The tank that hits, is hit and pushes men (S) knows nothing of it.
// v.data.kick = { at, dir: the gun's when it fired, lean: false with a man at the hull }, set by tkFire. null = no kick; the last answers of one are all zero: at rest, sent for some ticks
const TA_K0 = { rock: 0, back: 0, cam: 0 }, TA_REST = 0.08;
function taKick(v) {
  const D = v.data, F = CONFIG.TANK.FX, t = TNOW - D.kick.at, u = t / F.SECS; if (!(u >= 0 && u < 1)) { if (!(t < F.SECS + TA_REST)) D.kick = null; return TA_K0; }
  const w = clampN((t - 0.04) / Math.max(0.05, F.SECS - 0.04), 0, 1), run = t < 0.04 ? t / 0.04 : 1 - w * w * (3 - 2 * w);
  return { rock: 1.85 * (1 - u) * (1 - u) * Math.sin(5.65 * u) * F.ROCK * F.KICK, back: run * F.BACK * F.KICK, cam: run * run * F.CAM * F.KICK };
}
// hull, turret, barrel and roof gun leaning about the hull's origin; the belts stay on the ground
function taLean(v, dt, k, q, on) {
  const S = v.data.S, B = S.B, p = S.pitch, r = S.roll; S.pitch = p - k.rock * vdot(q.dir, B.f); S.roll = r + k.rock * vdot(q.dir, B.l); S.B = angleBasis(S);
  try { taMove(v, "hull", taPos(S), taAng(S)); taGun(v, dt, true, k); } finally { S.pitch = p; S.roll = r; S.B = B; }
  if (on) taBody(v, S, 1);
}

const taKinds = {
  A: {
    name: "A",
    drive(v, inp, dt, env) { TC.step(v.data.S, inp, dt, env, grHeight, grFlat, grRough); },
    apply(v, dt) {
      const D = v.data, S = D.S;
      D.still = S.moved ? 0 : D.still + dt; const q = D.kick, k = q ? taKick(v) : null, on = D.still < TA_QUIET;
      if (on || k || Math.abs(D.camZ - D.camT) > 0.05) taCam(v, dt, false, k);
      if (k && q.lean) { taLean(v, dt, k, q, on); return; }
      if (on) taBody(v, S, 0);
      taGun(v, dt, (on && CONFIG.LAB.TURRET_MOUNT !== "parent") || !!k, k);
    },
    read(v) { return v.data.S; },
  },
  E: {
    name: "E",
    drive(v, inp, dt, env) {
      const D = v.data, S = D.S; taReal(v);
      if (D.real) { const off = Math.hypot(D.V.x - S.x, D.V.y - S.y, D.V.z - S.z); D.offT = off > TA_OFF ? D.offT + dt : 0; if (D.offT > TA_OFF_SECS) { const sp = S.v, w = S.w; TC.put(S, { x: D.V.x, y: D.V.y, z: D.V.z, yaw: D.V.yaw, pitch: D.V.pitch, roll: D.V.roll }); S.v = sp * 0.5; S.w = w * 0.5; D.offT = 0; bump("tankAdopted"); } }
      TC.step(S, inp, dt, env, grHeight, grFlat, grRough);
    },
    apply(v, dt) {
      const D = v.data, S = D.S, V = D.V, o = S.old, e = v.ent.hull;
      D.still = S.moved || Math.hypot(V.x - S.x, V.y - S.y, V.z - S.z) > 0.5 || Math.abs(wrap180(V.yaw - S.yaw)) > 0.3 ? 0 : D.still + dt;
      if (e && D.still < TA_QUIET) {               // where it should be next tick, minus where it is
        const k = TA_K, lim = (d) => clampN(d * k, -TA_PULL, TA_PULL), vel = v3((S.x - o.x) / dt + lim(S.x - V.x), (S.y - o.y) / dt + lim(S.y - V.y), (S.z - o.z) / dt + lim(S.z - V.z));
        const p = (S.pitch - V.pitch) * k, y = S.w + wrap180(S.yaw - V.yaw) * k, r = (S.roll - V.roll) * k;      // roll about x, pitch about y, yaw about z, turned into the world
        try { e.Teleport({ velocity: vel, angularVelocity: v3(r * V.c - p * V.s, r * V.s + p * V.c, y) }); } catch (err) {}
      }
      V.tyaw = S.tyaw; V.gpitch = S.gpitch;
      if (D.still < TA_QUIET) { taBody(v, V, 1); taCam(v, dt, false); }
      taGun(v, dt, D.still < TA_QUIET);
    },
    read(v) { return v.data.V; },
  },
};
function taGun(v, dt, hull, k) {
  const D = v.data, S = D.S, a = D.sent, turned = Math.abs(wrap180(S.tyaw - a[0])) + Math.abs(S.gpitch - a[1]) + Math.abs(wrap180(D.mg.yaw - a[2])) + Math.abs(D.mg.pitch - a[3]) > 0.02;
  if (turned) { a[0] = S.tyaw; a[1] = S.gpitch; a[2] = D.mg.yaw; a[3] = D.mg.pitch; D.gunStill = 0; } else D.gunStill = k ? Math.min(D.gunStill + dt, TA_QUIET) : D.gunStill + dt;      // a kick keeps it awake: tkNap would freeze it leaning
  if (hull || D.gunStill < TA_QUIET) taTurret(v, taMove, k);
  taTracks(v);
}
// E: the pose the body has now
function taReal(v) {
  const D = v.data, e = v.ent.hull, V = D.V; D.real = false; if (!e) return;
  try {
    const p = e.GetAbsOrigin(), a = e.GetAbsAngles(); if (!finiteV(p) || !Number.isFinite(a.pitch + a.yaw + a.roll)) return;
    V.x = p.x; V.y = p.y; V.z = p.z; V.yaw = wrap180(a.yaw); V.pitch = wrap180(a.pitch); V.roll = wrap180(a.roll); V.rig = D.S.rig; V.R = D.S.R; TC.rebase(V); D.real = true;
  } catch (err) {}
}
// the effect of the shot hangs on the barrel at the muzzle, +X out of the bore: it goes along by itself, so the bore still smokes at its end while the turret turns.
// D.hung false = the barrel takes no child (the test yard's stand-in): tkBlast sets it there at each shot. Off at once, whatever it did before
function taHang(v) {
  const D = v.data, e = v.ent.shot, b = v.ent.barrel; D.kick = null; D.fxTill = 0; D.offAt = TNOW; D.blown = null; D.hung = false; fireEnt(v.ent.shotdust, "Stop"); fireEnt(v.ent.shotpave, "Stop"); if (!e) return; fireEnt(e, "Stop");
  try { e.SetParent(undefined); e.Teleport({ position: TC.muzzle(D.V).pos, angles: TC.barrelPose(D.V).ang }); if (b && typeof b.IsValid === "function") { e.SetParent(b); D.hung = true; } } catch (err) { logErr("shot effect of " + v.id, err); }
}
const taKind = () => taKinds[CONFIG.LAB.ARCH] || taKinds.A;
const taApply = {
  // the entities of a tank, once a round. false = this map has no hull for it
  bind(v) {
    for (const k of TA_PARTS) { const e = ent(taTag(v) + "_" + k); if (e) v.ent[k] = e; }
    if (!v.ent.hull) { logOnce("tank" + v.id, "tank " + v.id + " has no hull on this map"); return false; }
    const s = v.id[0], n = +v.id.slice(1); v.ent.shot = ent("cf_fx_shot_" + s + "_" + n); v.ent.shotdust = ent("cf_fx_shotdust_" + (s === "e" ? 2 + n : n)); v.ent.shotpave = ent("cf_fx_shotpave_" + (s === "e" ? 2 + n : n));      // a tank has its own: nobody else's shot cuts its smoke
    hitIgnore.push({ ent: v.ent.hull, v });      // the only part of it a trace could stop at
    const S = v.data.S; v.data.V = taKind() === taKinds.A ? S : Object.assign({}, S, { old: {}, ignore: [], known: [] });
    return true;
  },
  // at once at this pose: at the start and after a loss
  reset(v, pose) {
    const D = v.data, S = D.S; TC.put(S, pose); for (let i = 0; i < 60 && !S.settled; i++) { S.moved = false; TC.fit(S, 0.05, grHeight); } S.moved = true; S.tyaw = 0; S.gpitch = 0; S.gun = null; S.distL = S.distR = 0;
    if (D.V !== S) { const { old, ignore, known, ...rest } = S; Object.assign(D.V, rest); }
    D.nap = false; D.still = 0; D.gunStill = 0; D.offT = 0; D.sent = [999, 0, 0, 0]; D.track = [{ at: 0, p: 0, skin: -1 }, { at: 0, p: 0, skin: -1 }]; D.mg.yaw = S.yaw; D.mg.pitch = 0;
    const p = taPos(S), a = taAng(S); taPut(v, "hull", p, a); taPut(v, "track_l", p, a); taPut(v, "track_r", p, a); taTurret(v, taPut); taCam(v, 0, true); if (v.ent.wreck) parkEnt(v.ent.wreck, 60);
    for (const [k, x, z] of /** @type {[string, number, number][]} */ ([["dust", -150, 12], ["snd", -60, 50]])) { const e = v.ent[k], off = [x, 0, z]; if (!e) continue; try { e.SetParent(undefined); e.Teleport({ position: local(p, S.B, off), angles: a }); e.SetParent(v.ent.hull); } catch (err) {} }
    taHang(v); if (CONFIG.LAB.TURRET_MOUNT === "parent") { try { v.ent.turret.SetParent(v.ent.hull); v.ent.barrel.SetParent(v.ent.turret); v.ent.roof_mg.SetParent(v.ent.turret); } catch (err) {} }
  },
  drive(v, inp, dt, env) { taKind().drive(v, inp, dt, env); },
  apply(v, dt) { taKind().apply(v, dt); },
  read(v) { return taKind().read(v); },
  // out of the world; wreck = the burnt hull takes its place
  park(v, wreck) {
    const S = v.data.V; let i = 0; for (const k of ["turret", "barrel", "roof_mg", "track_l", "track_r", "hull"]) parkEnt(v.ent[k], 40 + i++);
    if (v.ent.wreck) { if (wreck) { try { v.ent.wreck.Teleport({ position: taPos(S), angles: taAng(S) }); } catch (err) {} } else parkEnt(v.ent.wreck, 60); }
  },
};
