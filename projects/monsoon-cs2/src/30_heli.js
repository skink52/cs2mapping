// ------------------------------------------------------------------ 30_heli: helicopters (script-moved prop_dynamic), seats, guns, rockets
// A helicopter's pose is (pos = point on the ground under the mast, yaw = nose heading, pitch, roll) in the NOSE frame; the model's own
// nose direction (NOSE_YAW) is applied when the entity angles are written, so every offset below is x forward, y left, z up.
const helis = { 2: [], 3: [] };
let allHelis = [];
const heliByName = new Map();
const isV3 = (q) => Array.isArray(q) && q.length === 3 && q.every(Number.isFinite);
// model numbers: CONFIG.HELI_MODELS holds the defaults; LAYOUT.models[kind] (written by tools/mv_models.py from the models the map was
// built with) overwrites nose yaw, rotor, hubs, seats, exits, pods and the gun's muzzle / camera. Older data (LAYOUT.apache /
// HUDDATA.apache = out/apache.json) is still read for the Apache when the models block is missing.
function heliModel(kind) {
  const M = CONFIG.HELI_MODELS[kind];
  if (!M || M._merged) return M;
  M._merged = true;
  const D = LAYOUT.models && LAYOUT.models[kind];
  try {
    if (D) {
      if (Number.isFinite(D.nose_yaw)) M.NOSE_YAW = D.nose_yaw;
      if (Number.isFinite(D.rotor_r)) M.ROTOR_R = D.rotor_r;
      if (isV3(D.hub)) { M.ROTOR_Z = D.hub[2]; if (!M.ANIMATED) M.HUB = D.hub; }
      if (isV3(D.tail_hub) && !M.ANIMATED) M.TAIL = D.tail_hub;
      if (Array.isArray(D.seats) && D.seats.length && D.seats.every((q) => q && typeof q.kind === "string" && isV3(q.off)) && D.seats[0].kind === "pilot")
        M.SEATS = D.seats.map((q) => ({ kind: q.kind, off: q.off }));
      if (Array.isArray(D.exits) && D.exits.length && D.exits.every(isV3)) M.EXIT = D.exits;
      if (Array.isArray(D.pods) && D.pods.every(isV3) && (D.pods.length >= 2 || !M.ROCKETS)) M.PODS = D.pods;
      if (D.gun) {
        if (isV3(D.gun.muzzle)) M.GUN.muzzle = D.gun.muzzle;
        if (isV3(D.gun.cam)) M.GUN.cam = D.gun.cam;
        for (const k of ["yaw", "cone", "up", "down"]) if (Number.isFinite(D.gun[k])) M.GUN[k] = D.gun[k];
      }
      return M;
    }
    if (kind !== "apache") return M;
    const A = LAYOUT.apache || HUDDATA.apache;
    if (!A) return M;
    if (Number.isFinite(A.nose_yaw)) M.NOSE_YAW = A.nose_yaw;
    if (Number.isFinite(A.rotor_radius)) M.ROTOR_R = A.rotor_radius;
    if (A.rotor_hub && Number.isFinite(A.rotor_hub[2])) M.ROTOR_Z = A.rotor_hub[2];
    const S = A.seats || {}, names = ["pilot_fwd", "gunner_fwd", "wing_left_fwd", "wing_right_fwd"];
    names.forEach((n, i) => { if (isV3(S[n])) M.SEATS[i].off = S[n]; });
    if (A.gun && isV3(A.gun.muzzle_fwd)) M.GUN.muzzle = A.gun.muzzle_fwd;
    if (Array.isArray(A.rocket_pods)) { const pods = A.rocket_pods.map((q) => q.muzzle_fwd).filter(isV3); if (pods.length >= 2) M.PODS = pods; }
  } catch (e) { log("model data ignored for " + kind + ": " + e); }
  return M;
}
// which model sits on which pad: LAYOUT.models.pads ({t: [...], ct: [...]}) when every name is a known model, else CONFIG.HELI_KINDS
function heliKind(team, n) {
  const P = LAYOUT.models && LAYOUT.models.pads && LAYOUT.models.pads[tagOf(team)];
  const k = Array.isArray(P) ? P[n - 1] : undefined;
  return k && CONFIG.HELI_MODELS[k] ? k : CONFIG.HELI_KINDS[team][n - 1];
}
function wreckYaw() { const w = LAYOUT.models && LAYOUT.models.wreck; return w && Number.isFinite(w.yaw) ? w.yaw : CONFIG.WRECK_YAW; }
function loadHelis() {
  const H = CONFIG.HELI;
  helis[T] = []; helis[CT] = []; allHelis = []; heliByName.clear();
  const ign = [];
  for (const team of TEAMS) {
    for (let n = 1; n <= H.COUNT; n++) {
      const tag = tagOf(team) + "_" + n, name = "mv_heli_" + tag;
      const e = need(name), padE = need("mv_pad_" + tag);
      const kind = heliKind(team, n), M = heliModel(kind);
      const lay = LAYOUT[tagOf(team)];
      const padPos = padE ? padE.GetAbsOrigin() : (e ? e.GetAbsOrigin() : v3(lay.pads[n - 1][0], lay.pads[n - 1][1], lay.z));
      const yaw = Number.isFinite(lay.pad_yaw) ? lay.pad_yaw : 0;
      const h = { team, n, tag, name, ent: e, kind, M, pad: { pos: padPos, yaw }, groundOff: 0,
                  rotor: M.ANIMATED ? undefined : need("mv_rotor_" + tag), tail: M.ANIMATED ? undefined : need("mv_tail_" + tag), hubOff: M.HUB, tailOff: M.TAIL,
                  wreck: need("mv_wreck_" + tag), owner: -1, yieldTo: -1,
                  state: "parked", landed: true, pos: v3(padPos.x, padPos.y, padPos.z), vel: v3(0, 0, 0), yaw, pitch: 0, roll: 0,
                  hp: M.HEALTH || H.HEALTH, maxHp: M.HEALTH || H.HEALTH, rockets: M.ROCKETS, rearmAcc: 0, rocketAt: 0, podI: 0,
                  seats: M.SEATS.map((s) => ({ kind: s.kind, off: s.off, slot: -1 })),
                  gun: gunFresh(),
                  rotorSpeed: 0, spin: 0, anim: "", rateSent: -1, pgun: gunFresh(), engine: false, engineSet: false, smoking: false, dust: false,
                  angSent: undefined, rotSent: undefined, tailSent: undefined, B: angleBasis({ pitch: 0, yaw, roll: 0 }),
                  lastHitBy: -1, lastHitAt: -99, lastSrc: "", rotorHitAt: 0, padT: 0, crashT: 0, respawnAt: 0, wreckUntil: 0, wreckOut: false,
                  guardUntil: 0, idleT: 0, firstFlightAt: 0, overWater: false, soft: false,
                  tick: n * 3 + team, gz: padPos.z, alt: 0, speed: 0, inp: null, ai: null, warn: "", flights: 0 };
      simReset(h);
      if (e) {
        // how high the model's origin sits over the pad as placed, and where the Hip's rotor props are on it
        const eo = e.GetAbsOrigin();
        h.groundOff = clampN(eo.z - padPos.z, 0, 120);
        const org = v3(padPos.x, padPos.y, padPos.z + h.groundOff);
        if (h.rotor) { const o = toLocal(org, h.B, h.rotor.GetAbsOrigin()); if (Math.hypot(o[0], o[1], o[2]) < 900 && o[2] > 20) h.hubOff = o; }
        if (h.tail) { const o = toLocal(org, h.B, h.tail.GetAbsOrigin()); if (Math.hypot(o[0], o[1], o[2]) < 900 && o[2] > 20) h.tailOff = o; }
        heliByName.set(name, h);
        ign.push(e); if (h.rotor) ign.push(h.rotor); if (h.tail) ign.push(h.tail); if (h.wreck) ign.push(h.wreck);
        placeHeli(h, true);
        setAnim(h, true);
      }
      helis[team].push(h); allHelis.push(h);
    }
  }
  hitIgnore = ign;
}
function heliCentre(h) { return v3(h.pos.x, h.pos.y, h.pos.z + CONFIG.HELI.HIT_UP); }
function heliOfEntity(e) {
  if (!e) return undefined;
  let nm = ""; try { nm = e.GetEntityName(); } catch (err) { return undefined; }
  return nm ? heliByName.get(nm) : undefined;
}
function heliOrigin(h) { return v3(h.pos.x, h.pos.y, h.pos.z + h.groundOff); }
function seatPos(h, i) { return local(heliOrigin(h), h.B, h.seats[i].off); }

// ------------------------------------------------------------------ pose -> entities
function placeHeli(h, snap) {
  if (!h.ent) return;
  const H = CONFIG.HELI;
  const B = angleBasis({ pitch: h.pitch * H.PITCH_SIGN, yaw: h.yaw, roll: h.roll * H.ROLL_SIGN });
  h.B = B;
  const E = h.M.NOSE_YAW ? yawBasis(B, h.M.NOSE_YAW) : B;
  const ang = anglesNear(anglesFromBasis(E.f, E.l, E.u), snap ? undefined : h.angSent);
  h.angSent = ang;
  const org = heliOrigin(h);
  try { if (snap) h.ent.Teleport({ position: org, angles: ang, velocity: v3(0, 0, 0) }); else h.ent.Move({ position: org, angles: ang, velocity: h.vel }); } catch (e) {}
  if (h.rotor && h.hubOff) {
    const R = yawBasis(B, h.spin), ra = anglesNear(anglesFromBasis(R.f, R.l, R.u), snap ? undefined : h.rotSent);
    h.rotSent = ra;
    try { if (snap) h.rotor.Teleport({ position: local(org, B, h.hubOff), angles: ra }); else h.rotor.Move({ position: local(org, B, h.hubOff), angles: ra }); } catch (e) {}
  }
  if (h.tail && h.tailOff) {
    const R = pitchBasis(B, h.spin * 3), ra = anglesNear(anglesFromBasis(R.f, R.l, R.u), snap ? undefined : h.tailSent);
    h.tailSent = ra;
    try { if (snap) h.tail.Teleport({ position: local(org, B, h.tailOff), angles: ra }); else h.tail.Move({ position: local(org, B, h.tailOff), angles: ra }); } catch (e) {}
  }
}
function placeRiders(h, snap) {
  for (let i = 0; i < h.seats.length; i++) {
    const s = h.seats[i]; if (s.slot < 0) continue;
    const pawn = pawnOf(s.slot); if (!pawn) continue;
    const sp = seatPos(h, i);
    try { if (snap) pawn.Teleport({ position: sp, velocity: v3(0, 0, 0) }); else pawn.Move({ position: sp, velocity: h.vel }); } catch (e) {}
    const p = players.get(s.slot);
    if (p && p.cam && (p.camKind === "gun" || p.camKind === "cockpit")) {
      const at = p.camKind === "gun" ? gunEye(h) : pilotEye(h);
      try { if (snap) p.cam.Teleport({ position: at }); else p.cam.Move({ position: at }); } catch (e) {}
    }
  }
}
// eye points in the airframe (01_cfg_heli.js): the pilot's cockpit eye = pilot seat (feet) + EYE_REL; the gunner's sight eye = GUN.EYE
// (behind the door gun / the Apache front seat), falling back to the old GUN.cam
function pilotEye(h) {
  const s = h.seats[0].off, e = h.M.EYE_REL || [0, 0, 60];
  return local(heliOrigin(h), h.B, [s[0] + e[0], s[1] + e[1], s[2] + e[2]]);
}
function gunEye(h) { const G = h.M.GUN; return local(heliOrigin(h), h.B, G.EYE || G.cam); }
// the Apache's rotors are its own sequences: idle (stopped), spin_slow, spin. CS2's prop_dynamic plays one with SetAnimationLooping and
// keeps it with SetIdleAnimationLooping (playtest 1: the old "SetAnimation" input does not exist in CS2, so the rotors never moved);
// SetPlaybackRate spools the blades up and down between the two speeds, sent in 0.1 steps
function setAnim(h, force) {
  if (!h.M.ANIMATED || !h.ent) return;
  const A = h.M.ANIMS, sp = h.rotorSpeed, want = sp <= 0.03 ? A.off : sp < 0.75 ? A.slow : A.full;
  if (want !== h.anim || force) {
    h.anim = want; h.rateSent = -1;
    fireEnt(h.ent, h.M.ANIM_INPUT, want);
    if (h.M.IDLE_INPUT) fireEnt(h.ent, h.M.IDLE_INPUT, want);
  }
  if (!h.M.RATE_INPUT) return;
  const rate = want === A.off ? 1 : want === A.slow ? 0.4 + clampN(sp, 0, 0.75) * 1.4 : 0.85 + (clampN(sp, 0.75, 1) - 0.75) * 0.6;
  const r = Math.round(rate * 10) / 10;
  if (r !== h.rateSent) { h.rateSent = r; fireEnt(h.ent, h.M.RATE_INPUT, r); }
}
function setEngine(h, on) {
  if (h.engine === on) return;
  h.engine = on;
  const snd = "mv_heli_eng_" + h.tag;
  if (on) {
    if (!h.engineSet) { h.engineSet = true; for (const k of ["eng", "gun", "gun2", "rkt"]) fire("mv_heli_" + k + "_" + h.tag, "SetSourceEntity", h.name); }
    fire(snd, "StartSound", undefined, 0.05);
  } else fire(snd, "StopSound");
}
function setSmoke(h, on) {
  if (h.smoking === on) return;
  h.smoking = on;
  fire("mv_heli_smoke_" + h.tag, on ? "Start" : "Stop");
}
function setDust(h, on) {
  if (h.dust === on) return;
  h.dust = on;
  fire("mv_heli_dust_" + h.tag, on ? "Start" : "Stop");
}

