// lab_seats.js: crew seats, cameras, the tank gun and its shells (CONTRACT.md section 4.4).
// Seat, camera and pawn handling follow cs2mapping projects/monsoon-cs2/src/30_heli.js setSeatCamera / restoreCamera / enterHeli /
// leaveHeli / placeRiders and 20_players.js hidePawn / freeze (639067b9), which skink52 has flown in game. The tank part is new.
// AI-generated (Claude) for skink52. Simulated only: nothing here has been seen in CS2.
const Seats = (() => {
  const CREW_UP = 20, USE_HOLD = 0.3, CAM_BACK = 330, CAM_UP = 60, SIGHT_UP = 20, RANGE = 8000;
  const SHELL = { speed: 4500, grav: 300, reload: 5, r1: 260, max: 110, min: 20, pool: 24, life: 6, hit: 20 };
  const COAX = { interval: 0.1, damage: 9 };
  const crew = new Map();            // slot -> record. In here = his pawn is changed and must be put back
  const dirty = new Map();           // slot -> what to undo when his pawn was not there to be restored (died, no pawn)
  const shells = []; let shellI = 0, boomI = 0;
  const stats = { enters: 0, leaves: 0, refused: 0, aborted: 0, shots: 0, hits: 0 };
  let last = null;                   // the last leave: {slot, why, exit, cam, pos}
  const kindOf = { driver: 1, gunner: 1, solo: 1, gunship: 1 };
  const T = () => TankCore;

  function crewOf(tank) { const o = {}; for (const r of crew.values()) if (r.tank === tank) o[r.seat === "solo" ? "driver" : r.seat] = r.slot; return o; }
  function taken(tank, seat) {
    for (const r of crew.values()) if (r.tank === tank && (r.seat === seat || r.seat === "solo" || seat === "solo")) return r;
    return null;
  }
  const hullPoint = (tank, x, y, z) => T().toWorld(tank.out.pose.pos, tank.out.pose.basis, { x, y, z });
  function sightPos(tank) {
    const p = tank.out.turret, t = tank.cfg.turret.trunnion;
    const q = T().toWorld(p.pos, p.basis || T().basis(p.angles), { x: t[0], y: t[1], z: t[2] });
    return { x: q.x, y: q.y, z: q.z + SIGHT_UP };
  }
  const vehicleEnts = (tank) => (tank ? ["hull", "turret"].map((k) => tank.ent[k]).filter((e) => !!e) : []);

  // ---------------------------------------------------------------- cameras
  /** where the engine should put a FOLLOW_POSITION camera: offset turned by the eye angles, one clip trace. extra: x offset for the dolly */
  function chasePoint(r, eye) {
    const tank = r.tank, base = r.view === "hull" ? tank.out.pose.pos : { x: tank.out.pose.pos.x, y: tank.out.pose.pos.y, z: tank.camZ || tank.out.pose.pos.z + 150 };
    const from = { x: base.x, y: base.y, z: base.z + (r.view === "hull" ? 150 : 0) };
    const to = T().toWorld(from, T().basis({ pitch: eye.pitch, yaw: eye.yaw, roll: 0 }), { x: r.view === "dolly" ? r.dolly : -CAM_BACK, y: 0, z: r.view === "dolly" ? 0 : CAM_UP });
    if (r.view === "dolly") return to;
    const tr = labLine(from, to, vehicleEnts(tank));
    return tr && tr.didHit ? tr.end : to;
  }
  function setCamera(r, pawn) {
    let cam; try { cam = pawn.GetCustomCamera(); } catch (e) { labErr("camera", e); }
    if (!cam) return;
    r.cam = cam;
    const own = r.seat === "gunner" || r.view === "sight" || r.view === "self" || r.gs;
    try {
      if (own) {
        // a camera the script places: taken off its parent first, then Teleport once, Move from then on
        if (r.camParent === undefined) { r.camParent = cam.GetParent() || null; cam.SetParent(undefined); }
        cam.Teleport({ position: camPos(r, pawn) });
        cam.SetMode(CustomCameraMode.CONTROLLED_POSITION);
      } else {
        const onHull = r.view === "hull" || !r.tank.ent.cam, dolly = r.view === "dolly";
        cam.SetFollowConfig({ followEntity: onHull ? r.tank.ent.hull : r.tank.ent.cam, followOffset: { x: 0, y: 0, z: onHull ? 150 : 0 },
          cameraOffset: dolly ? { x: r.dolly, y: 0, z: 0 } : { x: -CAM_BACK, y: 0, z: CAM_UP }, clipCameraOffset: !dolly, cameraOffsetReturnStrength: 0.2 });
        cam.SetMode(CustomCameraMode.FOLLOW_POSITION);
      }
      r.own = own;
    } catch (e) { labErr("camera", e); }
  }
  function camPos(r, pawn) {
    if (r.gs) return Gunship.camPos();
    if (r.seat === "gunner" || r.view === "sight") return sightPos(r.tank);
    let eye = { pitch: 0, yaw: r.tank.yaw, roll: 0 }; try { eye = pawn.GetEyeAngles(); } catch (e) {}
    return chasePoint(r, eye);
  }
  function restoreCamera(r, pawn) {
    let cam = r.cam; if (!cam && pawn) { try { cam = pawn.GetCustomCamera(); } catch (e) {} }
    if (!labAlive(cam)) return;
    try { cam.SetMode(CustomCameraMode.DISABLED); } catch (e) { labErr("camera off", e); }
    try { if (r.camParent) cam.SetParent(r.camParent); } catch (e) {}
    r.cam = null; r.camParent = undefined;
  }

  // ---------------------------------------------------------------- in and out
  function save(slot, pawn) {
    const s = { pos: pawn.GetAbsOrigin(), scale: 1, weapons: [] };
    try { s.scale = pawn.GetModelScale() || 1; if (s.scale < 0.1) s.scale = 1; } catch (e) {}
    for (const g of [CSGearSlot.RIFLE, CSGearSlot.PISTOL, CSGearSlot.KNIFE]) { try { const w = pawn.FindWeaponBySlot(g); if (w) s.weapons.push(w.GetClassName()); } catch (e) {} }
    return s;
  }
  function hide(pawn) {
    try { pawn.DestroyWeapons(); } catch (e) {}
    try { pawn.SetModelScale(0.02); } catch (e) {}
    try { pawn.SetMoveType(CSMoveType.NONE); } catch (e) {}
  }
  function unhide(pawn, s, guns) {
    try { pawn.SetModelScale(s.scale); } catch (e) {}
    try { pawn.SetMoveType(CSMoveType.WALK); } catch (e) {}
    if (guns) for (const w of s.weapons) { try { if (!pawn.FindWeapon(w)) pawn.GiveNamedItem(w, false); } catch (e) {} }
  }
  /** anyone into any seat. tank null with seat "gunship". Returns the record or null */
  function enter(slot, tank, seat) {
    const p = labPlayer(slot);
    if (!p || !kindOf[seat] || (seat !== "gunship" && (!tank || !tank.ent || !ApplyA.bound(tank)))) return null;
    if (tank) {
      const q = taken(tank, seat);
      if (q && q.slot !== slot) { const o = labPlayer(q.slot); if (o && !(o.bot && !p.bot)) { labSay("seat taken"); return null; } leave(q.slot, "swap"); }
    } else for (const q of [...crew.values()]) if (q.gs && q.slot !== slot) leave(q.slot, "swap");
    const was = crew.get(slot);
    let saved = was ? was.saved : save(slot, p.pawn);
    if (was) { restoreCamera(was, p.pawn); crew.delete(slot); }
    dirty.delete(slot);
    const r = { slot, bot: p.bot, tank: tank || null, seat, gs: seat === "gunship", saved, view: "anchor", dolly: 400, cam: null, camParent: undefined, useT: -1, own: false, aim: null, input: null,
      reloadAt: 0, coaxAt: 0, hp0: labHealth(p.pawn) };
    crew.set(slot, r); stats.enters++;
    hide(p.pawn);
    if (tank) { tank.driven = true; if (seat !== "gunner") { tank.team = p.team; tank.driver = slot; } }
    const at = tank ? hullPoint(tank, 0, 0, CREW_UP) : Gunship.waitPos();
    try { p.pawn.Teleport({ position: at, velocity: labV(0, 0, 0) }); } catch (e) {}
    if (!r.bot) { try { p.pawn.SetEyeAngles({ pitch: tank ? 5 : 55, yaw: tank ? tank.yaw : Gunship.lookYaw(), roll: 0 }); } catch (e) {} }   // once, never per tick
    setCamera(r, p.pawn);
    return r;
  }
  /** can a player's hull stand there? A crew pawn is itself no obstacle; the tank he leaves is not one either */
  function fitsFor(pawn, tank) {
    const ign = vehicleEnts(tank);
    return (x, y, z) => labFits(pawn, { x, y, z }, ign);
  }
  /** the ONE way out. why: use | cmd | swap | dead | gone | round | reload | exp. false = no room, he stays (use and cmd only) */
  function leave(slot, why) {
    const r = crew.get(slot); if (!r) return true;
    const p = labPlayer(slot), pawn = p ? p.pawn : labPawnOf(slot);
    const dead = why === "dead" || why === "gone" || !p;
    let exit = null;
    if (!dead && r.tank && r.tank.out && ApplyA.bound(r.tank) && why !== "round") {
      try { exit = T().findExit(r.tank, fitsFor(pawn, r.tank), labWorld()); } catch (e) { labErr("findExit", e); }
      if (!exit && (why === "use" || why === "cmd")) { stats.refused++; labSay("no room to get out here"); return false; }
    }
    crew.delete(slot); stats.leaves++;
    if (r.tank) { r.tank.driven = [...crew.values()].some((q) => q.tank === r.tank); if (r.tank.driver === slot) { r.tank.driver = undefined; r.tank.team = 0; } }
    if (r.gs) Gunship.left(slot, pawn);
    let mode = -1;
    if (labAlive(pawn)) {
      restoreCamera(r, pawn);
      unhide(pawn, r.saved, !dead);
      const at = exit ? exit.pos : r.saved.pos;
      if (!dead) { try { pawn.Teleport({ position: { x: at.x, y: at.y, z: at.z + 2 }, velocity: labV(0, 0, 0) }); } catch (e) {} }
      try { mode = pawn.GetCustomCamera().GetMode(); } catch (e) {}
      if (dead && why !== "gone") dirty.set(slot, r.saved);                 // looked at again at his next life
    }
    last = { slot, why, exit: exit ? exit.name : "", cam: mode, pos: exit ? exit.pos : r.saved.pos, at: labNow() };
    return true;
  }
  function leaveAll(why) { for (const s of [...crew.keys()]) leave(s, why); }
  /** a new life or a new round: nothing of the seat may be left on the pawn */
  function onReset(slot, pawn) {
    if (crew.has(slot)) leave(slot, "round");
    if (!dirty.has(slot)) return;
    dirty.delete(slot);
    unhide(pawn, { scale: 1, weapons: [] }, false);
    try { pawn.GetCustomCamera().SetMode(CustomCameraMode.DISABLED); } catch (e) {}
  }

  // ---------------------------------------------------------------- each tick
  const key = (pawn, k) => { try { return pawn.IsInputPressed(k); } catch (e) { return false; } };
  const edge = (pawn, k) => { try { return pawn.WasInputJustPressed(k); } catch (e) { return false; } };
  function look(r, pawn) {
    let eye; try { eye = pawn.GetEyeAngles(); } catch (e) { return; }
    const from = r.own ? camPos(r, pawn) : chasePoint(r, eye), f = T().basis({ pitch: eye.pitch, yaw: eye.yaw, roll: 0 }).f;
    const start = labAdd(from, f, 20), end = labAdd(from, f, RANGE), tr = labLine(start, end, vehicleEnts(r.tank));
    r.eye = eye; r.dir = f; r.camAt = from; r.aim = tr && tr.didHit ? tr.end : end;
  }
  /** keys -> r.input and the tank's input. Before drive */
  function inputs(dt, now) {
    for (const r of [...crew.values()]) {
      const p = labPlayer(r.slot);
      if (!p) { leave(r.slot, "gone"); continue; }
      if (r.tank && !ApplyA.bound(r.tank)) { leave(r.slot, "round"); continue; }
      if (r.bot) continue;                                                   // a bot is cargo: experiments drive his tank
      const w = p.pawn;
      if (key(w, CSInputs.USE)) { if (r.useT < 0) r.useT = now; if (now - r.useT >= USE_HOLD && r.useT > 0) { r.useT = 1e9; leave(r.slot, "use"); continue; } } else r.useT = -1;
      if (r.gs) { Gunship.keys(r, w, now); continue; }
      look(r, w);
      if (edge(w, CSInputs.LOOK_AT_WEAPON)) { r.view = r.view === "sight" ? "anchor" : "sight"; if (r.seat === "gunner") r.view = "sight"; setCamera(r, w); }
      const d = r.seat !== "gunner";
      if (d) {
        const i = r.tank.seatInput = {
          throttle: (key(w, CSInputs.FORWARD) ? 1 : 0) - (key(w, CSInputs.BACK) ? 1 : 0), steer: (key(w, CSInputs.LEFT) ? 1 : 0) - (key(w, CSInputs.RIGHT) ? 1 : 0),
          brake: key(w, CSInputs.JUMP), slow: key(w, CSInputs.WALK), aimPoint: r.seat === "solo" || !taken(r.tank, "gunner") ? r.aim : null };
        r.input = i;
      } else r.tank.gunnerAim = r.aim;
      if (r.seat !== "driver") {
        if (key(w, CSInputs.ATTACK) && now >= r.reloadAt) { r.reloadAt = now + SHELL.reload; fire(r.tank, w); }
        if (key(w, CSInputs.ATTACK2) && now >= r.coaxAt) { r.coaxAt = now + COAX.interval; coax(r.tank, w, p.team); }
      }
      pips(r);
    }
  }
  function inputOf(tank) {
    let i = null;
    for (const r of crew.values()) if (r.tank === tank && !r.bot) {
      if (r.seat === "gunner") i = Object.assign({ throttle: 0, steer: 0, brake: false, slow: false }, i, { aimPoint: tank.gunnerAim || null });
      else i = Object.assign({}, tank.seatInput || ApplyA.NEUTRAL, i && i.aimPoint ? { aimPoint: i.aimPoint } : {});
    }
    return i;
  }
  function pips(r) {                                                         // Debug calls draw in tools only: enough for a lab
    if (!r.aim || !r.tank.out.muzzle) return;
    const m = r.tank.out.muzzle, far = labAdd(m.pos, m.dir, RANGE), tr = labLine(m.pos, far, vehicleEnts(r.tank)), g = tr && tr.didHit ? tr.end : far;
    const size = (p) => labClamp(labDist(p, r.camAt) * 0.006, 2, 60);
    try {
      Instance.DebugSphere({ center: r.aim, radius: size(r.aim), duration: 0.05, color: { r: 255, g: 255, b: 255 } });
      Instance.DebugSphere({ center: g, radius: size(g), duration: 0.05, color: { r: 90, g: 255, b: 90 } });
    } catch (e) {}
  }
  /** crew pawns and script-placed cameras to the new pose. After apply */
  function place() {
    for (const r of crew.values()) {
      const p = labPlayer(r.slot); if (!p) continue;
      try {
        if (r.tank) p.pawn.Move({ position: hullPoint(r.tank, 0, 0, CREW_UP) });
        if (r.own && labAlive(r.cam)) r.cam.Move({ position: camPos(r, p.pawn) });
      } catch (e) { labErr("place crew", e); }
    }
  }

  // ---------------------------------------------------------------- gun
  function coax(tank, pawn, team) {
    const m = tank.out.muzzle, end = labAdd(m.pos, m.dir, 4000);
    let hits = []; try { hits = Instance.TraceBullet({ start: m.pos, end, shooter: pawn, damage: COAX.damage, rangeModifier: 0.95 }); } catch (e) { labErr("coax", e); }
    const h = hits.find((x) => x.hitEntity instanceof CSPlayerPawn);
    if (h && h.hitEntity instanceof CSPlayerPawn && h.hitEntity.GetTeamNumber() !== team) { try { h.hitEntity.TakeDamage({ damage: h.damage, damageTypes: CSDamageTypes.BULLET, attacker: pawn, inflictor: pawn }); } catch (e) {} }
    labDbg(1, "coax " + tank.id + " hits " + hits.length);
  }
  function fire(tank, by) {
    const m = tank.out.muzzle, tr0 = sightPos(tank); tr0.z -= SIGHT_UP;
    stats.shots++;
    TankCore.applyRecoil(tank, m.dir);
    const se = labFind("snd_fire_1");                                       // the map has one; its sound starts where the entity stands
    if (se) { try { se.Teleport({ position: m.pos }); se.FireInput({ input: "StartSound" }); } catch (e) {} }
    // a barrel poking through a wall must not shoot past it: trunnion -> muzzle first
    const w = labLine(tr0, m.pos, vehicleEnts(tank));
    if (w && w.didHit) { burst(w.end, by, "muzzle blocked"); return null; }
    const n = (shellI++ % SHELL.pool) + 1, prop = labFind("shell_" + n);
    const s = { n, prop, pos: labV(m.pos.x, m.pos.y, m.pos.z), vel: labScale(m.dir, SHELL.speed), by, own: tank.id, team: tank.team, until: labNow() + SHELL.life };
    if (prop) { try { prop.Teleport({ position: s.pos }); } catch (e) {} }
    shells.push(s); return s;
  }
  function tickShells(dt, now) {
    for (let i = shells.length - 1; i >= 0; i--) {
      const s = shells[i], p0 = s.pos, p1 = labAdd(p0, s.vel, dt); s.vel.z -= SHELL.grav * dt;
      let best = 1, what = "", hit = null;
      const tanks = labTanks(), h = T().hitTanks(tanks, p0, p1, 2, s.own);
      if (h && h.t <= best) { best = h.t; hit = h; what = h.id + " " + h.part + " " + h.face + " x" + h.mult; }
      for (const p of labPlayers()) {
        if (crew.has(p.slot)) continue;
        const t = labSegSphere(p0, p1, { x: p.pos.x, y: p.pos.y, z: p.pos.z + 36 }, SHELL.hit); if (t >= 0 && t < best) { best = t; what = "player"; hit = null; }
      }
      const w = labLine(p0, p1, labVehicleEnts());
      if (w && w.didHit && w.fraction < best) { best = w.fraction; what = "world"; hit = null; }
      if (what || now > s.until) {
        shells.splice(i, 1); park(s);
        if (what) { if (hit) stats.hits++; burst(labLerp(p0, p1, best), s.by, what); }
        continue;
      }
      s.pos = p1; if (labAlive(s.prop)) { try { s.prop.Move({ position: p1 }); } catch (e) {} }
    }
  }
  function park(s) { if (labAlive(s.prop)) { try { s.prop.Teleport({ position: labV(3600 + 16 * s.n, 2600, 8) }); } catch (e) {} } }
  function burst(pos, by, what) {
    labSay("shell -> " + what);
    boom(pos, 0, SHELL.r1, SHELL.max, SHELL.min, by);
  }
  /** blast: full damage inside r0, down to `min` at r1. Returns [{slot, damage}]. Crew are safe (their damage is aborted anyway) */
  function boom(pos, r0, r1, max, min, by) {
    const n = (boomI++ % 8) + 1, fx = labFind("fx_boom_" + n), snd = "snd_boom_" + (((n - 1) % 2) + 1), out = [];
    if (fx) { try { fx.FireInput({ input: "Stop" }); fx.Teleport({ position: pos }); fx.FireInput({ input: "Start", delay: 0.02 }); } catch (e) {} }
    const se = labFind(snd); if (se) { try { se.Teleport({ position: pos }); se.FireInput({ input: "StartSound" }); } catch (e) {} }
    for (const p of labPlayers()) {
      if (crew.has(p.slot)) continue;
      const d = labDist(pos, { x: p.pos.x, y: p.pos.y, z: p.pos.z + 36 }); if (d >= r1) continue;
      const dmg = d <= r0 ? max : max + (min - max) * (d - r0) / (r1 - r0);
      out.push({ slot: p.slot, damage: dmg });
      try { p.pawn.TakeDamage({ damage: dmg, damageTypes: CSDamageTypes.BLAST, attacker: by && labAlive(by) ? by : undefined }); } catch (e) { labErr("blast", e); }
    }
    return out;
  }
  function clear() { for (const s of shells) park(s); shells.length = 0; }

  return {
    SHELL, crew, stats, enter, leave, leaveAll, onReset, inputs, inputOf, place, crewOf, fire, tickShells, boom, clear, sightPos, setCamera,
    last: () => last, isCrew: (slot) => crew.has(slot), rec: (slot) => crew.get(slot), shellCount: () => shells.length,
    /** true = this damage is to be stopped: he sits in armour */
    shield(slot) { if (!crew.has(slot)) return false; stats.aborted++; return true; },
    view(slot, v, x) {
      const r = crew.get(slot), p = labPlayer(slot); if (!r || !p || r.gs) return false;
      if (Number.isFinite(x)) r.dolly = x;
      r.view = v; setCamera(r, p.pawn); return true;
    },
  };
})();
