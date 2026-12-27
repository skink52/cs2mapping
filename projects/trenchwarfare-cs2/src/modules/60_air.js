// 60_air: aircraft: arcade flight, guns, bombs, tracers, sights, cameras, crash

// ------------------------------------------------------------------ aircraft (arcade, mouse aim)
const bombs = [];
const tracers = [];
function tickTracers(dt) {
  try { tickRams(); } catch (e) { logErr("rams", e); }                   // aircraft against aircraft: once a tick, before the pilots' own ticks
  for (let i = tracers.length - 1; i >= 0; i--) {
    const r = tracers[i];
    const step = Math.min(r.left, CONFIG.AIR.TRACER_SPEED * dt);
    r.pos = vadd(r.pos, r.dir, step); r.left -= step;
    if (r.left <= 0 || !live(r.ent)) { park(r.ac, r.ent); tracers.splice(i, 1); continue; }
    try { r.ent.Teleport({ position: r.pos, angles: angOf(r.dir) }); } catch (e) {}
  }
}
// where a bomb released now would land: ballistic from the plane's velocity, ground looked up twice
function bombLanding(a) {
  const g = CONFIG.AIR.GRAVITY, p0 = v3(a.pos.x, a.pos.y, a.pos.z - 20), v = v3(a.f.x * a.speed, a.f.y * a.speed, a.f.z * a.speed);
  let gz = groundZ(p0.x, p0.y), x = p0.x, y = p0.y;
  for (let k = 0; k < 2; k++) {
    const h = p0.z - gz; if (h <= 0) break;
    const t = (v.z + Math.sqrt(v.z * v.z + 2 * g * h)) / g;
    x = p0.x + v.x * t; y = p0.y + v.y * t; gz = groundZ(x, y);
  }
  return v3(x, y, gz + 3);
}
// a world point on the pilot's screen: px from the centre (x right, y down) at 1080 high, from the camera gunAim saved (a.camPos /
// a.camB). null without a camera (script pilots). z = depth along the view (<= 1: behind the camera). IRONFRAME ifrHudProject.
function sightProject(a, pt) {
  const c = a.camPos, B = a.camB;
  if (!c || !B || !pt) return null;
  const d = v3(pt.x - c.x, pt.y - c.y, pt.z - c.z), F = CONFIG.AIR.SIGHT_HUD.FOCAL;
  const z = vdot(d, B.f), x = -vdot(d, B.l), y = vdot(d, B.u);
  if (!(z > 1)) return { x: x, y: -y, z: z };
  return { x: F * x / z, y: -F * y / z, z: z };
}
// moves sight mark <id> (panels id / id+"y" / id+"a") to the projected point pr: a grid step inside the screen, or an arrow on the edge
// pointing toward it (also when it is behind the camera). extra = more state classes for the art panel (the ring's size step)
function placeSight(p, id, pr, state) {
  const S = CONFIG.AIR.SIGHT_HUD;
  if (!pr) { hClass(p, id, "on", false); return; }
  let x = pr.x, y = pr.y, edge = !(pr.z > 1) || Math.abs(x) > S.EDGE_X || Math.abs(y) > S.EDGE_Y;
  if (edge) {
    if (Math.abs(x) < 1e-3 && Math.abs(y) < 1e-3) y = 1;           // straight behind: point down
    const k = Math.min(S.EDGE_X / (Math.abs(x) || 1e-6), S.EDGE_Y / (Math.abs(y) || 1e-6));
    x *= k; y *= k;
    const dir = ((Math.round(Math.atan2(y, x) / (Math.PI / 4)) % 8) + 8) % 8;   // 0 right, clockwise on screen (y down)
    hSwap(p, id + "a", "dir", "d" + dir);
  }
  else hSwap(p, id + "a", "dir", "");
  const kx = clampN(Math.round(x / S.STEP), -S.NX, S.NX), ky = clampN(Math.round(y / S.STEP), -S.NY, S.NY);
  hStep(p, id, "gx", kx + S.NX);
  hStep(p, id + "y", "gy", ky + S.NY);
  hSwap(p, id + "a", "st", edge ? "edge" : state);
  hClass(p, id, "on", true);
}
// pilot sights, on the pilot's own HUD only (17 Nov 2026; until then world props every player on the ground could see): the gun pip at
// the point the guns converge on (dim when they point at nothing inside GUN_RANGE), the bomb ring centred on the predicted landing point:
// a small mark, smaller the farther away it lands (24 Dec 2026: until then as wide as the blast, up to a third of the screen)
function drawSights(p, a) {
  const A = CONFIG.AIR, S = A.SIGHT_HUD, ac = a.ac;
  if (ac.gsight) park(ac, ac.gsight);                                   // old map props: never shown again (removed from the map later)
  if (ac.bsight) park(ac, ac.bsight);
  if (a.bombs > 0 && (!a.land || a.tick % 4 === 0)) a.land = bombLanding(a);   // before the bot return: 85_ai bombs on a.land
  if (p.bot || !a.camPos) return;
  const g = a.aim;
  placeSight(p, "tw_gpip", g ? sightProject(a, vadd(g.s, g.dir, g.dist)) : null, g && g.hit ? "" : "far");
  if (a.bombs > 0) {
    const pr = sightProject(a, a.land);
    const seen = pr && pr.z > 1 && Math.abs(pr.x) <= S.EDGE_X && Math.abs(pr.y) <= S.EDGE_Y;   // off screen: no size (the edge arrow is not scaled)
    hSwap(p, "tw_bringa", "size", seen ? "s" + Math.max(0, S.RING_FAR.findIndex((d) => pr.z >= d)) : "");
    placeSight(p, "tw_bring", pr, "");
  }
  else hClass(p, "tw_bring", "on", false);
}
// turn rate (deg/s) for a speed: brisk when slow, wider when fast, mushy near the stall
function turnRate(v) {
  const A = CONFIG.AIR, S = A.STEER;
  const r = clampN(S.RATE * Math.pow(S.REF_SPEED / Math.max(v, S.MIN_SPEED), 0.6), S.MIN_RATE, S.MAX_RATE);
  return r * clampN((v - A.V_STALL) / (A.V_MIN - A.V_STALL), A.TURN_SLOW, 1);
}
// a digital key as a stick: toward want in tIn seconds, back toward 0 (or through it) in tOut
function flightStick(cur, want, dt, tIn, tOut) {
  const growing = want !== 0 && Math.sign(want) === Math.sign(cur || want) && Math.abs(want) >= Math.abs(cur);
  const rate = 1 / Math.max(1e-3, growing ? tIn : tOut);
  return cur + clampN(want - cur, -rate * dt, rate * dt);
}
// 0 inside the flight box, rising to 1 at the hard wall; looks 1.5 turn radii ahead so the turn home starts in time
function boundsWeight(a) {
  const A = CONFIG.AIR, B = A.BOUNDS;
  const ahead = vadd(a.pos, a.f, B.AHEAD * a.speed / (Math.max(1, turnRate(a.speed)) * D2R));
  let w = 0, kind = "";
  for (const q of [a.pos, ahead]) {
    const wxy = Math.max(Math.abs(q.x) - A.BOX_X, Math.abs(q.y) - A.BOX_Y) / B.HARD, wz = (q.z - A.ALT_MAX) / B.HARD_Z;
    if (wxy > w) { w = wxy; kind = "xy"; }
    if (wz > w) { w = wz; kind = "z"; }
  }
  return { w: clampN(w, 0, 1), kind };
}
// a reversal keeps the side it started on (st.revSide) until it is done: with the aim almost straight behind, the side flipped from
// tick to tick (the bounds blend nudges the aim across 180 degrees), the plane never turned and held its dive into the ground
function capHeading(f, aim, maxRad, st) {
  const yf = Math.atan2(f.y, f.x), ya = Math.atan2(aim.y, aim.x);
  const dy = Math.atan2(Math.sin(ya - yf), Math.cos(ya - yf));
  if (Math.abs(dy) <= maxRad || Math.hypot(aim.x, aim.y) < 1e-3) { if (st) st.revSide = 0; return aim; }
  let side = Math.sign(dy) || 1;
  if (st) { if (st.revSide) side = st.revSide; else st.revSide = side; }
  const y = yf + side * maxRad, pz = clampN(aim.z, -1, 1), h = Math.sqrt(1 - pz * pz);
  return v3(Math.cos(y) * h, Math.sin(y) * h, pz);
}
// 0 to 1: how firmly the nose is held up so that an aircraft is FLOOR high when it leaves the map's own ground (CONFIG.AIR.EDGE). Free until the way
// left to the edge (less LEAD) is just enough for a climb of CLIMB; whoever flies inward low is left alone
function edgeClimb(a) {
  const E = CONFIG.AIR.EDGE, up = E.FLOOR - a.pos.z; if (up <= 0) return 0;
  const way = (q, f, e) => (Math.abs(q) > e ? 0 : f * Math.sign(q) > -0.3 ? (e - Math.abs(q)) / Math.max(0.2, f * Math.sign(q)) : 1e9);
  const d = Math.min(way(a.pos.x, a.f.x, E.X), way(a.pos.y, a.f.y, E.Y)); if (d > 1e8) return 0;
  return clampN(up / E.SOFT, 0, 1) * clampN(3 * up / (Math.max(1, d - E.LEAD) * E.CLIMB) - 2, 0, 1);
}
function pastGround(pos) { const E = CONFIG.AIR.EDGE; return Math.abs(pos.x) > E.X || Math.abs(pos.y) > E.Y; }
function farOutside(pos) {
  const A = CONFIG.AIR, F = A.BOUNDS.FAR;
  return Math.abs(pos.x) > A.BOX_X + F || Math.abs(pos.y) > A.BOX_Y + F || pos.z > A.ALT_MAX + F;
}
// one round: from the muzzle whose turn it is (CONFIG.AIR.MUZZLES, by the belt's count) to the point the guns converge on. That point is found from
// the middle of the muzzles, within GUN_GIMBAL of the nose, so two guns share it and the pip does not jump between them. No pt: straight ahead
function gunLine(a, pt) {
  const A = CONFIG.AIR, M = A.MUZZLES[a.ac.team], B = planeBasis(a), g = A.GUN_GIMBAL * D2R;
  const at = (m) => vadd(vadd(vadd(a.pos, B.f, m[0]), B.r, -m[1]), B.u, m[2]);
  const mid = at([0, 1, 2].map((k) => M.reduce((n, m) => n + m[k], 0) / M.length));
  const want = pt ? vnorm(vadd(pt, mid, -1)) : a.f, dir = angleBetween(a.f, want) <= g ? want : rotateToward(a.f, want, g);
  const q = vadd(mid, dir, pt ? clampN(dist3(pt, mid), 200, A.SIGHT_DIST * 3) : A.SIGHT_DIST), s = at(M[Math.max(0, a.ammo) % M.length]);
  return { s, dir: vnorm(vadd(q, s, -1)), dist: dist3(q, s) };
}
// the chase camera's position and view (the crosshair), rebuilt the way FOLLOW_POSITION places it: followed point + offset turned
// by the eye angles; guns converge on what the crosshair covers, within GUN_GIMBAL of the nose. A script pilot (85_ai) has no
// crosshair: steer.gunAt is the point it aims at (with its error already in it), held to the same gimbal
function gunAim(a, pawn, steer) {
  const A = CONFIG.AIR, F = A.CAM_FOLLOW;
  if (steer) return gunLine(a, steer.gunAt);
  let e; try { e = pawn.GetEyeAngles(); } catch (err) {}
  const B = angleBasis({ pitch: e ? e.pitch : 0, yaw: e ? e.yaw : 0, roll: 0 });
  const back = a.camBack || -A.CAM_OFFSET.x;
  const cam = a.view === "cockpit" ? cockpitPos(a) : vadd(vadd(v3(a.pos.x + F.x, a.pos.y + F.y, a.pos.z + F.z), B.f, -back), B.u, A.CAM_OFFSET.z);
  a.camPos = cam; a.camB = B;                                            // drawSights projects the HUD sights from this camera
  const L = A.GUN_RANGE + back;
  const tr = Instance.TraceLine({ start: cam, end: vadd(cam, B.f, L), ignoreEntity: gunSkip(a, pawn), traceHitboxes: true });
  const hitD = tr && tr.didHit ? Math.max(back + 150, tr.fraction * L) : L;
  const r = gunLine(a, vadd(cam, B.f, hitD));
  return { s: r.s, dir: r.dir, dist: r.dist, hit: !!(tr && tr.didHit) };
}
// what a pilot's own sight and guns pass through: his aircraft, its airscrew (the muzzles stand behind it), himself
function gunSkip(a, pawn) { return a.ac.prop ? [a.ac.ent, pawn, a.ac.prop] : [a.ac.ent, pawn]; }
// the dive sound: a pool of map emitters tw_plane_dive_1..DIVE.EMITTERS lent to an aircraft for the length of the sound (SetSourceEntity
// to it, then StartSound, as the engine's own emitter). Fewer map entities than one per aircraft; a busy emitter is never taken over
const diveBusy = [];                                   // emitter number -> { until, ac }
function diveSound(a, t) {
  const D = CONFIG.AIR.DIVE;
  if (a.diveArmed === undefined) a.diveArmed = true;
  if (!a.diveArmed) {
    if (a.f.z > -Math.sin(D.REARM * D2R) && t - (a.diveAt || -99) >= D.GAP) a.diveArmed = true;
    return;
  }
  if (a.f.z > -Math.sin(D.PITCH * D2R) || a.speed < D.SPEED) return;
  a.diveArmed = false; a.diveAt = t;
  for (let i = 1; i <= D.EMITTERS; i++) {
    const b = diveBusy[i];
    if (b && b.until > t) continue;
    if (!byName("tw_plane_dive_" + i)) break;           // a map without the pool (before tools/patch_sounds.py)
    diveBusy[i] = { until: t + D.LEN, ac: a.ac };
    a.diveEm = i;
    fire("tw_plane_dive_" + i, "SetSourceEntity", a.ac.ent.GetEntityName());
    fire("tw_plane_dive_" + i, "StartSound", undefined, 0.05);
    stats.dives++;
    return;
  }
  stats.divesSilent++;
}
// the flight ends (home, crash, AFK): a dive still sounding stops, or it would follow the aircraft to its park
function diveStop(a) {
  const i = a.diveEm; if (!i) return;
  a.diveEm = 0;
  const b = diveBusy[i];
  if (b && b.ac === a.ac && b.until > now()) { b.until = 0; fire("tw_plane_dive_" + i, "StopSound"); }
}
// the engine and the wind: three emitters of the aircraft, tw_plane_eng_ (the engine from the cockpit), tw_plane_gun2_ (the engine from the ground) and
// tw_plane_gun3_ (slipstream and wires, cockpit only), named so in the map from when they were guns. The loops of tools/sounds.py come in steps; a step is
// changed by stopping the emitter, giving it the next event and starting it: the event's own curves fade one into the other
const planeSuffix = (ac) => ac.ent.GetEntityName().slice("tw_plane_".length);
function stepIn(x, steps, was, hyst) { let k = 0; while (k < steps.length && x > steps[k] + (was === undefined ? 0 : was > k ? -hyst : hyst)) k++; return k; }
function engineStep(a, was) {
  const A = CONFIG.AIR, E = A.ENGINE;
  if (a.throttle < (was === 0 ? E.IDLE[1] : E.IDLE[0])) return 0;
  const v = clampN((a.speed - A.V_MIN) / (A.V_MAX - A.V_MIN), 0, 1.3);
  return 1 + stepIn(E.THROTTLE * a.throttle + (1 - E.THROTTLE) * v, E.STEPS, was ? was - 1 : undefined, E.HYST);
}
function planeSound(a, t) {
  const A = CONFIG.AIR, E = A.ENGINE, s = a.snd || (a.snd = { eng: undefined, wind: undefined, at: -99, windAt: -99, engOn: -99, windOn: -99 });
  const tg = planeSuffix(a.ac), side = tg.startsWith("ct") ? "ct" : "t";
  const play = (em, ev, on) => { const n = "tw_plane_" + em + "_" + tg; if (on) fire(n, "StopSound"); fire(n, "SetSoundEventName", ev); fire(n, "StartSound"); };
  if (t - s.at >= E.GAP) {
    const k = engineStep(a, s.eng);
    if (k !== s.eng || t - s.engOn >= E.RENEW) {
      play("eng", "tw.plane_engine_" + side + "_" + k, s.eng !== undefined);
      play("gun2", "tw.plane_engine_far_" + side + "_" + k, s.eng !== undefined);
      s.eng = k; s.at = s.engOn = t;
    }
  }
  if (t - s.windAt >= E.GAP) {
    const k = stepIn((a.speed - A.V_MIN) / (A.V_MAX - A.V_MIN), E.WIND, s.wind, E.HYST);
    if (k !== s.wind || t - s.windOn >= E.RENEW) { play("gun3", "tw.plane_wind_" + k, s.wind !== undefined); s.wind = k; s.windAt = s.windOn = t; }
  }
}
function planeSoundStop(a) {
  a.snd = undefined;
  for (const k of ["eng", "gun2", "gun3"]) fire("tw_plane_" + k + "_" + planeSuffix(a.ac), "StopSound");
}
function planeOfEntity(e) {
  if (!e || !points) return undefined;
  let nm = ""; try { nm = e.GetEntityName(); } catch (err) { return undefined; }
  if (!nm.startsWith("tw_plane_")) return undefined;
  for (const team of [T, CT]) for (const a of points.aircraft[team] || []) if (a.ent === e || a.ent.GetEntityName() === nm) return a;
  return undefined;
}
function startFlight(p, pawn, dest) {
  const team = pawn.GetTeamNumber();
  const list = (points.aircraft[team] || []).filter(a => live(a.ent));
  // a human takes one a script bot flies when none is free: the bot gives it up in this same call (aiYieldAircraft)
  const ac = list.find(a => a.pilot === p.slot) || list.find(a => a.pilot < 0) || (p.bot ? undefined : aiYieldAircraft(team, p));
  if (!ac) { toast(p, "No aircraft free", 4); return false; }
  ac.pilot = p.slot;
  const A = CONFIG.AIR;
  const base = freeAirPoint(p, team, dest ? dest.pos : ac.park);
  const f = v3(team === CT ? -1 : 1, 0, 0);
  p.air = { ac, born: now(), pos: v3(base.x, base.y, base.z + A.SPAWN_ALT), f, speed: A.V_CRUISE * 0.9, throttle: 0.7, bank: 0, yawRate: 0,
            phi: 0, stick: 0, roll: 0, angSent: undefined, propSent: undefined, camBack: -A.CAM_OFFSET.x, camSentBack: -A.CAM_OFFSET.x, camSentAt: -99,
            pullUp: false, tick: 0, aim: undefined,
            nextGun: 0, bombs: A.BOMBS, rearmAt: 0, lastHitBy: -1, lastHitGen: 0, lastHitAt: -99, warned: 0, ammo: A.GUN_AMMO, reloadAt: 0,
            view: p.airView || A.VIEW_DEFAULT, cam: undefined, camParent: undefined };
  try { pawn.DestroyWeapons(); pawn.GiveNamedItem("weapon_knife", false); } catch (e) {}
  try { pawn.SetMoveType(CSMoveType.NONE); } catch (e) {}
  propBlur(ac, true);
  hidePawn(pawn, true);                                 // the aircraft carries its own pilot figure; hits on the plane go to the pawn
  try { pawn.SetEyeAngles({ pitch: 0, yaw: team === CT ? 180 : 0, roll: 0 }); } catch (e) {}
  placePlane(p, pawn, true);
  if (!p.bot) setView(p, pawn);                         // a bot has no screen: no camera
  const nm = ac.ent.GetEntityName(), tg = nm.slice("tw_plane_".length);
  for (const k of ["eng", "gun", "gun2", "gun3"]) fire("tw_plane_" + k + "_" + tg, "SetSourceEntity", nm);
  fire("tw_plane_gun_" + tg, "SetSoundEventName", tg.startsWith("ct") ? "tw.plane_gun_ct" : "tw.plane_gun");
  p.sortie = true; p.lastActive = now(); stats.flights++;
  if (p.aiRole === "pilot") { stats.aiSorties++; p.aiFly = undefined; }
  return true;
}
function endFlight(p, pawn, crashed) {
  const a = p.air; if (!a) return;
  p.air = undefined;
  // the wreck hurts the pilot's enemies where it comes down, credited to the pilot. (It was credited to whoever last hit the plane:
  // that is the victims' own team-mate, so every death under a shot-down plane was a team kill. The hitter gets the pilot: crashPilot.)
  if (crashed) {
    stats.crashes++;
    impact({ team: p.team, k: -1, firerSlot: p.slot, firerGen: p.gen, src: "crash", x: a.pos.x, y: a.pos.y, z: a.pos.z, radius: 260, damage: 60 });
  }
  if (live(a.ac.ent)) {
    diveStop(a);
    planeSoundStop(a);
    fire("tw_plane_smoke_" + a.ac.ent.GetEntityName().slice("tw_plane_".length), "Stop");
    a.ac.ent.Teleport({ position: a.ac.park, angles: a.ac.parkAng, velocity: v3(0, 0, 0) });
    propBlur(a.ac, false);
    placeProp(a.ac);
  }
  a.ac.pilot = -1;
  park(a.ac, a.ac.gsight); park(a.ac, a.ac.bsight);
  hClass(p, "tw_fly", "show", false); hClass(p, "tw_prompt", "show", false); hClass(p, "tw_gpip", "on", false); hClass(p, "tw_bring", "on", false);
  if (pawn && live(pawn)) {
    try { const cam = pawn.GetCustomCamera(); if (cam) { cam.SetMode(CustomCameraMode.DISABLED); if (a.camParent) cam.SetParent(a.camParent); } } catch (e) {}
    try { if (pawn.IsAlive()) pawn.SetMoveType(CSMoveType.WALK); } catch (e) {}
    hidePawn(pawn, false);
  }
}
function placePlane(p, pawn, snap) {
  const a = p.air, A = CONFIG.AIR, f = a.f;
  const yaw = Math.atan2(f.y, f.x) * 180 / Math.PI, pitch = Math.asin(Math.max(-1, Math.min(1, f.z))) * 180 / Math.PI;
  const ang = anglesNear({ pitch: A.PITCH_SIGN * pitch, yaw: yaw + A.MODEL_YAW, roll: A.ROLL_SIGN * (a.roll || 0) }, snap ? undefined : a.angSent);
  a.angSent = ang;
  const vel = v3(f.x * a.speed, f.y * a.speed, f.z * a.speed);
  if (snap) a.ac.ent.Teleport({ position: a.pos, angles: ang, velocity: vel });
  else a.ac.ent.Move({ position: a.pos, angles: ang, velocity: vel });
  const ac = a.ac;
  if (ac.prop && ac.hub) {
    ac.spin = (ac.spin + (snap ? 0 : (ac.blur ? A.PROP_BLUR.RATE : 900 + 1500 * a.throttle) * Math.max(0.005, now() - (a.lastSpin || now())))) % 360;
    a.lastSpin = now();
    const Bq = angleBasis(ang), h = ac.hub;
    const hp = v3(a.pos.x + Bq.f.x * h.x + Bq.l.x * h.y + Bq.u.x * h.z, a.pos.y + Bq.f.y * h.x + Bq.l.y * h.y + Bq.u.y * h.z, a.pos.z + Bq.f.z * h.x + Bq.l.z * h.y + Bq.u.z * h.z);
    const pa = anglesNear({ pitch: ang.pitch, yaw: ang.yaw, roll: ang.roll + ac.spin }, snap ? undefined : a.propSent);
    a.propSent = pa;
    try { if (snap) ac.prop.Teleport({ position: hp, angles: pa, velocity: vel }); else ac.prop.Move({ position: hp, angles: pa, velocity: vel }); } catch (e) {}
  }
  const B = planeBasis(a);
  const hp = vadd(vadd(a.pos, f, -A.PILOT.back), B.u, A.PILOT.up);
  if (snap) pawn.Teleport({ position: hp, velocity: vel }); else pawn.Move({ position: hp, velocity: vel });
}
// who shot an aircraft up shortly before it came down
function lastHitter(p) {
  const a = p.air;
  return a.lastHitBy >= 0 && now() - a.lastHitAt < CONFIG.AIR.CRASH_CREDIT ? creditOf(a.lastHitBy, enemyOf(p.team), a.lastHitGen) : undefined;
}
function crashPilot(p, pawn) {
  const a = p.air; let killer = lastHitter(p);
  endFlight(p, pawn, true);
  if (killer) killer = creditOf(a.lastHitBy, enemyOf(p.team), a.lastHitGen);     // the wreck may just have come down on him: then by his controller
  p.crashing = true;
  hurt(pawn, { damage: 1000, damageTypes: CSDamageTypes.BLAST, attacker: killer || pawn, inflictor: killer || pawn }, killer ? "shot_down" : "crash_self", a.lastHitSrc);
  p.crashing = false;
}
function hitPilot(ac, damage, attackerPawn, src) {
  if (!ac || ac.pilot < 0) return;
  const vp = pawnOf(ac.pilot); const p = players.get(ac.pilot);
  if (!vp || !vp.IsAlive() || !p || !p.air) return;
  if (attackerPawn && attackerPawn.GetTeamNumber() === vp.GetTeamNumber()) return;
  const as = attackerPawn ? slotOfPawn(attackerPawn) : -1;
  if (as >= 0) { const q = players.get(as); p.air.lastHitBy = as; p.air.lastHitGen = q ? q.gen : 0; p.air.lastHitAt = now(); p.air.lastHitSrc = src || "shot_down"; }
  stats.planeHits++;
  const by = named(attackerPawn);                // (his last round may land in the tick he falls)
  hurt(vp, { damage, attacker: by, inflictor: by }, src || "shot_down");
}
// ---- aircraft are solid to each other (skink52, 24 Dec 2026). They are moved by the script, so the engine never lets them touch: every tick the
// way each pair came since the last look is walked in steps of RAM.STEP u of closing, and their bodies (RAM.BODY, boxes in the aircraft's axes)
// are tested. Both crash. Enemies: each gets the other's aircraft (a kill, as when he shot it down). Friends: nobody is blamed; whoever had shot
// one of them up a moment before gets that one. An aircraft counts RAM.SAFE s after take-off and once it has been clear of all others.
const flyers = [];                                     // who is up now: { p, pawn, a, d0: where he was at the last look }, for tickRams and the script pilots
function freeAirPoint(p, team, first) {                // two pilots who go up in the same tick must not start inside each other
  const near = (o) => { let m = 1e9; for (const q of players.values()) if (q !== p && q.air) m = Math.min(m, dist2(q.air.pos, o)); return m; };
  let best = first, bd = near(first);
  if (bd < 500) for (const s of points.plane[team] || []) { const d = near(s.pos); if (d > bd) { bd = d; best = s.pos; } }
  return best;
}
function tickRams() {
  const R = CONFIG.AIR.RAM, t = now();
  flyers.length = 0;
  for (const p of players.values()) {
    if (!p.air || !p.air.pos || !finiteV(p.air.pos)) continue;
    const pawn = pawnOf(p.slot); if (!pawn || !pawn.IsAlive()) continue;
    flyers.push({ p, pawn, a: p.air });
  }
  if (!R.ON) return;
  for (const q of flyers) { q.from = q.a.ramAt || q.a.pos; q.a.ramAt = q.a.pos; }
  for (let i = 0; i < flyers.length; i++) for (let j = i + 1; j < flyers.length; j++) {
    const A = flyers[i], B = flyers[j];
    if (!A.p.air || !B.p.air) continue;                                  // one of them has just gone down in this same look
    const r0 = vadd(B.from, A.from, -1), r1 = vadd(B.a.pos, A.a.pos, -1), way = vlen(vadd(r1, r0, -1));
    if (Math.min(vlen(r0), vlen(r1)) > R.NEAR + way) continue;
    if (!A.a.solid) A.crowd = true; if (!B.a.solid) B.crowd = true;      // still beside someone since take-off
    if (!A.a.solid || !B.a.solid) continue;
    const n = Math.max(1, Math.ceil(way / R.STEP));
    for (let k = 1; k <= n; k++) {
      const f = k / n;
      if (!bodiesTouch(A.a, vadd(A.from, vadd(A.a.pos, A.from, -1), f), B.a, vadd(B.from, vadd(B.a.pos, B.from, -1), f))) continue;
      ram(A, B); break;
    }
  }
  for (const q of flyers) if (!q.a.solid && !q.crowd && t - q.a.born >= R.SAFE) q.a.solid = true;
}
// the boxes of an aircraft standing at pos in the pose it has now
function bodyOf(a, pos) {
  const B = planeBasis(a), ax = [B.f, vscale(B.r, -1), B.u];
  return CONFIG.AIR.RAM.BODY[a.ac.team].map((b) => ({ ax, h: [(b[1] - b[0]) / 2, (b[3] - b[2]) / 2, (b[5] - b[4]) / 2],
    c: vadd(vadd(vadd(pos, ax[0], (b[0] + b[1]) / 2), ax[1], (b[2] + b[3]) / 2), ax[2], (b[4] + b[5]) / 2) }));
}
function bodiesTouch(a, pa, b, pb) {
  const A = bodyOf(a, pa), B = bodyOf(b, pb);
  return A.some((x) => B.some((y) => boxesMeet(x, y)));
}
// two turned boxes overlap unless one of the 15 axes parts them
function boxesMeet(x, y) {
  const d = vadd(y.c, x.c, -1);
  const parts = (n) => {
    const l = vlen(n); if (l < 1e-6) return false;
    let r = 0;
    for (let i = 0; i < 3; i++) r += x.h[i] * Math.abs(vdot(x.ax[i], n)) + y.h[i] * Math.abs(vdot(y.ax[i], n));
    return Math.abs(vdot(d, n)) > r;
  };
  for (let i = 0; i < 3; i++) if (parts(x.ax[i]) || parts(y.ax[i])) return false;
  for (const u of x.ax) for (const v of y.ax) if (parts(v3(u.y * v.z - u.z * v.y, u.z * v.x - u.x * v.z, u.x * v.y - u.y * v.x))) return false;
  return true;
}
function ram(A, B) {
  const foes = A.p.team !== B.p.team;
  stats.rams = (stats.rams || 0) + 1;
  // both pilots first, still in their seats, then the two wrecks: a wreck's blast must not take the other pilot's death away from the ram
  for (const [q, o] of [[A, B], [B, A]]) {
    const by = (foes ? creditOf(o.p.slot, o.p.team, o.p.gen) : lastHitter(q.p)) || q.pawn;
    q.p.crashing = true;
    hurt(q.pawn, { damage: 1000, damageTypes: CSDamageTypes.BLAST, attacker: by, inflictor: by }, by === q.pawn ? "crash_self" : foes ? "ram" : "shot_down", foes ? "crash" : q.a.lastHitSrc);
    q.p.crashing = false;
    toast(q.p, "Mid-air collision", 3);
  }
  for (const q of [A, B]) if (q.p.air) endFlight(q.p, q.pawn, true);
}
// a script pilot keeps clear: the nearest pass within AVOID_T s closer than AVOID u bends his aim away from it (never down when he is low)
function steerClear(a, aim) {
  const R = CONFIG.AIR.RAM; let out = aim;
  for (const q of flyers) {
    const b = q.a; if (b === a) continue;
    const d = vadd(b.pos, a.pos, -1); if (vlen(d) > 6000) continue;
    const v = vadd(vscale(b.f, b.speed), a.f, -a.speed), vv = vdot(v, v);
    const m = vadd(d, v, vv > 1 ? clampN(-vdot(d, v) / vv, 0, R.AVOID_T) : 0), miss = vlen(m);
    if (miss >= R.AVOID) continue;
    // straight at each other: both go to their own right, as the rule of the air has it
    const away = miss > 60 ? vscale(m, -1 / miss) : v3(a.f.y, -a.f.x, 0.3);
    if (away.z < 0 && a.pos.z - (a.gz || 0) < 700) away.z = 0;
    out = vadd(out, away, 2.5 * (1 - miss / R.AVOID));
  }
  return out === aim ? aim : vnorm(out);
}
// steer: a script pilot's inputs (85_ai aiSteer): { aim, held, pressed, gunAt } in place of the eye angles and the keys
function tickAir(p, pawn, dt, pressed, held, steer) {
  const a = p.air, A = CONFIG.AIR, t = now();
  if (!live(a.ac.ent)) { endFlight(p, pawn, false); return ""; }
  if (steer) { held = steer.held; pressed = steer.pressed; }
  if (held & CSInputs.FORWARD) a.throttle = Math.min(1, a.throttle + A.ACCEL * dt);
  if (held & CSInputs.BACK) a.throttle = Math.max(0, a.throttle - A.ACCEL * dt);
  // aim: where the pilot looks (raw, every tick); near the walls / ceiling blended toward home, nose down in a stall
  let aim = steer ? steer.aim : dirOf(pawn.GetEyeAngles());
  if (!finiteV(aim)) aim = a.f;
  if (steer) aim = steerClear(a, aim);
  else if (pressed & CSInputs.USE) toggleView(p, pawn);
  let prompt = "";
  const bw = boundsWeight(a);
  // at the hard wall the way home is chosen afresh: with the side of the pilot's own last turn still held it could lead the long way round, outward
  if (bw.w >= 1) { if (!a.walled) { a.walled = true; a.revSide = 0; a.wallSide = 0; } } else a.walled = false;
  if (bw.w > 0) {
    const home = vnorm(v3(-a.pos.x, -a.pos.y, A.BOUNDS.HOME_Z - a.pos.z));
    // blended by heading and climb separately: a vector sum (or slerp) of two nearly opposite directions points straight up
    // the turn home keeps its side (a.wallSide) while home is nearly behind: flying straight out, the side flipped as the plane
    // crossed the line to the centre, the turn undid itself and the aircraft overflew the wall into farOutside (destroyed)
    const ya = Math.atan2(aim.y, aim.x), yh = Math.atan2(home.y, home.x);
    let dh = Math.atan2(Math.sin(yh - ya), Math.cos(yh - ya));
    if (Math.abs(dh) > 150 * D2R && a.wallSide) dh = a.wallSide * Math.abs(dh); else a.wallSide = Math.sign(dh) || 1;
    const y = ya + bw.w * dh;
    const pz = clampN(aim.z + (clampN(home.z, -0.3, 0.3) - aim.z) * bw.w, -1, 1), hz = Math.sqrt(1 - pz * pz);
    aim = v3(Math.cos(y) * hz, Math.sin(y) * hz, pz);
    prompt = bw.kind === "z" ? "TOO HIGH" : "TURN BACK";
  } else a.wallSide = 0;
  const lift = edgeClimb(a);
  if (lift > 0 && aim.z < A.EDGE.CLIMB * lift) {
    const z = A.EDGE.CLIMB * lift, h = Math.hypot(aim.x, aim.y) || 1, k = Math.sqrt(1 - z * z) / h;
    aim = v3(aim.x * k, aim.y * k, z);
    if (!prompt || lift > 0.5) prompt = "PULL UP";
  }
  if (a.speed < A.V_STALL) { aim = vnorm(v3(aim.x, aim.y, Math.min(aim.z, -0.5))); prompt = "STALL: NOSE DOWN"; }
  const gz = groundZ(a.pos.x, a.pos.y);
  a.gz = gz;
  // look-ahead pull-up warning (trees, hangars, hills), a few planes per tick
  a.tick++;
  if ((a.tick + p.slot) % A.PULLUP_EVERY === 0) {
    const tr = Instance.TraceLine({ start: a.pos, end: vadd(a.pos, a.f, a.speed * A.PULLUP_SECONDS), ignoreEntity: planeEnts(), ignorePlayers: true });
    a.pullUp = !!(tr && tr.didHit);
  }
  if (!prompt && (a.pullUp || (a.pos.z - gz < 320 && a.f.z < 0.05))) prompt = "PULL UP";
  // steer (steerAim, from an earlier flight project of ours): the nose slerps toward the aim, proportional (GAIN) and capped by the turn rate
  // a reversal is flown as a level turn: the aim is held within 90 degrees of the heading (two nearly opposite vectors make
  // the slerp's great circle tip over the top, which a jet can loop but a biplane shouldn't)
  aim = capHeading(a.f, aim, Math.PI / 2, a);
  const S = A.STEER, R = A.ROLL, sdt = Math.max(dt, 1e-3);
  const wMax = turnRate(a.speed) * D2R;
  const th = angleBetween(a.f, aim);
  const step = bw.w >= 1 ? wMax * sdt : Math.min(wMax * sdt, S.GAIN * th * sdt);
  const yawOld = Math.atan2(a.f.y, a.f.x) * R2D;
  const inside = Math.abs(a.f.z) <= Math.sin(S.PITCH_LIMIT * D2R) + 1e-9;
  const nf = rotateToward(a.f, aim, step);
  if (finiteV(nf)) a.f = inside ? clampPitch(nf, S.PITCH_LIMIT) : nf;
  const yawRate = wrap180(Math.atan2(a.f.y, a.f.x) * R2D - yawOld) / sdt;
  a.yawRate = yawRate * D2R;
  a.bank += clampN(clampN(-yawRate * S.BANK_GAIN, -S.BANK_MAX, S.BANK_MAX) - a.bank, -S.BANK_RATE * sdt, S.BANK_RATE * sdt);
  // A/D: a free roll on top of the bank (no auto level; the mouse steers exactly the same rolled or not)
  const rollWant = bw.w >= 1 ? 0 : ((held & CSInputs.RIGHT) ? 1 : 0) - ((held & CSInputs.LEFT) ? 1 : 0);
  a.stick = flightStick(a.stick, rollWant, sdt, R.IN, R.OUT);
  if (a.stick) a.phi = wrap180(a.phi + a.stick * R.RATE * sdt);
  a.roll = a.phi ? a.phi + a.bank * Math.cos(a.phi * D2R) : a.bank;
  // speed: throttle target, gravity along the flight path
  const target = A.V_MIN + (A.V_MAX - A.V_MIN) * a.throttle;
  a.speed += (target - a.speed) * Math.min(1, dt * 0.6) - A.DIVE_GAIN * a.f.z * dt;
  a.speed = Math.max(A.V_STALL * 0.7, Math.min(A.V_MAX * 1.25, a.speed));
  const np = vadd(a.pos, a.f, a.speed * dt);
  if (!finiteV(np) || farOutside(np)) { crashPilot(p, pawn); return ""; }
  // collision with the world along the step (plus the nose), or the ground
  const tr = Instance.TraceLine({ start: a.pos, end: vadd(np, a.f, A.NOSE), ignoreEntity: planeEnts(), ignorePlayers: true });
  if ((tr && tr.didHit) || np.z < (pastGround(np) ? A.EDGE.CRASH : gz + A.ALT_MIN * 0.25)) { crashPilot(p, pawn); return ""; }
  a.pos = np;
  placePlane(p, pawn, false);
  diveSound(a, t); planeSound(a, t);
  easeCamera(a, dt, t);
  a.aim = gunAim(a, pawn, steer);
  if (a.view === "cockpit") { const cam = a.cam; if (cam && live(cam)) { try { cam.Move({ position: cockpitPos(a) }); } catch (e) {} } }
  // guns (belt; a short re-arm when empty)
  if (a.ammo <= 0 && t >= a.reloadAt) { a.ammo = A.GUN_AMMO; }
  if ((held & CSInputs.ATTACK) && t >= a.nextGun && a.ammo > 0) {
    a.nextGun = t + A.GUN_INTERVAL; stats.gunRounds++; if (steer) stats.aiGunRounds++;
    if (--a.ammo <= 0) { a.reloadAt = t + A.GUN_RELOAD; toast(p, "Reloading", 2); }
    if ((a.ammo % A.GUN_SOUND_EVERY) === 0) fire("tw_plane_gun_" + planeSuffix(a.ac), "StartSound");      // one emitter: each round cuts the tail of the last (tools/sounds.py)
    const s = a.aim.s, d0 = a.aim.dir;
    const dir = vnorm(v3(d0.x + gauss() * A.GUN_SPREAD, d0.y + gauss() * A.GUN_SPREAD, d0.z + gauss() * A.GUN_SPREAD));
    const g = Instance.TraceLine({ start: s, end: vadd(s, dir, A.GUN_RANGE), ignoreEntity: gunSkip(a, pawn), traceHitboxes: true });
    if ((a.ammo % A.TRACER_EVERY) === 0 && a.ac.tracerEnts.length) {
      const te = a.ac.tracerEnts[a.ac.ti++ % a.ac.tracerEnts.length];
      for (let i = tracers.length - 1; i >= 0; i--) if (tracers[i].ent === te) tracers.splice(i, 1);
      tracers.push({ ent: te, ac: a.ac, pos: s, dir, left: g && g.didHit ? g.fraction * A.GUN_RANGE : A.GUN_RANGE });
    }
    if (g && g.didHit && g.hitEntity) {
      const he = g.hitEntity;
      const ac = planeOfEntity(he);
      if (ac) hitPilot(ac, A.GUN_DAMAGE * 1.5, pawn, "plane_gun");
      else {
        const hp = toPawn(he);
        if (hp && hp.IsAlive() && hp.GetTeamNumber() !== pawn.GetTeamNumber()) { stats.gunHits++; hurt(hp, { damage: A.GUN_DAMAGE, attacker: pawn, inflictor: pawn }, "plane_gun"); }
      }
    }
  }
  // bombs
  if (a.bombs < A.BOMBS && t >= a.rearmAt) { a.bombs++; a.rearmAt = t + A.BOMB_REARM; }
  let bombKey = (pressed & CSInputs.ATTACK2) !== 0;
  if (!steer) { try { bombKey = bombKey || pawn.WasInputJustPressed(CSInputs.ATTACK2); } catch (e) {} }   // a bot's own brain must not drop bombs
  if (bombKey && a.bombs > 0) {
    a.bombs--; if (a.rearmAt < t) a.rearmAt = t + A.BOMB_REARM;
    const be = a.ac.bombEnts.find(e => !bombs.some(b => b.ent === e));
    bombs.push({ pos: v3(a.pos.x, a.pos.y, a.pos.z - 20), vel: v3(a.f.x * a.speed, a.f.y * a.speed, a.f.z * a.speed), team: pawn.GetTeamNumber(), slot: p.slot, gen: p.gen, ent: be, ac: a.ac });
    stats.bombs++; if (steer) stats.aiBombs++;
    toast(p, "Bomb away", 1.5);
  }
  const smoking = pawn.GetHealth() <= CONFIG.AIR.SMOKE_HP;
  if (smoking !== !!a.smoking) { a.smoking = smoking; fire("tw_plane_smoke_" + a.ac.ent.GetEntityName().slice("tw_plane_".length), smoking ? "Start" : "Stop"); }
  drawSights(p, a);
  drawFlight(p, a, gz);
  return prompt;
}
function planeBasis(a) {
  if (a.angSent) { const B = angleBasis(a.angSent); return { f: B.f, r: vscale(B.l, -1), u: B.u }; }
  const f = a.f;
  let r = v3(f.y, -f.x, 0); const rl = vlen(r);
  r = rl < 1e-3 ? v3(0, -1, 0) : v3(r.x / rl, r.y / rl, 0);
  const u = v3(r.y * f.z - r.z * f.y, r.z * f.x - r.x * f.z, r.x * f.y - r.y * f.x);
  const b = a.bank * Math.PI / 180, c = Math.cos(b), s = Math.sin(b);
  return { f, r: vadd(v3(r.x * c, r.y * c, r.z * c), u, -s), u: vadd(v3(u.x * c, u.y * c, u.z * c), r, s) };
}
function cockpitPos(a) {
  const B = planeBasis(a), C = CONFIG.AIR.COCKPIT;
  return vadd(vadd(a.pos, B.f, -C.back), B.u, C.up[a.ac.team]);
}
// E in the air: the pilot's own eyes (how he starts, AIR.VIEW_DEFAULT) <-> the chase view; kept for his next flights
function toggleView(p, pawn) {
  const a = p.air;
  a.view = p.airView = a.view === "cockpit" ? "chase" : "cockpit";
  if (a.view === "chase" && a.cam && a.camParent) { try { a.cam.SetParent(a.camParent); } catch (e) {} }
  if (a.view === "chase") a.camParent = undefined;
  setView(p, pawn);
  stats.views = (stats.views || 0) + 1;
}
function setView(p, pawn) {
  const a = p.air, A = CONFIG.AIR;
  let cam; try { cam = pawn.GetCustomCamera(); } catch (e) {}
  if (!cam) return;
  a.cam = cam;
  try {
    if (a.view === "cockpit") {
      if (a.camParent === undefined) { try { a.camParent = cam.GetParent() || null; cam.SetParent(undefined); } catch (e) { a.camParent = null; } }
      cam.Teleport({ position: cockpitPos(a) });
      cam.SetMode(CustomCameraMode.CONTROLLED_POSITION);
    } else {
      cam.SetFollowConfig({ followEntity: a.ac.ent, followOffset: A.CAM_FOLLOW, cameraOffset: v3(-(a.camBack || -A.CAM_OFFSET.x), A.CAM_OFFSET.y, A.CAM_OFFSET.z), clipCameraOffset: true, cameraOffsetReturnStrength: A.CAM_RETURN });
      a.camSentBack = a.camBack; a.camSentAt = now();
      cam.SetMode(CustomCameraMode.FOLLOW_POSITION);
    }
  } catch (e) {}
}
// chase camera eases back as the speed rises (flightBoostCam, from an earlier flight project of ours): sent only when it moved CAM_MIN_STEP, at most every CAM_EVERY
function easeCamera(a, dt, t) {
  const A = CONFIG.AIR;
  if (a.view === "cockpit" || !a.cam || !live(a.cam)) return;
  const base = -A.CAM_OFFSET.x, fast = clampN((a.speed - A.V_CRUISE) / (A.V_MAX - A.V_CRUISE), 0, 1);
  const want = base + (A.CAM_BACK_FAST - base) * fast;
  a.camBack += (want - a.camBack) * (1 - Math.exp(-Math.max(0, dt) / A.CAM_TAU));
  if (Math.abs(want - a.camBack) <= A.CAM_SNAP) a.camBack = want;
  const moved = Math.abs(a.camBack - a.camSentBack);
  if (moved < 1e-6 || t - a.camSentAt < A.CAM_EVERY - 1e-6 || (moved < A.CAM_MIN_STEP && a.camBack !== want)) return;
  try {
    a.cam.SetFollowConfig({ followEntity: a.ac.ent, followOffset: A.CAM_FOLLOW, cameraOffset: v3(-a.camBack, A.CAM_OFFSET.y, A.CAM_OFFSET.z),
                            clipCameraOffset: true, cameraOffsetReturnStrength: A.CAM_RETURN });
    a.camSentBack = a.camBack; a.camSentAt = t;
  } catch (e) {}
}
const NEEDLE = (deg) => ((Math.round(deg / 5) % 72) + 72) % 72;
function drawFlight(p, a, gz) {
  const A = CONFIG.AIR, t = now();
  const kmh = a.speed * 0.0254 * 3.6, altm = Math.max(0, (a.pos.z - gz) * 0.0254);
  const hdg = ((Math.atan2(a.f.x, a.f.y) * 180 / Math.PI) + 360) % 360;   // north = +y
  hClass(p, "tw_fly", "show", true);
  hClass(p, "tw_status", "show", false);
  hStep(p, "tw_n_asi", "a", NEEDLE(-150 + 300 * Math.min(1, kmh / 300)));
  hStep(p, "tw_n_alt", "a", NEEDLE((altm % 1000) / 1000 * 360));
  hStep(p, "tw_n_rpm", "a", NEEDLE(-150 + 300 * (0.25 + 0.75 * a.throttle)));
  hStep(p, "tw_card", "a", NEEDLE(-hdg));
  hStep(p, "tw_n_bank", "a", NEEDLE(wrap180(a.roll || 0)));
  hText(p, "tw_alt_drum", String(Math.floor(altm / 1000)) + " " + String(Math.floor(altm % 1000 / 100)));
  hText(p, "tw_hdg_txt", ("00" + Math.round(hdg) % 360).slice(-3));
  hText(p, "tw_ammo_txt", ("000" + Math.max(0, a.ammo)).slice(-4));
  hClass(p, "tw_bomb1", "on", a.bombs >= 1); hClass(p, "tw_bomb2", "on", a.bombs >= 2);
  hText(p, "tw_fly_info", "SORTIES LEFT " + p.lives + "   KILLS " + p.kills + (a.ammo <= 0 ? "   RE-ARMING " + Math.max(0, a.reloadAt - t).toFixed(0) : "") +
        (a.bombs < A.BOMBS ? "   BOMB " + Math.max(0, a.rearmAt - t).toFixed(0) + "s" : ""));
}
function tickBombs(dt) {
  const A = CONFIG.AIR;
  for (let i = bombs.length - 1; i >= 0; i--) {
    const b = bombs[i];
    b.vel.z -= A.GRAVITY * dt;
    const np = vadd(b.pos, b.vel, dt);
    const tr = Instance.TraceLine({ start: b.pos, end: np, ignoreEntity: planeEnts(), ignorePlayers: true });
    if (tr && tr.didHit) {
      bombs.splice(i, 1); if (b.ent) park(b.ac, b.ent);
      impact({ team: b.team, k: -1, firerSlot: b.slot, firerGen: b.gen, src: "bomb", x: tr.end.x, y: tr.end.y, z: tr.end.z, radius: A.BOMB_RADIUS, damage: A.BOMB_DAMAGE });
    } else if (np.z < (pastGround(np) ? 0 : -2000)) { bombs.splice(i, 1); if (b.ent) park(b.ac, b.ent); }
    else { b.pos = np; if (b.ent) { try { b.ent.Teleport({ position: np, angles: angOf(vnorm(b.vel)) }); } catch (e) {} } }
  }
}
try { Object.assign(globalThis.__twDebug, { bodiesTouch, sightProject, flyers }); } catch (e) {}
