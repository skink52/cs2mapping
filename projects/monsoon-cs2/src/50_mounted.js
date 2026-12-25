// ------------------------------------------------------------------ 50_mounted: emplaced guns (mv_mount_N: the gun part pivots on its pintle)
const mounts = [];
// "<kind>:<team>" of mount n. cs_script cannot read the mv_mountinfo_N message key, so tools/build_script.mjs copies those keys from
// out/entities.json into LAYOUT.mountinfo; a layout.json "mounts" list works too. Without either: by where the gun stands.
function mountInfo(n, pos) {
  let kind = "", team = -1;
  const src = (LAYOUT.mountinfo && (LAYOUT.mountinfo[n] || LAYOUT.mountinfo[String(n)])) || (Array.isArray(LAYOUT.mounts) && LAYOUT.mounts[n - 1]) || "";
  const txt = typeof src === "string" ? src : src && src.kind ? src.kind + ":" + (src.team || "any") : "";
  if (txt) {
    const q = txt.toLowerCase().split(":");
    if (CONFIG.MOUNT.KINDS[q[0]]) kind = q[0];
    team = q[1] === "t" ? T : q[1] === "ct" ? CT : q[1] === "any" ? 0 : -1;
  }
  if (team < 0) {
    team = 0;
    for (const tm of TEAMS) { const c = LAYOUT[tagOf(tm)].centre; if (Math.hypot(pos.x - c[0], pos.y - c[1]) < CONFIG.MOUNT.BASE_RADIUS) team = tm; }
  }
  if (!kind) kind = team === CT ? "m2" : "dshk";
  return { kind, team };
}
// a base gun's damage on men at this aim distance (1 = full; MOUNT.BASE_FALLOFF); guns either side can take: always 1
function mountFalloff(m, d) {
  const F = CONFIG.MOUNT.BASE_FALLOFF;
  if (!m.base || !F || !F.ON || !(d > F.FULL)) return 1;
  return Math.max(F.MIN, 1 - (1 - F.MIN) * Math.min(1, (d - F.FULL) / Math.max(1, F.FAR - F.FULL)));
}
// the gun's numbers with the damage on men scaled (cached per 5 % step: no object a shot)
function mountK(m, f) {
  if (f >= 1) return m.K;
  const k = Math.round(f * 20);
  let K = m.kAt.get(k);
  if (!K) { K = Object.assign({}, m.K, { damage: m.K.damage * k / 20 }); m.kAt.set(k, K); }
  return K;
}
function mountMuzzle(kind) {
  const g = LAYOUT.models && LAYOUT.models[kind];
  return g && Number.isFinite(g.muzzle) && g.muzzle > 0 ? g.muzzle : CONFIG.MOUNT.MUZZLE;
}
// the gunner's geometry for a kind: CONFIG.GAME.MOUNT_GEOM, overridden by what the generator exports in LAYOUT.models[kind]
function mountGeom(kind) {
  const G = CONFIG.GAME.MOUNT_GEOM[kind] || {}, L = (LAYOUT.models && LAYOUT.models[kind]) || {}, C = CONFIG.MOUNT.CAM;
  const num = (a, b, c) => (Number.isFinite(a) ? a : Number.isFinite(b) ? b : c);
  const aa = !!(CONFIG.MOUNT.KINDS[kind] || {}).aa;
  return { standBack: num(L.stand_back, G.standBack, 46), camBack: Math.max(aa ? 30 : 42, num(L.cam_back, G.camBack, C.back)), camUp: num(L.cam_up, G.camUp, C.up),
           hide: typeof L.hide === "boolean" ? L.hide : !!G.hide, clip: !aa };
}
// how far a gun may point below the horizon at this yaw. A machine gun: MOUNT.DOWN all round. An AA gun (KINDS.arc, 09_cfg_guns.js): `down` toward its
// front, and over its own base never lower than `lift` deg ABOVE the horizon
function mountDown(m, yaw) {
  const A = m.K.arc; if (!A) return CONFIG.MOUNT.DOWN;
  const d = Math.abs(wrap180(yaw - m.yaw0)), t = clampN((d - A.front) / Math.max(1, A.rear - A.front), 0, 1);
  return A.down + (-A.lift - A.down) * t;
}
// the second emitter of a gun's report (GUN_STOCK): an old per-pad emitter nobody uses any more (its side has the new set), set to one of CS2's own
// events. m.stock = its name, "" = none left or switched off. gunRound asks for the report's emitter on the rounds that sound: that is when both go
function mountStock() {
  const S = CONFIG.GUN_STOCK, free = [];
  if (S && S.ON) for (const team of TEAMS) {
    if (!ent("mv_heli_" + tagOf(team) + "_snd_rotor")) continue;
    for (let n = 1; n <= padCount(team); n++) for (const k of ["eng", "gun", "rkt"]) { const e = "mv_heli_" + k + "_" + tagOf(team) + "_" + n; if (ent(e)) free.push(e); }
  }
  for (const m of mounts) {
    m.stock = ""; const ev = S && S.MOUNT[m.kind], e = ev ? free.shift() : undefined; if (!e) continue;
    try { ent(e).Teleport({ position: v3(m.pos.x, m.pos.y, m.pos.z + 10) }); } catch (err) { continue; }
    fire(e, "SetSoundEventName", ev); m.stock = e;
  }
}
function mountReport(m) { if (m.stock) fire(m.stock, "StartSound"); return "mv_mount_snd_" + m.n; }
function loadMounts() {
  mounts.length = 0;
  for (let n = 1; n <= CONFIG.MOUNT.MAX; n++) {
    const e = ent("mv_mount_" + n); if (!e) continue;
    if ((CONFIG.MOUNT.SKIP || []).includes(n)) continue;      // (fix pass) a gun out of play by config (balance lever; the prop stays as dressing)
    const pos = e.GetAbsOrigin(), ang = e.GetAbsAngles(), seat = poseOf("mv_mountseat_" + n), inf = mountInfo(n, pos);
    const B = angleBasis({ pitch: 0, yaw: ang.yaw, roll: 0 });
    need("mv_mount_snd_" + n);
    const m = { n, name: "mv_mount_" + n, ent: e, pos, yaw0: ang.yaw, seat: seat || { pos: local(pos, B, [-50, 0, -30]), ang: { pitch: 0, yaw: ang.yaw, roll: 0 } },
                kind: inf.kind, K: CONFIG.MOUNT.KINDS[inf.kind], muzzle: mountMuzzle(inf.kind), team: inf.team, user: -1, st: gunFresh(),
                aimYaw: ang.yaw, aimPitch: 0, sentYaw: ang.yaw, sentPitch: 0, stock: "", brl: 0,
                cone: CONFIG.MOUNT.KINDS[inf.kind].arc ? CONFIG.MOUNT.KINDS[inf.kind].arc.cone : inf.team ? CONFIG.MOUNT.CONE : CONFIG.MOUNT.CONE_ANY,
                up: CONFIG.MOUNT.KINDS[inf.kind].arc ? CONFIG.MOUNT.KINDS[inf.kind].arc.up : CONFIG.MOUNT.UP,
                // overhaul 1: where the gunner stands (at the grips, on the ground, behind the gun as it traverses) and his camera
                geo: mountGeom(inf.kind), standYaw: ang.yaw, gz: new Map(), aimPt: null, boreAt: 0, limit: false,
                // overhaul 2: a base gun (one side only) loses damage on men past MOUNT.BASE_FALLOFF.FULL (05_cfg_game2.js)
                base: !!inf.team, kAt: new Map() };
    m.flag = mountFlag(m);
    mounts.push(m);
    const z = mountGround(m, ang.yaw);
    log("mount " + n + " " + inf.kind + ": gunner " + m.geo.standBack + " u behind the pintle, feet " + Math.round(m.pos.z - z) + " u below it" + (m.geo.hide ? " (hidden)" : ""));
  }
  mountStock();
}
// the ground under the gunner's feet when the gun points along yaw (one trace per 5 degrees of traverse, cached): never floating, never
// sunk. Without a hit (or a hit far off the seat's height) the seat marker's ground, which the generator checked.
function mountGround(m, yaw) {
  const k = Math.round(wrap180(yaw) / 5), c = m.gz.get(k);
  if (c !== undefined) return c;
  const sp = mountStandXY(m, yaw), seatZ = m.seat.pos.z - 8;
  let z = seatZ;
  try {
    const tr = Instance.TraceLine({ start: v3(sp.x, sp.y, m.pos.z + 10), end: v3(sp.x, sp.y, m.pos.z - 260), ignoreEntity: m.ent, ignorePlayers: true });
    if (tr && tr.didHit && finiteV(tr.end) && tr.end.z - seatZ < 16 && tr.end.z - seatZ > -24) z = tr.end.z + 1;     // (a tripod leg or a sandbag top is not ground)
  } catch (e) {}
  m.gz.set(k, z);
  return z;
}
function mountStandXY(m, yaw) { const b = m.geo.standBack, r = yaw * D2R; return { x: m.pos.x - Math.cos(r) * b, y: m.pos.y - Math.sin(r) * b }; }
function mountStandPos(m, yaw) { const s = mountStandXY(m, yaw); return v3(s.x, s.y, mountGround(m, yaw)); }
// is the stand point at this traverse clear for a standing hull? (fix pass 16 Dec: swung far round, an "any" mount put the gunner inside
// the sandbag horseshoe in front of it, half buried and covered by the bags.) One player trace per 5 degree step, cached with the ground.
// Not clear: the gunner stays at the last clear stand point while the gun turns on.
function mountStandClear(m, yaw) {
  if (!m.clear) m.clear = new Map();
  const k = Math.round(wrap180(yaw) / 5), c = m.clear.get(k);
  if (c !== undefined) return c;
  // world only (players never count: a team-mate standing there must not block the step for the rest of the map), from knee height
  // (STEP: a tripod leg or a kerb is no wall), 24 wide, to head height. The rest direction is the generator's checked seat: always clear.
  const at = mountStandPos(m, yaw);
  let ok = true;
  if (Math.abs(wrap180(yaw - m.yaw0)) > 1) {
    try {
      const tr = Instance.TraceBox({ start: v3(at.x, at.y, at.z + 18), end: v3(at.x, at.y, at.z + 19), mins: v3(-12, -12, 0), maxs: v3(12, 12, 52), ignoreEntity: m.ent, ignorePlayers: true });
      ok = !(tr && (tr.startedInSolid || tr.didHit));
    } catch (e) { ok = true; }
  }
  if (!ok) stats.mountStandBlocked = (stats.mountStandBlocked || 0) + 1;
  m.clear.set(k, ok);
  return ok;
}
function mountNear(p, pos) {
  let best = null, bd = CONFIG.MOUNT.USE_RADIUS;
  for (const m of mounts) {
    if (Math.abs(pos.z - m.seat.pos.z) > 90) continue;
    const d = dist2(pos, m.seat.pos);
    if (d < bd) { bd = d; best = m; }
  }
  return best;
}
// overhaul 2: a gun either side can take ("any") that stands at a flag (within MOUNT.FLAG_TIE u) belongs to that flag: only the side
// holding the flag may man it (either side while it is neutral), and its gunner lets go when the enemy takes it. Overhaul 1's balance gap (T won
// 23 % of the mixed matches) was mostly this: both neutral guns stand on the CT half of the valley (the bridge M2 south of B, the temple
// DShK at D), and the CT gunner at the bridge M2 killed about 30 T a round (sim_balance, overhaul 2 bisection in docs/SCRIPT.md).
function mountFlag(m) {
  const R = CONFIG.MOUNT.FLAG_TIE;
  if (m.team || !(R > 0)) return null;
  let best = null, bd = R;
  for (const f of flags) { const d = dist2(f.pos, m.pos); if (d < bd) { bd = d; best = f; } }
  return best;
}
// the side that may man m now (0 = either: a free gun, or a flag gun while its flag is neutral)
function mountSide(m) { return m.team ? m.team : m.flag ? m.flag.owner || 0 : 0; }
function mountFree(m, p) {
  const side = mountSide(m);
  if (side && side !== p.team) return false;
  if (m.user < 0) return true;
  const q = players.get(m.user);
  return !p.bot && !!q && q.bot;
}
function takeMount(p, pawn, m) {
  if (!mountFree(m, p)) return false;
  // (23 Dec) a bot doesn't push his own side's men from the grips: later. An enemy there doesn't keep him off
  if (p.bot) { const s = mountStandPos(m, m.aimYaw); if (fieldMen().some((e) => e.team === p.team && e.slot !== p.slot && !e.p.heli && manAt([e.q], s.x, s.y, s.z, 32))) return false; }
  if (m.user >= 0) { const q = players.get(m.user); if (q) aiRelease(q, true); if (m.user >= 0) return false; }
  unseat(p, pawn, "seat");
  m.user = p.slot; p.mount = mounts.indexOf(m);
  // (overhaul 6 integration, C16) bare like a helicopter seat: the gunner stands at the grips (17 u from the pawn origin; the quad .50's
  // inside its tub) and MOUSE1 fires the gun, so a held knife swung into the gun's own mesh (the S4 sparks). leaveMount's equip gives it back.
  stow(pawn, true);
  freeze(p, pawn, true);
  // at the grips, feet on the ground, facing down the gun's rest direction (playtest 1: he stood 60 u back, 10 u in the air)
  m.standYaw = m.aimYaw;
  clearSeat(p, mountStandPos(m, m.standYaw));
  try { pawn.Teleport({ position: mountStandPos(m, m.standYaw), angles: { pitch: 0, yaw: m.standYaw, roll: 0 }, velocity: v3(0, 0, 0) }); pawn.SetEyeAngles({ pitch: 0, yaw: m.aimYaw, roll: 0 }); } catch (e) {}
  setTint(p, pawn, m.geo.hide ? 0 : 254);
  let cam; try { cam = typeof pawn.GetCustomCamera === "function" ? pawn.GetCustomCamera() : undefined; } catch (e) {}
  if (cam) {
    try {
      cam.SetFollowConfig({ followEntity: m.ent, followOffset: v3(0, 0, m.geo.camUp), cameraOffset: v3(-m.geo.camBack, 0, 0), clipCameraOffset: m.geo.clip });
      cam.SetMode(CustomCameraMode.FOLLOW_POSITION);
      p.cam = cam; p.camKind = "mount";
    } catch (e) {}
  }
  if (!p.bot) toast(p, "MOUSE1  FIRE   R  RELOAD", 3);
  stats.mountUses++;
  return true;
}
function leaveMount(p, pawn) {
  const m = mounts[p.mount];
  if (m && m.user === p.slot) m.user = -1;
  p.mount = -1;
  restoreCamera(p);
  uiSight(p, null);
  let alive = false; try { alive = !!pawn && pawn.IsAlive(); } catch (e) {}
  if (alive) {
    // back to the clear spot the generator checked (standing at the grips could leave him inside the tripod or the sandbags)
    if (m) { try { const at = exitTo(p, pawn, m.seat.pos); pawn.Teleport({ position: v3(at.x, at.y, at.z + 2), velocity: v3(0, 0, 0) }); } catch (e) {} }
    setTint(p, pawn, 255); freeze(p, pawn, false); equip(p, pawn, false);
  }
  hClass(p, "mv_gun", "show", false);
}
// where the screen centre points: the FOLLOW_POSITION camera sits camUp over the pintle and camBack behind it along the view (the offset
// turns with the eye angles); traced from just past the pintle out to RANGE. The rounds and the barrel go to this point (convergence),
// so the reticle, the gun and the impacts agree at every range inside the cone (as pilotAimPoint, trenchwarfare gunAim).
function mountCamera(m, eye) {
  const B = angleBasis({ pitch: eye.pitch, yaw: eye.yaw, roll: 0 });
  return { pos: vadd(v3(m.pos.x, m.pos.y, m.pos.z + m.geo.camUp), B.f, -m.geo.camBack), B };
}
function mountAimPoint(m, eye, pawn) {
  const c = mountCamera(m, eye), R = CONFIG.MOUNT.RANGE;
  let tr; try { tr = Instance.TraceLine({ start: vadd(c.pos, c.B.f, m.geo.camBack + 60), end: vadd(c.pos, c.B.f, R), ignoreEntity: pawn ? [m.ent, pawn] : m.ent, ignorePlayers: true }); } catch (e) {}
  return tr && tr.didHit && finiteV(tr.end) ? tr.end : vadd(c.pos, c.B.f, R);
}
// aim (clamped to the cone around the gun's rest direction), move the gun part and the gunner, fire. aimPt (humans): the converged point;
// bots aim with their eye angles directly.
function mountAim(m, eye, firing, pawn, team, dt, spread, aimPt, tgtPt) {
  const C = CONFIG.MOUNT;
  const want = aimPt ? angOf(vnorm(vsub(aimPt, m.pos))) : eye;
  const aim = clampAim(want, m.yaw0, m.cone, m.up, mountDown(m, want.yaw));
  if (m.cone >= 180) aim.yaw = m.sentYaw + wrap180(aim.yaw - m.sentYaw);      // (all the way round: no turn back through the front)
  m.limit = Math.abs(wrap180(want.yaw - aim.yaw)) > 0.5 || Math.abs(wrap180(want.pitch) - aim.pitch) > 0.5;
  m.aimYaw = aim.yaw; m.aimPitch = aim.pitch;
  if (Math.abs(aim.yaw - m.sentYaw) > 0.25 || Math.abs(aim.pitch - m.sentPitch) > 0.25) {
    m.sentYaw = aim.yaw; m.sentPitch = aim.pitch;
    try { m.ent.Move({ angles: { pitch: aim.pitch, yaw: aim.yaw, roll: 0 } }); } catch (e) {}
  }
  // the gunner walks round behind the gun as it traverses (MoveType NONE: only the script moves him)
  if (pawn && Math.abs(wrap180(aim.yaw - m.standYaw)) > CONFIG.GAME.MOUNT_FOLLOW && mountStandClear(m, aim.yaw)) {
    m.standYaw = aim.yaw;
    try { pawn.Move({ position: mountStandPos(m, aim.yaw), velocity: v3(0, 0, 0) }); } catch (e) {}
  }
  if (gunTick(m.st, m.K, firing, dt)) {
    const dir = dirOf(aim);
    const at = aimPt || tgtPt, f = m.base && at ? mountFalloff(m, dist3(m.pos, at)) : 1;
    if (f < 1) stats.mountFalloff = (stats.mountFalloff || 0) + 1;
    // several barrels (KINDS.barrels) fire in turn, each at the point the gun is laid on
    let from = vadd(m.pos, dir, m.muzzle), d = dir;
    const Q = m.K.barrels;
    if (Q) {
      const b = Q[m.brl = (m.brl + 1) % Q.length], to = vadd(m.pos, dir, Math.max(400, at ? dist3(m.pos, at) : C.RANGE));
      from = local(m.pos, angleBasis({ pitch: aim.pitch, yaw: aim.yaw, roll: 0 }), [m.muzzle, b[0], b[1]]); d = vnorm(vsub(to, from));
    }
    gunRound(m.st, mountK(m, f), from, d, pawn, team, () => mountReport(m), C.RANGE, spread, "mount");
  }
}
// where the bore really points (the pip): the clamped barrel line traced, every few ticks
function mountBorePoint(m, pawn) {
  const dir = dirOf({ pitch: m.aimPitch, yaw: m.aimYaw, roll: 0 }), from = vadd(m.pos, dir, m.muzzle), R = CONFIG.MOUNT.RANGE;
  let tr; try { tr = Instance.TraceLine({ start: from, end: vadd(from, dir, R), ignoreEntity: pawn ? [m.ent, pawn] : m.ent, ignorePlayers: true }); } catch (e) {}
  return tr && tr.didHit && finiteV(tr.end) ? tr.end : vadd(from, dir, R);
}
function tickMount(p, pawn, dt, pressed, held) {
  const m = mounts[p.mount];
  if (!m || m.user !== p.slot) { leaveMount(p, pawn); return; }
  if (m.flag && m.flag.owner && m.flag.owner !== p.team) { toast(p, m.flag.id.toUpperCase() + " FELL: GUN LOST", 3); stats.mountFlagLost = (stats.mountFlagLost || 0) + 1; leaveMount(p, pawn); return; }
  if (pressed & CSInputs.RELOAD) gunReload(m.st, m.K);
  const eye = eyeOf(pawn);
  m.aimPt = mountAimPoint(m, eye, pawn);
  mountAim(m, eye, (held & CSInputs.ATTACK) !== 0, pawn, p.team, dt, undefined, m.aimPt);
  if (pressed & CSInputs.USE) { leaveMount(p, pawn); return; }
  // the reticle: the centre cross (hot when the barrel is locked by heat, limit when the view has left the gun's arc) and the bore pip
  if ((tickNo + p.slot) % CONFIG.GAME.MOUNT_SIGHT_EVERY === 0) {
    drawGun(p, m.K.name, m.st, m.K);
    const cam = mountCamera(m, eye);
    const bore = m.limit ? mountBorePoint(m, pawn) : m.aimPt;
    uiSight(p, { xhair: m.st.locked ? "hot" : m.limit ? "limit" : "show", cam: { pos: cam.pos, ang: { pitch: eye.pitch, yaw: eye.yaw, roll: 0 } },
                 pips: { gun: null, rkt: null, fpm: null, bore } });
  }
}
