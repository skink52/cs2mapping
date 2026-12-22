// apply_a.js: architecture A of CONTRACT.md section 3.1. A scripted hull: the solver's pose goes to props with Move, every tick.
// Pattern from cs2mapping projects/monsoon-cs2/src/30_heli.js placeHeli (639067b9): Move, never Teleport per tick, angles kept continuous.
// AI-generated (Claude) for skink52. Simulated only: nothing here has been seen in CS2.
const ApplyA = (() => {
  const PARTS = ["hull", "vis", "turret", "cam"];
  const NEUTRAL = { throttle: 0, steer: 0, brake: false, slow: false, aimPoint: null };
  const PLAIN = ["solid", "solidpush", "nocol"];            // forms on a hull that spawns with plain solid 6
  const near1 = (a, b) => { let d = (a - b) % 360; if (d > 180) d -= 360; else if (d < -180) d += 360; return b + d; };
  // angles at most half a turn from the last ones sent, so the client never interpolates the long way round (monsoon anglesNear)
  function nearAngles(a, last) {
    if (!last) return { pitch: a.pitch, yaw: a.yaw, roll: a.roll };
    return { pitch: near1(a.pitch, last.pitch), yaw: near1(a.yaw, last.yaw), roll: near1(a.roll, last.roll) };
  }
  const alive = (e) => { try { return !!e && e.IsValid(); } catch (err) { return false; } };

  function bindParts(tank, def, api) {
    tank.def = def; tank.api = api; tank.ent = {}; tank.sent = {}; tank.written = {}; tank.moveFrame = tank.moveFrame || "world";
    for (const k of PARTS) {
      let e; try { e = api.Entities.FindByName("tk_" + tank.id + "_" + k)[0]; } catch (err) { e = undefined; }
      if (e) tank.ent[k] = e;
    }
    if (!tank.ent.hull) { api.log("tank " + tank.id + ": no hull entity, left out"); return false; }
    tank.form = def.form; tank.camZ = undefined; tank.stillT = 0; tank.asleep = false;
    return true;
  }
  const bound = (tank) => !!tank.ent && alive(tank.ent.hull);

  /** one part: pos and angles in world coordinates; snap = Teleport (placing), else Move */
  function put(tank, part, pos, angles, snap) {
    const e = tank.ent[part]; if (!e) return;
    const a = angles ? nearAngles(angles, snap ? undefined : tank.sent[part]) : undefined;
    if (a) tank.sent[part] = a;
    const p = { x: pos.x, y: pos.y, z: pos.z };
    tank.written[part] = { pos: p, angles: a };
    const v = a ? { position: p, angles: a } : { position: p };
    try { if (snap) e.Teleport(Object.assign({ velocity: { x: 0, y: 0, z: 0 } }, v)); else e.Move(v); } catch (err) {
      if (!tank.moveErr) { tank.moveErr = true; tank.api.log("tank " + tank.id + " " + part + ": " + err); }
    }
  }
  /** turret: with a drawn hull (vis) it follows the visual pose, else the collision pose, so no gap opens at the ring */
  function putTurret(tank, snap) {
    const o = tank.out, w = tank.ent.vis ? o.turretVisual : o.turret; if (!tank.ent.turret || !w) return;
    if (!snap && tank.def.turret === "parent" && tank.moveFrame === "local") {
      // E4: Move on a child may want its position and angles relative to the parent. The parent is the hull prop = the collision pose
      const r = tank.cfg.ring, a = nearAngles({ pitch: tank.cfg.fusedGun ? -tank.gpitch : 0, yaw: tank.tyaw, roll: 0 }, tank.sentLocal);
      tank.sentLocal = a; tank.written.turret = { pos: { x: w.pos.x, y: w.pos.y, z: w.pos.z }, angles: nearAngles(w.angles, tank.sent.turret) };
      try { tank.ent.turret.Move({ position: { x: r[0], y: r[1], z: r[2] }, angles: a }); } catch (err) {}
      return;
    }
    put(tank, "turret", w.pos, w.angles, snap);
  }
  function putCam(tank, dt, snap) {
    const p = tank.out.pose.pos, want = p.z + 150;
    tank.camZ = snap || !Number.isFinite(tank.camZ) ? want : tank.camZ + (want - tank.camZ) * (1 - Math.exp(-dt / 0.15));
    put(tank, "cam", { x: p.x, y: p.y, z: tank.camZ }, { pitch: 0, yaw: tank.out.pose.angles.yaw, roll: 0 }, snap);
  }
  function putAll(tank, dt, snap) {
    const o = tank.out;
    put(tank, "hull", o.pose.pos, o.pose.angles, snap);
    if (tank.ent.vis) put(tank, "vis", o.visual.pos, o.visual.angles, snap);
    putTurret(tank, snap); putCam(tank, dt, snap);
  }
  /** a fresh core state at pose, written over the old one; what the lab hung on the tank stays */
  function freshState(tank, pose) {
    const f = TankCore.makeTank(tank.id, tank.cfg, pose);
    for (const k of Object.keys(f)) if (!["id", "cfg", "team", "pushOn", "noCrush"].includes(k)) tank[k] = f[k];
    tank.camZ = undefined; tank.stillT = 0; tank.asleep = false; tank.sentLocal = undefined;
  }
  const small = (v, lim) => !(Math.abs(v || 0) > lim);
  function neutral(i) { return !i || (!i.throttle && !i.steer && !i.aimPoint); }
  function still(tank) {
    const s = tank.vis || {};
    return small(tank.v, 0.01) && small(tank.w, 0.01) && small(tank.vz, 0.05) && small(tank.pitchV, 0.05) && small(tank.rollV, 0.05)
      && small(tank.tyawV, 0.05) && small(s.p, 0.02) && small(s.r, 0.02) && small(s.z, 0.02) && small(s.pv, 0.05) && small(s.rv, 0.05) && small(s.zv, 0.05);
  }

  return {
    name: "A", NEUTRAL, PLAIN, bindParts, bound, put, putTurret, putCam, freshState, neutral, nearAngles, alive,
    bind(tank, def, api) {
      if (!bindParts(tank, def, api)) return false;
      if (def.turret === "parent" && tank.ent.turret) {
        // SetParent keeps the child's offset at that moment (cs_script-notes "SetParent"), so the parts stand in place first
        this.reset(tank, { pos: { x: def.home[0], y: def.home[1], z: def.home[2] }, yaw: def.home[3] });
        try { tank.ent.turret.SetParent(tank.ent.hull); } catch (err) { api.log("tank " + tank.id + ": SetParent failed: " + err); }
      }
      tank.pushOn = tank.form !== "solid";
      return true;
    },
    setForm(tank, form) {
      const base = tank.def.form, plain = PLAIN.includes(base);
      const ok = plain ? PLAIN.includes(form) : form === base || form === "nocol";
      if (!ok) { tank.api.log("form " + form + " needs another tank"); return false; }
      if (form !== tank.form) {
        const input = form === "nocol" ? "DisableCollision" : "EnableCollision";
        if (form === "nocol" || tank.form === "nocol") for (const k of ["hull", "turret"]) if (tank.ent[k]) { try { tank.ent[k].FireInput({ input }); } catch (err) {} }
      }
      tank.form = form; tank.pushOn = form !== "solid"; return true;
    },
    reset(tank, pose) {
      freshState(tank, pose);
      if (!tank.out || !tank.out.pose || !tank.out.pose.pos) return;
      putAll(tank, 0, true);
    },
    drive(tank, input, dt, world) {
      tank.input = input || NEUTRAL;
      if (tank.asleep && neutral(tank.input)) return tank.out;
      tank.asleep = false;
      return TankCore.solve(tank, tank.input, dt, world);
    },
    apply(tank, dt) {
      if (tank.asleep || !bound(tank)) return;
      tank.stillT = neutral(tank.input) && !tank.driven && still(tank) ? tank.stillT + dt : 0;
      putAll(tank, dt, false);
      if (tank.stillT > 0.5) tank.asleep = true;             // the pose above was the last write
    },
    read(tank) { const h = tank.ent.hull; return { pos: h.GetAbsOrigin(), angles: h.GetAbsAngles(), vel: h.GetAbsVelocity() }; },
    /** at speed v at once (experiments) */
    kick(tank, v) { tank.v = v; tank.asleep = false; },
    park(tank, on) { tank.asleep = !!on; tank.stillT = 0; },
    release(tank) {
      if (tank.def && tank.def.turret === "parent" && tank.ent && alive(tank.ent.turret)) { try { tank.ent.turret.SetParent(undefined); } catch (err) {} }
      tank.ent = {}; tank.sent = {}; tank.written = {};
    },
  };
})();
