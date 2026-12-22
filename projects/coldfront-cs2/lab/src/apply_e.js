// apply_e.js: architecture E of CONTRACT.md section 3.2. A prop_physics_override whose velocity and angles the script writes each tick;
// the engine does the world and the players. The idea (rays, plane, friction limit, never write a position, pre-added gravity) is from
// cs2-map-mcp src/cs2map/data/vehicles/car.js (Rmgs123, MIT); this is new code, not a copy.
// One change to the contract's text: the height part is a velocity to reach (climb + 6 x height error), blended in by support. Adding
// 6 x error to the present speed every tick, as written there, is a spring without damping.
// AI-generated (Claude) for skink52. Simulated only: nothing here has been seen in CS2.
const ApplyE = (() => {
  const XS = [-126, 0, 126], YS = [-52, 52], CONTACT = 14, GRIP = 900, GRAV = 800, TILT_RATE = 90;
  const D2R = Math.PI / 180, R2D = 180 / Math.PI, clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  const toward = (a, b, m) => a + clamp(b - a, -m, m);
  const fire = (e, input) => { try { e.FireInput({ input }); } catch (err) {} };

  /** plane z = c + m x + n y (hull axes, level) over 3..6 contact points: small normal equations of its own, so a missing wheel is fine */
  function plane(S) {
    let n = 0, sx = 0, sy = 0, sz = 0, xx = 0, xy = 0, yy = 0, xz = 0, yz = 0;
    for (const s of S) { n++; sx += s.x; sy += s.y; sz += s.z; xx += s.x * s.x; xy += s.x * s.y; yy += s.y * s.y; xz += s.x * s.z; yz += s.y * s.z; }
    if (n < 3) return null;
    const X = xx - sx * sx / n, Y = yy - sy * sy / n, Q = xy - sx * sy / n, U = xz - sx * sz / n, V = yz - sy * sz / n, D = X * Y - Q * Q;
    if (!(D > 1)) return null;
    const m = (U * Y - V * Q) / D, k = (V * X - U * Q) / D;
    return { m, n: k, c: (sz - m * sx - k * sy) / n };
  }
  /** pose, visual pose, turret and muzzle from the body: hits, seats and players then work as with A */
  function fill(tank) {
    const o = tank.out || (tank.out = {}), a = { pitch: tank.pitch, yaw: tank.yaw, roll: tank.roll }, B = TankCore.basis(a);
    const old = o.pose && o.pose.pos;
    o.prev = { pos: old ? { x: old.x, y: old.y, z: old.z } : { x: tank.pos.x, y: tank.pos.y, z: tank.pos.z }, yaw: old ? o.pose.angles.yaw : tank.yaw };
    o.pose = { pos: { x: tank.pos.x, y: tank.pos.y, z: tank.pos.z }, angles: a, basis: B };
    o.visual = o.pose;
    o.turret = TankCore.turretPose(tank, false); o.turretVisual = o.turret; o.muzzle = TankCore.muzzle(tank);
    o.trackL = tank.trackL; o.trackR = tank.trackR; o.contacts = tank.contacts = []; o.blocked = tank.blocked = ""; o.impact = tank.impact = 0;
    return o;
  }
  function pull(tank) {
    const h = tank.ent.hull, p = h.GetAbsOrigin(), a = h.GetAbsAngles(), v = h.GetAbsVelocity();
    tank.pos = { x: p.x, y: p.y, z: p.z }; tank.yaw = a.yaw; tank.pitch = a.pitch; tank.roll = a.roll;
    tank.eVel = { x: v.x, y: v.y, z: v.z };
  }

  return {
    name: "E", plane,
    bind(tank, def, api) {
      if (!ApplyA.bindParts(tank, def, api)) return false;
      tank.pushOn = false; tank.eWrite = tank.eWrite || "teleport"; tank.eOut = null; tank.roofT = 0;
      return true;
    },
    setForm(tank, form) { if (form === "phys") return true; tank.api.log("form " + form + " needs another tank"); return false; },
    reset(tank, pose) {
      ApplyA.freshState(tank, pose);
      const p = pose.pos, h = tank.ent.hull, a = { pitch: pose.pitch || 0, yaw: pose.yaw, roll: pose.roll || 0 }, zero = { x: 0, y: 0, z: 0 };
      tank.pos = { x: p.x, y: p.y, z: p.z + 4 }; tank.yaw = a.yaw; tank.pitch = a.pitch; tank.roll = a.roll; tank.eOut = null; tank.roofT = 0; tank.eVel = zero;
      try { h.Teleport({ position: tank.pos, angles: a, velocity: zero, angularVelocity: zero }); } catch (err) {}
      fire(h, "EnableMotion"); fire(h, "Wake"); tank.eParked = false;
      tank.out = tank.out || {}; tank.out.pose = null; fill(tank); tank.fresh = true;
      ApplyA.putTurret(tank, true); ApplyA.putCam(tank, 0, true);
    },
    drive(tank, input, dt, world) {
      tank.input = input || ApplyA.NEUTRAL; tank.eOut = null;
      if (!(dt > 0) || !ApplyA.bound(tank)) return tank.out;
      if (tank.fresh) tank.fresh = false; else pull(tank);                    // the tick after a Teleport the body may still report the old place
      if (tank.eParked) return fill(tank);
      const cy = Math.cos(tank.yaw * D2R), sy = Math.sin(tank.yaw * D2R), sp = -Math.sin(tank.pitch * D2R), sr = Math.sin(tank.roll * D2R);
      const S = []; let touch = 0;
      for (const x of XS) for (const y of YS) {
        const z = tank.pos.z + x * sp + y * sr, g = world.ground(tank.pos.x + cy * x - sy * y, tank.pos.y + sy * x + cy * y, z);
        if (Number.isFinite(g) && z - g < CONTACT) { touch++; S.push({ x, y, z: g }); }
      }
      const P = plane(S), up = TankCore.basis({ pitch: tank.pitch, yaw: tank.yaw, roll: tank.roll }).u.z;
      tank.grounded = touch >= 2; tank.air = !tank.grounded;
      // the body's own forward speed is the truth: a wall the engine stopped it at shows up here
      const vel = tank.eVel, fwd = vel.x * cy + vel.y * sy;
      if (tank.kickT > 0) tank.kickT--;
      else if (tank.grounded && Math.abs(fwd) < Math.abs(tank.v) - 40) { tank.eLost = Math.abs(tank.v) - Math.abs(fwd); tank.v = fwd; }
      TankCore.driveModel(tank, tank.input, dt);
      if (tank.grounded) {
        const side = -vel.x * sy + vel.y * cy, keep = toward(side, 0, GRIP * dt), k = touch / 6;
        let pitch = tank.pitch, roll = tank.roll, vz = vel.z + GRAV * dt * k;
        if (P) {
          pitch = toward(tank.pitch, -Math.atan(P.m) * R2D, TILT_RATE * dt); roll = toward(tank.roll, Math.atan(P.n) * R2D, TILT_RATE * dt);
          vz = vel.z + (tank.v * P.m + clamp(6 * (P.c - tank.pos.z), -60, 60) - vel.z) * k + GRAV * dt * k;
        }
        const yaw = tank.yaw + tank.w * dt, c2 = Math.cos(yaw * D2R), s2 = Math.sin(yaw * D2R);
        tank.eOut = { angles: { pitch, yaw, roll }, velocity: { x: c2 * tank.v - s2 * keep, y: s2 * tank.v + c2 * keep, z: vz }, angularVelocity: { x: 0, y: 0, z: 0 } };
      }
      tank.roofT = up < 0.3 ? tank.roofT + dt : 0;
      TankCore.aimTurret(tank, tank.input.aimPoint || null, dt);
      const o = fill(tank); o.vel = { x: vel.x, y: vel.y, z: vel.z }; o.impact = tank.impact = tank.eLost || 0; tank.eLost = 0;
      return o;
    },
    apply(tank, dt) {
      if (!ApplyA.bound(tank) || !tank.out || !tank.out.pose) return;
      const h = tank.ent.hull;
      if (tank.roofT > 2) {                                                   // on its roof: the one time a position is written while running
        tank.roofT = 0;
        try { h.Teleport({ position: { x: tank.pos.x, y: tank.pos.y, z: tank.pos.z + 20 }, angles: { pitch: 0, yaw: tank.yaw, roll: 0 }, velocity: { x: 0, y: 0, z: 0 }, angularVelocity: { x: 0, y: 0, z: 0 } }); } catch (err) {}
        tank.api.log("tank " + tank.id + ": righted");
      } else if (tank.eOut) { try { if (tank.eWrite === "move") h.Move(tank.eOut); else h.Teleport(tank.eOut); } catch (err) {} }
      tank.written.hull = { pos: tank.out.pose.pos, angles: tank.out.pose.angles };
      ApplyA.putTurret(tank, false); ApplyA.putCam(tank, dt, false);
    },
    /** at speed v at once (experiments); a few ticks pass before the body's own speed is believed again */
    kick(tank, v) {
      const a = tank.yaw * D2R; tank.v = v; tank.kickT = 3;
      try { tank.ent.hull.Teleport({ velocity: { x: Math.cos(a) * v, y: Math.sin(a) * v, z: 0 } }); } catch (err) {}
    },
    read(tank) { return ApplyA.read(tank); },
    park(tank, on) { tank.eParked = !!on; if (ApplyA.bound(tank)) { fire(tank.ent.hull, on ? "DisableMotion" : "EnableMotion"); if (!on) fire(tank.ent.hull, "Wake"); } },
    release(tank) { ApplyA.release(tank); },
  };
})();