// ------------------------------------------------------------------ seats
function freeSeat(h, pilot, human) {
  const open = (s) => s.slot < 0 || (human && (() => { const q = players.get(s.slot); return !!(q && q.bot); })());
  if (pilot && open(h.seats[0])) return 0;
  for (const kind of ["gunner", "rider"]) for (let i = 1; i < h.seats.length; i++) if (h.seats[i].kind === kind && open(h.seats[i])) return i;
  return -1;
}
function crewCount(h) { let n = 0; for (const s of h.seats) if (s.slot >= 0) n++; return n; }
function setSeatCamera(p, pawn, h) {
  const C = CONFIG.HELI.CAM;
  let cam; try { cam = typeof pawn.GetCustomCamera === "function" ? pawn.GetCustomCamera() : undefined; } catch (e) {}
  if (!cam) return;
  p.cam = cam;
  // gunner: the sight eye; pilot: the cockpit (default) or the chase camera, F toggles (p.heliView); riders: the chase camera
  const kind = h.seats[p.seat].kind;
  const view = kind === "gunner" ? "gun" : kind === "pilot" && (p.heliView || CONFIG.HELI.COCKPIT.DEFAULT) === "cockpit" ? "cockpit" : "chase";
  try {
    if (view !== "chase") {
      if (p.camParent === undefined) { try { p.camParent = cam.GetParent() || null; cam.SetParent(undefined); } catch (e) { p.camParent = null; } }
      cam.Teleport({ position: view === "gun" ? gunEye(h) : pilotEye(h) });
      cam.SetMode(CustomCameraMode.CONTROLLED_POSITION);
      p.camKind = view;
    } else {
      p.camBack = C.BACK; p.camSentBack = C.BACK; p.camSentAt = TNOW;
      cam.SetFollowConfig({ followEntity: h.ent, followOffset: v3(0, 0, C.UP), cameraOffset: v3(-C.BACK, 0, 0), clipCameraOffset: true, cameraOffsetReturnStrength: C.RETURN });
      cam.SetMode(CustomCameraMode.FOLLOW_POSITION);
      p.camKind = "chase";
    }
  } catch (e) {}
}
function restoreCamera(p) {
  const cam = p.cam;
  if (cam && live(cam)) {
    try { cam.SetMode(CustomCameraMode.DISABLED); if (p.camParent) cam.SetParent(p.camParent); } catch (e) {}
  }
  p.cam = null; p.camKind = ""; p.camParent = undefined;
}
// the pilot's chase camera eases back with speed: sent only when it moved MIN_STEP, at most every EVERY
function easeCamera(p, h, dt) {
  const C = CONFIG.HELI.CAM;
  if (p.camKind !== "chase" || !p.cam) return;
  const want = C.BACK + (C.BACK_FAST - C.BACK) * clampN(h.speed / CONFIG.HELI.V_FWD, 0, 1);
  p.camBack += (want - p.camBack) * (1 - Math.exp(-Math.max(0, dt) / C.TAU));
  if (Math.abs(p.camBack - p.camSentBack) < C.MIN_STEP || TNOW - p.camSentAt < C.EVERY) return;
  try {
    p.cam.SetFollowConfig({ followEntity: h.ent, followOffset: v3(0, 0, C.UP), cameraOffset: v3(-p.camBack, 0, 0), clipCameraOffset: true, cameraOffsetReturnStrength: C.RETURN });
    p.camSentBack = p.camBack; p.camSentAt = TNOW;
  } catch (e) {}
}
function enterHeli(p, pawn, h, idx) {
  if (!h || !h.ent || idx < 0 || idx >= h.seats.length || h.state === "dead" || h.state === "crashing" || (h.engineOut && h.landed)) return false;   // (a downed engine-out airframe is being scuttled)
  const s = h.seats[idx];
  if (s.slot >= 0 && s.slot !== p.slot) {
    const q = players.get(s.slot);
    if (q && q.bot && !p.bot) aiRelease(q, true); else return false;      // a bot gives its seat to a human
    if (s.slot >= 0) return false;
  }
  unseat(p, pawn, "seat");
  s.slot = p.slot; p.heli = h; p.seat = idx; h.idleT = 0;
  stow(pawn);
  p.heldGun = "";
  if (!p.bot && s.kind === "gunner" && CONFIG.HELI.GUNNER_HELD && CONFIG.HELI.GUNNER_HELD !== "off") giveHeldGun(p, pawn);
  freeze(p, pawn, true); hidePawn(p, pawn, true);
  try { pawn.Teleport({ position: seatPos(h, idx), velocity: v3(0, 0, 0) }); } catch (e) {}
  try { pawn.SetEyeAngles({ pitch: s.kind === "gunner" ? 10 : 0, yaw: h.yaw + (s.kind === "gunner" ? h.M.GUN.yaw : 0), roll: 0 }); } catch (e) {}
  setSeatCamera(p, pawn, h);
  if (!p.bot) { toast(p, seatToast(h, s.kind), 6); if (TNOW - p.seatHelpAt > 120) { p.seatHelpAt = TNOW; uiHelp(p, h.M.label + " " + s.kind.toUpperCase(), seatHelp(h, s.kind), "!controls shows this again.", 10); } }
  return true;
}
function leaveHeli(p, pawn, why) {
  const h = p.heli, idx = p.seat, H = CONFIG.HELI;
  if (!h) return;
  const sp = seatPos(h, idx);
  if (h.seats[idx] && h.seats[idx].slot === p.slot) h.seats[idx].slot = -1;
  p.heli = null; p.seat = -1;
  stripHeldGun(p, pawn);
  restoreCamera(p);
  hClass(p, "mv_fly", "show", false); hClass(p, "mv_gun", "show", false);
  sendSight(p, { xhair: "off" });
  if (!pawn || !live(pawn)) { p.hidden = false; return; }
  hidePawn(p, pawn, false);
  let alive = false; try { alive = pawn.IsAlive(); } catch (e) {}
  if (!alive) return;                             // moveNone stays set: OnPlayerReset gives the new life its legs back
  if (why === "crash") return;                    // about to be killed where it sits
  freeze(p, pawn, false);
  if (why === "deploy") return;                   // deploy() places the pawn itself
  const ex = h.M.EXIT[idx] || [0, 160, 0];
  try {
    if (h.landed || h.alt < H.BOARD_ALT) {
      const out = local(h.pos, h.B, ex);
      pawn.Teleport({ position: v3(out.x, out.y, groundZ(out.x, out.y, h.pos.z + 120) + 6), velocity: v3(0, 0, 0) });
    } else if (h.alt < H.ROPE_ALT && h.speed < H.ROPE_SPEED && h.state !== "crashing") {      // no rope from a helicopter that is spinning in
      p.ropeUntil = TNOW + H.ROPE_SAFE; p.noFallUntil = TNOW + H.ROPE_SAFE + 1;
      pawn.Teleport({ position: v3(sp.x, sp.y, sp.z - H.ROPE_DROP), velocity: v3(0, 0, -H.ROPE_FALL) });
      stats.ropes++;
      if (!p.bot) toast(p, "Fast-roping", 2);
    } else {
      pawn.Teleport({ position: v3(sp.x, sp.y, sp.z - H.ROPE_DROP), velocity: v3(h.vel.x, h.vel.y, h.vel.z) });
      stats.jumps++;
      if (!p.bot) toast(p, "Too high or too fast for the rope: you jumped", 3);
    }
  } catch (e) {}
  if (why !== "role") equip(p, pawn, false);
}
// a human gunner holds a real gun (GUNNER_HELD "dummy"): the side's MG with an empty clip and no reserve, so CS2 draws a gun in his hands
// and MOUSE1 only dry-clicks; the script's hitscan stays the only damage. Taken away in leaveHeli on every path (exit, swap, role, death,
// crash) before equip() gives the kit back. Never for bots (the CS bot brain would pull its trigger).
function giveHeldGun(p, pawn) {
  const cls = (CONFIG.HELI.GUNNER_WEAPON || {})[p.team];
  if (!cls) return;
  give(pawn, cls, true);
  let w; try { w = pawn.FindWeapon(cls); } catch (e) {}
  if (!w) return;
  p.heldGun = cls;
  try { w.SetClipAmmo(0); } catch (e) {}
  try { w.SetReserveAmmo(0); } catch (e) {}
}
// keep the held gun in his hands (fix pass): CS2 switches away from a weapon with no ammo at all when the trigger is pulled, and the
// drop key (G) works on a frozen pawn. Every 8 ticks: a gun no longer carried is given again (OnWeaponDrop removes the dropped one
// from the world), and one carried but not in hand is selected again.
function keepHeldGun(p, pawn) {
  if (!p.heldGun || !pawn) return;
  let w; try { w = pawn.FindWeapon(p.heldGun); } catch (e) {}
  if (!w) { p.heldGun = ""; stats.heldRegive = (stats.heldRegive || 0) + 1; giveHeldGun(p, pawn); return; }
  let a; try { a = pawn.GetActiveWeapon(); } catch (e) {}
  if (a !== w) { try { pawn.SwitchToWeapon(w); stats.heldReselect = (stats.heldReselect || 0) + 1; } catch (e) {} }
}
// a dropped weapon (Instance.OnWeaponDrop): the held dummy MG of a seated gunner, or of one who just left the seat or died in it, is
// removed so empty LMGs do not pile up under the flight paths
function heldGunDropped(p, w) {
  let cls = ""; try { cls = w.GetClassName(); } catch (e) { return false; }
  if (!cls || !(cls === p.heldGun || (p.heldLast === cls && TNOW - (p.heldLastAt || -99) < 2))) return false;
  try { w.Remove(); } catch (e) {}                  // (p.heldGun stays set while he is in the seat: keepHeldGun gives him another)
  stats.heldDrops = (stats.heldDrops || 0) + 1;
  return true;
}
function stripHeldGun(p, pawn) {
  const cls = p.heldGun; p.heldGun = "";
  if (cls) { p.heldLast = cls; p.heldLastAt = TNOW; }
  if (!cls || !pawn || !live(pawn)) return;
  try { const w = pawn.FindWeapon(cls); if (w) pawn.DestroyWeapon(w); } catch (e) {}
}
// the shared sight (70_hud drawSight, overhaul 1 contract): tolerated while the HUD track's function is not there yet
// (through 10_util uiSight, so p.sightOn stays in step with the emplaced guns' use of the same sight)
function sendSight(p, s) {
  if (!p || p.bot) return;
  uiSight(p, s);
}
// a fast-roping player: fall speed capped until the ground or the timer
function tickRope(p, pawn) {
  if (TNOW >= p.ropeUntil) { p.ropeUntil = 0; return; }
  try {
    if (pawn.GetGroundEntity()) { p.ropeUntil = 0; return; }
    const v = pawn.GetAbsVelocity(), cap = -CONFIG.HELI.ROPE_FALL;
    if (v && v.z < cap - 5) pawn.Teleport({ velocity: v3(v.x * 0.9, v.y * 0.9, cap) });
  } catch (e) {}
}
// the nearest friendly helicopter a walking player can board, with the seat they would get
function boardable(p, pos) {
  const H = CONFIG.HELI;
  let best = null, bd = H.BOARD_RADIUS;
  for (const h of helis[p.team] || []) {
    if (!h.ent || h.engineOut || (h.state !== "parked" && h.state !== "flying") || (!h.landed && h.alt > H.BOARD_ALT)) continue;
    const d = dist2(pos, h.pos);
    if (d >= bd || Math.abs(pos.z - h.pos.z) > 220) continue;
    const idx = freeSeat(h, h.owner === p.slot, !p.bot);
    if (idx < 0) continue;
    bd = d; best = { h, idx };
  }
  return best;
}

