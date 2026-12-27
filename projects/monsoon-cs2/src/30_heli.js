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
  heliModelData(kind, M);
  if ((CONFIG.HELI.RIDERS || {})[kind] === false) M.SEATS = M.SEATS.filter((s) => s.kind !== "rider");      // (26 Dec, skink52: "The Apache has no riders": 09_cfg_gunseat.js)
  return M;
}
function heliModelData(kind, M) {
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
      // (23 Dec) a body of ours with a cockpit of its own (M.OURS, 09_cfg_guns.js): its eyes, and no gun part cut from the converted hull
      if (M.OURS && typeof D.model === "string" && !D.model.includes("/ext/")) { M.EYE_REL = M.OURS.EYE_REL; M.GUN.EYE = M.OURS.GUN_EYE; M.GUN.PART = null; }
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
// overhaul 2: one live helicopter a side (CONFIG.HELI.PER_SIDE). The pads are ranked by how early their airframe comes in
// CONFIG.HELI.PREFER[team] (then by pad number; a pad whose prop is missing last); the first PER_SIDE are live, the others' hull / rotor /
// tail / wreck props are parked out of the world and their pads are kept as landing spots (any own pad repairs and re-arms: h.pads).
// (PT9) the pad count comes from the layout (padCount: 2 a side from the PT9 layout, 3 on older builds), and reserve = the pad of the
// second helicopter (CONFIG.HELI.SECOND, 04_cfg_heli2.js): SECOND.PAD[team] when that pad has its prop (never taken as a live pad then),
// else the best spare by SECOND.PREFER, then pad number. Empty when SECOND is off or every pad is live.
function padCount(team) {
  const lay = LAYOUT[tagOf(team)], n = lay && Array.isArray(lay.pads) ? lay.pads.length : 0;
  return n > 0 ? n : CONFIG.HELI.COUNT || 3;
}
function activePads(team) {
  const H = CONFIG.HELI, S = H.SECOND, count = padCount(team), per = Math.max(1, Math.min(count, H.PER_SIDE || count)), pref = (H.PREFER || {})[team] || [];
  const all = [];
  for (let n = 1; n <= count; n++) {
    const kind = heliKind(team, n), r = pref.indexOf(kind);
    all.push({ n, kind, has: !!ent("mv_heli_" + tagOf(team) + "_" + n), rank: r < 0 ? 99 : r });
  }
  let order = all.slice().sort((a, b) => (a.has === b.has ? 0 : a.has ? -1 : 1) || a.rank - b.rank || a.n - b.n);
  let reserve = [];
  if (S && S.ON && count > per && all.filter((q) => q.has).length > per) {
    const want = (S.PAD || {})[team], forced = all.find((q) => q.n === want && q.has);
    if (forced) { order = order.filter((q) => q !== forced); reserve = [forced.n]; }
    else {
      const sp = (S.PREFER || {})[team] || [], rk = (q) => { const i = sp.indexOf(q.kind); return i < 0 ? 99 : i; };
      const r = order.slice(per).filter((q) => q.has).sort((a, b) => rk(a) - rk(b) || a.n - b.n)[0];
      if (r) reserve = [r.n];
    }
  }
  return { live: order.slice(0, per).map((q) => q.n).sort((a, b) => a - b), all: all.map((q) => q.n), reserve };      // (live ones in pad order)
}
function padPosOf(team, n) {
  const tag = tagOf(team) + "_" + n, padE = ent("mv_pad_" + tag), e = ent("mv_heli_" + tag), lay = LAYOUT[tagOf(team)];
  return padE ? padE.GetAbsOrigin() : e ? e.GetAbsOrigin() : lay.pads && lay.pads[n - 1] ? v3(lay.pads[n - 1][0], lay.pads[n - 1][1], lay.z) : null;
}
function parkSpare(team, n) {
  const tag = tagOf(team) + "_" + n, M = heliModel(heliKind(team, n));
  parkEnt(ent("mv_heli_" + tag), 20 + n + team * 4); parkEnt(ent("mv_wreck_" + tag), 50 + n + team * 4);
  parkEnt(ent("mv_dgun_" + tag), 60 + n + (team === CT ? 8 : 0));
  if (M && !M.ANIMATED) { parkEnt(ent("mv_rotor_" + tag), 30 + n + (team === CT ? 8 : 0)); parkEnt(ent("mv_tail_" + tag), 40 + n + (team === CT ? 8 : 0)); }
  stats.heliSpares = (stats.heliSpares || 0) + 1;
}
// (PT9) the second helicopter a side (CONFIG.HELI.SECOND): the locked reserve airframe per side, whether it is up this round, and the
// round it was judged for
const heliReserve = { 2: null, 3: null };
let secondUp = { 2: false, 3: false }, secondRound = -1;
// one airframe on pad n, its props measured where the map placed them (before any park). pads: this pad first, then the extra
// landing pads (overhaul 2: the spares; PT9: the reserve's are every other own pad)
function makeHeli(team, n, extra) {
  const H = CONFIG.HELI, tag = tagOf(team) + "_" + n, name = "mv_heli_" + tag;
  const e = need(name), padE = need("mv_pad_" + tag);
  const kind = heliKind(team, n), M = heliModel(kind);
  const lay = LAYOUT[tagOf(team)];
  const padPos = padE ? padE.GetAbsOrigin() : (e ? e.GetAbsOrigin() : v3(lay.pads[n - 1][0], lay.pads[n - 1][1], lay.z));
  const yaw = Number.isFinite(lay.pad_yaw) ? lay.pad_yaw : 0;
  const spare = extra.map((k) => padPosOf(team, k)).filter((q) => !!q);
  const h = { team, home: team, homePad: null, homePads: null, stolen: false, n, tag, name, ent: e, kind, M, pad: { pos: padPos, yaw }, pads: [padPos].concat(spare), groundOff: 0,
              snd: null, aud: null,
              rotor: M.ANIMATED ? undefined : need("mv_rotor_" + tag), tail: M.ANIMATED ? undefined : need("mv_tail_" + tag), hubOff: M.HUB, tailOff: M.TAIL,
              dgun: M.GUN.PART ? ent("mv_dgun_" + tag) : undefined, dgunSent: undefined, look: null,      // (the gun part: 09_cfg_guns.js PART; optional)
              wreck: need("mv_wreck_" + tag), owner: -1, yieldTo: -1, dmgAt: -99,
              state: "parked", landed: true, pos: v3(padPos.x, padPos.y, padPos.z), vel: v3(0, 0, 0), yaw, pitch: 0, roll: 0,
              hp: M.HEALTH || H.HEALTH, maxHp: M.HEALTH || H.HEALTH, rockets: M.ROCKETS, rearmAcc: 0, rocketAt: 0, podI: 0, brg: 0, brgAt: 0,
              msl: M.MSL ? M.MSL.COUNT | 0 : 0, mslAt: 0, mslI: 0, mslAcc: 0, mslTgt: null, mslSince: 0, mslSt: "off", mslStAt: 0, exitNoteAt: -9, mslAim: null, lockedAt: 0, mslInAt: 0,
              seats: M.SEATS.map((s) => ({ kind: s.kind, off: s.off, slot: -1 })),
              gun: gunFresh(),
              rotorSpeed: 0, spin: 0, anim: "", rateSent: -1, pgun: gunFresh(), engine: false, engineSet: false, smoking: false, dust: false,
              angSent: undefined, rotSent: undefined, tailSent: undefined, B: angleBasis({ pitch: 0, yaw, roll: 0 }),
              lastHitBy: -1, lastHitAt: -99, lastSrc: "", rotorHitAt: 0, padT: 0, crashT: 0, respawnAt: 0, wreckUntil: 0, wreckOut: false,
              guardUntil: 0, idleT: 0, firstFlightAt: 0, overWater: false, soft: false,
              tick: n * 3 + team, gz: padPos.z, alt: 0, speed: 0, inp: null, ai: null, warn: "", flights: 0 };
  simReset(h);
  const eo0 = e ? e.GetAbsOrigin() : null;
  // (PT9 review) measured only while the hull stands on its pad as the map placed it: a script reload (OnScriptReload -> loadPoints) finds
  // a parked reserve at PARK_Z or an airframe in flight, which gave a groundOff up to 120 and a wrong hub; defaults then (the map puts
  // every hull at its pad's z, groundOff 0)
  if (e && eo0 && dist2(eo0, padPos) < 64 && Math.abs(eo0.z - padPos.z) < 130) {
    // how high the model's origin sits over the pad as placed, and where the Hip's rotor props are on it
    const eo = eo0;
    h.groundOff = clampN(eo.z - padPos.z, 0, 120);
    const org = v3(padPos.x, padPos.y, padPos.z + h.groundOff);
    if (h.rotor) { const o = toLocal(org, h.B, h.rotor.GetAbsOrigin()); if (Math.hypot(o[0], o[1], o[2]) < 900 && o[2] > 20) h.hubOff = o; }
    if (h.tail) { const o = toLocal(org, h.B, h.tail.GetAbsOrigin()); if (Math.hypot(o[0], o[1], o[2]) < 900 && o[2] > 20) h.tailOff = o; }
  }
  return h;
}
function loadHelis() {
  helis[T] = []; helis[CT] = []; allHelis = []; heliByName.clear();
  heliReserve[T] = null; heliReserve[CT] = null; secondUp = { 2: false, 3: false };
  const ign = [];
  const ignore = (h) => { ign.push(h.ent); if (h.rotor) ign.push(h.rotor); if (h.tail) ign.push(h.tail); if (h.dgun) ign.push(h.dgun); if (h.wreck) ign.push(h.wreck); };
  for (const team of TEAMS) {
    const AP = activePads(team), res = AP.reserve || [];
    for (const n0 of AP.all) if (!AP.live.includes(n0) && !res.includes(n0)) parkSpare(team, n0);
    for (const n of AP.live) {
      const h = makeHeli(team, n, AP.all.filter((k) => !AP.live.includes(k)));     // its landing pads: its own and every pad with no live airframe
      if (h.ent) {
        heliByName.set(h.name, h);
        ignore(h);
        placeHeli(h, true);
        setAnim(h, true);
        heliSoundLoad(h);
      }
      helis[team].push(h); allHelis.push(h);
    }
    // (PT9) the reserve: measured on its pad, then parked and locked until tickSecondHeli unlocks it
    for (const n of res) {
      const h = makeHeli(team, n, AP.all.filter((k) => k !== n));
      h.reserve = true; h.locked = true;
      if (h.ent) { heliByName.set(h.name, h); ignore(h); heliSoundLoad(h); }
      heliReserve[team] = h;
      parkSpare(team, n);
    }
  }
  hitIgnore = ign;
}
// (PT9 issue 7) every think (90_main, after tickStolen): a side whose OWN tickets are under SECOND.BELOW in the battle phase, or that is
// more than SECOND.BEHIND tickets behind, gets its reserve airframe. Waits while another airframe (a live one, a stolen one) stands on the reserve pad. A new round seen
// here (game.round changed) relocks first, in case resetRound's own call is missing. Safe with no reserve (no prop, SECOND off).
// (skink52, 22 Dec) may the side have its second airframe? held: it has it, so the gap may close by BEHIND_HYST before the answer changes
function secondDue(team, held) {
  const S = CONFIG.HELI.SECOND, own = game.tickets[team];
  return own < S.BELOW || (S.BEHIND > 0 && game.tickets[otherTeam(team)] - own > S.BEHIND - (held ? S.BEHIND_HYST || 0 : 0));
}
function tickSecondHeli() {
  const S = CONFIG.HELI.SECOND;
  if (!S || !S.ON) return;
  if (game.round !== secondRound) { if (secondRound >= 0) relockSecond(); secondRound = game.round; }
  if (game.over || game.phase !== "battle") return;
  for (const team of TEAMS) {
    const h = heliReserve[team];
    if (!h || !h.ent) continue;
    // lost (its wreck gone) after the gap closed again: no replacement
    if (secondUp[team] && !h.locked && h.state === "dead" && !h.wreckOut && !secondDue(team, true)) {
      const q = h.owner >= 0 ? players.get(h.owner) : null;
      const due = h.respawnAt;
      relockOne(team);
      h.secondAt = due;                              // (join review: the gap opening again brings the next one no sooner than a replacement would have come)
      if (q && q.bot && q.aiRole === "pilot") aiRelease(q, true);
      stats.secondEnded = (stats.secondEnded || 0) + 1;
      feed(team, "Second " + h.M.label + " not replaced", "", false);
      continue;
    }
    if (!h.locked || secondUp[team] || TNOW < (h.secondAt || 0) || !secondDue(team, false)) continue;
    // (PT9 review: a burning wreck on the pad holds it back too, WRECK_TIME at most, so the new airframe does not appear inside it)
    if (allHelis.some((x) => x !== h && x.ent && (x.state !== "dead" || x.wreckOut) && dist2(x.pos, h.pad.pos) < CONFIG.HELI.PAD_RADIUS)) { stats.secondWait = (stats.secondWait || 0) + 1; continue; }
    unlockSecond(team, h);
  }
}
function unlockSecond(team, h) {
  const S = CONFIG.HELI.SECOND;
  secondUp[team] = true; h.locked = false;
  h.owner = -1; h.yieldTo = -1; h.ai = null; h.inp = null;
  for (const s of h.seats) s.slot = -1;
  if (!helis[team].includes(h)) helis[team].push(h);
  if (!allHelis.includes(h)) allHelis.push(h);
  respawnHeli(h);
  stats.secondHelis = (stats.secondHelis || 0) + 1;
  log("second helicopter: " + TEAM_NAME[team] + " at " + game.tickets[team] + " : " + game.tickets[otherTeam(team)] + " tickets, a " + h.M.label + " on pad " + h.tag);
  announceTeam(team, "SECOND " + h.M.label + " READY", "ON YOUR PAD", "info", S.ANNOUNCE || 6);
  feed(team, "Second " + h.M.label + " on our pad", "good", true);
  feed(otherTeam(team), "Enemy has second " + h.M.label, "bad", false);
}
// back to locked and parked (a new round; also called by 90_main resetRound before its helicopter loop). Only an unlocked reserve is
// touched: anyone aboard gets out, a stolen one goes home first, it leaves the lists, and its props go back out of the world.
function relockSecond() { for (const team of TEAMS) { relockOne(team); if (heliReserve[team]) heliReserve[team].secondAt = 0; } }
function relockOne(team) {
  secondUp[team] = false;
  const h = heliReserve[team];
  if (!h || h.locked) return;
  for (const s of h.seats) { if (s.slot < 0) continue; const q = players.get(s.slot); if (q) leaveHeli(q, pawnOf(s.slot), ""); s.slot = -1; }
  if (h.stolen) unsteal(h);
  for (const tm of TEAMS) { const i = helis[tm].indexOf(h); if (i >= 0) helis[tm].splice(i, 1); }
  const j = allHelis.indexOf(h); if (j >= 0) allHelis.splice(j, 1);
  for (const q of players.values()) if (q.waitRole === "air" && h.yieldTo === q.slot) q.waitRole = "";
  h.owner = -1; h.yieldTo = -1; h.ai = null; h.inp = null;
  setEngine(h, false); setDust(h, false); heliAudioOff(h); hideWreck(h);
  respawnHeli(h); h.rotorSpeed = 0;
  h.locked = true;
  parkSpare(h.home, h.n);
  stats.secondRelocks = (stats.secondRelocks || 0) + 1;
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
  dgPlace(h, snap);
}
// the gun part (09_cfg_guns.js PART): held on its pivot in the hull's frame. Body directions: where the gun points while somebody works it (the gunner,
// or the pilot who has the chin gun), else its rest direction; the hull carries it along between two aims
const dgBody = (h, d) => [vdot(d, h.B.f), vdot(d, h.B.l), vdot(d, h.B.u)];
function dgDir(h) {
  const G = h.M.GUN, st = h.gun;
  if (h.dgSweep) { const a = (G.yaw + DG_SWEEP.DEG * Math.sin((TNOW - h.dgSweep.t0) / DG_SWEEP.TIME * 2 * Math.PI)) * D2R; return vadd(vscale(h.B.f, Math.cos(a)), h.B.l, Math.sin(a)); }
  if (st.body && dgHeld(h)) return vnorm(vadd(vadd(vscale(h.B.f, st.body[0]), h.B.l, st.body[1]), h.B.u, st.body[2]));
  return clampAimBody(h.B.f, h.B, G.yaw, 0, 0, 0).dir;
}
function dgHeld(h) { let pilot = false; for (const s of h.seats) { if (s.slot < 0) continue; if (s.kind === "gunner") return true; if (s.kind === "pilot") pilot = true; } return pilot && h.M.PILOT_GUN === "chin"; }
function dgPivot(h) { return local(heliOrigin(h), h.B, h.M.GUN.PART.PIVOT); }
// a basis with its forward along d and its up as near the hull's as it can be
function dgBasis(h, d) {
  const u = h.B.u, k = vdot(u, d), a = Math.abs(k) > 0.999 ? vscale(h.B.f, k > 0 ? -1 : 1) : vadd(u, d, -k), up = vnorm(a);
  return { f: d, u: up, l: v3(up.y * d.z - up.z * d.y, up.z * d.x - up.x * d.z, up.x * d.y - up.y * d.x) };
}
function dgMuzzle(h, dir) { const P = h.dgun && h.M.GUN.PART; return P ? local(dgPivot(h), dgBasis(h, dir), P.MUZZLE) : local(heliOrigin(h), h.B, h.M.GUN.muzzle); }
function dgPlace(h, snap) {
  const G = h.M.GUN, P = h.dgun && G.PART; if (!P) return;
  const Q = dgBasis(h, clampAimBody(dgDir(h), h.B, G.yaw, G.cone, P.DRAW[0], P.DRAW[1]).dir);
  const ang = anglesNear(anglesFromBasis(Q.f, Q.l, Q.u), snap ? undefined : h.dgunSent), at = dgPivot(h), o = h.dgunSent, q = h.dgunAt;
  // (on the ground a gun held still is not sent again)
  if (!snap && h.landed && o && q && Math.abs(ang.pitch - o.pitch) + Math.abs(ang.yaw - o.yaw) + Math.abs(ang.roll - o.roll) < 0.02 && dist3(at, q) < 0.02) return;
  h.dgunSent = ang; h.dgunAt = at;
  try { if (snap) h.dgun.Teleport({ position: at, angles: ang }); else h.dgun.Move({ position: at, angles: ang }); } catch (e) {}
}
// (24 Dec, skink52's second live test: "gun still doesnt move") a landed airframe is not placed: tickHeliCore's landed branch ends before placeHeli
// and placeRiders (only the Mi-8's hull was sent there, and only while its rotor turned). A man who gets in alone and works the gun on the pad saw
// it stand still, in both helicopters, and the Mi-8 gunner's camera with it. So every landed tick: the part while somebody works it, one more
// step to take it back to rest when he lets go, and the gunner's camera
function dgGround(h) {
  if (!h.dgun || !h.M.GUN.PART) return;
  const busy = !!h.dgSweep || (!!h.gun.body && dgHeld(h));
  if (busy || h.dgOut) dgPlace(h, false);
  h.dgOut = busy;
  for (const s of h.seats) {
    if (s.kind !== "gunner" || s.slot < 0) continue;
    const p = players.get(s.slot); if (!p || !p.cam || p.camKind !== "gun") continue;
    const at = gunEye(h); if (h.gunCamAt && dist3(at, h.gunCamAt) < 0.05) continue;
    h.gunCamAt = at; try { p.cam.Move({ position: at }); } catch (e) {}
  }
}
// what the ENTITY says, not what was sent: its bearing and elevation off the gun's rest direction in the hull, and how far it stands from its pivot
function dgRead(h) {
  try {
    const b = dgBody(h, dirOf(h.dgun.GetAbsAngles()));
    return { yaw: wrap180(Math.atan2(b[1], b[0]) * R2D - h.M.GUN.yaw), pitch: -Math.asin(clampN(b[2], -1, 1)) * R2D, off: dist3(h.dgun.GetAbsOrigin(), dgPivot(h)) };
  } catch (e) { return null; }
}
// the server console says whether the part turns. By itself: one line when a man leaves the gunner's seat. The command mv_dgun (sv_cheats 1; no chat
// command): the parts of all live helicopters swing DEG to either side for TIME s with nobody aboard, then one line each
const DG_SWEEP = { DEG: 45, TIME: 6 };
const dgSpan = () => ({ t0: TNOW, lo: 999, hi: -999, off: 0, wLo: 999, wHi: -999 });
function dgNote(h, R) {
  const r = dgRead(h); if (!r) return;
  const w = dgBody(h, dgDir(h)), wy = wrap180(Math.atan2(w[1], w[0]) * R2D - h.M.GUN.yaw);
  R.lo = Math.min(R.lo, r.yaw); R.hi = Math.max(R.hi, r.yaw); R.off = Math.max(R.off, r.off); R.wLo = Math.min(R.wLo, wy); R.wHi = Math.max(R.wHi, wy);
}
function dgSay(h, R, head) {
  if (!h.dgun) { log(head + " " + h.tag + ": NO PART on this map (mv_dgun_" + h.tag + "): the gun is in the hull and cannot turn"); return; }
  const want = Math.max(0, R.wHi - R.wLo), got = Math.max(0, R.hi - R.lo), n = h.dgun.GetModelName ? String(h.dgun.GetModelName()).split("/").pop() : "";
  log(head + " " + h.tag + (n ? " (" + n + ")" : "") + (want > 5 && got < want / 2 ? " STANDS STILL:" : want > 5 ? " MOVES:" : ":") + " turned " + Math.round(got) + " deg, aimed over " + Math.round(want) + " deg, at most " + R.off.toFixed(1) + " u off its pivot, " + (h.landed ? "on the ground" : "in the air"));
}
function dgTick(h) {
  const S = h.dgSweep; if (!S) return;
  if (TNOW - S.t0 >= DG_SWEEP.TIME) { h.dgSweep = null; dgSay(h, S, "mv_dgun"); } else if (TNOW - S.t0 > 0.1) dgNote(h, S);
}
function dgTest() {
  for (const h of allHelis) {
    if (h.state === "dead" || !h.ent) log("mv_dgun " + h.tag + ": not there now");
    else if (h.seats.some((s) => s.kind === "gunner" && s.slot >= 0)) log("mv_dgun " + h.tag + ": somebody is at the gun; its line comes when he leaves");
    else if (!h.dgun) dgSay(h, dgSpan(), "mv_dgun"); else h.dgSweep = dgSpan();
  }
  log("mv_dgun: the free guns swing for " + DG_SWEEP.TIME + " s now");
}
try { Console.RegisterCheatCommand("mv_dgun", () => { try { TNOW = now(); dgTest(); } catch (e) { logErr("mv_dgun", e); } }); } catch (e) {}
function placeRiders(h, snap) {
  for (let i = 0; i < h.seats.length; i++) {
    const s = h.seats[i]; if (s.slot < 0) continue;
    const ro = snap ? null : rosterAt[s.slot], pawn = ro && ro.alive && !botCtl.size ? ro.pawn : pawnOf(s.slot); if (!pawn) continue;      // (perf pass: this tick's roster has him)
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
  if (isV3(h.M.EYE_ABS)) return local(heliOrigin(h), h.B, h.M.EYE_ABS);      // overhaul 2: the Apache's eye outside the windscreen
  const s = h.seats[0].off, e = h.M.EYE_REL || [0, 0, 60];
  return local(heliOrigin(h), h.B, [s[0] + e[0], s[1] + e[1], s[2] + e[2]]);
}
// (23 Dec) with a gun part he sits behind the gun and moves round with it (PART.EYE in the gun's frame, along the way he LOOKS, h.look: a body
// direction, so the camera never waits for the gun); GUN.EYE_CLEAR: an eye below the hull stays that far over the ground under it
function gunEye(h) {
  const G = h.M.GUN, P = h.dgun && G.PART;
  if (P && P.EYE) {
    const L = h.look, d = L && dgHeld(h) ? vadd(vadd(vscale(h.B.f, L[0]), h.B.l, L[1]), h.B.u, L[2]) : clampAimBody(h.B.f, h.B, G.yaw, 0, 0, 0).dir;
    return local(dgPivot(h), dgBasis(h, clampAimBody(d, h.B, G.yaw, P.EYE_YAW, 12, 25).dir), P.EYE);
  }
  const e = local(heliOrigin(h), h.B, G.EYE || G.cam);
  if (G.EYE_CLEAR && (h.landed || h.alt < 200)) e.z = Math.max(e.z, (h.landed ? h.pos.z : h.gz) + G.EYE_CLEAR);
  return e;
}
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
  if (h.snd && h.snd.rotor) return;                // overhaul 2 emitters: tickHeliAudio runs the engine sounds
  const snd = "mv_heli_eng_" + h.tag;
  if (on) {
    if (!h.engineSet) { h.engineSet = true; for (const k of ["eng", "gun", "gun2", "rkt"]) fire("mv_heli_" + k + "_" + h.tag, "SetSourceEntity", h.name); }
    fire(snd, "StartSound", undefined, 0.05);
  } else fire(snd, "StopSound");
}

// ------------------------------------------------------------------ sound (overhaul 2; docs/HELI_SIM.md "Sound")
// One emitter set per side: point_soundevent mv_heli_<t|ct>_snd_<role> (or per pad mv_heli_<tag>_snd_<role>), bound to the live hull with
// SetSourceEntity at load, driven with StartSound / StopSound. CS2 has no per-player sound and no script-set pitch or volume on a
// point_soundevent, so the engine is a set of states (start-up, rotor loop, cockpit loop, spool on a pull, warning loops) switched on
// their edges; guns go round robin over three emitters so a repeat does not cut the last one off. Without the new emitters the
// overhaul-1 ones (mv_heli_eng / gun / gun2 / rkt_<tag>) are used as before.
// (integration pass: msl_b, the second launch emitter; seek, the seeker growl; stop, the turbine shutdown: all optional)
// (fix pass: mslwarn, the TARGET's own warning loop while it is locked / a missile is inbound; optional, no emitter in the map yet)
const HELI_SND_ROLES = ["rotor", "cockpit", "start", "spool", "lowrpm", "overtq", "gun_a", "gun_b", "gun_c", "door_a", "door_b", "door_c", "rkt_a", "rkt_b", "msl", "msl_b", "lock", "seek", "stop", "mslwarn"];
function heliSoundLoad(h) {
  const S = {}, side = tagOf(h.team);
  for (const role of HELI_SND_ROLES) {
    S[role] = "";
    // (PT9) the reserve airframe (the second helicopter) binds only its per-pad set: the side's set stays on the first airframe
    for (const nm of h.reserve ? ["mv_heli_" + h.tag + "_snd_" + role] : ["mv_heli_" + side + "_snd_" + role, "mv_heli_" + h.tag + "_snd_" + role]) if (ent(nm)) { S[role] = nm; break; }
  }
  const legacy = (k) => (ent("mv_heli_" + k + "_" + h.tag) ? "mv_heli_" + k + "_" + h.tag : "");
  // round-robin lists per weapon (the old pair gun / gun2 when the new ones are missing)
  const rr = (roles, fb) => { const l = roles.map((r) => S[r]).filter((x) => !!x); return l.length ? l : fb.filter((x) => !!x); };
  h.snd = S;
  h.sndRR = { gun: rr(["gun_a", "gun_b", "gun_c"], [legacy("gun"), legacy("gun2")]), door: rr(["door_a", "door_b", "door_c"], [legacy("gun"), legacy("gun2")]),
              rkt: rr(["rkt_a", "rkt_b"], [legacy("rkt")]) };
  if (!h.sndRR.door.length) h.sndRR.door = h.sndRR.gun;
  if (!h.sndRR.gun.length) h.sndRR.gun = h.sndRR.door;
  h.aud = { eng: false, rot: false, ck: false, low: false, ot: false, lowT: 0, otT: 0, tq: [], spoolAt: -99, rr: 0, locked: false };
  const bound = new Set();
  // (24 Dec) the reports of the gun that is a part of its own come from the gun, not from the hull's origin (on the ground under the mast, 100 to 140 u
  // from the gunner, the cabin floor between them)
  const own = h.dgun ? (h.M.GUN.snd || "door") + "_" : "?";
  for (const role of HELI_SND_ROLES) if (S[role] && !bound.has(S[role])) { bound.add(S[role]); fire(S[role], "SetSourceEntity", role.startsWith(own) ? "mv_dgun_" + h.tag : h.name); }
  if (S.rotor) h.engineSet = true;
  stats.heliSndEmitters = (stats.heliSndEmitters || 0) + bound.size;
  // (23 Dec) the guns' second emitter (GUN_STOCK, 09_cfg_guns.js): one of CS2's own events, on the old emitter this airframe no longer uses
  const G = CONFIG.GUN_STOCK, g2 = legacy("gun2"); h.stockSnd = "";
  if (G && G.ON && S.rotor && g2 && G.HELI[h.home || h.team]) { fire(g2, "SetSoundEventName", G.HELI[h.home || h.team]); fire(g2, "SetSourceEntity", h.name); h.stockSnd = g2; }
}
// a gun's report: the next emitter of its round robin ("" = none), and the stock one beside it
function heliReport(h, which) { if (h.stockSnd) fire(h.stockSnd, "StartSound"); return sndNext(h, which); }
function sndPlay(h, role) { const n = h.snd && h.snd[role]; if (n) { fire(n, "StartSound"); return true; } return false; }
function sndLoop(h, role, on) { const n = h.snd && h.snd[role]; if (n) fire(n, on ? "StartSound" : "StopSound"); }
// the next emitter of a weapon's round robin ("gun", "door", "rkt"); "" when there is none
function sndNext(h, which) {
  const l = h.sndRR && h.sndRR[which]; if (!l || !l.length) return "";
  h.aud.rr = (h.aud.rr + 1) % 1024;
  return l[h.aud.rr % l.length];
}
// every tick of a live helicopter: the engine's sound states, switched only on their edges
function tickHeliAudio(h) {
  const S = h.snd, A = h.aud, C = CONFIG.HELI.SOUND || {};
  if (!S || !S.rotor || C.ON === false) return;
  const alive = h.state !== "dead";
  // (fix pass) the engine sounds follow the COMMAND (h.wantSpin: a pilot aboard or airborne, no flame-out), not the rotor speed: the start
  // plays on the commanded light-off from cold and the rotor loop comes in START_LOOP s later, as the 4.5 s start fades (docs/SOUNDS.md);
  // the stop plays on the commanded shutdown and the rotor loop ends STOP_OVERLAP s into it on the ground (the stop carries the blades
  // running down); airborne (a flame-out, autorotation) the loop runs on while the rotor does.
  const eng = alive && !!h.wantSpin && !h.engineOut;
  if (eng && !A.eng) {
    if (h.rotorSpeed < 0.5) { sndPlay(h, "start"); A.startAt = TNOW; } else A.startAt = -99;   // a warm restart: straight to the loop
  }
  if (!eng && A.eng && alive) { sndPlay(h, "stop"); A.offAt = TNOW; }      // shut down / flamed out (the optional stop emitter)
  A.eng = eng;
  const rot = alive && (eng ? TNOW - (A.startAt === undefined ? -99 : A.startAt) >= (C.START_LOOP || 3.0)
                            : (!h.landed && h.rotorSpeed > (C.ROTOR_OFF || 0.15)) || (A.rot && TNOW - (A.offAt || -99) < (C.STOP_OVERLAP || 0.35)));
  if (rot !== A.rot) { A.rot = rot; sndLoop(h, "rotor", rot); }
  const ck = eng && crewCount(h) > 0;
  if (ck !== A.ck) { A.ck = ck; sndLoop(h, "cockpit", ck); }
  // spool: the torque coming up fast (a collective pull), or the lift-off
  const SP = C.SPOOL || { DTQ: 0.25, WIN: 0.6, GAP: 2.5 };
  A.tq.push([TNOW, h.tq || 0]);
  while (A.tq.length > 2 && TNOW - A.tq[0][0] > SP.WIN) A.tq.shift();
  let pull = false;
  if (eng && !h.landed && A.tq.length > 1) { let lo = Infinity; for (const q of A.tq) if (q[1] < lo) lo = q[1]; pull = (h.tq || 0) - lo > SP.DTQ; }
  if ((pull || (eng && h.landed === false && A.wasLanded)) && TNOW - A.spoolAt > SP.GAP) { A.spoolAt = TNOW; sndPlay(h, "spool"); A.tq.length = 0; }
  A.wasLanded = h.landed;
  // warnings: a loop while the warning holds WARN_HOLD s (no flicker on a one-tick blip)
  const W = h.warns || [], hold = C.WARN_HOLD || 0.4;
  const lowOn = alive && W.includes("LOW RPM"), otOn = alive && W.includes("OVERTORQUE");
  A.lowT = lowOn ? A.lowT + 1 / 64 : 0; A.otT = otOn ? A.otT + 1 / 64 : 0;
  const low = lowOn && A.lowT >= hold, ot = otOn && A.otT >= hold;
  if (low !== A.low && (low || !lowOn)) { A.low = low; sndLoop(h, "lowrpm", low); }
  if (ot !== A.ot && (ot || !otOn)) { A.ot = ot; sndLoop(h, "overtq", ot); }
}
// everything off (destroyed, round reset): loops stopped, states cleared
function heliAudioOff(h) {
  const A = h.aud; if (!A || !h.snd || !h.snd.rotor) return;
  for (const [k, role] of [["rot", "rotor"], ["ck", "cockpit"], ["low", "lowrpm"], ["ot", "overtq"]]) { if (A[k]) sndLoop(h, role, false); A[k] = false; }
  if (A.mslSt === "seek") sndLoop(h, "seek", false); else if (A.mslSt === "lock") sndLoop(h, "lock", false);
  if (A.mslWarn) { sndLoop(h, "mslwarn", false); A.mslWarn = false; }
  A.mslSt = "off"; h.mslSt = "off"; h.mslTgt = null;
  A.eng = false; A.tq.length = 0; A.startAt = -99; A.offAt = -99;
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
// (overhaul 5, helicam; docs/OVERHAUL_5_HELICAM.md) the chase camera numbers for this airframe: CONFIG.HELI.CAM with the model's CAM over it
function camCfg(h) {      // (perf pass: merged every 16 ticks, as mslCfg)
  if (h && h.camC && tickNo - h.camCAt < 16 && tickNo >= h.camCAt && h.camCM === h.M) return h.camC;
  const K = Object.assign({}, CONFIG.HELI.CAM, (h && h.M && h.M.CAM) || {});
  if (h) { h.camCAt = tickNo; h.camCM = h.M; h.camC = K; }
  return K;
}
function setSeatCamera(p, pawn, h) {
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
      // (overhaul 5, helicam) the chase camera sits BACK behind and LIFT above the pivot (FUP over the origin, at the rotor hub) in the
      // view frame, so the hull drops into the lower third and the centre crosshair is clear air over the rotor (as Battlefield)
      const K = camCfg(h);
      p.camBack = p.camSentBack = K.BACK; p.camLift = p.camSentLift = K.LIFT; p.camSentAt = TNOW; p.camClip = 1;
      cam.SetFollowConfig({ followEntity: h.ent, followOffset: v3(0, 0, K.FUP), cameraOffset: v3(-K.BACK, 0, K.LIFT), clipCameraOffset: true, cameraOffsetReturnStrength: K.RETURN });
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
// the pilot's chase camera eases back and up with speed: sent only when either moved MIN_STEP, at most every EVERY
function easeCamera(p, h, dt) {
  if (p.camKind !== "chase" || !p.cam) return;
  const K = camCfg(h), s = clampN(h.speed / CONFIG.HELI.V_FWD, 0, 1), k = 1 - Math.exp(-Math.max(0, dt) / K.TAU);
  if (!Number.isFinite(p.camLift)) p.camLift = p.camSentLift = K.LIFT;
  p.camBack += (K.BACK + (K.BACK_FAST - K.BACK) * s - p.camBack) * k;
  p.camLift += (K.LIFT + (K.LIFT_FAST - K.LIFT) * s - p.camLift) * k;
  if ((Math.abs(p.camBack - p.camSentBack) < K.MIN_STEP && Math.abs(p.camLift - p.camSentLift) < K.MIN_STEP) || TNOW - p.camSentAt < K.EVERY) return;
  try {
    p.cam.SetFollowConfig({ followEntity: h.ent, followOffset: v3(0, 0, K.FUP), cameraOffset: v3(-p.camBack, 0, p.camLift), clipCameraOffset: true, cameraOffsetReturnStrength: K.RETURN });
    p.camSentBack = p.camBack; p.camSentLift = p.camLift; p.camSentAt = TNOW;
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
  s.slot = p.slot; p.heli = h; p.seat = idx;
  if (!p.bot || s.kind === "pilot") h.idleT = 0;      // (23 Dec: a bot gunner who climbs in again does not start the ground crew's clock anew)
  // (overhaul 4 integration) a human in the pilot seat owns the airframe unless its owner is a human aboard it: a PILOT may fly any of
  // his side's airframes (R1), and the fetch home for a pilot who died in the air (review 2) and the pad re-arm follow the owner. The
  // owner was left as the bot or walker who had it, so the airframe was never fetched for the man who flew it (mock review2)
  if (!p.bot && s.kind === "pilot" && h.owner !== p.slot) {
    const o = h.owner >= 0 ? players.get(h.owner) : undefined;
    if (!o || o.heli !== h) {
      for (const x of helis[p.team] || []) if (x !== h && x.owner === p.slot) x.owner = -1;
      if (o && o.bot) aiRelease(o, true);
      h.owner = p.slot; h.yieldTo = -1;
    }
  }
  stow(pawn, true);                               // (S4) no knife aboard: its swing sparked off the hull
  p.heldGun = "";
  if (!p.bot && s.kind === "gunner" && CONFIG.HELI.GUNNER_HELD && CONFIG.HELI.GUNNER_HELD !== "off") giveHeldGun(p, pawn);
  freeze(p, pawn, true); hidePawn(p, pawn, true);
  try { pawn.Teleport({ position: seatPos(h, idx), velocity: v3(0, 0, 0) }); } catch (e) {}
  try { pawn.SetEyeAngles({ pitch: s.kind === "gunner" ? 10 : 0, yaw: h.yaw + (s.kind === "gunner" ? h.M.GUN.yaw : 0), roll: 0 }); } catch (e) {}
  if (s.kind === "gunner") { h.look = null; h.gun.body = null; h.gunLook = null; h.gunCamAt = null; h.dgLog = p.bot ? null : dgSpan(); }      // (he starts at the gun's rest direction)
  setSeatCamera(p, pawn, h);
  // (overhaul 4, R2) a first-time hint per seat kind per player per map (at most 7 words); the key list is in !controls only
  if (!p.bot) { const seen = p.seatHints || (p.seatHints = {}); if (!seen[h.kind + s.kind]) { seen[h.kind + s.kind] = true; toast(p, seatToast(h, s.kind), 4); } }
  return true;
}
// (round 6 J1, PLAN_R6 1.1 item 3) the corner cuts moved the FOOT line in, and the band behind it is a heli-only zone: an exit there
// would leave a man on foot outside the play area, killed RING.OUT_S s later by the out-of-area rule (90_main). exitSpot = where
// this exit would put him: the door (landed or under BOARD_ALT, as below), under his seat (a fast-rope), or for a jump the seat
// carried along the airframe's track for the fall time sqrt(2 alt / 800) (CS2's gravity). exitRefused: only a man's own E press
// (why "use"; a forced exit, a dead or vanished airframe, a steal, a role change, a deploy or a crash is never refused) and never
// from a helicopter that is going down (state "crashing": he may jump anywhere). CONFIG.RING.EXIT_GUARD 0: as before.
function exitSpot(h, idx) {
  const H = CONFIG.HELI;
  if (h.landed || h.alt < H.BOARD_ALT) return local(h.pos, h.B, h.M.EXIT[idx] || [0, 160, 0]);
  const sp = seatPos(h, idx);
  if (h.alt < H.ROPE_ALT && h.speed < H.ROPE_SPEED) return sp;
  const t = chuteFor(h, idx, "use") ? chuteDrift() : Math.sqrt(2 * Math.max(0, h.alt) / 800);      // (a passenger's parachute soon takes the speed away: 33_chute.js)
  return v3(sp.x + h.vel.x * t, sp.y + h.vel.y * t, sp.z);
}
// (r6b review) also never from a downed engine-out airframe (engineOut and landed: "DOWN SAFE - E OUT", scuttled ENGINE.SCUTTLE s
// later with the crew forced out anyway). The FOOT test is RING.EXIT_M (140), not playOut's FOOT_M 200: the clip_line's inner face is
// 162 u past the line, so a door / rope spot 146-200 u out put him inside the player clip or behind it, where the out-of-area rule
// (200) never fired: stuck for the round. EXIT_M absent: FOOT_M, as the builder had it.
function exitRefused(p, h, idx, why) {
  if (!CONFIG.RING.EXIT_GUARD || why !== "use" || !h || !h.ent || h.state === "dead" || h.state === "crashing" || (h.engineOut && h.landed)) return false;
  const o = exitSpot(h, idx), R = CONFIG.RING;
  if (!(footOut(o.x, o.y) > (R.EXIT_M || R.FOOT_M) || ringOut(o.x, o.y) > R.OUT_M)) return false;
  if (!p.bot && !(TNOW - h.exitNoteAt < 1.5)) { h.exitNoteAt = TNOW; toast(p, "NO EXIT: OUT OF BOUNDS", 2.5); }
  return true;
}
function leaveHeli(p, pawn, why) {
  const h = p.heli, idx = p.seat, H = CONFIG.HELI;
  if (!h) return;
  if (exitRefused(p, h, idx, why)) return;      // (round 6 J1) he stays in his seat
  const sp = seatPos(h, idx);
  if (h.seats[idx] && h.seats[idx].slot === p.slot) h.seats[idx].slot = -1;
  if (why === "use" && h.landed && !p.bot && h.seats[idx] && h.seats[idx].kind === "gunner") h.gsHold = TNOW + CONFIG.GUNSEAT.HOLD;      // (35_gunseat.js)
  if (h.dgLog && h.seats[idx] && h.seats[idx].kind === "gunner" && !p.bot) { if (h.dgun) dgSay(h, h.dgLog, "gun part"); h.dgLog = null; }
  p.heli = null; p.seat = -1;
  // (overhaul 6 integration) a PILOT whose seat unlock ended while he sat in it (server mode: the plugin's s1 at a new round, 27_server
  // srvState keeps the class while he is aboard) becomes INFANTRY once he is out, as srvState says; the mock's "PILOT without the pilot
  // seat" invariant caught it once rounds ended inside scenario=server on the integrated world
  if (!p.bot && classLocked(p, p.cls)) dropLockedClass(p);
  stripHeldGun(p, pawn);
  restoreCamera(p);
  hClass(p, "mv_fly", "show", false); hClass(p, "mv_gun", "show", false);
  sendSight(p, { xhair: "off" });
  if (idx === 0) uiMissile(p, { state: "off", pip: null });   // (fix pass) no LOCK cue lingering on foot
  if (!pawn || !live(pawn)) { p.hidden = false; return; }
  hidePawn(p, pawn, false);
  if (why === "crash") { p.protectUntil = 0; p.protectBase = false; p.protectPilot = false; }      // (26 Dec) a gunner's deploy cover does not carry him through the crash
  let alive = false; try { alive = pawn.IsAlive(); } catch (e) {}
  if (!alive) return;                             // moveNone stays set: OnPlayerReset gives the new life its legs back
  if (why === "crash") return;                    // about to be killed where it sits
  p.moveNone = true; freeze(p, pawn, false);      // (26 Dec: always sent, whatever an admin's noclip did to his legs meanwhile)
  if (why === "role" || why === "deploy") give(pawn, "weapon_knife", false);     // (S4: the seat took the knife too; a role change re-equips, a bare AI hand-off keeps the knife as before; S4 review R2: a soft round reset unseats with "deploy" and no deploy follows until the lobby ends, so the knife comes back here too: deploy()'s equip replaces it anyway)
  if (why === "deploy") return;                   // deploy() places the pawn itself
  watchOut(p, h, idx);                            // (31_hull.js) whoever is still inside the hull in a moment is put out of it
  try {
    let low = h.landed || h.alt < H.BOARD_ALT;
    if (!low && h.alt < H.ROPE_ALT) { const u = underHull(h, sp); low = u.z < groundZ(u.x, u.y, h.pos.z + 20) + 4; }      // (a slope or a roof close under him: no room under the hull)
    if (low) {
      const at = doorSpot(p, pawn, h, idx);      // (somebody may wait to board there, or a wall stands there)
      pawn.Teleport({ position: v3(at.x, at.y, at.z + 6), velocity: v3(0, 0, 0) });
    } else if (h.alt < H.ROPE_ALT && h.speed < H.ROPE_SPEED && h.state !== "crashing") {      // no rope from a helicopter that is spinning in
      // two men off opposite seats in one tick can come down a little into each other when the hull stands askew to the map: the second a step further out
      if (manAt(menNear(p.slot, sp, 80), sp.x, sp.y, sp.z, 32)) { const d = Math.hypot(sp.x - h.pos.x, sp.y - h.pos.y) || 1; sp.x += (sp.x - h.pos.x) / d * 24; sp.y += (sp.y - h.pos.y) / d * 24; }
      putAt(p, v3(sp.x, sp.y, sp.z));
      p.ropeUntil = TNOW + H.ROPE_SAFE; p.noFallUntil = TNOW + H.ROPE_SAFE + 1;
      pawn.Teleport({ position: underHull(h, sp), velocity: v3(0, 0, -H.ROPE_FALL) });
      stats.ropes++;
      if (!p.bot) toast(p, "FAST-ROPE", 1.5);
    } else if (!chuteStart(p, pawn, h, idx, sp, why)) {      // (23 Dec) out with a parachute (33_chute.js); else he just falls (a role change, a seat closed over him, a low hop)
      pawn.Teleport({ position: underHull(h, sp), velocity: v3(h.vel.x, h.vel.y, h.vel.z) });
      stats.jumps++;
    }
  } catch (e) {}
  if (why !== "role") { equip(p, pawn, false); if (pilotClass(p)) pilotKit(p, pawn); }
}
// overhaul 2: a pilot out of his helicopter (landed, roped, jumped) carries the side's pilot pistol (Five-SeveN / Tec-9) instead of the
// default one, and once a life a medi-shot (CONFIG.HELI.PILOT_PISTOL / PILOT_MEDI). Idempotent: nothing is given twice.
function pilotKit(p, pawn) {
  const H = CONFIG.HELI, team = p.team, pc = (H.PILOT_PISTOL || {})[team];
  if (!pawn || !live(pawn)) return;
  if (pc) {
    // (fix pass) equip already gave pistolOf(p) with the era-pistol fallback. Only when the pilot pistol is really in hand is the era one
    // taken away: when CS2 refuses the class (a server weapon restriction) the bailed-out pilot keeps the era pistol, not a knife alone.
    give(pawn, pc, true);
    let have = false; try { have = !!pawn.FindWeapon(pc); } catch (e) {}
    const std = (CONFIG.PISTOL || {})[team];
    if (have && std && std !== pc) { try { const w = pawn.FindWeapon(std); if (w) pawn.DestroyWeapon(w); } catch (e) {} }
  }
  // (integration pass: the aid stations' pilot medi-shot is given at the deploy by equip, and equip keeps it through the seats; only a
  // build without CONFIG.AID.PILOT gives it here, once a life)
  if (H.PILOT_MEDI && !(CONFIG.AID && CONFIG.AID.ON && CONFIG.AID.PILOT) && p.pilotMedLife !== p.deployedAt) {
    p.pilotMedLife = p.deployedAt; give(pawn, H.PILOT_MEDI, false); stats.pilotMedi = (stats.pilotMedi || 0) + 1;
  }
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
// (overhaul 6, S4) a knife swung by anyone aboard a helicopter (Instance.OnKnifeAttack): the seat gives none (stow bare), so this is a
// knife from somewhere else (another plugin, a give command); it is taken away at its first swing so no second spark follows.
// (integration, C16) the same at an emplaced gun or the plotting board, which stow bare now too
function seatKnife(p, pawn, w) {
  if (!p || !(p.heli || p.mount >= 0 || p.board) || !pawn || !w) return false;
  try { pawn.DestroyWeapon(w); } catch (e) { return false; }
  stats.seatKnife = (stats.seatKnife || 0) + 1;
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
// (overhaul 4, R1 seat rule) who takes the pilot seat on E: a human of the PILOT class (isPilot, 20_players.js), a bot the AI director
// assigned to this airframe (h.owner). Everyone else gets the gunner seat, else a rider seat; a non-pilot never gets the pilot seat.
// freeSeat lets a human take a seat a bot holds (enterHeli releases the bot).
function pilotClass(p) { return !!p && isPilot(p); }
function pilotSeatFor(p, h) { return p.bot ? h.owner === p.slot : pilotClass(p); }
// the nearest friendly helicopter a walking player can board, with the seat they would get
function boardable(p, pos) {
  const H = CONFIG.HELI;
  let best = null, bd = H.BOARD_RADIUS;
  for (const h of helis[p.team] || []) {
    if (!h.ent || h.engineOut || (h.state !== "parked" && h.state !== "flying") || (!h.landed && h.alt > H.BOARD_ALT)) continue;
    const d = dist2(pos, h.pos);
    if (d >= bd || Math.abs(pos.z - h.pos.z) > 220) continue;
    const idx = freeSeat(h, pilotSeatFor(p, h), !p.bot);
    if (idx < 0) continue;
    bd = d; best = { h, idx };
  }
  return best;
}

// he stands at a friendly helicopter that waits on the ground, and every seat he could have is taken
function heliFull(p, pos) {
  const H = CONFIG.HELI;
  return (helis[p.team] || []).some((h) => h.ent && !h.engineOut && h.landed && (h.state === "parked" || h.state === "flying") && dist2(pos, h.pos) < H.BOARD_RADIUS && Math.abs(pos.z - h.pos.z) <= 220 && freeSeat(h, pilotSeatFor(p, h), !p.bot) < 0);
}
// has any helicopter of this side a seat for a passenger at all?
function sideRides(team) { return (helis[team] || []).some((h) => h.ent && h.seats.some((s) => s.kind === "rider")); }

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
  if (snd && st.shots % (G.sndEvery || (src === "mount" ? CONFIG.MOUNT.SOUND_EVERY : CONFIG.HELI.SOUND_EVERY)) === 0) {
    const sn = typeof snd === "function" ? snd() : snd;          // (a round robin advances only on the rounds that sound)
    if (sn) fire(sn, "StartSound");
  }
  if (dist < range - 1 && TNOW - (st.impactAt || 0) >= CONFIG.HELI.IMPACT_EVERY) { st.impactAt = TNOW; puff(vadd(muzzle, d, Math.max(0, dist - 6))); stats.impactPuffs++; }
  stats.gunShots++;
  cfxRound(st, muzzle, d, dist, team, src);        // (45_combatfx.js)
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
// (fix pass) a missile's nose turning toward a direction at most maxDeg this tick at ANY angle: slewDir hands back `want` at once past 170 deg
// (right for a gun mount, wrong for a missile: a lock straight behind left the rail backwards). Antiparallel turns about a perpendicular axis.
function mslSlew(cur, want, maxDeg) {
  if (!cur || !finiteV(cur)) return want;
  const ang = Math.acos(clampN(vdot(cur, want), -1, 1)) * R2D;
  if (ang <= maxDeg) return want;
  const cx = (a, b) => v3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x);
  let ax = cx(cur, want);
  if (vlen(ax) < 1e-4) { ax = cx(cur, v3(0, 0, 1)); if (vlen(ax) < 1e-4) ax = cx(cur, v3(1, 0, 0)); }
  ax = vnorm(ax);
  const t = maxDeg * D2R;
  return vnorm(vadd(vscale(cur, Math.cos(t)), cx(ax, cur), Math.sin(t)));
}
// a missile's turn rate (deg/s) at speed sp: a lateral acceleration budget LAT u/s^2, at most MAX deg/s (slow off the rail it turns hard,
// at full speed about LAT / SPEED rad/s). Older configs without LAT keep the flat rate.
function mslTurn(MS, sp, lat, flat) { return lat ? Math.min(MS.TURN_MAX || 140, lat / Math.max(sp, 1) * R2D) : flat; }
// a world point along a camera ray: the first thing it hits (helicopters and players looked through), else `far` along it
function rayPoint(from, dir, len, far) {
  let tr; try { tr = Instance.TraceLine({ start: from, end: vadd(from, dir, len), ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
  return tr && tr.didHit ? { pos: tr.end, hit: true } : { pos: vadd(from, dir, far === undefined ? len : far), hit: false };
}
// the helicopter's gunner seat. A human (camPos = his sight eye): the rounds converge on what the camera ray hits, fired from the muzzle
// at that point, then held inside the gun's arc in the airframe frame (the reticle tells the truth; at the arc edge it reads "limit").
// A bot (no camPos): the eye direction is its aim. Returns { hit, muzzle, dir, clamped } for the sight.
function gunnerSlot(h) { for (const s of h.seats) if (s.kind === "gunner") return s.slot; return 0; }
function tickHeliGun(h, pawn, team, eye, firing, dt, spread, camPos) {
  const G = h.M.GUN, P = h.dgun && G.PART, muzzle = P ? dgPivot(h) : local(heliOrigin(h), h.B, G.muzzle);      // (a gun part: laid from its pivot, fired from the barrel's end)
  // (perf pass) a human gunner off the trigger: the ray that finds what he looks at is only for his sight, so only on the sight's ticks
  if (camPos && !firing && h.gunLook && (h.tick + h.gunLook.slot) % CONFIG.HUDCFG.SIGHT_EVERY !== 0) { gunTick(h.gun, G, false, dt); return h.gunLook.r; }
  const f = dirOf(eye);
  let want = f, hit = null;
  if (camPos) {
    const r = rayPoint(vadd(camPos, f, 20), f, G.range, G.range);
    hit = r.pos;
    if (dist3(hit, muzzle) > 60) want = vnorm(vsub(hit, muzzle));
  }
  const c = clampAimBody(want, h.B, G.yaw, G.cone, G.up, G.down);
  h.gun.dir = c.dir; h.gun.clamped = c.clamped; h.gun.body = dgBody(h, c.dir);
  if (gunTick(h.gun, G, firing && h.state !== "crashing", dt)) {
    const mz = P ? dgMuzzle(h, c.dir) : muzzle, to = hit && !c.clamped && dist3(hit, mz) > 60 ? vnorm(vsub(hit, mz)) : c.dir;
    gunRound(h.gun, G, mz, to, pawn, team, () => heliReport(h, G.snd || "door"), G.range, spread, "heligun");
  }
  const r = { hit, muzzle, dir: c.dir, clamped: c.clamped };
  h.gunLook = camPos ? { slot: gunnerSlot(h), r } : null;
  return r;
}

// ------------------------------------------------------------------ rockets (helicopter pods, the AT kit, battery rockets in their last seconds are shells)
const rockets = [];
// (overhaul 4) pool slots: the last CONFIG.HELI.FX.MSL_SLOTS props carry the missile model, the others the rocket model; every slot has its
// motor trail mv_rocket_fx_<n> (an info_particle_system parented to the prop in the map). trailOn: slots whose trail runs.
let mslPoolI = 0;
const trailOn = new Set();
// (fix pass) the next slot no rocket in flight holds; the oldest one in flight only when every slot of the kind is busy (round-robin alone
// took the prop off a rocket still flying, which went on invisible, with no trail)
function rocketSlot(kind) {
  const n = CONFIG.POOL.ROCKET, m = clampN(((CONFIG.HELI.FX || {}).MSL_SLOTS | 0), 0, n - 1);
  const msl = kind === "missile" && m > 0, cnt = msl ? m : n - m, first = msl ? n - m + 1 : 1;
  const busy = new Set(); for (const r of rockets) if (r.ent) busy.add(r.i);
  for (let k = 0; k < cnt; k++) {
    const i = first + ((msl ? mslPoolI : pool.rocket) + k) % cnt;
    if (!busy.has(i)) { if (msl) mslPoolI += k + 1; else pool.rocket += k + 1; return i; }
  }
  return msl ? first + (mslPoolI++ % cnt) : first + (pool.rocket++ % cnt);
}
function trail(i, on) {
  const nm = "mv_rocket_fx_" + i;
  if (!ent(nm)) return;
  if (on) { fire(nm, "Stop"); fire(nm, "Start", undefined, (CONFIG.HELI.FX || {}).TRAIL_DELAY || 0.03); trailOn.add(i); }
  else if (trailOn.has(i)) { fire(nm, "Stop"); trailOn.delete(i); }
}
function parkRocket(r) { trail(r.i, false); if (r.ent) parkEnt(r.ent, r.i); }
function launchRocket(o) {
  const i = rocketSlot(o.kind);
  const e = need("mv_rocket_" + i);
  for (let k = rockets.length - 1; k >= 0; k--) if (rockets[k].ent && rockets[k].ent === e) rockets[k].ent = undefined;
  rockets.push({ pos: o.pos, vel: o.vel, team: o.team, slot: o.slot, grav: o.grav, blast: o.blast, damage: o.damage, heli: o.heli, until: TNOW + o.life,
                 gunRadius: o.gunRadius || 0, ent: e, i, first: true, src: o.src || "helirocket", guide: o.guide || null, prox: null, direct: o.direct || 0 });
  if (e) trail(i, true);
  stats.rockets++;
}
function tickRockets(dt) {
  // a trail whose rocket is gone without passing through here (the round reset empties the list): stopped
  if (trailOn.size > rockets.length || (trailOn.size && (TNOW * 4 | 0) % 8 === 0)) {
    const live = new Set(); for (const r of rockets) if (r.ent) live.add(r.i);
    for (const k of [...trailOn]) if (!live.has(k)) trail(k, false);
  }
  for (let i = rockets.length - 1; i >= 0; i--) {
    const r = rockets[i];
    if (r.guide) steerMissile(r, dt);
    r.vel.z -= r.grav * dt;
    const np = vadd(r.pos, r.vel, dt);
    const seg = vsub(np, r.pos), L = vlen(seg) || 1e-6, dir = vscale(seg, 1 / L);
    let hitAt = -1, heli = null;
    if (!finiteV(np) || TNOW >= r.until || Math.abs(np.x) > AIRX + 900 || Math.abs(np.y) > AIRY + 900 || np.z > AIRZ + 700 || np.z < WATER_Z - 400) {
      if (r.ent) parkRocket(r);
      rockets.splice(i, 1); continue;               // left the world: no burst on the sky shell
    }
    let tr; try { tr = Instance.TraceLine({ start: r.pos, end: np, ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) { tr = undefined; }
    if (tr && tr.didHit) hitAt = tr.fraction * L;
    for (const h of allHelis) {
      if (h.team === r.team || h.state === "dead") continue;
      const d = raySphere(r.pos, dir, L, heliCentre(h), CONFIG.HELI.HIT_RADIUS);
      if (d >= 0 && (hitAt < 0 || d < hitAt)) { hitAt = d; heli = h; }
    }
    let man = null;
    for (const q of roster) {
      if (!q.alive || q.team === r.team || q.seated || !q.p.deployed) continue;
      // (fix pass) the body as two spheres of DIRECT_R (hips, chest) inside the 32 x 72 hull: the old 44-u sphere counted a rocket
      // passing 40 u beside a man as a direct hit
      const rr = CONFIG.HELI.ROCKET.DIRECT_R || 20;
      const d1 = raySphere(r.pos, dir, L, v3(q.pos.x, q.pos.y, q.pos.z + 22), rr), d2 = raySphere(r.pos, dir, L, v3(q.pos.x, q.pos.y, q.pos.z + 52), rr);
      const d = d1 >= 0 && d2 >= 0 ? Math.min(d1, d2) : Math.max(d1, d2);
      if (d >= 0 && (hitAt < 0 || d < hitAt)) { hitAt = d; heli = null; man = q; }
    }
    if (heli) man = null;
    if (hitAt < 0 && r.prox) { hitAt = 0; heli = r.prox; stats.mslProx++; }       // a guided missile's proximity fuze (steerMissile)
    if (hitAt >= 0) {
      const at = vadd(r.pos, dir, hitAt);
      if (r.ent) parkRocket(r);
      rockets.splice(i, 1);
      // (overhaul 4) a direct hit on a man: the warhead's DIRECT damage to him first (the small blast alone does not kill)
      if (man && r.direct > 0 && man.pawn) { hurt(man.pawn, r.direct, creditOf(r.slot, r.team), CSDamageTypes.BLAST, r.src); stats.rocketDirect = (stats.rocketDirect || 0) + 1; }
      if (heli) { damageHeli(heli, r.heli, r.slot, r.src); stats.rocketHeliHits++; if (r.guide) stats.mslHeliHits++; }
      if (r.guide) stats.mslHits++;
      blast({ pos: at, radius: r.blast, damage: r.damage, team: r.team, slot: r.slot, fo: -1, heliRadius: heli ? 0 : r.blast * 0.6, heliDamage: r.heli * 0.5,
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
// one rocket from the pods (overhaul 4: single rockets, the pods alternating left, right, left, right: PODS are listed in L / R pairs).
// AI pilots and the arcade model: toward the aim point, held inside the pods' gimbal around the level nose. fixed (human pilot, sim model):
// aimDir is already the pods' line (the nose plus the small convergence, rocketDir) and is flown as is. A loaded barrage (h.brg, the
// killstreak reward) is fired instead of the rockets: the same key, every BARRAGE.INTERVAL s, with its own warhead and spread.
function brgCfg() { const B = CONFIG.HELI.BARRAGE; return B && B.ON ? B : null; }
function fireRockets(h, pawn, aimDir, spread, fixed) {
  const R = CONFIG.HELI.ROCKET, M = h.M, B = brgCfg(), brg = !!B && h.brg > 0;
  if ((!brg && h.rockets < 1) || TNOW < h.rocketAt || h.landed || M.PODS.length < 2) return false;
  const W = brg ? B : R;
  h.rocketAt = TNOW + (brg ? B.INTERVAL : R.INTERVAL || R.PAIR_INTERVAL || 0.35);
  if (brg) { h.brg--; stats.barrageFired = (stats.barrageFired || 0) + 1; } else h.rockets--;
  const a = angOf(aimDir);
  const yaw = fixed ? a.yaw : h.yaw + clampN(wrap180(a.yaw - h.yaw), -R.GIMBAL_YAW, R.GIMBAL_YAW), pitch = fixed ? a.pitch : clampN(a.pitch, -R.GIMBAL_UP, R.GIMBAL_DOWN);
  const org = heliOrigin(h), pod = M.PODS[h.podI++ % M.PODS.length];
  const s = Math.max(spread || 0.008, brg ? B.SPREAD || 0 : R.SPREAD_MIN || 0);      // (fix pass: SPREAD_MIN, FFAR-like dispersion for everyone)
  const d0 = dirOf({ pitch, yaw, roll: 0 }), d = vnorm(v3(d0.x + gauss() * s, d0.y + gauss() * s, d0.z + gauss() * s));
  launchRocket({ pos: vadd(local(org, h.B, pod), d, 30), vel: vadd(vscale(d, R.SPEED), h.vel, 0.5), team: h.team, slot: h.seats[0].slot, grav: R.GRAVITY,
                 blast: W.BLAST, damage: W.DAMAGE, heli: W.HELI, life: R.LIFE, gunRadius: W.GUN_DISABLE, direct: brg ? 0 : R.DIRECT || 0,
                 src: brg ? "helibarrage" : "helirocket" });
  const rs = sndNext(h, "rkt"); if (rs) fire(rs, "StartSound");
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
// ------------------------------------------------------------------ guided missiles (overhaul 2, playtest feedback 2: "both helicopters get
// missiles and guns"). CONFIG.HELI.MSL (04_cfg_heli2.js) and per model M.MSL { name, COUNT }. A missile is a rocket (the same pool, props,
// hit and blast code) with a guide: { tgt: an enemy helicopter it homes on (locked at launch) } or { tgt: null }: launched toward the
// pilot's crosshair point and flying straight on (overhaul 4 removed the command guidance). Missiles fly on the missile props (rocketSlot).
// Seeker (pilot; fix pass: always on while the rails are loaded in flight): every SEEK_EVERY ticks the nearest enemy helicopter inside
// CONE deg of the look line, within RANGE and in sight; held LOCK_TIME s on the same one, inside GATE deg of the nose, it locks.
// Keys (tickMissileSeat, overhaul 4): MOUSE1 while the seeker shows LOCK = a homing missile; MOUSE1 otherwise = rockets.
// A homing missile that loses sight of its target for LOS_LOSE s (terrain, a karst tower between) flies on straight: that is the
// counter, with the target's warnings (MSL LOCK while a seeker holds it, MISSILE while one is inbound).
// (perf pass) one merged object per airframe, made anew every 16 ticks (it was built up to six times a tick)
function mslCfg(h) {
  const M = h && h.M && h.M.MSL;
  if (!M || !(M.COUNT > 0)) return null;
  if (h.mslC && tickNo - h.mslCAt < 16 && tickNo >= h.mslCAt && h.mslCM === M) return h.mslC;
  h.mslCAt = tickNo; h.mslCM = M;
  return (h.mslC = Object.assign({}, CONFIG.HELI.MSL || {}, M));
}
function mslSeek(h, from, dir, MS, cone) {
  let best = null, ba = cone;
  for (const x of allHelis) {
    if (x.team === h.team || !x.ent || x.state === "dead" || x.state === "crashing") continue;
    const c = heliCentre(x), v = vsub(c, from), d = vlen(v);
    if (d > MS.RANGE || d < MS.MIN) continue;
    const a = Math.acos(clampN(vdot(v, dir) / (d || 1), -1, 1)) * R2D;
    if (a > ba) continue;
    let tr; try { tr = Instance.TraceLine({ start: from, end: c, ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) { tr = undefined; }
    if (tr && tr.didHit && tr.fraction < 0.98) continue;
    best = x; ba = a;
  }
  return best;
}
// the seeker of a helicopter for this tick: from / dir = the pilot's camera and look line (AI: the nose). Returns "off" | "seek" | "lock"
// (fix pass) the lock needs the target inside GATE deg of the NOSE too (the seeker looks along the look line, which free look can point
// anywhere): off the nose the seeker stays at "seek" (h.mslOff: the cue says NOSE ON TARGET) and the lock clock restarts.
// Returns "off" (nothing in the cone), "seek" or "lock". (overhaul 4: `armed` is no longer used; kept for old callers)
function mslTrack(h, from, dir, MS, cone, armed) {
  if (h.tick % (MS.SEEK_EVERY || 4) === 0) {
    const t = mslSeek(h, from, dir, MS, cone);
    if (t !== h.mslTgt) { h.mslTgt = t; h.mslSince = TNOW; }
  }
  if (h.mslTgt && (h.mslTgt.state === "dead" || h.mslTgt.state === "crashing")) h.mslTgt = null;
  h.mslOff = false;
  if (h.mslTgt && MS.GATE) {
    const v = vsub(heliCentre(h.mslTgt), heliCentre(h)), d = vlen(v) || 1;
    if (Math.acos(clampN(vdot(v, h.B.f) / d, -1, 1)) * R2D > MS.GATE) { h.mslOff = true; h.mslSince = TNOW; }
  }
  const lock = !!h.mslTgt && !h.mslOff && TNOW - h.mslSince >= MS.LOCK_TIME;
  if (lock) h.mslTgt.lockedAt = TNOW;
  return lock ? "lock" : h.mslTgt || armed ? "seek" : "off";
}
function fireMissile(h, slot, homing) {
  const MS = mslCfg(h);
  if (!MS || h.msl < 1 || TNOW < h.mslAt || h.landed || h.state !== "flying") return false;
  h.mslAt = TNOW + MS.INTERVAL; h.msl--;
  const org = heliOrigin(h), P = h.M.PODS && h.M.PODS.length ? h.M.PODS : [[60, 0, 40]], side = h.mslI++ % 2;
  const rail = P[Math.min(P.length - 1, side)], from = local(org, h.B, rail);
  const tgt = homing && h.mslTgt && h.mslTgt.state !== "dead" ? h.mslTgt : null;
  // off the rail toward the target, at most RAIL deg off the nose (then the guidance takes it; mslSlew, never backwards). (overhaul 4) No
  // target: toward the crosshair point, at most FREE_RAIL deg off the nose, and straight on from there (no command guidance any more)
  const want = tgt ? vnorm(vsub(heliCentre(tgt), from)) : h.mslAim ? vnorm(vsub(h.mslAim, from)) : vnorm(vadd(h.B.f, h.B.u, -0.04));
  const d = mslSlew(h.B.f, want, tgt ? MS.RAIL || 10 : MS.FREE_RAIL || MS.RAIL || 10);
  launchRocket({ pos: vadd(from, d, 40), vel: vadd(vscale(d, MS.LAUNCH), h.vel, 1), team: h.team, slot, grav: 0, blast: MS.BLAST, damage: MS.DAMAGE,
                 heli: MS.HELI, life: MS.LIFE, gunRadius: MS.GUN_DISABLE, src: "helimissile", kind: "missile",
                 guide: { MS, tgt, lost: 0, n: 0 } });
  stats.missiles++; if (tgt) stats.mslLocked++; else stats.mslFree = (stats.mslFree || 0) + 1;
  if (!sndPlay(h, side ? "msl_b" : "msl")) { if (!sndPlay(h, "msl")) { const rs = sndNext(h, "rkt"); if (rs) fire(rs, "StartSound"); } }
  if (tgt) tgt.mslInAt = TNOW;
  return true;
}
// a guided missile's flight (tickRockets, before the move): speed builds to SPEED; the nose turns at most TURN_MAX deg/s
// (a LAT lateral-acceleration budget) toward a lead point on the target; with no target it flies straight on. Proximity fuze PROX u from the target helicopter.
function steerMissile(r, dt) {
  const g = r.guide, MS = g.MS;
  let sp = vlen(r.vel); const cur = sp > 1 ? vscale(r.vel, 1 / sp) : v3(1, 0, 0);
  sp = Math.min(MS.SPEED, sp + MS.ACCEL * dt);
  let want = null, turn = 0;
  if (g.tgt) {
    const t = g.tgt;
    if (t.state === "dead" || t.state === "crashing" || !t.ent) g.tgt = null;
    else {
      const c = heliCentre(t), dd = dist3(c, r.pos);
      if ((g.n++ & 3) === 0) {
        let tr; try { tr = Instance.TraceLine({ start: r.pos, end: c, ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) { tr = undefined; }
        g.lost = tr && tr.didHit && tr.fraction < 0.97 ? g.lost + 4 / 64 : 0;
        if (g.lost >= MS.LOS_LOSE) { g.tgt = null; stats.mslLost++; }
      }
      if (g.tgt) {
        if (dd < MS.PROX) r.prox = t;
        t.mslInAt = TNOW;
        want = vnorm(vsub(vadd(c, t.vel, MS.LEAD * dd / Math.max(sp, 1)), r.pos)); turn = mslTurn(MS, sp, MS.LAT, MS.TURN);
      }
    }
  }
  const dir = want ? mslSlew(cur, want, turn * dt) : cur;       // no target (lost, or launched without one): straight on
  r.vel = vscale(dir, sp);
}
// the pilot's missile seeker and cue, every tick in the seat (tickSeat). (overhaul 4: one key) The seeker runs whenever the rails are
// loaded and the airframe flies, along the look line (the nose unless SHIFT looks round); it locks only with the target inside GATE deg of
// the nose. MOUSE1 pressed while it shows LOCK fires one homing missile (tickSeat gives MOUSE1 to the missiles then, and no rockets).
// launch: MOUSE1 pressed this tick while the seeker was at LOCK.
function tickMissileSeat(p, h, launch, camPos, eye, aimPt) {
  const MS = mslCfg(h);
  if (!MS) return;
  h.mslAim = aimPt || null;
  const ready = h.msl > 0 && !h.landed && h.state === "flying";
  const st = ready && !p.afk ? mslTrack(h, camPos, dirOf(eye), MS, MS.CONE) : "off";
  if (st === "off") h.mslTgt = null;
  h.mslSt = st; h.mslStAt = TNOW;
  if (launch && !p.afk) {
    if (st === "lock" && fireMissile(h, p.slot, true)) toast(p, MS.name + " AWAY", 1.5);
    else if (TNOW - p.gunNote > 1.5) { p.gunNote = TNOW; toast(p, h.msl < 1 ? "MISSILES EMPTY" : st !== "lock" ? "LOCK LOST" : "RAIL RELOADING", 1.5); }
  }
  // the cue's word (hud missileState label): LOCK at a lock, NOSE ON TARGET while the seeker holds a helicopter off the nose
  const label = st === "lock" ? "MOUSE1  MISSILE" : st === "seek" && h.mslOff && h.mslTgt ? "NOSE ON TARGET" : "";
  uiMissile(p, st === "off" ? { state: "off", pip: null } : { state: st, pip: h.mslTgt ? heliCentre(h.mslTgt) : aimPt || null, label });
}
// AI pilots: a missile at an enemy helicopter held inside AI_CONE of the nose for LOCK_TIME x AI_LOCK s (never command guided)
function tickMissileAI(h) {
  const MS = mslCfg(h);
  if (!MS || h.msl < 1 || h.landed || h.state !== "flying" || TNOW < h.mslAt) return;
  const st = mslTrack(h, local(heliOrigin(h), h.B, [200, 0, 60]), h.B.f, MS, MS.AI_CONE, false);
  h.mslSt = st; h.mslStAt = TNOW;                  // (fix pass) a bot-flown airframe has its seek / lock tones too
  if (st === "lock" && TNOW - h.mslSince >= MS.LOCK_TIME * MS.AI_LOCK) fireMissile(h, h.seats[0].slot, true);
}
// the seeker tones (point_soundevent loops, on their edges) and the target's warnings; tickHeli, every tick of a live airframe
function tickMissileTones(h) {
  const st = h.mslStAt && TNOW - h.mslStAt < 0.1 ? h.mslSt : "off", A = h.aud || (h.aud = {});
  if (A.mslSt === undefined) A.mslSt = "off";
  if (st !== A.mslSt) {
    if (A.mslSt === "seek") sndLoop(h, "seek", false); else if (A.mslSt === "lock") sndLoop(h, "lock", false);
    if (st === "seek") sndLoop(h, "seek", true); else if (st === "lock") sndLoop(h, "lock", true);
    A.mslSt = st;
  }
  const warn = h.state !== "dead" && ((h.mslInAt && TNOW - h.mslInAt < 0.3) || (h.lockedAt && TNOW - h.lockedAt < 0.3));
  if (!!warn !== !!A.mslWarn) { A.mslWarn = !!warn; sndLoop(h, "mslwarn", !!warn); }      // the target's own warning (optional emitter)
  if (Array.isArray(h.warns)) {
    if (h.mslInAt && TNOW - h.mslInAt < 0.3) h.warns.unshift("MISSILE"); else if (h.lockedAt && TNOW - h.lockedAt < 0.3) h.warns.unshift("MSL LOCK");
  } else if (!h.warn) {
    if (h.mslInAt && TNOW - h.mslInAt < 0.3) h.warn = "MISSILE"; else if (h.lockedAt && TNOW - h.lockedAt < 0.3) h.warn = "MSL LOCK";
  }
}
// where the pilot's camera is: the cockpit eye, or the FOLLOW_POSITION chase camera rebuilt from the eye angles
// (overhaul 5, helicam) chase: pivot (origin + FUP) - f * back + u * lift in the eye frame, from the offset last SENT to the client (what
// the player really has, as Skylark's cameraRay), pulled in along pivot -> camera to CLIP_PAD short of a solid as clipCameraOffset does
// (the in-game pull-in path is an assumption: docs/OVERHAUL_5_HELICAM.md section 6). p.camClip = the share of the offset kept (0..1).
// One trace per chase viewer per tick: kept for the tick (pilotAimPoint asks again).
function pilotCam(p, h, eye) {
  if (p.camKind === "cockpit") return pilotEye(h);
  const c = p.camCache, o = heliOrigin(h);
  if (c && c.t === TNOW && c.h === h && c.pitch === eye.pitch && c.yaw === eye.yaw && c.back === p.camSentBack && c.lift === p.camSentLift
      && c.o.x === o.x && c.o.y === o.y && c.o.z === o.z) return c.pos;
  const K = camCfg(h), B = angleBasis({ pitch: eye.pitch, yaw: eye.yaw, roll: 0 });
  const back = p.camSentBack || K.BACK, lift = Number.isFinite(p.camSentLift) ? p.camSentLift : K.LIFT;
  const piv = v3(o.x, o.y, o.z + K.FUP), want = vadd(vadd(piv, B.f, -back), B.u, lift);
  let clip = 1, tr;
  try { tr = Instance.TraceLine({ start: piv, end: want, ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
  if (tr && tr.didHit && !tr.startedInSolid) { const len = Math.hypot(back, lift); clip = clampN((tr.fraction * len - (K.CLIP_PAD || 0)) / len, 0, 1); }
  const pos = clip < 1 ? vadd(piv, vsub(want, piv), clip) : want;
  p.camClip = clip;
  p.camCache = { t: TNOW, h, o, pitch: eye.pitch, yaw: eye.yaw, back: p.camSentBack, lift: p.camSentLift, pos, skip: Math.max(0, back * clip - 40) };
  return pos;
}
// where the pilot's crosshair points: the camera ray traced from the eye (cockpit) or, in chase, from 40 u before the point where it
// passes over the pivot (LIFT above the airframe, and hitIgnore looks through every helicopter): a target just past the nose is aimed at
function pilotAimPoint(p, h, eye) {
  const f = dirOf(eye), cam = pilotCam(p, h, eye), L = 9000;
  const skip = p.camKind === "cockpit" ? 20 : p.camCache ? p.camCache.skip : 0;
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
// (balance, 22 Dec) a small game: neither side has more than CONFIG.AI.LOW_MEN players (dead, waiting and bots count too)
let lowAt = -1, lowIs = false;
function lowPop() {
  if (lowAt !== tickNo) { lowAt = tickNo; let t = 0, c = 0; for (const r of roster) if (r.team === T) t++; else if (r.team === CT) c++; lowIs = Math.max(t, c) <= (CONFIG.AI.LOW_MEN || 0); }
  return lowIs;
}
// the pilot gun's rounds: as configured, or weaker against men (AI.LOW_GUN) from a bot's hands in a small game
function pilotRounds(h, G) {
  const k = h.M.AI && h.M.AI.LOW_GUN;
  if (!(k > 0) || k === 1) return G;
  const q = players.get(h.seats[0].slot);
  return q && q.bot && lowPop() ? Object.assign({}, G, { damage: G.damage * k }) : G;
}
function tickPilotGun(h, inp, dt) {
  const pg = pilotGun(h);
  if (!pg) return;
  const G = pg.G, st = pg.st, firing = !!inp.gun && !!inp.gunAt && h.state === "flying" && !h.landed;
  const muzzle = G === h.M.GUN && st.dir && finiteV(st.dir) ? dgMuzzle(h, st.dir) : local(heliOrigin(h), h.B, G.muzzle);
  const want = inp.gunAt && dist3(inp.gunAt, muzzle) > 60 ? vnorm(vsub(inp.gunAt, muzzle)) : clampAimBody(h.B.f, h.B, G.yaw, 0, 0, 0).dir;
  const c = clampAimBody(want, h.B, G.yaw, G.cone, G.up, G.down);
  st.dir = clampAimBody(slewDir(st.dir, c.dir, (G.slew || 360) * dt), h.B, G.yaw, G.cone, G.up, G.down).dir;
  st.clamped = c.clamped; st.body = dgBody(h, st.dir);
  if (gunTick(st, G, firing, dt)) stats.pilotGunShots++, gunRound(st, pilotRounds(h, G), muzzle, st.dir, pawnOf(h.seats[0].slot), h.team, () => heliReport(h, pg.G === h.M.GUN ? G.snd || "gun" : "gun"), G.range, undefined, "heligun");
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
    if (pg.st.dir && ((h.tick + p.slot) % S.GUN_EVERY === 0 || !h.gunPip)) h.gunPip = rayPoint(pg.G === h.M.GUN ? dgMuzzle(h, pg.st.dir) : local(heliOrigin(h), h.B, pg.G.muzzle), pg.st.dir, pg.G.range, S.FAR).pos;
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
  if (r.clamped) { if ((h.tick + p.slot) % S.GUN_EVERY === 0 || !h.gunnerPip) h.gunnerPip = rayPoint(r.muzzle, r.dir, G.range, S.FAR).pos; gun = h.gunnerPip; }
  sendSight(p, { xhair: xhairOf(h.gun), cam: { pos: camPos, ang: eye }, pips: { gun, rkt: null, fpm: null, bore: null } });
}
// the seat's info line on the instruments when nothing is wrong (overhaul 4, R2: at most 5 words, no key list) and the first-time hint
function seatHint(h, kind) {
  if (kind === "pilot") return h.landed && !h.hold ? "E  OUT" : "";      // (the hover hold has its own lamp)
  const low = h.landed || h.alt < CONFIG.HELI.BOARD_ALT ? "E  OUT" : "";      // (26 Dec: what E does in the air is the prompt under the crosshair, 31_hull seatPrompt)
  return kind === "gunner" ? "R  RELOAD" + (low ? "   " + low : "") : low;
}
function seatToast(h, kind) {
  if (kind === "pilot") return simOn() ? "SPACE  LIFT   MOUSE1  FIRE   !controls" : "MOUSE1  FIRE   !controls";
  if (kind === "gunner") return "MOUSE1  FIRE   R  RELOAD   E  OUT";
  return "E  OUT / PARACHUTE   !swap  SEAT";
}
// a seat's controls as five card lines of at most 34 characters (!controls and the boarding card; 90_main seatHelp may return this)
function heliKeyHelp(h, kind) {
  const M = h.M, PG = M.PILOT_GUN;
  if (kind === "pilot") {
    if (!simOn()) return ["SPACE climbs, CTRL descends", "Mouse turns, WASD moves", M.ROCKETS ? "MOUSE1: rocket (" + M.ROCKETS + " a pad stop)" : PG && typeof PG === "object" ? "MOUSE1: nose gun" : "No pilot weapon",
      PG === "chin" ? "MOUSE2: chin gun (no gunner)" : "F: cockpit / chase view", "Land slow and level. E: out"];
    // (overhaul 4) MOUSE1 = a rocket (4 a pad stop, pods L / R), or at a LOCK a homing missile; 5 kills = a barrage at the next pad stop
    if (M.MSL) return ["SPACE/CTRL  COLLECTIVE", "W/S  NOSE   A/D  BANK", "MOUSE1  ROCKET   MOUSE2  GUN", "ON LOCK: MOUSE1  MISSILE", "R  HOVER HOLD   F  VIEW"];
    return ["SPACE/CTRL  COLLECTIVE", "W/S  NOSE   A/D  BANK", "MOUSE  PEDALS   SHIFT  LOOK",
      (M.ROCKETS ? "MOUSE1  ROCKETS" : PG && typeof PG === "object" ? "MOUSE1  NOSE GUN" : "R  HOVER HOLD   F  VIEW"),
      M.ROCKETS || (PG && typeof PG === "object") ? (PG === "chin" ? "MOUSE2  GUN   R  HOLD   F  VIEW" : "R  HOVER HOLD   F  VIEW") : "E  OUT"];
  }
  if (kind === "gunner") return ["MOUSE1  FIRE", "R  RELOAD", "E  OUT", "E  LOW AND SLOW: FAST-ROPE", CONFIG.CHUTE.GUNNER ? "E  HIGHER: PARACHUTE, WASD STEERS" : ""];
  return ["E  OUT", "E  LOW AND SLOW: FAST-ROPE", "E  HIGHER: PARACHUTE, WASD STEERS", "!swap  SEAT", ""];
}

// ------------------------------------------------------------------ the killstreak barrage (overhaul 4, docs/OVERHAUL_4.md 8)
// heliStreak(a, victim): called from OnPlayerKill (90_main) for every kill, a = the killer's player record (undefined for no enemy
// killer), victim = the dead player's record. The victim's own streak ends with his death (a held token stays). A kill by an airframe's
// gun, rockets or missile (dmgSrc heligun / helirocket / helimissile) counts for the player in that airframe's pilot seat: his own kills
// and his gunner's. Barrage kills (helibarrage) never count. At BARRAGE.KILLS he earns a token (at most MAX; while one is held the
// streak does not grow), toast "BARRAGE READY: PAD".
function heliStreak(a, victim) {
  const B = brgCfg(), lh = victim && victim.lastHit, src = dmgSrc || (lh && TNOW - lh.at <= 0.5 ? lh.src : "");   // (fix pass: not only inside TakeDamage)
  if (victim) { victim.brgStreak = 0; victim.lastHit = null; }
  if (!B || !a) return;
  if (src === "helibarrage") { stats.barrageKills = (stats.barrageKills || 0) + 1; return; }
  if (src !== "heligun" && src !== "helirocket" && src !== "helimissile") return;
  const h = a.heli;
  if (!h || h.seats[0].slot < 0) return;
  const pl = players.get(h.seats[0].slot);
  if (!pl || pl.team !== a.team || (pl.bot && !B.AI)) return;
  if (!(h.M.ROCKETS > 0 && h.M.PODS.length >= 2)) return;          // (fix pass: an airframe with no pods earns no barrage)
  if ((pl.brgTok || 0) >= (B.MAX || 1)) return;
  pl.brgStreak = (pl.brgStreak || 0) + 1;
  stats.heliStreakKills = (stats.heliStreakKills || 0) + 1;
  if (pl.brgStreak >= B.KILLS) {
    pl.brgStreak = 0; pl.brgTok = (pl.brgTok || 0) + 1;
    stats.barrageEarned = (stats.barrageEarned || 0) + 1;
    if (!pl.bot) toast(pl, "BARRAGE READY: PAD", 3);
  }
}
// on the own pad (tickHeliCore): the pilot's token is turned into a loaded barrage after BARRAGE.LOAD s (the rockets give way to it).
// Returns true while it is loading.
function barrageLoad(h) {
  const B = brgCfg();
  if (!B || h.brg > 0 || h.seats[0].slot < 0) { h.brgAt = 0; return false; }
  const pl = players.get(h.seats[0].slot);
  if (!pl || !(pl.brgTok > 0) || !(h.M.ROCKETS > 0 && h.M.PODS.length >= 2)) { h.brgAt = 0; return false; }   // (fix pass: the token waits for a gunship)
  if (!h.brgAt) h.brgAt = TNOW;
  if (TNOW - h.brgAt < (B.LOAD || 0)) return true;
  pl.brgTok--; pl.brgStreak = 0; h.brgAt = 0;
  h.brg = B.COUNT; h.rockets = 0; h.rearmAcc = 0;
  stats.barrageLoaded = (stats.barrageLoaded || 0) + 1;
  if (!pl.bot) toast(pl, "BARRAGE LOADED", 2);
  return false;
}

// ------------------------------------------------------------------ damage, crash, wreck, respawn
// src = what did it, for the stats ("rifle", "mg", "at", "heligun", "helirocket", "arty", "mount"; no attacker = "crash")
function damageHeli(h, dmg, attackerSlot, src, as) {
  if (!h || !h.ent || h.locked || h.state === "dead" || h.state === "crashing" || !(dmg > 0)) return;     // (PT9: a parked, locked reserve takes none)
  if (attackerSlot >= 0) {
    const q = players.get(attackerSlot);
    if (q && q.team === h.team) return;
    if (TNOW < h.guardUntil) { stats.heliGuard++; return; }      // a helicopter just rolled out on its pad: no kills before anyone can reach it
    h.lastHitBy = attackerSlot; h.lastHitAt = TNOW; h.lastSrc = src || "rifle";
    h.lastAs = { how: statHow(h.lastSrc, q), cls: (as && as.cls) || statClass(q) };      // (it falls for seconds: he may have left the gun or his class by then)
  }
  h.dmgAt = TNOW;                                  // (S3: any damage cancels a steal hold on it, 32_steal.js)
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
  for (const s of h.seats) if (s.slot >= 0) toastSlot(s.slot, s === h.seats[0] ? "ENGINE OUT" : "BRACE", 4);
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
  { const lt = stats.heliLostByTeam || (stats.heliLostByTeam = {}); const o = lt[h.team] || (lt[h.team] = {}); o[src] = (o[src] || 0) + 1; }   // (S5 round 2: by side, for sim_balance)
  if (h.firstFlightAt) { const life = Math.round(TNOW - h.firstFlightAt); if (stats.heliLives.length < 400) stats.heliLives.push(life); if (stats.heliLivesTeam[h.team] && stats.heliLivesTeam[h.team].length < 200) stats.heliLivesTeam[h.team].push(life); h.firstFlightAt = 0; }   // (S5: by side too, for sim_balance)
  const pos = v3(h.pos.x, h.pos.y, h.pos.z + 20);
  const victims = [];
  for (const s of h.seats) {
    if (s.slot < 0) continue;
    const q = players.get(s.slot), pw = pawnOf(s.slot);
    if (q) { leaveHeli(q, pw, "crash"); if (pw) victims.push([q, pw]); }
    s.slot = -1;
  }
  h.state = "dead"; h.landed = true; h.respawnAt = TNOW + ((H.RESPAWN_TEAM && H.RESPAWN_TEAM[h.home || h.team]) || H.RESPAWN); h.wreckUntil = TNOW + H.WRECK_TIME; h.vel = v3(0, 0, 0);
  h.rotorSpeed = 0; h.pitch = 0; h.roll = 0; h.ai = null; h.inp = null;
  setEngine(h, false); setDust(h, false); setAnim(h, false); heliAudioOff(h);
  h.look = null; parkEnt(h.dgun, 60 + h.n + ((h.home || h.team) === CT ? 8 : 0));
  stats.heliLost++;
  if (!cfxCrash(h, pos)) effects(pos, false);      // (45_combatfx.js)
  if (h.wreck) { try { h.wreck.Teleport({ position: v3(h.pos.x, h.pos.y, h.pos.z), angles: { pitch: 0, yaw: h.yaw + wreckYaw(), roll: 0 } }); h.wreckOut = true; } catch (e) {} }
  const sm = ent("mv_heli_smoke_" + h.tag);
  if (sm) { try { sm.Teleport({ position: v3(h.pos.x, h.pos.y, h.pos.z + 40) }); } catch (e) {} }
  h.smoking = false; setSmoke(h, true);
  parkEnt(h.ent, 20 + h.n + (h.home || h.team) * 4); parkEnt(h.rotor, 30 + h.n + ((h.home || h.team) === CT ? 8 : 0)); parkEnt(h.tail, 40 + h.n + ((h.home || h.team) === CT ? 8 : 0));   // (S3: by its home side: a stolen one never lands on the other side's spot)
  for (const [q, pw] of victims) {
    let a = false; try { a = pw.IsAlive(); } catch (e) {}
    if (a) scriptKill(pw, killer, src, killerSlot >= 0 ? h.lastAs : null);
    a = false; try { a = pw.IsAlive(); } catch (e) {}
    if (a) {                                       // the kill was refused (another plugin, god mode): never leave him frozen in the air
      freeze(q, pw, false);
      try { const at = exitTo(q, pw, v3(h.pos.x, h.pos.y, groundZ(h.pos.x, h.pos.y, h.pos.z + 120))); pw.Teleport({ position: v3(at.x, at.y, at.z + 6), velocity: v3(0, 0, 0) }); } catch (e) {}
      equip(q, pw, false); stats.crashSurvivors++;
    }
  }
  if (!quiet) blast({ pos, radius: H.CRASH_BLAST, damage: H.CRASH_BLAST_DAMAGE, team: otherTeam(h.team), slot: killerSlot, fo: -1, heliRadius: 0, heliDamage: 0, gunRadius: 0, quiet: true, src, as: killerSlot >= 0 ? h.lastAs : null });
  h.engineOut = false; h.downAt = 0;
  if (H.LOSS_TICKETS) loseTicket(h.team, H.LOSS_TICKETS);
  if (killerSlot >= 0) {
    kq.merit++; toast(kq, "HELICOPTER DESTROYED", 2.5); reqEarn(kq, "heli"); srvEvent(kq, "aircraft");
    feed(otherTeam(h.team), nameOf(killerSlot) + " shot down a " + h.M.label, "good", false);
    feed(h.team, "We lost a " + h.M.label + " to " + nameOf(killerSlot), "bad", false);
  } else feed(h.team, "Our " + h.M.label + " crashed", "bad", false);
  // (S3) a stolen airframe goes back to the side it was built for: its wreck burns out and it respawns on its own pad (32_steal.js)
  if (h.stolen) unsteal(h);
}
function respawnHeli(h) {
  const H = CONFIG.HELI;
  h.state = "parked"; h.landed = true; h.hp = h.maxHp; h.rockets = h.M.ROCKETS; h.rearmAcc = 0; h.brg = 0; h.brgAt = 0;
  h.msl = h.M.MSL ? h.M.MSL.COUNT | 0 : 0; h.mslAcc = 0; h.mslAt = 0; h.mslTgt = null; h.lockedAt = 0; h.mslInAt = 0; h.pgun = gunFresh();
  h.pos = v3(h.pad.pos.x, h.pad.pos.y, h.pad.pos.z); h.vel = v3(0, 0, 0); h.yaw = h.pad.yaw; h.pitch = 0; h.roll = 0; h.spin = 0;
  h.gsN = 0; h.gsAt = undefined; h.gsHold = 0;
  h.lastHitBy = -1; h.padT = 0; h.gun = gunFresh(); h.alt = 0; h.speed = 0;
  h.guardUntil = TNOW + H.SPAWN_GUARD; h.stealGuardUntil = TNOW + ((CONFIG.STEAL && CONFIG.STEAL.RESPAWN_GUARD) || 0); h.idleT = 0; h.firstFlightAt = 0; h.overWater = false;
  simReset(h);
  setSmoke(h, false);
  heliAudioOff(h); h.wantSpin = 0;               // (fix pass) a fresh airframe is silent: no shutdown whine on the pad after a round reset
  placeHeli(h, true);
  setAnim(h, true);
  if (h.owner >= 0) toastSlot(h.owner, "NEW " + h.M.label + " ON PAD", 3);
}
// on one of the side's pads (the live one or a spare: overhaul 2 keeps the spare pads as landing spots)
function onOwnPad(h) { for (const q of h.pads || [h.pad.pos]) if (dist2(h.pos, q) < CONFIG.HELI.PAD_RADIUS) return true; return false; }
function hideWreck(h) {
  if (!h.wreckOut) return;
  h.wreckOut = false; stats.wrecksCleared++;
  parkEnt(h.wreck, 50 + h.n + (h.home || h.team) * 4);
  setSmoke(h, false);
}
// an empty, ownerless helicopter standing in the field goes back to its pad as it is (the pad then repairs and re-arms it)
function recallHeli(h) {
  h.pos = v3(h.pad.pos.x, h.pad.pos.y, h.pad.pos.z); h.vel = v3(0, 0, 0); h.yaw = h.pad.yaw; h.pitch = 0; h.roll = 0;
  h.idleT = 0; h.padT = 0; h.rotorSpeed = 0; h.alt = 0; h.speed = 0;
  simReset(h);
  setEngine(h, false); setDust(h, false); heliAudioOff(h); h.wantSpin = 0;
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
  h.pw = 1; h.pwS = 0;
  h.engineOut = false; h.outDmg = 0; h.downAt = 0; h.otT = 0; h.otAcc = 0; h.vrs = 0;
  h.ias = 0; h.vs = 0; h.hdg = ((90 - h.yaw) % 360 + 360) % 360; h.slip = 0; h.warns = []; h.view = "chase";
  h.ccip = null; h.ccipOn = false; h.gunPip = null; h.gunnerPip = null; h.lookYaw = undefined; h.trimP = null; h.trimR = null; h.trimOn = false;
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
const SIM_WARN_TEXT = { "ENGINE OUT": "ENGINE OUT", "PULL UP": "PULL UP", "VRS": "VORTEX RING: NOSE DOWN",
                        "LOW RPM": "LOW RPM: LESS COLLECTIVE", "OVERTORQUE": "OVERTORQUE: LESS COLLECTIVE", "ENGINE": "ENGINE DAMAGED" };
// (26 Dec) what the flight state asks of the engine for the same collective (CONFIG.HELI.SIM.POWER): h.pw, 1 = the hover out of ground effect; h.pwS = how much of
// the speed's saving is there (0-1). Eased, so it never jumps
function powerFactor(h, dt) {
  const S = CONFIG.HELI.SIM, P = S.POWER;
  if (!P || !P.ON) { h.pwS = 0; return (h.pw = 1); }
  const sm = (a, b, x) => { const t = clampN((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
  const up = sm(P.V2, P.V3, h.ias), save = sm(P.V0, P.V1, h.ias) * (1 - up), ge = Math.pow(Math.max(0, 1 - h.alt / (2 * (h.M.ROTOR_R || 400))), 2);
  const turn = P.PEDAL * clampN((h.M.ROTOR_DIR || 1) * h.yRate / S.YAW.RATE, 0, 1), men = P.MAN * Math.max(0, crewCount(h) - 2);
  const want = 1 - P.GE * ge * (1 - save) - P.SAVE * save * (1 - P.CLIMB * clampN(h.vel.z / P.VZ, 0, 1)) + P.TOP * up + Math.min(P.XTRA, turn + men);
  const k = 1 - Math.exp(-dt / P.TAU);
  h.pw += (want - h.pw) * k; h.pwS += (save - h.pwS) * k;
  return h.pw;
}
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
      h.warn = "OUT OF BOUNDS: TURNING BACK"; autoAtt = autoColl = true;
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
  h.tq = h.engineOut ? 0 : load * powerFactor(h, dt); h.vrs = L.vrs;
  // pedals: the nose follows the heading asked for (mouse), at most YAW.RATE x RPM, accelerating at YAW.ACC; the nose turns into the
  // relative wind above ETL (weathercock), and a collective jerk kicks the tail against the rotor's turn (torque)
  const gs = Math.hypot(h.vel.x, h.vel.y);
  const slipL = gs > 80 ? wrap180(Math.atan2(h.vel.y, h.vel.x) * R2D - h.yaw) : 0;     // + = the air comes from the left of the nose
  const yawT = auto && autoAtt && Number.isFinite(auto.yaw) ? auto.yaw : inp.yaw;
  let yc = clampN(wrap180(yawT - h.yaw) * Y.GAIN, -Y.RATE, Y.RATE) * clampN(h.nr, 0, 1);
  if (Math.abs(slipL) < 120) yc += Y.WEATHERCOCK * slipL * etlF;
  h.yRate += clampN(yc - h.yRate, -Y.ACC * dt, Y.ACC * dt);
  h.yRate += -(M.ROTOR_DIR || 1) * Y.TQ_KICK * ((h.engineOut ? 0 : load) - h.tqPrev);
  h.tqPrev = h.engineOut ? 0 : load;
  h.yaw = wrap180(h.yaw + h.yRate * dt);
  // thrust along the rotor axis, gravity, quadratic + linear drag per body axis
  const free = S.TORQUE.WARN / R.TQ_SCALE, cap = S.POWER && S.POWER.ON ? S.POWER.CAP * Math.min(1, 2.5 * h.pwS) * Math.max(0, h.coll - free) : 0;      // (POWER.CAP)
  const thrust = g * thrustRatio(h, L, h.coll - cap);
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
  h.tqPrev = h.coll * S.ROTOR.TQ_SCALE * h.nr; h.tq = h.tqPrev * powerFactor(h, dt);      // (ground effect: about 0.9 of it on the pad, as just over it)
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
    for (const s of h.seats) if (s.slot >= 0) toastSlot(s.slot, "LANDED   E  OUT", 5);
  }
  if (TNOW - h.downAt < (humansAboard(h) ? E.SCUTTLE : 3)) return;
  for (const s of h.seats) {
    if (s.slot < 0) continue;
    const q = players.get(s.slot), pw = pawnOf(s.slot);
    if (q) leaveHeli(q, pw, ""); else s.slot = -1;
  }
  explodeHeli(h, true);
}
// the airframe's tick and, after it, the missile tones / warnings (flightSim rebuilt h.warns) and an AI pilot's missile
function tickHeli(h, dt) {
  tickHeliCore(h, dt);
  if (!h.ent || h.state === "dead") return;
  if (h.dgSweep) dgTick(h);
  tickMissileTones(h);
  const q = h.seats[0].slot >= 0 ? players.get(h.seats[0].slot) : null;
  if (q && q.bot && h.ai && h.state === "flying") tickMissileAI(h);
}
function tickHeliCore(h, dt) {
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
  h.wantSpin = wantSpin;                                                     // the engine command (tickHeliAudio)
  h.rotorSpeed += clampN(wantSpin - h.rotorSpeed, -dt / H.SPOOL, dt / H.SPOOL);
  if (sim && !h.landed) h.rotorSpeed = clampN(h.nr, 0, 1);
  setEngine(h, h.rotorSpeed > 0.05 && !h.engineOut);
  tickHeliAudio(h);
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
      if (onOwnPad(h) && !h.engineOut) {
        h.padT += dt; h.gsN = 0;
        if (h.padT >= H.REPAIR_TIME && h.hp < h.maxHp) { h.hp = h.maxHp; stats.padRepairs++; setSmoke(h, false); for (const s of h.seats) if (s.slot >= 0) toastSlot(s.slot, "REPAIRED", 2); }
        // (overhaul 4) a barrage token held by the pilot: the pad loads the barrage in place of the rockets (barrageLoad); while one is
        // on the rails the rockets are not re-armed. Rockets one at a time: ROCKETS in REARM_TIME s.
        const brgLoading = barrageLoad(h);
        if (!(h.brg > 0) && !brgLoading && h.rockets < h.M.ROCKETS) { h.rearmAcc += h.M.ROCKETS * dt / (h.M.REARM_TIME || H.REARM_TIME); if (h.rearmAcc >= 1) { h.rearmAcc -= 1; h.rockets = Math.min(h.M.ROCKETS, h.rockets + 1); stats.padRearms++; } }
        const MSc = mslCfg(h);
        if (MSc && h.msl < MSc.COUNT) { h.mslAcc += MSc.COUNT * dt / MSc.REARM_TIME; if (h.mslAcc >= 1) { h.mslAcc -= 1; h.msl = Math.min(MSc.COUNT, h.msl + 1); stats.mslRearms++; } }
        h.warn = h.hp < h.maxHp ? "PAD: REPAIR " + Math.max(0, H.REPAIR_TIME - h.padT).toFixed(0) + " s" : brgLoading ? "PAD: LOADING BARRAGE"
               : !(h.brg > 0) && h.rockets < h.M.ROCKETS ? "PAD: RE-ARMING " + h.rockets + "/" + h.M.ROCKETS
               : MSc && h.msl < MSc.COUNT ? "PAD: MISSILES " + h.msl + "/" + MSc.COUNT : "";
        h.idleT = 0;
      } else {
        if (h.engineOut) h.warn = "ENGINE OUT   E  OUT";
        else if (inp.coll > 0.1 && h.rotorSpeed < 0.9) h.warn = "ROTOR " + Math.round(h.rotorSpeed * 100) + " %";
        // left in the field with no human aboard and no pilot assigned (the pilot quit, changed role or went AFK): the ground crew fetch
        // it (an AI gunner sitting in it no longer keeps it out there all round: he comes along). Its pilot back on his pad, alive and on
        // foot (he died in the air and redeployed while it let itself down somewhere): it is fetched for him at once (review 2)
        const r = h.owner >= 0 ? rosterAt[h.owner] : null, op = r ? r.p : null;
        const waiting = !!op && r.alive && op.deployed && !op.heli && op.mount < 0 && dist2(r.pos, h.pad.pos) < H.PAD_RADIUS + 340 && dist2(r.pos, h.pos) > H.BOARD_RADIUS;
        if (humansAboard(h) === 0 && (h.owner < 0 || waiting) && !h.engineOut) {
          h.idleT += dt;
          if (h.idleT >= (waiting ? H.FETCH : H.ABANDON)) { recallHeli(h); if (waiting) { stats.fetched++; toast(op, h.M.label + " ON PAD", 3); } return; }
        } else h.idleT = 0;
      }
      if (sim && inp.mode === "keys" && !h.warn && h.rotorSpeed >= 0.9 && h.coll > 0.05) h.warn = "COLLECTIVE " + Math.round(h.coll * 100) + " %   LIFT AT ~" + Math.round(100 * hoverColl(h)) + " %";
      if (h.rotorSpeed > 0 && (h.rotor || h.tail)) placeHeli(h, false);
      dgGround(h);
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
      else { const d = Math.hypot(h.pos.x, h.pos.y) || 1; tx += (-h.pos.x / d * H.BOUNDS.HOME_SPEED - tx) * bw.w; ty += (-h.pos.y / d * H.BOUNDS.HOME_SPEED - ty) * bw.w; h.warn = "OUT OF BOUNDS: TURNING BACK"; }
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
  if (inp.fire && inp.aim && (h.M.ROCKETS || h.brg > 0)) fireRockets(h, pawnOf(h.seats[0].slot), inp.aim, inp.spread, !!inp.fixed);
  if (h.M.PILOT_GUN && h.seats[0].slot >= 0) tickPilotGun(h, inp, dt);
  // effects that follow the airframe
  if (h.smoking && h.tick % 2 === 0) { const sm = ent("mv_heli_smoke_" + h.tag); if (sm) { try { sm.Teleport({ position: v3(np.x, np.y, np.z + h.groundOff + 90) }); } catch (e) {} } }
  const dusty = h.alt < H.DUST_ALT && h.rotorSpeed > 0.5;
  if (dusty && h.tick % 8 === 0) { const du = ent("mv_heli_dust_" + h.tag); if (du) { try { du.Teleport({ position: v3(np.x, np.y, h.gz + 4) }); } catch (e) {} } }
  setDust(h, dusty);
  if (!h.warn && h.hp < H.SMOKE_HP) h.warn = "DAMAGED: RETURN TO PAD";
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
    // (overhaul 2: the Mi-8TV's A-12.7 nose gun is on MOUSE2, MOUSE1 being its rockets: PILOT_GUN.key "alt")
    // (overhaul 4) the missiles own MOUSE1 while the seeker shows LOCK (last tick's state, tickMissileSeat): a press fires one homing missile
    const mslMode = !!mslCfg(h) && h.msl > 0 && h.mslSt === "lock" && TNOW - h.mslStAt < 0.1;
    const gunKey = PG === "chin" ? altKey : PG ? (PG.key === "alt" ? altKey : fireKey && !mslMode) : false;
    // F: cockpit <-> chase (only in the pilot seat: on foot F is the armory)
    if (pressed & CSInputs.LOOK_AT_WEAPON) {
      p.heliView = p.camKind === "cockpit" ? "chase" : "cockpit";
      setSeatCamera(p, pawn, h);
      toast(p, p.camKind === "cockpit" ? "COCKPIT VIEW" : "CHASE VIEW", 1.5);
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
      toast(p, h.hold ? "HOVER HOLD ON" : h.landed ? "AIRBORNE ONLY" : "HOVER HOLD OFF", 1.5);
    }
    if (h.hold && (fwd || side)) { h.hold = false; toast(p, "HOVER HOLD OFF", 1.5); }
    const camPos = pilotCam(p, h, eye), aimPt = h.landed ? null : pilotAimPoint(p, h, eye);
    // (24 Dec) on the ground the chin gun looks where the lone pilot looks; it fires in the air only (tickPilotGun)
    if (h.landed && PG === "chin" && h.dgun && pilotGun(h)) h.gun.body = dgBody(h, slewDir(dgDir(h), clampAimBody(dirOf(eye), h.B, h.M.GUN.yaw, h.M.GUN.cone, h.M.GUN.up, h.M.GUN.down).dir, (h.M.GUN.slew || 360) * dt));
    let rdir = null;
    if (sim && (h.M.ROCKETS || h.brg > 0) && aimPt) {
      rdir = rocketDir(h, aimPt);
      // (perf pass) no impact within CCIP_TIME is an answer too: it was asked again every tick, 12 traces each, whenever he looked at the sky
      if ((h.tick + p.slot) % H.SIGHT.CCIP_EVERY === 0 || !h.ccipOn) { h.ccip = rocketCCIP(h, rdir); h.ccipOn = true; }
    } else { h.ccip = null; h.ccipOn = false; }
    if (!p.afk) h.inp = { mode: "keys", fwd, side, coll: ((held & CSInputs.JUMP) ? 1 : 0) - ((held & CSInputs.DUCK) ? 1 : 0), fine,
              yaw: h.lookYaw !== undefined ? h.lookYaw : eye.yaw, fire: fireKey && !mslMode && (h.M.ROCKETS > 0 || h.brg > 0),
              aim: fireKey && !mslMode && (h.M.ROCKETS || h.brg > 0) && aimPt ? (rdir || pilotAim(p, h, eye)) : null, fixed: !!rdir, spread: 0,
              gun: gunKey, gunAt: aimPt };
    // an AFK pilot (no key, no look for AFK.TIME): the stick is let go so it does not fly on with the last keys held. It settles and
    // lets down; over the river it creeps to the bank first (a landing on water is a ditching). tickAfk takes him out once it is down.
    else { h.inp = letDown(h); h.hold = false; }
    // a trigger that does nothing says why, now and then (playtest 1: "helicopters need weapons")
    if ((pressed & (CSInputs.ATTACK | CSInputs.ATTACK2)) && TNOW - p.gunNote > 4) {
      const why = mslMode && fireKey ? ""                                         // (the missile's own notes: tickMissileSeat)
                : h.landed && (fireKey || gunKey) ? "AIRBORNE ONLY"
                : fireKey && !h.M.ROCKETS && !(PG && PG !== "chin" && PG.key !== "alt") ? "DOOR GUNNER ONLY"
                : fireKey && h.M.ROCKETS && h.rockets < 1 && !(h.brg > 0) ? "ROCKETS EMPTY: PAD"
                : altKey && PG === "chin" && !pilotGun(h) ? "GUNNER HAS THE GUN" : "";
      if (why) { p.gunNote = TNOW; toast(p, why, 3); }
    }
    easeCamera(p, h, dt);
    h.view = p.camKind === "cockpit" ? "cockpit" : "chase";
    if (pressed & CSInputs.USE) {
      if (h.landed || (CONFIG.CHUTE.PILOT && wayOut(h, p.seat) === "chute")) { leaveHeli(p, pawn, "use"); if (!p.heli) return; }
      else toast(p, CONFIG.CHUTE.PILOT ? "LAND FIRST" : "LAND FIRST: NO PILOT PARACHUTE", 2.5);
    }
    if ((h.tick + p.slot) % CONFIG.HUDCFG.SIGHT_EVERY === 0) pilotSight(p, h, eye, camPos);      // (perf pass: 32 times a second, on the attitude's tick)
    tickMissileSeat(p, h, mslMode && (pressed & CSInputs.ATTACK) !== 0, camPos, eye, aimPt);
  } else {
    if (s.kind === "gunner") {
      if (pressed & CSInputs.RELOAD) gunReload(h.gun, h.M.GUN);
      if (p.heldGun && (h.tick + p.slot) % 8 === 0) keepHeldGun(p, pawn);
      h.look = dgBody(h, dirOf(eye));
      const camPos = gunEye(h), r = tickHeliGun(h, pawn, p.team, eye, (held & CSInputs.ATTACK) !== 0, dt, undefined, camPos);
      if ((h.tick + p.slot) % CONFIG.HUDCFG.SIGHT_EVERY === 0) gunnerSight(p, h, eye, camPos, r);
      if (h.dgun && h.dgLog && (h.tick & 7) === 0) dgNote(h, h.dgLog);
    }
    // (26 Dec) no way down without a parachute (CONFIG.CHUTE off for his seat): he stays, instead of falling to his death
    if (pressed & CSInputs.USE) { if (!wayOut(h, p.seat)) toast(p, "LAND FIRST: NO PARACHUTE", 2.5); else { leaveHeli(p, pawn, "use"); if (!p.heli) return; } }
  }
  // somebody else gave him his legs back while he sits (an admin's noclip): the seat takes them again, or he and the hull push each other about
  if ((h.tick + p.slot) % 16 === 0) { try { if (pawn.GetMoveType() !== CSMoveType.NONE) { pawn.SetMoveType(CSMoveType.NONE); p.moveNone = true; stats.seatLegs = (stats.seatLegs || 0) + 1; } } catch (e) {} }
  drawFlight(p, h, s);
}