// ------------------------------------------------------------------ guns shared by door guns, the chin gun and emplaced guns
// st = { heat, locked, next, shots, ammo, reloadAt }. Heat locks the gun at 1 until it cools to 0.25; a belt (G.belt rounds) runs
// out and is changed in G.reload seconds (by itself when empty, or early with RELOAD: gunReload).
function gunTick(st, G, firing, dt) {
  if (st.locked && st.heat <= 0.25) st.locked = false;
  if (G.belt) {
    if (st.ammo === undefined) st.ammo = G.belt;
    if (st.reloadAt) { if (TNOW >= st.reloadAt) { st.reloadAt = 0; st.ammo = G.belt; } else firing = false; }
  }
  const can = firing && !st.locked;
  if (can) { st.heat = Math.min(1, st.heat + dt / G.overheat); if (st.heat >= 1) st.locked = true; }
  else st.heat = Math.max(0, st.heat - dt / G.cool);
  if (can && TNOW >= st.next) {
    st.next = TNOW + G.interval; st.shots++;
    if (G.belt && --st.ammo <= 0) { st.ammo = 0; st.reloadAt = TNOW + G.reload; stats.beltReloads++; }
    return true;
  }
  return false;
}
function gunReload(st, G) { if (G.belt && !st.reloadAt && st.ammo !== undefined && st.ammo < G.belt) { st.reloadAt = TNOW + G.reload; stats.beltReloads++; } }
function gunFresh() { return { heat: 0, locked: false, next: 0, shots: 0, ammo: undefined, reloadAt: 0, impactAt: 0 }; }
// one round: hit test, a tracer every TRACER_EVERY rounds, the report every SOUND_EVERY (emplaced guns: every round), and a dirt puff
// where the rounds land at most every IMPACT_EVERY s (playtest 1: firing showed nothing at the far end)
function gunRound(st, G, muzzle, dir, pawn, team, snd, range, spread, src) {
  const s = spread === undefined ? G.spread : spread;
  const d = vnorm(v3(dir.x + gauss() * s, dir.y + gauss() * s, dir.z + gauss() * s));
  const dist = hitscan(muzzle, d, range, pawn, team, G.damage, G.heli, hitIgnore, src);
  if (st.shots % (G.tracer || CONFIG.HELI.TRACER_EVERY) === 0) tracer(muzzle, d, Math.max(60, dist));
  if (st.shots % (src === "mount" ? CONFIG.MOUNT.SOUND_EVERY : CONFIG.HELI.SOUND_EVERY) === 0) fire(snd, "StartSound");
  if (dist < range - 1 && TNOW - (st.impactAt || 0) >= CONFIG.HELI.IMPACT_EVERY) { st.impactAt = TNOW; puff(vadd(muzzle, d, Math.max(0, dist - 6))); stats.impactPuffs++; }
  stats.gunShots++;
}
// a direction held inside a gun's arc in the AIRFRAME frame (the mount turns with the hull, so pitching the nose down extends the reach):
// cYaw / cPitch = the arc's centre in body degrees (yaw + = left, pitch + = down), cone = +- yaw, up / down = pitch limits around cPitch.
// Returns { dir (unit world vector), clamped (the limit moved it by more than SIGHT.LIMIT_DEG) }
function clampAimBody(dir, B, cYaw, cone, up, down, cPitch) {
  const x = vdot(dir, B.f), y = vdot(dir, B.l), z = vdot(dir, B.u);
  const by = Math.atan2(y, x) * R2D, bp = -Math.asin(clampN(z / (Math.hypot(x, y, z) || 1), -1, 1)) * R2D, c0 = cPitch || 0;
  const ry = wrap180(by - cYaw), dy = clampN(ry, -cone, cone), p = clampN(bp - c0, -up, down) + c0;
  const yy = (cYaw + dy) * D2R, pp = p * D2R, cp = Math.cos(pp), sp = Math.sin(pp), cyy = Math.cos(yy) * cp, syy = Math.sin(yy) * cp;
  const out = vnorm(v3(B.f.x * cyy + B.l.x * syy - B.u.x * sp, B.f.y * cyy + B.l.y * syy - B.u.y * sp, B.f.z * cyy + B.l.z * syy - B.u.z * sp));
  const lim = (CONFIG.HELI.SIGHT || {}).LIMIT_DEG || 1;
  return { dir: out, clamped: Math.abs(ry - dy) > lim || Math.abs(bp - p) > lim };
}
// a gun mount slewing toward a direction at most maxDeg this tick
function slewDir(cur, want, maxDeg) {
  if (!cur || !finiteV(cur)) return want;
  const ang = Math.acos(clampN(vdot(cur, want), -1, 1)) * R2D;
  if (ang <= maxDeg || ang > 170) return want;
  const t = maxDeg / ang;
  return vnorm(v3(cur.x + (want.x - cur.x) * t, cur.y + (want.y - cur.y) * t, cur.z + (want.z - cur.z) * t));
}
// a world point along a camera ray: the first thing it hits (helicopters and players looked through), else `far` along it
function rayPoint(from, dir, len, far) {
  let tr; try { tr = Instance.TraceLine({ start: from, end: vadd(from, dir, len), ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
  return tr && tr.didHit ? { pos: tr.end, hit: true } : { pos: vadd(from, dir, far === undefined ? len : far), hit: false };
}
// the helicopter's gunner seat. A human (camPos = his sight eye): the rounds converge on what the camera ray hits, fired from the muzzle
// at that point, then held inside the gun's arc in the airframe frame (the reticle tells the truth; at the arc edge it reads "limit").
// A bot (no camPos): the eye direction is its aim. Returns { hit, muzzle, dir, clamped } for the sight.
function tickHeliGun(h, pawn, team, eye, firing, dt, spread, camPos) {
  const G = h.M.GUN, muzzle = local(heliOrigin(h), h.B, G.muzzle);
  const f = dirOf(eye);
  let want = f, hit = null;
  if (camPos) {
    const r = rayPoint(vadd(camPos, f, 20), f, G.range, G.range);
    hit = r.pos;
    if (dist3(hit, muzzle) > 60) want = vnorm(vsub(hit, muzzle));
  }
  const c = clampAimBody(want, h.B, G.yaw, G.cone, G.up, G.down);
  h.gun.dir = c.dir; h.gun.clamped = c.clamped;
  if (gunTick(h.gun, G, firing && h.state !== "crashing", dt)) {
    gunRound(h.gun, G, muzzle, c.dir, pawn, team, "mv_heli_" + (h.gun.shots % 4 < 2 ? "gun_" : "gun2_") + h.tag, G.range, spread, "heligun");
  }
  return { hit, muzzle, dir: c.dir, clamped: c.clamped };
}

// ------------------------------------------------------------------ rockets (helicopter pods, the AT kit, battery rockets in their last seconds are shells)
const rockets = [];
function launchRocket(o) {
  const i = (pool.rocket++ % CONFIG.POOL.ROCKET) + 1;
  const e = need("mv_rocket_" + i);
  for (let k = rockets.length - 1; k >= 0; k--) if (rockets[k].ent && rockets[k].ent === e) rockets[k].ent = undefined;
  rockets.push({ pos: o.pos, vel: o.vel, team: o.team, slot: o.slot, grav: o.grav, blast: o.blast, damage: o.damage, heli: o.heli, until: TNOW + o.life,
                 gunRadius: o.gunRadius || 0, ent: e, i, first: true, src: o.src || "helirocket" });
  stats.rockets++;
}
function tickRockets(dt) {
  for (let i = rockets.length - 1; i >= 0; i--) {
    const r = rockets[i];
    r.vel.z -= r.grav * dt;
    const np = vadd(r.pos, r.vel, dt);
    const seg = vsub(np, r.pos), L = vlen(seg) || 1e-6, dir = vscale(seg, 1 / L);
    let hitAt = -1, heli = null;
    if (!finiteV(np) || TNOW >= r.until || Math.abs(np.x) > AIRX + 900 || Math.abs(np.y) > AIRY + 900 || np.z > AIRZ + 700 || np.z < WATER_Z - 400) {
      if (r.ent) parkEnt(r.ent, r.i);
      rockets.splice(i, 1); continue;               // left the world: no burst on the sky shell
    }
    let tr; try { tr = Instance.TraceLine({ start: r.pos, end: np, ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) { tr = undefined; }
    if (tr && tr.didHit) hitAt = tr.fraction * L;
    for (const h of allHelis) {
      if (h.team === r.team || h.state === "dead") continue;
      const d = raySphere(r.pos, dir, L, heliCentre(h), CONFIG.HELI.HIT_RADIUS);
      if (d >= 0 && (hitAt < 0 || d < hitAt)) { hitAt = d; heli = h; }
    }
    for (const q of roster) {
      if (!q.alive || q.team === r.team || q.seated || !q.p.deployed) continue;
      const d = raySphere(r.pos, dir, L, v3(q.pos.x, q.pos.y, q.pos.z + 40), 44);
      if (d >= 0 && (hitAt < 0 || d < hitAt)) { hitAt = d; heli = null; }
    }
    if (hitAt >= 0) {
      const at = vadd(r.pos, dir, hitAt);
      if (r.ent) parkEnt(r.ent, r.i);
      rockets.splice(i, 1);
      if (heli) { damageHeli(heli, r.heli, r.slot, r.src); stats.rocketHeliHits++; }
      blast({ pos: at, radius: r.blast, damage: r.damage, team: r.team, slot: r.slot, loader: -1, fo: -1, heliRadius: heli ? 0 : r.blast * 0.6, heliDamage: r.heli * 0.5,
              gunRadius: r.gunRadius, skipHeli: heli, src: r.src });
      continue;
    }
    r.pos = np;
    if (r.ent) {
      const ang = angOf(vnorm(r.vel));
      try { if (r.first) { r.ent.Teleport({ position: np, angles: ang }); r.first = false; } else r.ent.Move({ position: np, angles: ang }); } catch (e) { r.ent = undefined; }
    }
  }
}
// rocket pair from the pods. AI pilots and the arcade model: toward the aim point, held inside the pods' gimbal around the level nose.
// fixed (human pilot, sim model): aimDir is already the pods' line (the nose plus the small convergence, rocketDir) and is flown as is.
function fireRockets(h, pawn, aimDir, spread, fixed) {
  const R = CONFIG.HELI.ROCKET, M = h.M;
  if (h.rockets < 2 || TNOW < h.rocketAt || h.landed || M.PODS.length < 2) return false;
  h.rocketAt = TNOW + R.PAIR_INTERVAL; h.rockets -= 2;
  const a = angOf(aimDir);
  const yaw = fixed ? a.yaw : h.yaw + clampN(wrap180(a.yaw - h.yaw), -R.GIMBAL_YAW, R.GIMBAL_YAW), pitch = fixed ? a.pitch : clampN(a.pitch, -R.GIMBAL_UP, R.GIMBAL_DOWN);
  const org = heliOrigin(h), pair = (h.podI++ % Math.floor(M.PODS.length / 2)) * 2;
  for (let k = 0; k < 2; k++) {
    const s = spread || 0.008;
    const d0 = dirOf({ pitch, yaw, roll: 0 }), d = vnorm(v3(d0.x + gauss() * s, d0.y + gauss() * s, d0.z + gauss() * s));
    launchRocket({ pos: vadd(local(org, h.B, M.PODS[pair + k]), d, 30), vel: vadd(vscale(d, R.SPEED), h.vel, 0.5), team: h.team, slot: h.seats[0].slot, grav: R.GRAVITY,
                   blast: R.BLAST, damage: R.DAMAGE, heli: R.HELI, life: R.LIFE, gunRadius: R.GUN_DISABLE, src: "helirocket" });
  }
  fire("mv_heli_rkt_" + h.tag, "StartSound");
  return true;
}
// the pods' line for a human pilot: the nose pitched BORE down, converging at most GIMBAL deg on the crosshair point
function podMid(h) {
  const P = h.M.PODS; if (!P || P.length < 2) return null;
  const org = heliOrigin(h), a = local(org, h.B, P[0]), b = local(org, h.B, P[1]);
  return v3((a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2);
}
function rocketDir(h, aimPt) {
  const R = CONFIG.HELI.ROCKET, from = podMid(h) || heliOrigin(h);
  const want = aimPt ? vnorm(vsub(aimPt, from)) : h.B.f;
  return clampAimBody(want, h.B, 0, R.GIMBAL || 0, R.GIMBAL || 0, R.GIMBAL || 0, R.BORE || 0).dir;
}
// rocket CCIP: the pair's ballistics (SPEED + half the airframe's velocity, GRAVITY) marched in CCIP_STEP s steps, traced segment by segment
function rocketCCIP(h, dir) {
  const R = CONFIG.HELI.ROCKET, S = CONFIG.HELI.SIGHT, from = podMid(h);
  if (!from) return null;
  let pos = vadd(from, dir, 30), vel = vadd(vscale(dir, R.SPEED), h.vel, 0.5);
  for (let t = 0; t < S.CCIP_TIME; t += S.CCIP_STEP) {
    vel = v3(vel.x, vel.y, vel.z - R.GRAVITY * S.CCIP_STEP);
    const np = vadd(pos, vel, S.CCIP_STEP);
    let tr; try { tr = Instance.TraceLine({ start: pos, end: np, ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) { return null; }
    if (tr && tr.didHit) return tr.end;
    pos = np;
  }
  return null;
}
// where the pilot's camera is: the cockpit eye, or the FOLLOW_POSITION chase camera rebuilt from the eye angles
function pilotCam(p, h, eye) {
  if (p.camKind === "cockpit") return pilotEye(h);
  const C = CONFIG.HELI.CAM, B = angleBasis({ pitch: eye.pitch, yaw: eye.yaw, roll: 0 });
  return vadd(v3(h.pos.x, h.pos.y, h.pos.z + h.groundOff + C.UP), B.f, -(p.camBack || C.BACK));
}
// where the pilot's crosshair points: the camera ray traced from in front of the airframe (chase) or the eye (cockpit)
function pilotAimPoint(p, h, eye) {
  const C = CONFIG.HELI.CAM, f = dirOf(eye), cam = pilotCam(p, h, eye), L = 9000;
  const skip = p.camKind === "cockpit" ? 20 : (p.camBack || C.BACK) + 200;
  return rayPoint(vadd(cam, f, skip), f, L - skip, L).pos;
}
function pilotAim(p, h, eye) {
  const from = local(heliOrigin(h), h.B, h.M.PODS[0] || [0, 0, 60]);
  return vnorm(vsub(pilotAimPoint(p, h, eye), from));
}
// the pilot's own gun: the Apache's chin gun while the gunner seat is empty (MOUSE2), or the Mi-8 slick's nose gun (MOUSE1). Returns
// { G, st, name } when this helicopter has one the pilot can fire now, else null
function pilotGun(h) {
  const M = h.M, PG = M.PILOT_GUN;
  if (!PG) return null;
  if (PG === "chin") { const gi = h.seats.findIndex((q) => q.kind === "gunner"); return gi >= 0 && h.seats[gi].slot < 0 ? { G: M.GUN, st: h.gun, name: M.GUN.name } : null; }
  return { G: PG, st: h.pgun, name: PG.name };
}
// a flexible mount: the gun slews (G.slew deg/s) toward the crosshair point (inp.gunAt, every tick for a human so the pipper is live) and
// is held inside its arc in the AIRFRAME frame (nose down reaches further down). The Mi-8 A-12.7: +-25 / +10 / -40 (01_cfg_heli.js).
function tickPilotGun(h, inp, dt) {
  const pg = pilotGun(h);
  if (!pg) return;
  const G = pg.G, st = pg.st, firing = !!inp.gun && !!inp.gunAt && h.state === "flying" && !h.landed;
  const muzzle = local(heliOrigin(h), h.B, G.muzzle);
  const want = inp.gunAt && dist3(inp.gunAt, muzzle) > 60 ? vnorm(vsub(inp.gunAt, muzzle)) : clampAimBody(h.B.f, h.B, G.yaw, 0, 0, 0).dir;
  const c = clampAimBody(want, h.B, G.yaw, G.cone, G.up, G.down);
  st.dir = clampAimBody(slewDir(st.dir, c.dir, (G.slew || 360) * dt), h.B, G.yaw, G.cone, G.up, G.down).dir;
  st.clamped = c.clamped;
  if (gunTick(st, G, firing, dt)) stats.pilotGunShots++, gunRound(st, G, muzzle, st.dir, pawnOf(h.seats[0].slot), h.team, "mv_heli_" + (st.shots % 4 < 2 ? "gun_" : "gun2_") + h.tag, G.range, undefined, "heligun");
}
// the sight marks for a seat (drawSight contract): reticle state from the gun's heat / belt / arc, the camera pose they are projected from,
// and the pips. Pilot: gun pipper (the slewed, clamped gun line's hit, traced every GUN_EVERY ticks), rocket CCIP (every CCIP_EVERY),
// flight-path marker, nose boresight. Gunner: where the clamped gun line hits (the reticle centre itself while the gun is not at a stop).
function xhairOf(st, plain) { return st.locked || st.reloadAt ? "hot" : st.clamped ? "limit" : plain || "show"; }
function pilotSight(p, h, eye, camPos) {
  const S = CONFIG.HELI.SIGHT, pg = pilotGun(h);
  let gun = null, xh = "show";
  if (pg) {
    xh = xhairOf(pg.st);
    if (pg.st.dir && (h.tick % S.GUN_EVERY === 0 || !h.gunPip)) h.gunPip = rayPoint(local(heliOrigin(h), h.B, pg.G.muzzle), pg.st.dir, pg.G.range, S.FAR).pos;
    gun = h.gunPip;
  } else h.gunPip = null;
  const sp = vlen(h.vel);
  const fpm = sp > S.FPM_MIN ? vadd(camPos, vscale(h.vel, 1 / sp), S.FAR) : null;
  sendSight(p, { xhair: xh, cam: { pos: camPos, ang: eye },
                 pips: { gun, rkt: h.M.ROCKETS && !h.landed ? h.ccip : null, fpm, bore: vadd(heliOrigin(h), h.B.f, S.FAR) } });
}
function gunnerSight(p, h, eye, camPos, r) {
  const G = h.M.GUN, S = CONFIG.HELI.SIGHT;
  let gun = r.hit;
  if (r.clamped) { if (h.tick % S.GUN_EVERY === 0 || !h.gunnerPip) h.gunnerPip = rayPoint(r.muzzle, r.dir, G.range, S.FAR).pos; gun = h.gunnerPip; }
  sendSight(p, { xhair: xhairOf(h.gun), cam: { pos: camPos, ang: eye }, pips: { gun, rkt: null, fpm: null, bore: null } });
}
// the controls of a seat in one HUD line (the instruments' info line when nothing is wrong) and in the boarding toast
// (the info line is 700 px of 19 px text: about 60 characters; the toast 540 px of 27 px: about 36)
function seatHint(h, kind) {
  const M = h.M, pg = M.PILOT_GUN, sim = simOn();
  if (kind === "pilot") {
    const w = (M.ROCKETS ? "MOUSE1 RKT " + h.rockets + "  " : pg && typeof pg === "object" ? "MOUSE1 GUN  " : "") + (pg === "chin" && pilotGun(h) ? "MOUSE2 GUN  " : "");
    return w + (sim ? "SPC/CTRL COLL  R " + (h.hold ? "HOLD ON" : "HOLD") + "  F VIEW  E OUT" : "SPACE / CTRL   F VIEW   E OUT");
  }
  if (kind === "gunner") return "MOUSE1 FIRE   R BELT   E OUT   !swap";
  return "RIDING   E OUT   !swap SEAT";
}
function seatToast(h, kind) {
  if (kind === "pilot") {
    if (!simOn()) return h.M.ROCKETS ? "You fly. MOUSE1 fires rockets" : "You fly. !controls for the keys";
    return h.M.ROCKETS ? "SPACE: collective up. Rockets: nose" : "SPACE raises the collective";
  }
  if (kind === "gunner") return "MOUSE1 fires. R belt. E out";
  return "Aboard. E gets out";
}
// a seat's controls as five card lines of at most 34 characters (!controls and the boarding card; 90_main seatHelp may return this)
function heliKeyHelp(h, kind) {
  const M = h.M, PG = M.PILOT_GUN;
  if (kind === "pilot") {
    if (!simOn()) return ["SPACE climbs, CTRL descends", "Mouse turns, WASD moves", M.ROCKETS ? "MOUSE1: rocket pair (" + M.ROCKETS + ")" : PG && typeof PG === "object" ? "MOUSE1: nose gun" : "No pilot weapon",
      PG === "chin" ? "MOUSE2: chin gun (no gunner)" : "F: cockpit / chase view", "Land slow and level. E: out"];
    return ["SPACE/CTRL collective (it stays)", "W/S nose (holds), A/D bank", "Mouse: pedals. SHIFT: free look",
      (M.ROCKETS ? "MOUSE1 rockets (aim the nose)" : PG && typeof PG === "object" ? "MOUSE1 nose gun (slews)" : "R hover hold  F view"),
      M.ROCKETS || (PG && typeof PG === "object") ? (PG === "chin" ? "MOUSE2 chin gun. R hold F view" : "R hover hold  F view  E out") : "Land slow and level. E: out"];
  }
  if (kind === "gunner") return ["MOUSE1 fires, the mouse aims", "Rounds meet the reticle", "Dim reticle: gun at its stop", "R: new belt. Red: hot", "E: out (rope when low)"];
  return ["You ride", "E: out (rope when low)", "!swap: a free seat or the gun", "", ""];
}

// ------------------------------------------------------------------ damage, crash, wreck, respawn
// src = what did it, for the stats ("rifle", "mg", "at", "heligun", "helirocket", "arty", "mount"; no attacker = "crash")
function damageHeli(h, dmg, attackerSlot, src) {
  if (!h || !h.ent || h.state === "dead" || h.state === "crashing" || !(dmg > 0)) return;
  if (attackerSlot >= 0) {
    const q = players.get(attackerSlot);
    if (q && q.team === h.team) return;
    if (TNOW < h.guardUntil) { stats.heliGuard++; return; }      // a helicopter just rolled out on its pad: no kills before anyone can reach it
    h.lastHitBy = attackerSlot; h.lastHitAt = TNOW; h.lastSrc = src || "rifle";
  }
  const k = attackerSlot >= 0 ? src || "rifle" : "crash";
  stats.heliDmgBy[k] = (stats.heliDmgBy[k] || 0) + dmg;
  h.hp -= dmg; stats.heliDamage += dmg;
  if (h.engineOut) {                               // already gliding down engine-out: more hits end it
    h.hp = 0; h.outDmg += dmg;
    if (h.outDmg >= CONFIG.HELI.SIM.ENGINE.KILL_AFTER) startCrash(h);
    return;
  }
  if (h.hp <= 0) {
    const over = -h.hp; h.hp = 0;
    if (canAutorotate(h, over)) { engineOut(h); return; }
    startCrash(h); return;
  }
  if (h.hp < CONFIG.HELI.SMOKE_HP) setSmoke(h, true);
}
// sim model: a helicopter brought to 0 hp by a hit that did not overshoot by more than ENGINE.OVERKILL, in the air with a human pilot,
// loses its engine instead of spinning in: he can autorotate it down (docs/HELI_SIM.md). A big hit (a rocket) is still the spin-in.
function canAutorotate(h, over) {
  if (!simOn() || h.landed || h.state !== "flying" || over > CONFIG.HELI.SIM.ENGINE.OVERKILL) return false;
  const q = players.get(h.seats[0].slot);
  return !!q && !q.bot;
}
function engineOut(h) {
  h.engineOut = true; h.outDmg = 0; h.hold = false; h.downAt = 0;
  setSmoke(h, true);
  stats.engineOuts = (stats.engineOuts || 0) + 1;
  for (const s of h.seats) if (s.slot >= 0) toastSlot(s.slot, s === h.seats[0] ? "ENGINE OUT: collective DOWN, flare low" : "ENGINE OUT - BRACE", 4);
}
function startCrash(h) {
  if (h.landed) { explodeHeli(h); return; }
  h.state = "crashing"; h.crashT = TNOW;
  setSmoke(h, true);
  for (const s of h.seats) if (s.slot >= 0) toastSlot(s.slot, "GOING DOWN", 3);
}
// quiet: a survived autorotation scuttled with nobody aboard (no blast to hurt the crew standing next to it)
function explodeHeli(h, quiet) {
  const H = CONFIG.HELI;
  let killerSlot = h.lastHitBy >= 0 && (h.engineOut || TNOW - h.lastHitAt < H.CRASH_CREDIT) ? h.lastHitBy : -1;
  const kq = players.get(killerSlot);
  if (!kq || kq.team !== otherTeam(h.team)) killerSlot = -1;          // the slot changed hands or sides since the hit
  const killer = creditOf(killerSlot, otherTeam(h.team)), src = killerSlot >= 0 ? h.lastSrc || "rifle" : "crash";
  stats.heliLostBy[src] = (stats.heliLostBy[src] || 0) + 1; stats.heliLostTeam[h.team]++;
  if (h.firstFlightAt) { if (stats.heliLives.length < 400) stats.heliLives.push(Math.round(TNOW - h.firstFlightAt)); h.firstFlightAt = 0; }
  const pos = v3(h.pos.x, h.pos.y, h.pos.z + 20);
  const victims = [];
  for (const s of h.seats) {
    if (s.slot < 0) continue;
    const q = players.get(s.slot), pw = pawnOf(s.slot);
    if (q) { leaveHeli(q, pw, "crash"); if (pw) victims.push([q, pw]); }
    s.slot = -1;
  }
  h.state = "dead"; h.landed = true; h.respawnAt = TNOW + H.RESPAWN; h.wreckUntil = TNOW + H.WRECK_TIME; h.vel = v3(0, 0, 0);
  h.rotorSpeed = 0; h.pitch = 0; h.roll = 0; h.ai = null; h.inp = null;
  setEngine(h, false); setDust(h, false); setAnim(h, false);
  stats.heliLost++;
  effects(pos, false);
  if (h.wreck) { try { h.wreck.Teleport({ position: v3(h.pos.x, h.pos.y, h.pos.z), angles: { pitch: 0, yaw: h.yaw + wreckYaw(), roll: 0 } }); h.wreckOut = true; } catch (e) {} }
  const sm = ent("mv_heli_smoke_" + h.tag);
  if (sm) { try { sm.Teleport({ position: v3(h.pos.x, h.pos.y, h.pos.z + 40) }); } catch (e) {} }
  h.smoking = false; setSmoke(h, true);
  parkEnt(h.ent, 20 + h.n + h.team * 4); parkEnt(h.rotor, 30 + h.n); parkEnt(h.tail, 40 + h.n);
  for (const [q, pw] of victims) {
    let a = false; try { a = pw.IsAlive(); } catch (e) {}
    if (a) scriptKill(pw, killer, src);
    a = false; try { a = pw.IsAlive(); } catch (e) {}
    if (a) {                                       // the kill was refused (another plugin, god mode): never leave him frozen in the air
      freeze(q, pw, false);
      try { pw.Teleport({ position: v3(h.pos.x, h.pos.y, groundZ(h.pos.x, h.pos.y, h.pos.z + 120) + 6), velocity: v3(0, 0, 0) }); } catch (e) {}
      equip(q, pw, false); stats.crashSurvivors++;
    }
  }
  if (!quiet) blast({ pos, radius: H.CRASH_BLAST, damage: H.CRASH_BLAST_DAMAGE, team: otherTeam(h.team), slot: killerSlot, loader: -1, fo: -1, heliRadius: 0, heliDamage: 0, gunRadius: 0, quiet: true, src });
  h.engineOut = false; h.downAt = 0;
  if (H.LOSS_TICKETS) loseTicket(h.team, H.LOSS_TICKETS);
  if (killerSlot >= 0) {
    kq.merit++; toast(kq, "Helicopter destroyed!", 3); reqEarn(kq, CONFIG.REQ.HELI, "heli");
    feed(otherTeam(h.team), nameOf(killerSlot) + " shot down a " + h.M.label, "good", false);
    feed(h.team, "We lost a " + h.M.label + " to " + nameOf(killerSlot), "bad", false);
  } else feed(h.team, "Our " + h.M.label + " crashed", "bad", false);
}
function respawnHeli(h) {
  const H = CONFIG.HELI;
  h.state = "parked"; h.landed = true; h.hp = h.maxHp; h.rockets = h.M.ROCKETS; h.rearmAcc = 0;
  h.pos = v3(h.pad.pos.x, h.pad.pos.y, h.pad.pos.z); h.vel = v3(0, 0, 0); h.yaw = h.pad.yaw; h.pitch = 0; h.roll = 0; h.spin = 0;
  h.lastHitBy = -1; h.padT = 0; h.gun = gunFresh(); h.alt = 0; h.speed = 0;
  h.guardUntil = TNOW + H.SPAWN_GUARD; h.idleT = 0; h.firstFlightAt = 0; h.overWater = false;
  simReset(h);
  setSmoke(h, false);
  placeHeli(h, true);
  setAnim(h, true);
  if (h.owner >= 0) toastSlot(h.owner, "A new " + h.M.label + " is on your pad", 4);
}
function hideWreck(h) {
  if (!h.wreckOut) return;
  h.wreckOut = false; stats.wrecksCleared++;
  parkEnt(h.wreck, 50 + h.n + h.team * 4);
  setSmoke(h, false);
}
// an empty, ownerless helicopter standing in the field goes back to its pad as it is (the pad then repairs and re-arms it)
function recallHeli(h) {
  h.pos = v3(h.pad.pos.x, h.pad.pos.y, h.pad.pos.z); h.vel = v3(0, 0, 0); h.yaw = h.pad.yaw; h.pitch = 0; h.roll = 0;
  h.idleT = 0; h.padT = 0; h.rotorSpeed = 0; h.alt = 0; h.speed = 0;
  simReset(h);
  setEngine(h, false); setDust(h, false);
  placeHeli(h, true); setAnim(h, true);
  placeRiders(h, true);                          // an AI gunner still aboard comes with it
  stats.recalls++;
}

// ------------------------------------------------------------------ flight (DESIGN 3.2; overhaul 1: the sim model, docs/HELI_SIM.md)
// the stick of a helicopter nobody flies (the pilot left, died, switched sides, was kicked, or is AFK): it settles and lets down;
// over the river it first holds its height and creeps toward its pad, because touching the water is a ditching that kills everyone
// aboard (review 2: only the AFK pilot had the creep; a pilot who quit over the river drowned his riders)
// h.inp contract: a human pilot's keys are { mode: "keys", fwd, side, coll (-1/0/1 key states), yaw (pedal heading), fine, ... }; anything
// else (AI, letDown, the pad idle) is a VELOCITY REQUEST { fwd, side (fractions of V_FWD / V_BACK / V_SIDE), coll (fraction of VS_MAX), yaw }
// that the arcade model flies directly and the sim model turns into stick positions with velHold.
function letDown(h) {
  const H = CONFIG.HELI, home = Math.atan2(h.pad.pos.y - h.pos.y, h.pad.pos.x - h.pos.x) * R2D;
  return h.overWater ? { fwd: 0.4, side: 0, coll: 0, yaw: home, fire: false, aim: null, spread: 0 }
                     : { fwd: 0, side: 0, coll: H.AUTOLAND_VS / H.VS_MAX, yaw: h.yaw, fire: false, aim: null, spread: 0 };
}
function humansAboard(h) { let n = 0; for (const s of h.seats) { if (s.slot < 0) continue; const q = players.get(s.slot); if (!q || !q.bot) n++; } return n; }
function heliBounds(h) {
  const B = CONFIG.HELI.BOUNDS;
  let w = 0, kind = "";
  for (let k = 0; k < 2; k++) {
    const q = k ? vadd(h.pos, h.vel, B.AHEAD) : h.pos;
    const wxy = Math.max(Math.abs(q.x) - AIRX, Math.abs(q.y) - AIRY) / B.HARD, wz = (q.z - AIRZ) / B.HARD;
    if (wxy > w) { w = wxy; kind = "xy"; }
    if (wz > w) { w = wz; kind = "z"; }
  }
  return { w: clampN(w, 0, 1), kind };
}
const simOn = () => CONFIG.HELI.MODEL === "sim";
// the sim state of a helicopter (load, respawn, recall): collective, rotor RPM, torque, attitude rates, hover hold, engine, HUD read-outs
function simReset(h) {
  h.coll = 0; h.nr = 0; h.tq = 0; h.tqPrev = 0; h.pRate = 0; h.rRate = 0; h.yRate = 0; h.hold = false; h.holdZ = 0;
  h.engineOut = false; h.outDmg = 0; h.downAt = 0; h.otT = 0; h.otAcc = 0; h.vrs = 0;
  h.ias = 0; h.vs = 0; h.hdg = ((90 - h.yaw) % 360 + 360) % 360; h.slip = 0; h.warns = []; h.view = "chase";
  h.ccip = null; h.gunPip = null; h.gunnerPip = null; h.lookYaw = undefined; h.trimP = null; h.trimR = null; h.trimOn = false;
}
// lift terms at this airspeed / flow through the disc (vzb = velocity along the rotor axis, + = climbing): k multiplies the collective
// (translational lift, ground effect, vortex-ring loss), inflow adds thrust when air comes up through the disc (descent, flare)
function simLift(h, vzb, ias, coll) {
  const S = CONFIG.HELI.SIM, V = S.VRS;
  const etl = S.ETL.GAIN * clampN((ias - S.ETL.V0) / (S.ETL.V1 - S.ETL.V0), 0, 1);
  const ge = S.GE.GAIN * Math.pow(Math.max(0, 1 - h.alt / (2 * (h.M.ROTOR_R || 400))), 2);
  const vrs = h.engineOut ? 0 : clampN((-vzb - V.VZ0) / (V.VZ1 - V.VZ0), 0, 1) * clampN((V.VH1 - ias) / (V.VH1 - V.VH0), 0, 1) * clampN((coll - V.COLL0) / (V.COLL1 - V.COLL0), 0, 1);
  const inflow = (vzb < 0 ? S.INFLOW.DOWN * (1 + (S.INFLOW.FWD || 0) * clampN(ias / S.ETL.V1, 0, 1.5)) : S.INFLOW.UP) * -vzb * (1 - (1 - (V.INFLOW_KEEP || 0)) * vrs);
  return { k: 1 + etl + ge - V.LOSS * vrs, inflow, vrs };
}
// airspeed across the rotor disc (ETL, the vortex ring and the forward-flight inflow go by it, not by the sink rate through the disc)
function edgeSpeed(h, vzb) { return Math.sqrt(Math.max(0, vdot(h.vel, h.vel) - vzb * vzb)); }
// thrust / weight per unit collective at this rotor RPM (thrust ~ Nr^2; the blades stall below ROTOR.STALL)
function rotorEff(h) {
  const R = CONFIG.HELI.SIM.ROTOR;
  return (h.M.TW_MAX || 1.4) * h.nr * h.nr * clampN((h.nr - R.STALL + 0.22) / 0.22, 0, 1);
}
function thrustRatio(h, L, coll) { return Math.max(0, rotorEff(h) * (coll * L.k + L.inflow)); }
// the collective that gives a vertical acceleration az at this attitude (uz = the rotor axis' vertical part)
function collFor(h, az, L, uz) {
  const g = CONFIG.HELI.SIM.GRAV, eff = rotorEff(h);
  if (eff < 1e-3) return 1;
  return ((g + az) / (g * Math.max(0.3, uz)) / eff - L.inflow) / Math.max(0.3, L.k);
}
// velHold: a velocity request { vx, vy, vz (world u/s), yaw } -> the stick positions { pitch, roll, coll, yaw } that fly it (AI pilots,
// letDown, the AFK pilot, hover hold, the bounds). Horizontal: accel = KV x error plus the drag at that speed, as attitude; vertical: KZ x
// climb error, solved for the collective with the same lift terms flightSim uses; sink capped near the ground so it touches down softly.
function velHold(h, want) {
  const S = CONFIG.HELI.SIM, Hd = S.HOLD, D = S.DRAG, g = S.GRAV;
  const cy = Math.cos(h.yaw * D2R), sy = Math.sin(h.yaw * D2R);
  const vf = h.vel.x * cy + h.vel.y * sy, vr = h.vel.x * sy - h.vel.y * cy;
  const tf = want.vx * cy + want.vy * sy, tr = want.vx * sy - want.vy * cy;
  const amax = g * Math.tan(Hd.TILT_MAX * D2R);
  const af = clampN(Hd.KV * (tf - vf) + D.F * vf * Math.abs(vf) + D.LIN * vf, -amax, amax);
  const ar = clampN(Hd.KV * (tr - vr) + D.S * vr * Math.abs(vr) + D.LIN * vr, -amax, amax);
  const pitch = Math.atan2(af, g) * R2D, roll = Math.atan2(ar, g) * R2D;
  let vzT = want.vz;
  if (h.alt < 300) vzT = Math.max(vzT, -(60 + h.alt * 0.6));
  if (Math.hypot(tf, tr) < S.VRS.VH1) vzT = Math.max(vzT, -0.9 * S.VRS.VZ0);     // no straight-down sink into the vortex ring
  const az = clampN(Hd.KZ * (vzT - h.vel.z), -Hd.AZ_MAX, Hd.AZ_MAX);
  const vzu = vdot(h.vel, h.B.u), L = simLift(h, vzu, edgeSpeed(h, vzu), h.coll);
  const coll = collFor(h, az, L, Math.cos(pitch * D2R) * Math.cos(roll * D2R));
  return { pitch, roll, coll: clampN(coll, 0, Hd.COLL_MAX), yaw: want.yaw };
}
// the autopilot's collective in an engine-out descent: 0 (the upflow keeps the rotor turning) until AR.CUSHION u above the ground,
// then raised as the ground comes up to trade rotor RPM for a soft touchdown (the same procedure a human flies: docs/HELI_SIM.md)
function autorotColl(h) {
  const A = CONFIG.HELI.SIM.AUTOROT || { CUSHION: 220, COLL: 0.9 };
  if (h.alt > A.CUSHION || h.vel.z > -40) return 0;
  return clampN((A.CUSHION - h.alt) / A.CUSHION, 0, 1) * A.COLL;
}
// a velocity request in the arcade contract -> world velocity (the old model's target velocity, in the current heading frame)
function inpToWant(h, inp) {
  const H = CONFIG.HELI, cy = Math.cos(h.yaw * D2R), sy = Math.sin(h.yaw * D2R);
  const tf = inp.fwd >= 0 ? inp.fwd * H.V_FWD : inp.fwd * H.V_BACK, ts = inp.side * H.V_SIDE;
  return { vx: cy * tf + sy * ts, vy: sy * tf - cy * ts, vz: inp.coll * H.VS_MAX, yaw: inp.yaw };
}
// the short warnings (h.warns, contract) and the one line the info strip shows (h.warn, unless something louder set it)
const SIM_WARN_TEXT = { "ENGINE OUT": "ENGINE OUT - COLLECTIVE DOWN, FLARE LOW", "PULL UP": "PULL UP", "VRS": "VORTEX RING - FORWARD CYCLIC / LOWER COLLECTIVE",
                        "LOW RPM": "LOW ROTOR RPM - LOWER THE COLLECTIVE", "OVERTORQUE": "OVERTORQUE - EASE THE COLLECTIVE", "ENGINE": "ENGINE DAMAGED - LIMITED POWER" };
// one tick of the sim model in the air: collective, cyclic (rate command + SAS, or attitude targets from velHold), pedals, rotor RPM and
// torque, thrust along the disc, drag, gravity. Changes h.vel (the caller integrates the position, collisions and touchdown). Returns
// false when the airframe was lost on the way (overtorque damage).
function flightSim(h, inp, dt, bw) {
  const H = CONFIG.HELI, S = H.SIM, R = S.ROTOR, Y = S.YAW, Hd = S.HOLD, g = S.GRAV, M = h.M;
  const keys = inp.mode === "keys";
  let auto = null, autoAtt = false, autoColl = false;
  if (bw.w > 0) {                                  // the soft box: the stick is taken over (home, or down from the ceiling)
    const w = keys ? { vx: h.vel.x, vy: h.vel.y, vz: 0, yaw: inp.yaw } : inpToWant(h, inp);
    if (bw.kind === "z") { w.vz = Math.min(w.vz, -H.VS_MAX * bw.w); h.warn = "CEILING"; autoColl = true; autoAtt = !keys; }
    else {
      const d = Math.hypot(h.pos.x, h.pos.y) || 1, hx = -h.pos.x / d * H.BOUNDS.HOME_SPEED, hy = -h.pos.y / d * H.BOUNDS.HOME_SPEED;
      w.vx += (hx - w.vx) * bw.w; w.vy += (hy - w.vy) * bw.w; w.yaw = Math.atan2(hy, hx) * R2D;
      h.warn = "LEAVING THE VALLEY - TURNING BACK"; autoAtt = autoColl = true;
    }
    auto = velHold(h, w); h.hold = false;
    if (!h.soft) { h.soft = true; stats.softWall++; }
  } else {
    h.soft = false;
    if (!keys) { auto = velHold(h, inpToWant(h, inp)); autoAtt = autoColl = true; }
    else if (h.hold) {                             // hover hold (R): zero ground speed, the height it was set at (SPACE / CTRL move it)
      if (inp.coll) h.holdZ = h.pos.z;
      auto = velHold(h, { vx: 0, vy: 0, vz: inp.coll ? inp.coll * Hd.VZ : clampN((h.holdZ - h.pos.z) * Hd.ALT_K, -Hd.VZ, Hd.VZ), yaw: inp.yaw });
      autoAtt = !(inp.fwd || inp.side); autoColl = true;
    }
  }
  // engine out under the autopilot (letDown after the pilot left / went AFK, the soft wall): velHold would ask for a powered collective
  // and stall the rotor; fly the autorotation instead: collective down, then cushion with the rotor's energy near the ground (fix pass)
  if (h.engineOut && auto && autoColl) auto.coll = autorotColl(h);
  const fine = keys && !!inp.fine, lag = 1 - Math.exp(-dt / S.TAU);
  // collective: keys move it and it stays; the autopilot sets it
  if (autoColl) h.coll += clampN(auto.coll - h.coll, -2 * S.COLL_RATE * dt, 2 * S.COLL_RATE * dt);
  else if (keys) h.coll += (inp.coll || 0) * S.COLL_RATE * (fine ? S.COLL_FINE : 1) * dt;
  h.coll = clampN(h.coll, 0, 1);
  // cyclic: rate command with lag (keys), SAS back to level / into a coordinated bank when released, or attitude targets (autopilot)
  const etlF = clampN((h.ias - S.ETL.V0) / (S.ETL.V1 - S.ETL.V0), 0, 1);
  let pc, rc;
  if (autoAtt) {
    pc = clampN(Hd.ATT_K * (auto.pitch - h.pitch), -S.RATE_P, S.RATE_P);
    rc = clampN(Hd.ATT_K * (auto.roll - h.roll), -S.RATE_R, S.RATE_R);
    h.trimP = null; h.trimR = null;
  } else {
    const kf = fine ? S.FINE : 1, sas = S.ASSIST !== "off", A = S.SAS, TR = A.TRIM;
    const bankT = clampN(-A.TURN_COORD * etlF * Math.atan(h.ias * h.yRate * D2R / g) * R2D, -30, 30);
    // trim (fix pass, 16 Dec): above ETL a released cyclic holds the attitude the key left (attitude hold), so a cruise attitude can be
    // set with a few taps instead of pulsing W; below ETL x HYST (hover, low speed) SAS eases back to level as before
    h.trimOn = sas && !!TR && !!TR.ON && h.ias > S.ETL.V0 * (h.trimOn ? TR.HYST : 1);
    const pMax = S.RATE_P * A.RATE_MAX, rMax = S.RATE_R * A.RATE_MAX;
    // the attitude is captured only when the key comes up above ETL (a dive started from the hover is still levelled), at most TR.MAX
    const has = (x) => x !== null && x !== undefined;
    if (!h.trimOn) { h.trimP = null; h.trimR = null; }
    if (inp.fwd) { pc = inp.fwd * S.RATE_P * kf; h.trimP = null; h.trimKeyP = true; }
    else {
      if (h.trimKeyP && h.trimOn) h.trimP = clampN(h.pitch + h.pRate * S.TAU, -TR.MAX, TR.MAX);
      h.trimKeyP = false;
      pc = has(h.trimP) ? clampN(TR.K * (h.trimP - h.pitch), -pMax, pMax) : sas ? clampN(A.RETURN * -h.pitch, -pMax, pMax) : 0;
    }
    if (inp.side) { rc = inp.side * S.RATE_R * kf; h.trimR = null; h.trimKeyR = true; }
    else {
      if (h.trimKeyR && h.trimOn && TR.ROLL) h.trimR = clampN(h.roll + h.rRate * S.TAU, -TR.MAX, TR.MAX);
      h.trimKeyR = false;
      rc = has(h.trimR) ? clampN(TR.K * (h.trimR + bankT - h.roll), -rMax, rMax) : sas ? clampN(A.RETURN * (bankT - h.roll), -rMax, rMax) : 0;
    }
  }
  h.pRate += (pc - h.pRate) * lag; h.rRate += (rc - h.rRate) * lag;
  h.pitch += h.pRate * dt; h.roll += h.rRate * dt;
  if (Math.abs(h.pitch) > S.PITCH_MAX) { h.pitch = clampN(h.pitch, -S.PITCH_MAX, S.PITCH_MAX); h.pRate = 0; }
  if (Math.abs(h.roll) > S.ROLL_MAX) { h.roll = clampN(h.roll, -S.ROLL_MAX, S.ROLL_MAX); h.rRate = 0; }
  const B = angleBasis({ pitch: h.pitch * H.PITCH_SIGN, yaw: h.yaw, roll: h.roll * H.ROLL_SIGN });
  // airspeed, flow through the disc, lift terms, rotor RPM and torque
  const vzb = vdot(h.vel, B.u);
  h.ias = Math.hypot(h.vel.x, h.vel.y);            // horizontal airspeed: a vertical sink is not airspeed (fix pass; ETL / SAS use it too)
  const L = simLift(h, vzb, edgeSpeed(h, vzb), h.coll);
  const power = h.engineOut ? 0 : h.hp < S.ENGINE.WEAK_HP ? S.ENGINE.WEAK_POWER : 1;
  const load = h.coll * R.TQ_SCALE * h.nr;
  let dn;
  if (!h.engineOut) dn = R.GOV * (1 - h.nr) - R.DROOP * Math.max(0, load - R.AVAIL * power);
  else dn = (R.AR_DRIVE * Math.max(0, -vzb) / R.AR_REF - R.AR_LOAD * (0.2 + h.coll) * h.nr * h.nr) / R.I;
  h.nr = clampN(h.nr + dn * dt, 0, R.MAX);
  h.tq = h.engineOut ? 0 : load; h.vrs = L.vrs;
  // pedals: the nose follows the heading asked for (mouse), at most YAW.RATE x RPM, accelerating at YAW.ACC; the nose turns into the
  // relative wind above ETL (weathercock), and a collective jerk kicks the tail against the rotor's turn (torque)
  const gs = Math.hypot(h.vel.x, h.vel.y);
  const slipL = gs > 80 ? wrap180(Math.atan2(h.vel.y, h.vel.x) * R2D - h.yaw) : 0;     // + = the air comes from the left of the nose
  const yawT = auto && autoAtt && Number.isFinite(auto.yaw) ? auto.yaw : inp.yaw;
  let yc = clampN(wrap180(yawT - h.yaw) * Y.GAIN, -Y.RATE, Y.RATE) * clampN(h.nr, 0, 1);
  if (Math.abs(slipL) < 120) yc += Y.WEATHERCOCK * slipL * etlF;
  h.yRate += clampN(yc - h.yRate, -Y.ACC * dt, Y.ACC * dt);
  h.yRate += -(M.ROTOR_DIR || 1) * Y.TQ_KICK * (h.tq - h.tqPrev);
  h.tqPrev = h.tq;
  h.yaw = wrap180(h.yaw + h.yRate * dt);
  // thrust along the rotor axis, gravity, quadratic + linear drag per body axis
  const thrust = g * thrustRatio(h, L, h.coll);
  const vf = vdot(h.vel, B.f), vl = vdot(h.vel, B.l), vu = vzb, D = S.DRAG;
  const df = D.F * vf * Math.abs(vf) + D.LIN * vf, dl = D.S * vl * Math.abs(vl) + D.LIN * vl, du = D.V * vu * Math.abs(vu);
  h.vel = v3(h.vel.x + (B.u.x * thrust - B.f.x * df - B.l.x * dl - B.u.x * du) * dt,
             h.vel.y + (B.u.y * thrust - B.f.y * df - B.l.y * dl - B.u.y * du) * dt,
             h.vel.z + (B.u.z * thrust - g - B.f.z * df - B.l.z * dl - B.u.z * du) * dt);
  // overtorque: over TORQUE.WARN for GRACE s costs the airframe
  if (h.tq > S.TORQUE.WARN) {
    h.otT += dt;
    if (h.otT > S.TORQUE.GRACE) {
      h.otAcc += S.TORQUE.DMG * dt;
      if (h.otAcc >= 1) { const d = Math.floor(h.otAcc); h.otAcc -= d; stats.overtorque = (stats.overtorque || 0) + d; damageHeli(h, d, -1); if (h.state !== "flying") return false; }
    }
  } else h.otT = Math.max(0, h.otT - dt);
  // read-outs (HUD contract) and warnings
  h.vs = h.vel.z; h.slip = -slipL; h.hdg = ((90 - h.yaw) % 360 + 360) % 360;
  const W = [];
  if (h.engineOut) W.push("ENGINE OUT"); else if (power < 1) W.push("ENGINE");
  if (h.alt > 20 && h.vel.z < -S.PULLUP.VS && h.alt < -h.vel.z * S.PULLUP.T) W.push("PULL UP");
  if (h.vrs > 0.3) W.push("VRS");
  if (h.nr < R.LOW && !h.landed) W.push("LOW RPM");
  if (h.tq > S.TORQUE.WARN) W.push("OVERTORQUE");
  h.warns = W;
  if (!h.warn && W.length) { const order = ["ENGINE OUT", "PULL UP", "VRS", "LOW RPM", "OVERTORQUE", "ENGINE"]; h.warn = SIM_WARN_TEXT[order.find((k) => W.includes(k))]; }
  return true;
}
// the read-outs of the arcade model, so the instruments work with either model
function arcadeGauges(h) {
  const H = CONFIG.HELI;
  h.ias = Math.hypot(h.vel.x, h.vel.y); h.vs = h.vel.z; h.hdg = ((90 - h.yaw) % 360 + 360) % 360;
  const gs = Math.hypot(h.vel.x, h.vel.y);
  h.slip = gs > 80 ? -wrap180(Math.atan2(h.vel.y, h.vel.x) * R2D - h.yaw) : 0;
  h.coll = clampN(0.55 + 0.45 * h.vel.z / H.VS_MAX, 0, 1); h.nr = h.rotorSpeed; h.tq = h.coll * 0.9; h.warns = [];
}
// sim model on the ground: the collective follows the keys (a human) or goes down (a velocity request that does not climb); it leaves the
// ground when thrust beats weight by LAND.LIFT (or a request climbs), with the rotor up to speed and an engine
function simGround(h, inp, dt) {
  const S = CONFIG.HELI.SIM;
  h.nr = h.rotorSpeed; h.pitch = 0; h.roll = 0; h.pRate = 0; h.rRate = 0; h.yRate = 0; h.hold = false;
  h.ias = 0; h.vs = 0; h.slip = 0; h.hdg = ((90 - h.yaw) % 360 + 360) % 360; h.warns = h.engineOut ? ["ENGINE OUT"] : [];
  if (inp.mode === "keys") h.coll = clampN(h.coll + (inp.coll || 0) * S.COLL_RATE * (inp.fine ? S.COLL_FINE : 1) * dt, 0, 1);
  else if (!(inp.coll > 0.1)) h.coll = Math.max(0, h.coll - 2 * S.COLL_RATE * dt);
  h.tq = h.coll * S.ROTOR.TQ_SCALE * h.nr; h.tqPrev = h.tq;
  if (h.engineOut || h.rotorSpeed <= 0.9) return false;
  if (inp.mode === "keys") return thrustRatio(h, simLift(h, 0, 0, h.coll), h.coll) > S.LAND.LIFT;
  if (inp.coll > 0.1) { h.coll = clampN(collFor(h, 60, simLift(h, 0, 0, 0.6), 1), 0, S.HOLD.COLL_MAX); return true; }
  return false;
}
// a survived autorotation: the crew gets out; the airframe is scuttled after ENGINE.SCUTTLE s (sooner once nobody is aboard)
function tickDowned(h) {
  const E = CONFIG.HELI.SIM.ENGINE;
  if (!h.downAt) {
    h.downAt = TNOW; stats.autoLandings = (stats.autoLandings || 0) + 1;
    for (const s of h.seats) if (s.slot >= 0) toastSlot(s.slot, "AUTOROTATION LANDING - GET OUT (E)", 5);
  }
  if (TNOW - h.downAt < (humansAboard(h) ? E.SCUTTLE : 3)) return;
  for (const s of h.seats) {
    if (s.slot < 0) continue;
    const q = players.get(s.slot), pw = pawnOf(s.slot);
    if (q) leaveHeli(q, pw, ""); else s.slot = -1;
  }
  explodeHeli(h, true);
}
function tickHeli(h, dt) {
  const H = CONFIG.HELI, sim = simOn();
  if (!h.ent) return;
  h.tick++;
  if (h.state === "dead") {
    if (h.wreckOut && TNOW >= h.wreckUntil) hideWreck(h);
    if (TNOW >= h.respawnAt) { hideWreck(h); respawnHeli(h); }
    return;
  }
  if (h.state === "crashing") { tickCrash(h, dt); return; }
  let inp = h.inp; h.inp = null;
  const piloted = !!inp;
  if (!inp) inp = h.landed ? { fwd: 0, side: 0, coll: 0, yaw: h.yaw, fire: false, aim: null, spread: 0 } : letDown(h);
  // rotor
  const wantSpin = (piloted || !h.landed) && !(h.engineOut && h.landed) ? 1 : 0;
  h.rotorSpeed += clampN(wantSpin - h.rotorSpeed, -dt / H.SPOOL, dt / H.SPOOL);
  if (sim && !h.landed) h.rotorSpeed = clampN(h.nr, 0, 1);
  setEngine(h, h.rotorSpeed > 0.05 && !h.engineOut);
  setAnim(h, false);
  if (h.rotorSpeed > 0) h.spin = (h.spin + H.ROTOR_RPM * h.rotorSpeed * dt) % 360;
  h.warn = "";
  if (h.landed) {
    h.alt = 0; h.speed = 0;
    if (h.engineOut) { tickDowned(h); if (h.state === "dead") return; }
    const lift = sim ? simGround(h, inp, dt) : inp.coll > 0.1 && h.rotorSpeed > 0.9;
    if (!sim) arcadeGauges(h);
    if (lift) {
      h.landed = false; h.state = "flying"; h.vel = v3(0, 0, sim ? 40 : 60); h.padT = 0; h.idleT = 0; h.flights++; stats.flights++;
      if (!h.firstFlightAt) h.firstFlightAt = TNOW;
    } else {
      // on the own pad: repair and re-arm
      if (dist2(h.pos, h.pad.pos) < H.PAD_RADIUS && !h.engineOut) {
        h.padT += dt;
        if (h.padT >= H.REPAIR_TIME && h.hp < h.maxHp) { h.hp = h.maxHp; stats.padRepairs++; setSmoke(h, false); for (const s of h.seats) if (s.slot >= 0) toastSlot(s.slot, "Repaired", 2); }
        if (h.rockets < h.M.ROCKETS) { h.rearmAcc += h.M.ROCKETS * dt / (h.M.REARM_TIME || H.REARM_TIME); if (h.rearmAcc >= 2) { h.rearmAcc -= 2; h.rockets = Math.min(h.M.ROCKETS, h.rockets + 2); stats.padRearms++; } }
        h.warn = h.hp < h.maxHp ? "PAD: REPAIR " + Math.max(0, H.REPAIR_TIME - h.padT).toFixed(0) + " s" : h.rockets < h.M.ROCKETS ? "PAD: RE-ARMING " + h.rockets + "/" + h.M.ROCKETS : "";
        h.idleT = 0;
      } else {
        if (h.engineOut) h.warn = "ENGINE OUT - GET OUT (E)";
        else if (inp.coll > 0.1 && h.rotorSpeed < 0.9) h.warn = "ROTOR " + Math.round(h.rotorSpeed * 100) + " %";
        // left in the field with no human aboard and no pilot assigned (the pilot quit, changed role or went AFK): the ground crew fetch
        // it (an AI gunner sitting in it no longer keeps it out there all round: he comes along). Its pilot back on his pad, alive and on
        // foot (he died in the air and redeployed while it let itself down somewhere): it is fetched for him at once (review 2)
        const r = h.owner >= 0 ? rosterAt[h.owner] : null, op = r ? r.p : null;
        const waiting = !!op && r.alive && op.deployed && !op.heli && op.mount < 0 && dist2(r.pos, h.pad.pos) < H.PAD_RADIUS + 340 && dist2(r.pos, h.pos) > H.BOARD_RADIUS;
        if (humansAboard(h) === 0 && (h.owner < 0 || waiting) && !h.engineOut) {
          h.idleT += dt;
          if (h.idleT >= (waiting ? H.FETCH : H.ABANDON)) { recallHeli(h); if (waiting) { stats.fetched++; toast(op, "Your " + h.M.label + " is back on the pad", 4); } return; }
        } else h.idleT = 0;
      }
      if (sim && inp.mode === "keys" && !h.warn && h.rotorSpeed >= 0.9 && h.coll > 0.05) h.warn = "COLLECTIVE " + Math.round(h.coll * 100) + " %   LIFT AT ~" + Math.round(100 * hoverColl(h)) + " %";
      if (h.rotorSpeed > 0 && (h.rotor || h.tail)) placeHeli(h, false);
      setDust(h, false);
      return;
    }
  }
  const bw = heliBounds(h);
  if (sim) {
    if (!flightSim(h, inp, dt, bw)) return;
  } else {
    // pedals: the nose follows the wanted yaw
    h.yaw = wrap180(h.yaw + clampN(wrap180(inp.yaw - h.yaw) * H.YAW_GAIN, -H.YAW_RATE, H.YAW_RATE) * dt);
    // cyclic: wanted ground velocity in the heading frame
    const cy = Math.cos(h.yaw * D2R), sy = Math.sin(h.yaw * D2R);
    const tf = inp.fwd >= 0 ? inp.fwd * H.V_FWD : inp.fwd * H.V_BACK, ts = inp.side * H.V_SIDE;
    let tx = cy * tf + sy * ts, ty = sy * tf - cy * ts, vsT = inp.coll * H.VS_MAX;
    if (bw.w > 0) {
      if (bw.kind === "z") { vsT = Math.min(vsT, -H.VS_MAX * bw.w); h.warn = "CEILING"; }
      else { const d = Math.hypot(h.pos.x, h.pos.y) || 1; tx += (-h.pos.x / d * H.BOUNDS.HOME_SPEED - tx) * bw.w; ty += (-h.pos.y / d * H.BOUNDS.HOME_SPEED - ty) * bw.w; h.warn = "LEAVING THE VALLEY - TURNING BACK"; }
      if (!h.soft) { h.soft = true; stats.softWall++; }
    } else h.soft = false;
    const ax = (tx - h.vel.x) * H.ACCEL, ay = (ty - h.vel.y) * H.ACCEL, k = Math.min(1, H.ACCEL * dt);
    h.vel.x += (tx - h.vel.x) * k; h.vel.y += (ty - h.vel.y) * k;
    h.vel.z += (vsT - h.vel.z) * Math.min(1, dt / (inp.coll !== 0 || bw.kind === "z" ? H.VS_EASE : H.VS_SETTLE));
    // the body tilts into the acceleration and a little with the speed
    const vf = h.vel.x * cy + h.vel.y * sy, vr = h.vel.x * sy - h.vel.y * cy, af = ax * cy + ay * sy, ar = ax * sy - ay * cy;
    const pT = H.TILT_PITCH * clampN(H.TILT_ACC * af / (H.V_FWD * H.ACCEL) + (1 - H.TILT_ACC) * vf / H.V_FWD, -1, 1);
    const rT = H.TILT_ROLL * clampN(H.TILT_ACC * ar / (H.V_SIDE * H.ACCEL) + (1 - H.TILT_ACC) * vr / H.V_SIDE, -1, 1);
    h.pitch += clampN(pT - h.pitch, -H.TILT_RATE * dt, H.TILT_RATE * dt);
    h.roll += clampN(rT - h.roll, -H.TILT_RATE * dt, H.TILT_RATE * dt);
    arcadeGauges(h);
  }
  // ground under the skids; ground effect (the sim model has its own, in the lift)
  h.gz = groundZ(h.pos.x, h.pos.y, h.pos.z + 150);
  h.overWater = h.gz < WATER_Z;                      // the river: the surface is the floor, and there is no landing on it
  if (h.overWater) h.gz = WATER_Z;
  h.alt = Math.max(0, h.pos.z - h.gz);
  if (!sim && h.alt < H.GE_ALT && h.vel.z < -H.GE_VS) h.vel.z = -H.GE_VS;
  const speed = vlen(h.vel);
  h.speed = Math.hypot(h.vel.x, h.vel.y);
  let np = vadd(h.pos, h.vel, dt);
  if (!finiteV(np) || Math.abs(np.x) > AIRX + H.BOUNDS.HARD || Math.abs(np.y) > AIRY + H.BOUNDS.HARD || np.z > AIRZ + H.BOUNDS.HARD) { h.pos.z = Math.min(h.pos.z, AIRZ + H.BOUNDS.HARD); explodeHeli(h); return; }
  // the airframe against the world along its velocity (floors are the landing code's business)
  if (speed > 30) {
    const dir = vscale(h.vel, 1 / speed), c = v3(h.pos.x, h.pos.y, h.pos.z + H.BODY_UP);
    let tr; try { tr = Instance.TraceLine({ start: c, end: vadd(c, dir, speed * dt + H.BODY_AHEAD * (h.speed / speed)), ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
    if (tr && tr.didHit && !(tr.normal && tr.normal.z > 0.7)) {
      damageHeli(h, H.HIT_BASE + speed / H.HIT_DIV, -1);
      if (h.state !== "flying") return;
      h.vel = v3(-h.vel.x * 0.35, -h.vel.y * 0.35, Math.max(h.vel.z, 0) * 0.5);
      np = v3(h.pos.x, h.pos.y, h.pos.z);
      h.warn = "COLLISION";
    }
  }
  // rotor disc: two of the four blade-tip traces per tick
  if (h.alt > H.ROTOR_MIN_ALT && TNOW >= h.rotorHitAt) {
    const m = v3(np.x, np.y, np.z + h.groundOff + h.M.ROTOR_Z), R = h.M.ROTOR_R;
    for (let q = 0; q < 2; q++) {
      const a = (h.yaw + 45 + (h.tick % 2) * 90 + q * 180) * D2R, dx = Math.cos(a), dy = Math.sin(a);
      let tr; try { tr = Instance.TraceLine({ start: m, end: v3(m.x + dx * R, m.y + dy * R, m.z), ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
      if (tr && tr.didHit) {
        h.rotorHitAt = TNOW + H.ROTOR_COOLDOWN;
        damageHeli(h, H.ROTOR_DAMAGE, -1);
        if (h.state !== "flying") return;
        h.vel.x = -dx * 160; h.vel.y = -dy * 160; h.warn = "ROTOR STRIKE";
        break;
      }
    }
  }
  // touchdown. Arcade: total speed and tilt. Sim: sink rate, ground speed and tilt separately (engine out: the wider autorotation window)
  if (np.z <= h.gz && h.vel.z <= 0) {
    const tilt = Math.max(Math.abs(h.pitch), Math.abs(h.roll));
    if (h.overWater) { h.pos = v3(np.x, np.y, h.gz); h.hp = 0; stats.ditched++; for (const s of h.seats) if (s.slot >= 0) toastSlot(s.slot, "DITCHED IN THE RIVER", 3); explodeHeli(h); return; }
    const LD = H.SIM.LAND;
    const soft = !sim ? tilt < H.LAND_TILT && speed < H.LAND_SPEED
               : h.engineOut ? -h.vel.z < LD.AR_VS && h.speed < LD.AR_GS && tilt < LD.AR_TILT
               : -h.vel.z < LD.VS && h.speed < LD.GS && tilt < LD.TILT;
    if (soft) {
      h.pos = v3(np.x, np.y, h.gz); h.vel = v3(0, 0, 0); h.pitch = 0; h.roll = 0; h.landed = true; h.state = "parked"; h.alt = 0; h.speed = 0; h.padT = 0;
      h.pRate = 0; h.rRate = 0; h.yRate = 0; h.hold = false;
      placeHeli(h, false); placeRiders(h, false); setDust(h, false);
      stats.landings++;
      return;
    }
    if (H.SIM.DEBUG) Console.Log("[heli] hard touchdown " + h.tag + " sink " + Math.round(-h.vel.z) + " gs " + Math.round(h.speed) + " tilt " + Math.round(tilt) + " pilot " + (h.seats[0].slot >= 0 ? ((players.get(h.seats[0].slot) || {}).bot ? "bot" : "human") : "none") + (h.engineOut ? " engine out" : "") + " hp " + Math.round(h.hp));
    if (h.engineOut) { h.pos = v3(np.x, np.y, h.gz); stats.crashLandings++; explodeHeli(h); return; }
    const dmg = H.CRASH_BASE + speed / H.CRASH_DIV;
    if (dmg > H.CRASH_KILL) { h.pos = v3(np.x, np.y, h.gz); h.hp = 0; stats.crashLandings++; explodeHeli(h); return; }
    stats.hardLandings++;
    damageHeli(h, dmg, -1);
    if (h.state !== "flying") { if (h.state === "crashing") { h.pos = v3(np.x, np.y, h.gz); explodeHeli(h); } return; }
    np.z = h.gz + 2; h.vel = v3(h.vel.x * 0.4, h.vel.y * 0.4, 90); h.warn = "HARD LANDING";
    if (sim) { h.pRate = 0; h.rRate = 0; h.pitch *= 0.5; h.roll *= 0.5; }
  }
  h.pos = np;
  placeHeli(h, false);
  placeRiders(h, false);
  // rockets; the pilot's own gun (chin gun with the gunner seat empty, the slick's nose gun)
  if (inp.fire && inp.aim && h.M.ROCKETS) fireRockets(h, pawnOf(h.seats[0].slot), inp.aim, inp.spread, !!inp.fixed);
  if (h.M.PILOT_GUN && h.seats[0].slot >= 0) tickPilotGun(h, inp, dt);
  // effects that follow the airframe
  if (h.smoking && h.tick % 2 === 0) { const sm = ent("mv_heli_smoke_" + h.tag); if (sm) { try { sm.Teleport({ position: v3(np.x, np.y, np.z + h.groundOff + 90) }); } catch (e) {} } }
  const dusty = h.alt < H.DUST_ALT && h.rotorSpeed > 0.5;
  if (dusty && h.tick % 8 === 0) { const du = ent("mv_heli_dust_" + h.tag); if (du) { try { du.Teleport({ position: v3(np.x, np.y, h.gz + 4) }); } catch (e) {} } }
  setDust(h, dusty);
  if (!h.warn && h.hp < H.SMOKE_HP) h.warn = "DAMAGED - RETURN TO THE PAD";
}
// the collective that hovers this helicopter in ground effect (the boarding hint)
function hoverColl(h) { return clampN(collFor(h, 0, simLift(h, 0, 0, 0.6), 1), 0, 1); }
function tickCrash(h, dt) {
  const H = CONFIG.HELI, t = TNOW - h.crashT;
  h.yaw = wrap180(h.yaw + H.SPIN_RATE * Math.min(1, t / 0.8) * dt);
  h.rotorSpeed = Math.max(0.15, 1 - t / H.SPINDOWN);
  h.spin = (h.spin + H.ROTOR_RPM * h.rotorSpeed * dt) % 360;
  if (t < H.SPINDOWN) h.vel.z += (-220 - h.vel.z) * Math.min(1, dt * 1.5); else h.vel.z -= H.GRAVITY * dt;
  h.vel.x *= 1 - 0.4 * dt; h.vel.y *= 1 - 0.4 * dt;
  h.roll = clampN(h.roll + 25 * dt, -40, 40); h.pitch = clampN(h.pitch + 12 * dt, -30, 30);
  const np = vadd(h.pos, h.vel, dt);
  h.gz = Math.max(WATER_Z, groundZ(h.pos.x, h.pos.y, h.pos.z + 150));
  h.alt = Math.max(0, h.pos.z - h.gz); h.speed = Math.hypot(h.vel.x, h.vel.y);
  let wall = false;
  if (h.speed > 60) {
    const c = v3(h.pos.x, h.pos.y, h.pos.z + H.BODY_UP), d = vnorm(v3(h.vel.x, h.vel.y, 0));
    let tr; try { tr = Instance.TraceLine({ start: c, end: vadd(c, d, h.speed * dt + 100), ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
    wall = !!(tr && tr.didHit);
  }
  if (!finiteV(np) || np.z <= h.gz || wall || t > 20) { h.pos = v3(h.pos.x, h.pos.y, Math.max(h.gz, Math.min(h.pos.z, np.z))); explodeHeli(h); return; }
  h.pos = np;
  placeHeli(h, false);
  placeRiders(h, false);
  if (h.tick % 2 === 0) { const sm = ent("mv_heli_smoke_" + h.tag); if (sm) { try { sm.Teleport({ position: v3(np.x, np.y, np.z + h.groundOff + 90) }); } catch (e) {} } }
}

// ------------------------------------------------------------------ a seated player's tick (pilot keys, gunner, rider)
// Pilot keys (sim model, docs/HELI_SIM.md): W/S cyclic pitch, A/D cyclic roll, SPACE/CTRL collective (it stays), mouse = pedals (heading),
// SHIFT = free look (the heading holds while the mouse looks around), SHIFT + SPACE / CTRL = fine collective, R = hover hold, F = cockpit / chase,
// MOUSE1 = rockets (gunships) or the nose gun (the slick), MOUSE2 = the chin gun (Apache, gunner seat empty), E = out when landed.
function tickSeat(p, pawn, dt, pressed, held) {
  const h = p.heli, H = CONFIG.HELI, s = h.seats[p.seat], sim = simOn();
  if (!h.ent || h.state === "dead") { leaveHeli(p, pawn, ""); return; }
  const eye = eyeOf(pawn);
  if (s.kind === "pilot") {
    const fireKey = (held & CSInputs.ATTACK) !== 0, altKey = (held & CSInputs.ATTACK2) !== 0, PG = h.M.PILOT_GUN;
    // MOUSE1 = rockets (gunships) or the nose gun (the slick); MOUSE2 = the chin gun (Apache, gunner seat empty)
    const gunKey = PG === "chin" ? altKey : PG ? fireKey : false;
    // F: cockpit <-> chase (only in the pilot seat: on foot F is the armory)
    if (pressed & CSInputs.LOOK_AT_WEAPON) {
      p.heliView = p.camKind === "cockpit" ? "chase" : "cockpit";
      setSeatCamera(p, pawn, h);
      toast(p, p.camKind === "cockpit" ? "Cockpit view (F: chase)" : "Chase view (F: cockpit)", 2);
    }
    const fwd = ((held & CSInputs.FORWARD) ? 1 : 0) - ((held & CSInputs.BACK) ? 1 : 0), side = ((held & CSInputs.RIGHT) ? 1 : 0) - ((held & CSInputs.LEFT) ? 1 : 0);
    // SHIFT: free look (sim): the pedals hold the heading it had when SHIFT went down, the cyclic keeps its full rate. SHIFT with
    // SPACE / CTRL: fine collective (and fine cyclic while both are held). Fix pass 16 Dec: SHIFT used to cut every rate to 35 %, so a
    // glance round could not be combined with a full-rate correction.
    const look = (held & CSInputs.WALK) !== 0, fine = look && (held & (CSInputs.JUMP | CSInputs.DUCK)) !== 0;
    if (sim && look) { if (h.lookYaw === undefined) h.lookYaw = h.yaw; } else h.lookYaw = undefined;
    // R: hover hold (sim). Any cyclic key lets go of it
    if (sim && (pressed & CSInputs.RELOAD) && !p.afk) {
      h.hold = !h.hold && !h.landed && !h.engineOut;
      if (h.hold) h.holdZ = h.pos.z;
      toast(p, h.hold ? "HOVER HOLD (R: off, WASD takes over)" : h.landed ? "Hover hold: in the air only" : "Hover hold off", 2);
    }
    if (h.hold && (fwd || side)) { h.hold = false; toast(p, "Hover hold off", 1.5); }
    const camPos = pilotCam(p, h, eye), aimPt = h.landed ? null : pilotAimPoint(p, h, eye);
    let rdir = null;
    if (sim && h.M.ROCKETS && aimPt) {
      rdir = rocketDir(h, aimPt);
      if (h.tick % H.SIGHT.CCIP_EVERY === 0 || !h.ccip) h.ccip = rocketCCIP(h, rdir);
    } else h.ccip = null;
    if (!p.afk) h.inp = { mode: "keys", fwd, side, coll: ((held & CSInputs.JUMP) ? 1 : 0) - ((held & CSInputs.DUCK) ? 1 : 0), fine,
              yaw: h.lookYaw !== undefined ? h.lookYaw : eye.yaw, fire: fireKey && h.M.ROCKETS > 0,
              aim: fireKey && h.M.ROCKETS && aimPt ? (rdir || pilotAim(p, h, eye)) : null, fixed: !!rdir, spread: 0,
              gun: gunKey, gunAt: aimPt };
    // an AFK pilot (no key, no look for AFK.TIME): the stick is let go so it does not fly on with the last keys held. It settles and
    // lets down; over the river it creeps to the bank first (a landing on water is a ditching). tickAfk takes him out once it is down.
    else { h.inp = letDown(h); h.hold = false; }
    // a trigger that does nothing says why, now and then (playtest 1: "helicopters need weapons")
    if ((pressed & (CSInputs.ATTACK | CSInputs.ATTACK2)) && TNOW - p.gunNote > 4) {
      const why = h.landed && (fireKey || gunKey) ? "Weapons fire in the air"
                : fireKey && !h.M.ROCKETS && !(PG && PG !== "chin") ? "No pilot gun: the door gunner fires"
                : fireKey && h.M.ROCKETS && h.rockets < 2 ? "Rockets empty: re-arm on your pad"
                : altKey && PG === "chin" && !pilotGun(h) ? "Your gunner has the chin gun" : "";
      if (why) { p.gunNote = TNOW; toast(p, why, 3); }
    }
    easeCamera(p, h, dt);
    h.view = p.camKind === "cockpit" ? "cockpit" : "chase";
    if (pressed & CSInputs.USE) {
      if (h.landed) { leaveHeli(p, pawn, ""); return; }
      toast(p, sim ? "Land first: CTRL lowers the collective" : "Land first: CTRL takes you down", 2);
    }
    pilotSight(p, h, eye, camPos);
  } else {
    if (s.kind === "gunner") {
      if (pressed & CSInputs.RELOAD) gunReload(h.gun, h.M.GUN);
      if (p.heldGun && (h.tick + p.slot) % 8 === 0) keepHeldGun(p, pawn);
      const camPos = gunEye(h), r = tickHeliGun(h, pawn, p.team, eye, (held & CSInputs.ATTACK) !== 0, dt, undefined, camPos);
      gunnerSight(p, h, eye, camPos, r);
    }
    if (pressed & CSInputs.USE) { leaveHeli(p, pawn, ""); return; }
  }
  drawFlight(p, h, s);
}
