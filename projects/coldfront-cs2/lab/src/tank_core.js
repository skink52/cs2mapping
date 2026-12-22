// TankCore: the scripted tank's solver. Pure maths: no engine names, no clock, no random. Contract: CONTRACT.md section 2.
// AI-generated (Claude) for skink52. SIMULATED only (test/core.test.mjs); never run in CS2 yet.
// Units u, seconds, degrees. x forward, y left, z up. Yaw + = left, pitch + = nose down, roll + = right side down; gun pitch + = up.
// Basis maths follows REPO projects/monsoon-cs2/src/10_util.js angleBasis / anglesFromBasis (639067b9).
const TankCore = (() => {
  const D2R = Math.PI / 180, R2D = 180 / Math.PI, STEP = 1 / 64;
  const clamp = (v, a, b) => v < a ? a : v > b ? b : v;
  const toward = (v, t, d) => v < t ? Math.min(t, v + d) : Math.max(t, v - d);
  const wrap = (a) => { a = (a + 180) % 360; return a < 0 ? a + 180 : a - 180; };
  const num = (v, d) => typeof v === 'number' && isFinite(v) ? v : (d || 0);
  const v3 = (x, y, z) => ({ x, y, z });

  const DEFAULTS = {
    hull: { x0: -142, x1: 144, y: 66, z0: 0, z1: 90 },
    ring: [-10, 0, 88],
    turret: { x0: -49, x1: 49, y: 40, z0: 0, z1: 36, trunnion: [38, 0, 18], barrel: 112 },
    mass: 1, vmaxRoad: 330, vmaxOpen: 400, vmaxField: 240, vmaxRev: 140, accel: 120, brake: 350, coast: 90, slowMul: 0.4,
    pivotRate: 40, topTurnRate: 22, yawAccel: 120, yawStop: 120, turnDrag: 0.25, turnPow: 1, gauge: 104,      // turnPow 2: the cost goes with the hull's real turn rate, squared (g3)
    grav: 200, climbMax: 32, step: 26, stepBase: 20, bridge: 30, edgeDrop: 72, edgeProbe: 100, dropOff: 40,
    cols: [-126, -63, 0, 63, 126], trackY: 52, look: 0.10, lookMax: 24, contactW: 4,
    sinkMax: 12, hW: 16, hAccMax: 1400, fall: 800, pW: 12, pAccMax: 600, pRateMax: 90, tiltMax: 40,
    turretRate: 35, gunUp: 18, gunDown: 8, gunRate: 25, stab: true, fusedGun: true,
    vis: { w: 9, zeta: 0.35, accelPitch: 2.0, brakePitch: 2.5, turnRoll: 1.2, max: 4, recoil: 22 },
    wallZ: [44, 84], lowZ: 28, edgeR: 5,         // outline sweeps: heights, and one that follows the ground lowZ above it; edgeR = half thickness of the swept line
    slipMax: 3, assist: 25, scrape: 0.25,        // slipMax: shove off a wall, u per 1/64 s; assist: deg/s a glancing wall turns the hull; scrape: share of the speed a wall takes at most
    // bands: under crushFrom he is only pushed, up to lethalAt hurt, from there dead (g3: 140 / 200)
    push: { range: 260, half: 16, tall: 72, crushFrom: 140, dmgMin: 40, lethalAt: 200, cooldown: 0.8, deckV: 60, dropMax: 200, skin: 2,
      runFor: 0.4, creep: 20, squeeze: 8, chain: 6, pinFor: 0.045, ejectAfter: 2, shoveFor: 1,
      glide: 40, glideMax: 380, glideLead: 2, glideStall: 6 },      // a man before the bow slides off to the side at the hull's speed + glide u/s, from glideLead ticks before the touch. glide 0 = the old way: set down beside it after shoveFor
  };
  // Other feels to try. street = the numbers of research g3_tank_solver.md (g3_tmp/tank.mjs SPEC, 22 Dec 2026)
  const PROFILES = {
    street: { vmaxRoad: 300, vmaxOpen: 400, vmaxField: 240, vmaxRev: 150, slowMul: 0.37, accel: 170, brake: 420, coast: 200, pivotRate: 45, topTurnRate: 38, yawAccel: 110, yawStop: 260, turnDrag: 0.6, turnPow: 2 },
    fast: { vmaxRoad: 400, vmaxOpen: 400, vmaxField: 290, vmaxRev: 180, slowMul: 0.4, accel: 220, brake: 350, coast: 90, pivotRate: 45, topTurnRate: 35, yawAccel: 120, yawStop: 120, turnDrag: 0.25, turnPow: 1 },
  };
  PROFILES.base = {}; for (const k in PROFILES.street) PROFILES.base[k] = DEFAULTS[k];
  const setProfile = (cfg, name) => { const q = PROFILES[name]; if (q) Object.assign(cfg, q); return !!q; };

  const isObj = (o) => !!o && typeof o === 'object' && !Array.isArray(o);
  function merge(base, over) {
    const o = {};
    for (const k in base) o[k] = isObj(base[k]) ? merge(base[k], {}) : Array.isArray(base[k]) ? base[k].slice() : base[k];
    for (const k in over || {}) {
      const v = over[k];
      if (v === undefined) continue;
      o[k] = isObj(v) ? merge(isObj(o[k]) ? o[k] : {}, v) : Array.isArray(v) ? v.slice() : v;
    }
    return o;
  }
  const makeConfig = (over) => merge(DEFAULTS, over);

  // ---------------------------------------------------------------- basis helpers
  function basis(a) {
    const p = a.pitch * D2R, y = a.yaw * D2R, r = a.roll * D2R;
    const sp = Math.sin(p), cp = Math.cos(p), sy = Math.sin(y), cy = Math.cos(y), sr = Math.sin(r), cr = Math.cos(r);
    return {
      f: v3(cp * cy, cp * sy, -sp),
      l: v3(sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, sr * cp),
      u: v3(cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp),
    };
  }
  const nearTo = (a, n) => a + 360 * Math.round((n - a) / 360);
  function anglesOf(B, near) {
    const a = { pitch: -Math.asin(clamp(B.f.z, -1, 1)) * R2D, yaw: Math.atan2(B.f.y, B.f.x) * R2D, roll: Math.atan2(B.l.z, B.u.z) * R2D };
    if (near) { a.pitch = nearTo(a.pitch, near.pitch); a.yaw = nearTo(a.yaw, near.yaw); a.roll = nearTo(a.roll, near.roll); }
    return a;
  }
  const dirWorld = (B, x, y, z) => v3(B.f.x * x + B.l.x * y + B.u.x * z, B.f.y * x + B.l.y * y + B.u.y * z, B.f.z * x + B.l.z * y + B.u.z * z);
  const dot = (a, b) => a.x * b.x + a.y * b.y + a.z * b.z;
  function toWorld(pos, B, p) { const d = dirWorld(B, p.x, p.y, p.z); d.x += pos.x; d.y += pos.y; d.z += pos.z; return d; }
  function toLocal(pos, B, p) { const d = v3(p.x - pos.x, p.y - pos.y, p.z - pos.z); return v3(dot(d, B.f), dot(d, B.l), dot(d, B.u)); }
  function spin(B, yawDeg, upDeg) {                                   // B turned left by yawDeg, then its nose raised by upDeg
    let c = Math.cos(yawDeg * D2R), s = Math.sin(yawDeg * D2R);
    const f = dirWorld(B, c, s, 0), l = dirWorld(B, -s, c, 0), u = B.u;
    if (!upDeg) return { f, l, u: v3(u.x, u.y, u.z) };
    c = Math.cos(upDeg * D2R); s = Math.sin(upDeg * D2R);
    return { f: v3(f.x * c + u.x * s, f.y * c + u.y * s, f.z * c + u.z * s), l, u: v3(u.x * c - f.x * s, u.y * c - f.y * s, u.z * c - f.z * s) };
  }

  // ---------------------------------------------------------------- state
  // t: seconds the contact is still remembered; on: a wall line is known; (x, y) a point on it, (nx, ny) its normal toward the hull; cos: heading against the wall
  const noSlide = () => ({ t: 0, on: false, x: 0, y: 0, nx: 0, ny: 0, cos: 1, a: 0, sgn: 0 });
  function makeTank(id, cfg, pose) {
    const t = {
      id, cfg: cfg || makeConfig(), team: 0, pushOn: true, noCrush: false,
      pos: v3(0, 0, 0), yaw: 0, pitch: 0, roll: 0, v: 0, w: 0, vz: 0, pitchV: 0, rollV: 0, tyaw: 0, tyawV: 0, gpitch: 0,
      vis: { p: 0, r: 0, z: 0, pv: 0, rv: 0, zv: 0 }, trackL: 0, trackR: 0, distL: 0, distR: 0,
      grounded: true, air: false, edge: false, blocked: '', impact: 0, contacts: [], tick: 0, out: null,
      slide: noSlide(), jam: 0, stuckOn: '', gunW: null, men: new Map(),                      // private: the wall it slides on, stuck time, last world gun direction, players touched
    };
    resetTank(t, pose);
    return t;
  }
  // Put the tank somewhere, at rest. Use this (or write pos/yaw and call refresh) after any teleport.
  function resetTank(t, pose) {
    const p = pose || {}, q = p.pos || v3(0, 0, 0);
    t.pos = v3(q.x, q.y, q.z); t.yaw = num(p.yaw); t.pitch = num(p.pitch); t.roll = num(p.roll);
    t.v = t.w = t.vz = t.pitchV = t.rollV = t.tyawV = t.trackL = t.trackR = t.impact = t.jam = 0;
    t.vis = { p: 0, r: 0, z: 0, pv: 0, rv: 0, zv: 0 };
    t.slide = noSlide();
    t.contacts = []; t.blocked = ''; t.edge = false; t.air = false; t.grounded = true; t.gunW = null;
    t.out = null;
    return refresh(t);
  }
  const poseOf = (t) => ({ pos: v3(t.pos.x, t.pos.y, t.pos.z), yaw: t.yaw, pitch: t.pitch, roll: t.roll });

  // Rebuild tank.out from the state. Needed after anything outside solve() moves the tank.
  function refresh(t, prev, dt) {
    const o = t.out || (t.out = { prev: prev || poseOf(t), vel: v3(0, 0, 0) });
    if (prev) o.prev = prev;
    const a = { pitch: t.pitch, yaw: t.yaw, roll: t.roll };
    o.pose = { pos: v3(t.pos.x, t.pos.y, t.pos.z), angles: a, basis: basis(a) };
    const va = { pitch: t.pitch + t.vis.p, yaw: t.yaw, roll: t.roll + t.vis.r };
    o.visual = { pos: v3(t.pos.x, t.pos.y, t.pos.z + t.vis.z), angles: va, basis: basis(va) };
    const n = o.turret && o.turret.angles, nv = o.turretVisual && o.turretVisual.angles;
    o.turret = turretPose(t, false); o.turretVisual = turretPose(t, true);
    if (n) o.turret.angles = anglesOf(o.turret.basis, n);
    if (nv) o.turretVisual.angles = anglesOf(o.turretVisual.basis, nv);
    o.muzzle = muzzle(t);
    if (dt > 0) { o.vel = v3((t.pos.x - o.prev.pos.x) / dt, (t.pos.y - o.prev.pos.y) / dt, (t.pos.z - o.prev.pos.z) / dt); }
    o.trackL = t.trackL; o.trackR = t.trackR; o.contacts = t.contacts; o.blocked = t.blocked; o.impact = t.impact;
    return o;
  }
  // 'halt': back to the pose before this tick, stopped. keep = the speed stays ('hold': a stall of a few ticks)
  function haltTank(t, keep) {
    const q = t.out.prev;
    t.pos = v3(q.pos.x, q.pos.y, q.pos.z); t.yaw = q.yaw; t.pitch = num(q.pitch, t.pitch); t.roll = num(q.roll, t.roll);
    t.vz = t.pitchV = t.rollV = 0;
    if (!keep) { if (Math.abs(t.v) > 5) t.impact = Math.max(t.impact, Math.abs(t.v)); t.v = t.w = t.trackL = t.trackR = 0; }
    refresh(t); t.out.vel = v3(0, 0, 0);
    return t.out;
  }

  // ---------------------------------------------------------------- drive: throttle and steer to v and w (also used by ApplyE)
  function driveModel(t, input, dt) {
    const c = t.cfg, i = input || {}, th = clamp(num(i.throttle), -1, 1), st = clamp(num(i.steer), -1, 1);
    dt = clamp(num(dt), 0, 0.05);
    const n = Math.max(1, Math.ceil(dt / STEP - 1e-6)), h = dt / n;
    const s = -Math.sin(t.pitch * D2R), sMax = Math.sin(c.climbMax * D2R);
    for (let k = 0; k < n && h > 0; k++) {
      const v = t.v, sp = Math.abs(v), way = th !== 0 ? Math.sign(th) : Math.sign(v), climb = s * way;
      let vm = way < 0 ? c.vmaxRev : i.surface === 'field' ? c.vmaxField : i.surface === 'open' ? c.vmaxOpen : c.vmaxRoad;
      if (i.slow) vm *= c.slowMul;
      let R = c.pivotRate + (c.topTurnRate - c.pivotRate) * clamp(Math.abs(t.v) / c.vmaxRoad, 0, 1);
      const share = c.turnPow === 2 ? clamp(Math.abs(t.w) / R, 0, 1) : Math.abs(st);
      vm *= 1 - c.turnDrag * (c.turnPow === 2 ? share * share : share);
      if (t.slide.t > 0 && t.slide.on) vm *= t.slide.cos * (1 - c.scrape * Math.sqrt(Math.max(0, 1 - t.slide.cos * t.slide.cos)));     // on a wall only the part along it drives
      if (climb > 0) vm *= clamp(1 - 1.2 * climb, 0.3, 1);
      const steep = Math.abs(s) > sMax, hold = !th || i.brake;
      if (!t.air) {
        const vt = i.brake ? 0 : th * vm;
        let rate;
        if (i.brake) rate = c.brake;
        else if (vt * v < 0) rate = c.brake;
        else if (!th) rate = Math.max(c.coast, c.grav * Math.abs(s) + 30);       // engine braking: a coasting tank never runs away downhill
        else if (sp > Math.abs(vt)) rate = c.coast;
        else rate = Math.max(25, c.accel * (1 - 0.6 * sp / vm));
        if (steep && climb > 0 && th && !i.brake) { rate = 0; t.blocked = 'slope'; }
        let nv = toward(v, vt, rate * h);
        if (nv * v < 0) nv = 0;                                                   // come to rest first, then go the other way
        if ((!hold || sp > 5)) {
          const lim = Math.max(vm * 1.15, Math.abs(nv));
          nv = clamp(nv - c.grav * s * h, -lim, lim);
        }
        if (hold && Math.abs(nv) <= 5 && !steep) nv = 0;
        else if (hold && steep && sp <= 5) nv = v - c.grav * s * h;
        t.v = nv;
      }
      if (t.air) R *= 0.6;
      t.w = toward(t.w, st * R, (st * t.w <= 0 ? c.yawStop : c.yawAccel) * h);
    }
    tracks(t);
    t.distL += t.trackL * dt; t.distR += t.trackR * dt;
    return { v: t.v, w: t.w, trackL: t.trackL, trackR: t.trackR };
  }
  function tracks(t) { const d = t.w * D2R * t.cfg.gauge / 2; t.trackL = t.v - d; t.trackR = t.v + d; }

  // ---------------------------------------------------------------- ground plane z = c + m*x + n*y; high samples weigh more
  function planeFit(samples, contactW) {
    const W = contactW || DEFAULTS.contactW;
    let c = 0, m = 0, n = 0, got = 0;
    for (let pass = 0; pass < 3; pass++) {
      let s = 0, sx = 0, sy = 0, sz = 0, xx = 0, xy = 0, yy = 0, xz = 0, yz = 0, cnt = 0;
      for (let i = 0; i < samples.length; i++) {
        const q = samples[i];
        if (q.skip || !(q.z > -1e6)) continue;
        const w = pass && q.z - (c + m * q.x + n * q.y) > 0.5 ? W : 1;
        cnt++; s += w; sx += w * q.x; sy += w * q.y; sz += w * q.z;
        xx += w * q.x * q.x; xy += w * q.x * q.y; yy += w * q.y * q.y; xz += w * q.x * q.z; yz += w * q.y * q.z;
      }
      if (cnt < 3) return null;
      const mx = sx / s, my = sy / s, mz = sz / s;
      const a = xx - sx * mx, b = xy - sx * my, d = yy - sy * my, e = xz - sx * mz, f = yz - sy * mz, det = a * d - b * b;
      if (!(det > 1e-3 * s * s)) return null;
      m = (e * d - f * b) / det; n = (a * f - b * e) / det; c = mz - m * mx - n * my; got = cnt;
    }
    return { c, m, n, count: got };
  }

  // ---------------------------------------------------------------- is a pose allowed? Fills the scratch S (samples) and C (contacts)
  const S = []; for (let i = 0; i < 16; i++) S.push({ x: 0, y: 0, z: 0, g: 0, pl: 0, drop: 0, skip: false });
  let C = [], sFront = false, sFull = false;
  function sweep(world, ax, ay, az, bx, by, bz, r) {
    if (world.sweep) return world.sweep(ax, ay, az, bx, by, bz, r || 0);
    const n = Math.max(1, Math.ceil(Math.hypot(bx - ax, by - ay, bz - az) / 8));
    for (let i = 0; i <= n; i++) { const f = i / n; if (world.blocked(ax + (bx - ax) * f, ay + (by - ay) * f, az + (bz - az) * f)) return Math.max(0, (i - 1) / n); }
    return 1;
  }
  // Length of the hull outline that is inside something. The outline is swept as a line 2 * edgeR thick that lies just inside the hull, so between two ticks nothing
  // slips past it, however thin (more lines behind the leading edge when a tick is longer than one line is thick). Heights: wallZ on the hull's plane, and lowZ above
  // the ground under each corner: what is too high to climb but passes between or beside the tracks. detail = also the contacts; else stop at the first hit.
  const Q4 = [v3(0, 0, 0), v3(0, 0, 0), v3(0, 0, 0), v3(0, 0, 0)];
  function outline(t, world, px, py, pz, B, hi, k, back) {               // the four corners of line k at height number hi (Z.length = the low one)
    const c = t.cfg, H = c.hull, Z = c.wallZ, r = c.edgeR, low = hi === Z.length, z = low ? c.lowZ + r : Z[hi], nc = c.cols.length;
    for (let i = 0; i < 4; i++) {
      const front = i < 2, left = i === 0 || i === 3, x = front ? H.x1 - r - (back > 0 ? k : 0) : H.x0 + r + (back < 0 ? k : 0), y = left ? H.y - r : r - H.y, q = Q4[i];
      q.x = px + B.f.x * x + B.l.x * y + B.u.x * z; q.y = py + B.f.y * x + B.l.y * y + B.u.y * z; q.z = pz + B.f.z * x + B.l.z * y + B.u.z * z;
      if (low) {
        const s = S[(left ? 0 : nc) + (front ? nc - 1 : 0)], pl = q.z - z * B.u.z, g = world.ground(q.x, q.y, pl);
        if (g > pl && !(g - s.g > c.step)) q.z += Math.min(g - pl, c.step);                    // follows a slope or a kerb, never climbs a wall
      }
    }
    return Q4;
  }
  function wallScore(t, world, px, py, pz, B, both, dir, detail, travel) {
    if (world.clearance && world.clearance(px, py) > 175) return 0;
    const c = t.cfg, H = c.hull, r = c.edgeR, nz = c.wallZ.length + 1;
    let score = 0;
    for (let hi = 0; hi < nz; hi++) {
      const only = !both && hi !== t.tick % nz;                        // moving in the open: the leading edge at every height, the others in turn
      if (only && !dir) continue;
      for (let k = 0; k === 0 || (dir && k < travel); k += 2 * r - 1) {
        const q = outline(t, world, px, py, pz, B, hi, k, dir);
        for (let n = 0; n < (only || k ? 1 : 4); n++) {
          const e = dir < 0 ? (n + 2) % 4 : n;                         // the leading edge first
          const a = q[e], b = q[(e + 1) % 4], f0 = sweep(world, a.x, a.y, a.z, b.x, b.y, b.z, r);
          if (f0 >= 1) continue;
          if (!detail) return 1;
          const f1 = Math.max(f0, 1 - sweep(world, b.x, b.y, b.z, a.x, a.y, a.z, r)), f = (f0 + f1) / 2;
          const L = (e % 2 ? H.x1 - H.x0 : 2 * H.y) - 2 * r, len = (f1 - f0) * L;
          const lx = e === 0 ? H.x1 : e === 2 ? H.x0 : e === 1 ? H.x1 - r - f * L : H.x0 + r + f * L;
          const ly = e === 1 ? -H.y : e === 3 ? H.y : e === 0 ? H.y - r - f * L : r - H.y + f * L;
          score += 1 + len;
          if (e % 2 === 0 && (e === 0 ? dir > 0 : dir < 0)) { sFront = true; if (len > L - 12) sFull = true; }
          C.push({ kind: 'wall', lx, ly, x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f, z: a.z + (b.z - a.z) * f, len, e });
        }
      }
    }
    return score;
  }
  // Something inside the hull that no outline line touches (it appeared there: a teleport, a door). Only asked when the tank is stuck
  function inside(t, world, px, py, yaw) {
    const c = t.cfg, H = c.hull, B = basis({ pitch: t.pitch, yaw, roll: t.roll }), r = 8, P = v3(px, py, t.pos.z); let n = 0;
    for (const z of [c.wallZ[0], c.wallZ[1]]) for (let y = r - H.y; y <= H.y - r + 0.1; y += (H.y - r) / 4) {
      const a = toWorld(P, B, v3(H.x0 + r, y, z)), b = toWorld(P, B, v3(H.x1 - r, y, z)), f0 = sweep(world, a.x, a.y, a.z, b.x, b.y, b.z, r);
      if (f0 < 1) { const f1 = Math.max(f0, 1 - sweep(world, b.x, b.y, b.z, a.x, a.y, a.z, r)); n += 1 + (f1 - f0) * (H.x1 - H.x0); C.push({ kind: 'wall', lx: H.x0 + r + (f0 + f1) / 2 * (H.x1 - H.x0 - 2 * r), ly: y, x: a.x + (b.x - a.x) * f0, y: a.y + (b.y - a.y) * f0, z: a.z, len: 1, e: -1 }); }
    }
    return n;
  }
  // The straight line of the wall that a contact lies on: two rays from inside the hull at its present, free pose (across it for a glancing wall, along it for a steep one).
  // {x, y, nx, ny}: a point and the normal toward the hull; null when the rays do not agree on a line (a post, a corner)
  function wallLine(t, world, h, dir, reach) {
    const c = t.cfg, H = c.hull, B = basis(t), sx = dir || Math.sign(h.lx) || 1, sy = Math.sign(h.ly) || 1, z = h.kind === 'wall' ? h.z - t.pos.z - B.f.z * h.lx - B.l.z * h.ly : c.lowZ + 1;
    const ray = (x, y, dx, dy, len) => { const a = toWorld(t.pos, B, v3(x, y, z)), b = toWorld(t.pos, B, v3(x + dx * len, y + dy * len, z)), f = sweep(world, a.x, a.y, a.z, b.x, b.y, b.z, 0); return f > 0 && f < 1 ? { x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f } : null; };
    const line = (p, q) => {
      if (!p || !q) return null;
      let nx = -(q.y - p.y), ny = q.x - p.x; const l = Math.hypot(nx, ny); if (l < 1) return null;
      nx /= l; ny /= l; if ((t.pos.x - p.x) * nx + (t.pos.y - p.y) * ny < 0) { nx = -nx; ny = -ny; }
      return { x: p.x, y: p.y, nx, ny };
    };
    const end = Math.abs(h.lx) > Math.abs(sx > 0 ? H.x1 : H.x0) - 20, x0 = clamp(end ? h.lx - sx * 2 : h.lx + 20, H.x0 + 2, H.x1 - 2), x1 = clamp(x0 - (end ? sx : 1) * 40, H.x0 + 2, H.x1 - 2);
    const A = line(ray(x0, 0, 0, sy, H.y + reach), ray(x1, 0, 0, sy, H.y + reach));
    if (A && Math.abs(B.f.x * A.nx + B.f.y * A.ny) < 0.64) return A;                         // under 40 deg to the wall
    const y0 = clamp(h.ly, -H.y + 1, H.y - 1), y1 = clamp(y0 - sy * 24, -H.y + 1, H.y - 1), from = (sx > 0 ? H.x1 : -H.x0) - 60;
    return line(ray(sx * from, y0, sx, 0, 60 + reach), ray(sx * from, y1, sx, 0, 60 + reach)) || A;
  }
  // how far the hull's outline reaches from its origin against the direction (nx, ny)
  function reachTo(t, yaw, nx, ny) {
    const H = t.cfg.hull, a = yaw * D2R, f = Math.cos(a) * nx + Math.sin(a) * ny, l = -Math.sin(a) * nx + Math.cos(a) * ny;
    return Math.max(-f * H.x0, -f * H.x1) + H.y * Math.abs(l);
  }
  function refuse(kind, k, by, lead) {
    C.push({ kind, lx: k.lx, ly: k.ly, x: k.wx, y: k.wy, z: k.g, len: 20 });
    if (lead) sFront = true;
    return 20 + Math.min(by, 200);
  }
  function evalPose(t, world, px, py, yaw, dir, both, detail, travel) {
    const c = t.cfg, pz = t.pos.z, B = basis({ pitch: t.pitch, yaw, roll: t.roll });
    const cy = Math.cos(yaw * D2R), sy = Math.sin(yaw * D2R), nc = c.cols.length, mid = nc >> 1;
    C = []; sFront = false; sFull = false;
    let score = 0, carry = 0;
    for (let tr = 0; tr < 2; tr++) for (let i = 0; i < nc; i++) {
      const x = c.cols[i], y = tr ? -c.trackY : c.trackY, k = S[tr * nc + i] || (S[tr * nc + i] = {});
      const dx = B.f.x * x + B.l.x * y, dy = B.f.y * x + B.l.y * y, pl = pz + B.f.z * x + B.l.z * y;
      k.lx = x; k.ly = y; k.wx = px + dx; k.wy = py + dy; k.x = dx * cy + dy * sy; k.y = dy * cy - dx * sy; k.pl = pl; k.skip = false;
      let g = world.ground(k.wx, k.wy, pl);
      if (!(g > -1e9)) g = pl - 999;
      k.g = k.z = g; k.drop = pl - g;
      if (k.drop <= c.dropOff) carry++;
      if (g - pl > c.bridge) { score += refuse('step', k, g - pl - c.bridge, dir > 0 ? i > mid : dir < 0 ? i < mid : false); if (!detail) return score; }
    }
    S.length = nc * 2;
    for (let tr = 0; tr < 2; tr++) {
      const o = tr * nc;
      if (dir) {                                                       // the leading column: steps, slopes, edges, look-ahead
        const li = dir > 0 ? nc - 1 : 0, k = S[o + li], b = S[o + li - dir], sb = c.stepBase * dir;
        const plB = k.pl - B.f.z * sb;
        let gb = world.ground(k.wx - B.f.x * sb, k.wy - B.f.y * sb, plB);
        gb = !(gb > plB - c.dropOff) ? plB : Math.max(gb, plB - 12);   // a gap behind the column (trench) is no base for a step
        let by = 0, kind = 'step';
        if (k.g - gb > c.step) by = k.g - gb - c.step;
        else if (b.drop <= c.dropOff) {                                // too steep: seen under the nose, so the hull stops at the foot, not half way up
          const rise = k.g - b.g, most = Math.max(c.step, Math.tan((c.climbMax + 2) * D2R) * Math.abs(k.x - b.x));
          if (rise > most) { by = rise - most; kind = 'slope'; }
        }
        if (by > 0) { score += refuse(kind, k, by, true); if (!detail) return score; }
        if (k.drop > c.edgeDrop) {
          const e = c.edgeProbe * dir, pe = k.pl + B.f.z * e, ge = world.ground(k.wx + B.f.x * e, k.wy + B.f.y * e, pe);
          if (!(ge > pe - c.edgeDrop)) { score += refuse('edge', k, k.drop > 900 ? 100 : k.drop - c.edgeDrop, true); if (!detail) return score; }
        }
        if (c.look > 0 && k.drop <= c.dropOff) {
          const e = c.look * Math.abs(t.v) * dir, ga = world.ground(k.wx + B.f.x * e, k.wy + B.f.y * e, k.pl);
          const up = ga - k.g - B.f.z * e;                             // what rises above the slope the hull is already on
          if (up > 0 && ga - k.g <= c.lookMax + 2) k.z = k.g + Math.min(up, c.lookMax);       // higher than that is a wall: no nose lift before a crash
        }
      }
      // columns over a drop
      let f = 0, r = 0;
      while (f < nc && S[o + nc - 1 - f].drop > c.dropOff) f++;
      while (r < nc && S[o + r].drop > c.dropOff) r++;
      if (carry && f < nc && (f > mid || r > mid) && S[o + mid].drop > c.edgeDrop || carry && f === nc && S[o + mid].drop > c.edgeDrop) {
        // the middle of a track over a deep drop: a pivot or a slip would tip the tank over the edge
        score += refuse('edge', S[o + mid], Math.min(100, S[o + mid].drop - c.edgeDrop), false);
        if (!detail) return score;
      }
      for (let i = 0; i < nc; i++) {
        const k = S[o + i];
        if (k.drop <= c.dropOff) continue;
        const run = i < r ? r : i >= nc - f ? f : 0;
        if (!run) k.skip = true;                                       // ground on both sides: the hull bridges it
        else if (run < 3) k.z = k.pl - 12;
        else k.z = k.drop > 900 ? (carry ? k.pl - 120 : -1e9) : carry ? Math.max(k.g, k.pl - 120) : k.g;
        if (k.z < -1e8) k.skip = true;
      }
    }
    return travel === -1 ? score : score + wallScore(t, world, px, py, pz, B, both, dir, detail, travel || 0);       // -1: only the ground samples are wanted
  }

  // ---------------------------------------------------------------- one tick
  const SLIDES = [6, 12, 20, 30, 40, 50, 62, 75];
  function solve(t, input, dt, world) {
    dt = num(dt);
    if (!(dt > 0)) return t.out;
    dt = Math.min(dt, 0.05);
    const c = t.cfg, i = input || {}, prev = poseOf(t), v0 = t.v;
    t.tick++; t.contacts = []; t.blocked = ''; t.impact = 0; t.edge = false;
    driveModel(t, i, dt);
    const dv = (t.v - v0) / dt;
    move(t, world, dt, i);
    if (t.contacts.length) t.slide.t = Math.max(t.slide.t, 0.25);        // remember the contact: test every edge at every height for a while
    tracks(t);
    settle(t, dt);
    visual(t, dv, v0, dt);
    aimTurret(t, i.aimPoint || null, dt);
    return refresh(t, prev, dt);
  }

  function move(t, world, dt, input) {
    const c = t.cfg, w = t.w, sl = t.slide, x0 = t.pos.x, y0 = t.pos.y, yaw0 = t.yaw, yaw1 = yaw0 + w * dt, cp = Math.cos(t.pitch * D2R);
    const v = t.v, dir = Math.abs(v) < 0.01 ? 0 : Math.sign(v), slip = c.slipMax * dt * 64;
    const d = v * cp * dt, both = Math.abs(v) < 40 || sl.t > 0;
    sl.t = Math.max(0, sl.t - dt);
    if (!sl.t) { sl.on = false; sl.a = 0; sl.cos = 1; }
    let nx = x0, ny = y0, nyaw = yaw0;
    const to = (x, y, yaw, way, detail) => { nx = x; ny = y; nyaw = yaw; return evalPose(t, world, x, y, yaw, way, both, detail, Math.hypot(x - x0, y - y0)); };
    const at = (yaw, fwd, lat, way, detail) => { const cy = Math.cos(yaw * D2R), sy = Math.sin(yaw * D2R); return to(x0 + cy * fwd - sy * lat, y0 + sy * fwd + cy * lat, yaw, way, detail); };
    const take = () => { t.pos.x = nx; t.pos.y = ny; t.yaw = nyaw; t.jam = 0; };
    const thud = (u) => { if (u > 5) t.impact = Math.max(t.impact, u); };

    // Along a known wall. The hull keeps touching it: its place across the wall follows from the heading, so a small error of the direction can't add up. t.v is the speed
    // ALONG the wall: what went into the wall was taken off once, when the contact began. The wall turns the hull parallel to itself unless the driver steers against that.
    const wish = (L) => { const cy = Math.cos(yaw1 * D2R), sy = Math.sin(yaw1 * D2R), k = cy * L.nx + sy * L.ny, sg = cy * -L.ny + sy * L.nx >= 0 ? 1 : -1; return { into: -k * dir, sg, tx: -L.ny * sg, ty: L.nx * sg, cos: Math.sqrt(Math.max(0, 1 - k * k)) }; };
    const slideOn = (L, q, run) => {
      let yaw = yaw1;
      if (dir && Math.abs(v) > 15) {
        const err = wrap(Math.atan2(q.ty, q.tx) * R2D - yaw1), st = num(input.steer);
        if (Math.abs(err) < 80 && st * err >= -0.01) yaw += clamp(err, -c.assist * dt, c.assist * dt);
      }
      const now = (x0 - L.x) * L.nx + (y0 - L.y) * L.ny, r1 = reachTo(t, yaw, L.nx, L.ny), most = slip + Math.max(0, r1 - reachTo(t, yaw0, L.nx, L.ny));
      for (const gap of [0.1, 0.6, 2]) {
        const n = clamp(r1 + gap - now, -Math.max(0, Math.abs(d) * q.into) - 0.01, most);
        if (to(x0 + q.tx * run + L.nx * n, y0 + q.ty * run + L.ny * n, yaw, dir, false) === 0) { take(); if (yaw !== yaw1 && w && w * (yaw - yaw1) < 0) t.w = toward(t.w, 0, c.assist * 4 * dt); return true; }
      }
      return false;
    };
    const run = (cos) => Math.abs(t.v) * cp * dt * (cos === undefined ? 1 : cos);

    if (sl.t && sl.on && (dir || w)) {
      const q = wish(sl);
      if (dir ? q.into > 0.001 : true) {
        sl.cos = dir ? q.cos : 1;
        if ((!dir || q.cos > 0.2) && slideOn(sl, q, dir ? run() : 0)) { t.blocked = 'wall'; sl.t = 0.25; return; }
      } else if (q.into < -0.02) { sl.on = false; sl.cos = 1; }          // driving away from it
    }
    const idle = t.jam > 0.1 && t.tick % 4 > 0;                        // stuck since a while: look for a way out on every 4th tick only (it costs 20+ sweeps)
    if (at(yaw1, d, 0, dir, !idle) === 0) { take(); if (!sl.on) sl.cos = 1; return; }
    if (idle) { t.jam += dt; t.v = t.w = 0; t.blocked = t.stuckOn; sl.t = 0.25; evalPose(t, world, x0, y0, yaw0, 0, both, true, -1); return; }

    // refused: what touched, and on which side
    const hits = C, front = sFront, full = sFull;
    t.contacts = hits.map((h) => ({ kind: h.kind === 'slope' ? 'step' : h.kind, lx: h.lx, ly: h.ly, x: h.x, y: h.y, z: h.z }));
    let my = 0, mx = 0, tot = 0, kind = hits[0].kind;
    for (const h of hits) { my += h.ly * h.len; mx += h.lx * h.len; tot += h.len; if (h.kind === 'edge') t.edge = true; }
    my /= tot || 1; mx /= tot || 1;
    t.blocked = t.stuckOn = kind;
    const sgn = Math.abs(my) < 1 ? 0 : -Math.sign(my), fresh = !sl.t;

    // a new wall: find its line once, take the speed into it off once, go on along it
    if (!full || !dir) {
      const was = sl.on && sl.t ? { nx: sl.nx, ny: sl.ny } : null;
      const seen = [];
      for (const h of hits) {
        if (h.kind === 'edge' || h.kind === 'slope' || seen.length > 1) continue;
        const L = wallLine(t, world, h, dir, Math.abs(d) + 34);
        if (!L || seen.some((q) => q.nx * L.nx + q.ny * L.ny > 0.9998)) continue;
        seen.push(L);
      }
      for (const L of seen) {
        const q = wish(L); if (dir && (q.into < -0.02 || q.cos <= 0.2)) continue;
        let keep = q.cos;
        if (was) {                                                     // already on another wall: turn from that one onto this one, or it is a corner to stop in
          const k = q.tx * was.nx + q.ty * was.ny; if (dir && k < -0.01) continue;
          const o = wish(was); if (o.into > 0) keep = Math.max(0, o.tx * q.tx + o.ty * q.ty);
        }
        if (seen.some((o) => o !== L && dir && q.tx * o.nx + q.ty * o.ny < -0.01)) continue;
        if (!slideOn(L, q, dir ? run(keep) : 0)) continue;
        if (dir) { thud(Math.abs(v) * Math.sqrt(Math.max(0, 1 - keep * keep)) * (fresh || was ? 1 : 0)); t.v = v * keep; }
        Object.assign(sl, L, { on: true, cos: dir ? q.cos : 1, t: 0.25, a: 0 });
        return;
      }
    }

    // no straight wall (a post, a pit's edge, a kerb too high): the smallest angle to the side that is free. The lost share is taken off once per contact here too
    if (dir && sgn && !full) {
      const n0 = sl.on || sl.sgn !== sgn ? 0 : sl.a;
      for (const a of SLIDES) {
        if (a < n0 - 13) continue;                                     // held at this angle: one step smaller is tried first, so it eases off
        const k = Math.cos(a * D2R), n = Math.sin(a * D2R), dd = run(Math.min(1, k / (sl.on ? 1 : sl.cos)));
        if (at(yaw1, dir * dd * k, sgn * Math.min(slip, dd * n), dir, false) !== 0) continue;
        const before = sl.on ? 1 : sl.cos; take();
        if (k < before) { if (fresh) thud(Math.abs(v) * n); t.v = v * k / before; }
        Object.assign(sl, { on: false, cos: Math.min(before, k), a, sgn, t: 0.25 }); return;
      }
    }
    if (dir && sgn && (hits[0].kind === 'wall') && !full) {            // wedged between two walls: the nose is turned along the wall it touches
      const y = yaw0 + (mx * dir > 0 ? 1 : -1) * dir * sgn * c.assist * dt;
      for (const q of [[d * 0.5, sgn * slip * 0.5], [d * 0.5, 0], [0, 0]]) {
        if (at(y, q[0], q[1], q[0] ? dir : 0, false) === 0) { take(); t.w = 0; t.v *= 1 - 2 * dt; sl.sgn = sgn; sl.t = 0.25; return; }
      }
    }
    if (w) {                                                           // a turning corner pushes the hull off the wall
      const s = Math.min(slip, Math.abs(w * D2R * dt) * 165);
      for (const q of [[d, sgn * s], [0, sgn * s], [-Math.sign(mx) * s, 0], [-Math.sign(mx) * s, sgn * s]]) {
        if (at(yaw1, q[0], q[1], q[0] ? Math.sign(q[0]) : 0, false) === 0) {
          take(); t.w *= 1 - Math.min(1, 1.5 * dt); if (q[0] !== d) stop(front); sl.t = 0.25; return;
        }
      }
      if (dir && at(yaw0, d, 0, dir, false) === 0) { take(); t.w = 0; return; }
    }
    if (w && dir && at(yaw1, 0, 0, 0, false) === 0) { take(); stop(front); return; }
    if (dir && fresh && Math.abs(d) > 1) for (const k of [0.75, 0.5, 0.25, 0.1]) if (at(yaw0, d * k, 0, dir, false) === 0) { take(); t.w = 0; stop(front); return; }

    // nothing is free. If the tank is already inside something, any way that gets it less so is allowed
    let now = at(yaw0, 0, 0, 0, true), core = false;
    if (now === 0 && t.jam > 0.1) { now = inside(t, world, x0, y0, yaw0); core = now > 0; }
    if (now > 0) {
      let ahead = 0; for (const h of C) ahead += h.lx * h.len;         // where it is caught: driving away from there is always allowed
      const tries = [[yaw1, d, 0, dir], [yaw0, d, 0, dir], [yaw1, 0, 0, 0]];
      if (sgn) tries.push([yaw0, d, sgn * slip, dir], [yaw0, 0, sgn * slip, 0]);
      tries.push([yaw0, 0, slip, 0], [yaw0, 0, -slip, 0], [yaw0, slip, 0, 1], [yaw0, -slip, 0, -1]);
      let best = (core || t.jam > 1) && (dir || w) ? now + 0.001 : now - 0.01, bi = null;
      for (const q of tries) { let s = at(q[0], q[1], q[2], q[3], true); if (core) s += inside(t, world, nx, ny, nyaw); const away = q[1] && ahead * q[1] < 0 && !sFront || core && q[1] === d && dir; if (away) s = Math.min(s, now - 1); if (s < best) { best = s; bi = q; if (s === 0 || away) break; } }
      t.jam += dt; sl.t = 0.25; sl.on = false;
      if (bi) {
        const j = t.jam;
        at(bi[0], bi[1], bi[2], bi[3], true); take(); t.jam = best < now && !core ? 0 : j;
        if (!bi[1]) stop(front); else if (bi[1] === d) t.v = clamp(t.v, -60, 60);
        if (bi[0] === yaw0) t.w = 0;
        return;
      }
      at(yaw0, 0, 0, 0, true);
    }
    t.w = 0; stop(true);
    t.jam += dt;

    function stop(hard) { if (hard && fresh) thud(Math.abs(v)); if (hard) sl.t = Math.max(sl.t, 0.25); t.v = 0; }
  }
  // Height, pitch and roll follow the plane under the tracks through springs. Uses the samples of the last evalPose (the pose taken).
  function settle(t, dt) {
    const c = t.cfg, fit = planeFit(S, c.contactW), n = Math.max(1, Math.ceil(dt / STEP - 1e-6)), h = dt / n;
    let tp = t.pitch, tr = t.roll, cz = -Infinity, ff = 0;
    if (fit) {
      tp = clamp(-Math.atan(fit.m) * R2D, -c.tiltMax, c.tiltMax); tr = clamp(Math.atan(fit.n) * R2D, -c.tiltMax, c.tiltMax);
      cz = fit.c;
      for (const k of S) if (!k.skip && k.drop <= c.dropOff) cz = Math.max(cz, k.g - fit.m * k.x - fit.n * k.y - c.sinkMax);      // a crest or lip never cuts deep into the hull
      ff = t.v * fit.m / Math.sqrt(1 + fit.m * fit.m);
    }
    for (let k = 0; k < n; k++) {
      const z = t.pos.z;
      const a = fit ? clamp(c.hW * c.hW * (cz - z) + 2 * c.hW * (ff - t.vz), -c.fall, c.hAccMax) : -c.fall;
      t.vz = Math.max(-1500, t.vz + a * h); t.pos.z += t.vz * h;
      if (fit) {
        if (t.pos.z < cz - 16) t.pos.z += (cz - 16 - t.pos.z) * 0.5;
        t.pitchV = clamp(t.pitchV + clamp(c.pW * c.pW * (tp - t.pitch) - 2 * c.pW * t.pitchV, -c.pAccMax, c.pAccMax) * h, -c.pRateMax, c.pRateMax);
        t.rollV = clamp(t.rollV + clamp(c.pW * c.pW * (tr - t.roll) - 2 * c.pW * t.rollV, -c.pAccMax, c.pAccMax) * h, -c.pRateMax, c.pRateMax);
      } else { t.pitchV = 0; t.rollV = 0; }
      t.pitch += t.pitchV * h; t.roll += t.rollV * h;
    }
    t.air = !fit || t.pos.z - cz > 6; t.grounded = !t.air;
  }

  function visual(t, dv, v0, dt) {
    const c = t.cfg, V = c.vis, s = t.vis, n = Math.max(1, Math.ceil(dt / STEP - 1e-6)), h = dt / n;
    dv = clamp(dv, -c.brake, c.brake);
    const p = clamp(dv * v0 < 0 ? -V.brakePitch * dv / c.brake : -V.accelPitch * dv / c.accel, -V.max, V.max);
    const r = clamp(V.turnRoll * (t.w / c.pivotRate) * (t.v / c.vmaxRoad), -V.max, V.max);
    if (t.impact > 0) s.pv += Math.sign(v0) * Math.min(45, t.impact * 0.14);     // the nose dips when it hits something
    for (let k = 0; k < n; k++) {
      s.pv += (V.w * V.w * (p - s.p) - 2 * V.zeta * V.w * s.pv) * h; s.p += s.pv * h;
      s.rv += (V.w * V.w * (r - s.r) - 2 * V.zeta * V.w * s.rv) * h; s.r += s.rv * h;
      s.zv += (V.w * V.w * (0 - s.z) - 2 * V.zeta * V.w * s.zv) * h; s.z += s.zv * h;
      if (Math.abs(s.p) > V.max) { s.p = clamp(s.p, -V.max, V.max); s.pv = 0; }
      if (Math.abs(s.r) > V.max) { s.r = clamp(s.r, -V.max, V.max); s.rv = 0; }
    }
  }
  function applyRecoil(t, dir) {                                       // tips the hull away from the shot
    const B = t.out.pose.basis, k = t.cfg.vis.recoil;
    t.vis.pv -= k * dot(dir, B.f); t.vis.rv += k * 0.5 * dot(dir, B.l);
  }

  // ---------------------------------------------------------------- turret and gun
  function aimTurret(t, aim, dt) {
    const c = t.cfg, B = basis(t), T = c.turret.trunnion, R = c.ring, last = t.tyaw;
    if (aim && c.stab && t.gunW) {                                     // stabiliser: keep the gun's world direction while the hull moves under it
      const x = dot(t.gunW, B.f), y = dot(t.gunW, B.l), z = dot(t.gunW, B.u), ty = Math.atan2(y, x) * R2D;
      if (Math.abs(wrap(ty - t.tyaw)) < 10) { t.tyaw = wrap(ty); t.gpitch = clamp(Math.asin(clamp(z, -1, 1)) * R2D, -c.gunDown, c.gunUp); }
    }
    if (aim && num(aim.x, NaN) === aim.x && dt > 0) {
      const q = toLocal(t.pos, B, aim), x = q.x - R[0], y = q.y - R[1], z = q.z - R[2], far = Math.max(200, Math.hypot(x, y));
      const err = Math.hypot(x, y) > 1 ? wrap(Math.atan2(y, x) * R2D - t.tyaw) : 0;
      t.tyaw = wrap(t.tyaw + clamp(err, -c.turretRate * dt, c.turretRate * dt));
      const up = c.fusedGun ? (Math.atan2(z, far) - Math.asin(clamp(T[2] / Math.hypot(far, z), -1, 1))) * R2D : Math.atan2(z - T[2], far - T[0]) * R2D;
      t.gpitch = toward(t.gpitch, clamp(up, -c.gunDown, c.gunUp), c.gunRate * dt);
    }
    if (dt > 0) t.tyawV = wrap(t.tyaw - last) / dt;
    t.gunW = spin(B, t.tyaw, t.gpitch).f;
  }
  function turretPose(t, vis) {
    const a = vis ? { pitch: t.pitch + t.vis.p, yaw: t.yaw, roll: t.roll + t.vis.r } : t, B = basis(a), R = t.cfg.ring;
    const pos = toWorld(vis ? v3(t.pos.x, t.pos.y, t.pos.z + t.vis.z) : t.pos, B, v3(R[0], R[1], R[2]));
    const b = spin(B, t.tyaw, t.cfg.fusedGun ? t.gpitch : 0);
    return { pos, angles: anglesOf(b, { pitch: 0, yaw: t.yaw + t.tyaw, roll: 0 }), basis: b };
  }
  function muzzle(t) {
    const c = t.cfg, T = c.turret.trunnion, q = turretPose(t, false), g = c.fusedGun ? q.basis : spin(q.basis, 0, t.gpitch);
    const p = toWorld(q.pos, q.basis, v3(T[0], T[1], T[2])), L = c.turret.barrel;
    return { pos: v3(p.x + g.f.x * L, p.y + g.f.y * L, p.z + g.f.z * L), dir: v3(g.f.x, g.f.y, g.f.z), trunnion: p };
  }

  // ---------------------------------------------------------------- tank against tank (separating axis in the plane)
  function separateTanks(tanks, world) {
    const out = [];
    for (let pass = 0; pass < 2; pass++) for (let i = 0; i < tanks.length; i++) for (let j = i + 1; j < tanks.length; j++) {
      const a = tanks[i], b = tanks[j], dx = b.pos.x - a.pos.x, dy = b.pos.y - a.pos.y;
      if (dx * dx + dy * dy > 330 * 330) continue;
      const dz = b.pos.z - a.pos.z;
      if (dz > a.cfg.hull.z1 || -dz > b.cfg.hull.z1) continue;
      const A = plan(a), B = plan(b);
      let best = Infinity, nx = 0, ny = 0;
      for (const ax of [A.f, A.l, B.f, B.l]) {
        const pa = span(A, ax), pb = span(B, ax), o1 = pa[1] - pb[0], o2 = pb[1] - pa[0], o = Math.min(o1, o2);
        if (o <= 0) { best = -1; break; }
        if (o < best) { best = o; const s = o1 < o2 ? 1 : -1; nx = ax[0] * s; ny = ax[1] * s; }          // n points from a to b
      }
      if (best <= 0 || best === Infinity) continue;
      const need = best + 0.05, ma = num(a.cfg.mass, 1) || 1, mb = num(b.cfg.mass, 1) || 1;
      let sa = mb / (ma + mb), sb = ma / (ma + mb);
      if (world) {
        const fa = clear(a, -nx * need * sa, -ny * need * sa, world), fb = clear(b, nx * need * sb, ny * need * sb, world);
        if (!fa && fb) { sa = 0; sb = 1; } else if (fa && !fb) { sa = 1; sb = 0; }
      }
      const va = a.v * (A.f[0] * nx + A.f[1] * ny), vb = b.v * (B.f[0] * nx + B.f[1] * ny), rel = Math.max(0, va - vb);
      if (rel > 0) {
        const vc = !sb ? 0 : !sa ? va : (ma * va + mb * vb) / (ma + mb);
        const fa = A.f[0] * nx + A.f[1] * ny, fb = B.f[0] * nx + B.f[1] * ny;
        a.v += (vc - va) * fa; b.v += (Math.max(vc, vb) - vb) * fb;
      }
      a.pos.x -= nx * need * sa; a.pos.y -= ny * need * sa; b.pos.x += nx * need * sb; b.pos.y += ny * need * sb;
      const px = (a.pos.x + b.pos.x) / 2, py = (a.pos.y + b.pos.y) / 2, pz = Math.max(a.pos.z, b.pos.z) + 40;
      for (const [t, o] of [[a, b], [b, a]]) {
        const q = toLocal(t.pos, basis(t), v3(px, py, pz));
        t.contacts.push({ kind: 'tank', lx: clamp(q.x, t.cfg.hull.x0, t.cfg.hull.x1), ly: clamp(q.y, -t.cfg.hull.y, t.cfg.hull.y), x: px, y: py, z: pz, other: o.id });
        if (!t.blocked) t.blocked = 'tank';
        if (rel > 5) t.impact = Math.max(t.impact, rel);
        tracks(t); refresh(t);
      }
      const had = out.find((r) => r.a === a.id && r.b === b.id);
      if (had) { had.push.x += nx * need; had.push.y += ny * need; had.rel = Math.max(had.rel, rel); } else out.push({ a: a.id, b: b.id, push: { x: nx * need, y: ny * need }, rel });
    }
    return out;
  }
  function plan(t) {                                                   // hull rectangle seen from above
    const y = t.yaw * D2R, f = [Math.cos(y), Math.sin(y)], l = [-f[1], f[0]], H = t.cfg.hull, m = (H.x0 + H.x1) / 2;
    return { f, l, cx: t.pos.x + f[0] * m, cy: t.pos.y + f[1] * m, hx: (H.x1 - H.x0) / 2, hy: H.y };
  }
  function span(R, ax) {
    const c = R.cx * ax[0] + R.cy * ax[1], h = R.hx * Math.abs(R.f[0] * ax[0] + R.f[1] * ax[1]) + R.hy * Math.abs(R.l[0] * ax[0] + R.l[1] * ax[1]);
    return [c - h, c + h];
  }
  function clear(t, dx, dy, world) { return evalPose(t, world, t.pos.x + dx, t.pos.y + dy, t.yaw, 0, true, false) === 0; }

  // ---------------------------------------------------------------- tanks against players. Call after solve() and separateTanks()
  // Rules and the exact 4-axis test from research g3_tank_solver.md / g3_tmp/push.mjs (22 Dec 2026): ways out along the hull's axes and the world's, chains of men,
  // own running counted for a moment only, a man who stays pinned is set down beside the hull, the top is a fifth face, no man may end inside any hull.
  // Added here: tilted hulls, floors of another height, ways out at an angle (along the wall that blocks the straight one), the velocity we wrote ourselves.
  // Everything a man needs remembered is in `men` (Map id -> memo). Positions are worked out on copies; each man gets at most one position action, at the end.
  const WAYS = [0, 35, -35, 60, -60, 75, -75].map((a) => [Math.cos(a * D2R), Math.sin(a * D2R)]);
  const SPOTS = []; for (const f of [-130, -65, 0, 65, 130]) for (const l of [-1, 1]) SPOTS.push([f, l, 0]); for (const l of [-50, 0, 50]) SPOTS.push([-1, l, 1], [1, l, 1]);
  /** overlap of the hull's plan (grown by skin) with a man's box whose feet are at hull coordinates (qx, qy); yaw only. null, or the four ways out by depth */
  function sat(H, c, s, qx, qy, half, skin, list) {
    const m = (H.x0 + H.x1) / 2, L = (H.x1 - H.x0) / 2 + skin, Q = H.y + skin, f = qx - m, l = qy, ac = Math.abs(c), as = Math.abs(s), e = half * (ac + as);
    const d0 = L + e - Math.abs(f), d1 = Q + e - Math.abs(l); if (d0 <= 0 || d1 <= 0) return null;
    const dx = f * c - l * s, dy = f * s + l * c, d2 = L * ac + Q * as + half - Math.abs(dx), d3 = L * as + Q * ac + half - Math.abs(dy); if (d2 <= 0 || d3 <= 0) return null;
    if (!list) return [];                                                        // yes, and the ways out were not asked for
    const sf = f < 0 ? -1 : 1, sl = l < 0 ? -1 : 1;
    return [{ x: c * sf, y: s * sf, d: d0 }, { x: -s * sl, y: c * sl, d: d1 }, { x: dx < 0 ? -1 : 1, y: 0, d: d2 }, { x: 0, y: dy < 0 ? -1 : 1, d: d3 }].sort((a, b) => a.d - b.d);
  }
  const headOf = (yaw) => ({ c: Math.cos(yaw * D2R), s: Math.sin(yaw * D2R) });
  /** is the man at (x, y, z) inside this hull? prev = at its pose before the tick */
  function inHull(t, x, y, z, skin, prev) {
    const P = t.cfg.push, H = t.cfg.hull, o = t.out, q0 = prev ? o.prev : null, B = prev ? basis({ pitch: num(q0.pitch, t.pitch), yaw: q0.yaw, roll: num(q0.roll, t.roll) }) : o.pose.basis, pos = prev ? q0.pos : o.pose.pos;
    const q = toLocal(pos, B, v3(x, y, z)); if (q.z >= H.z1 - 6 || q.z + P.tall <= H.z0) return false;
    const h = headOf(prev ? q0.yaw : t.yaw); return !!sat(H, h.c, h.s, q.x, q.y, P.half, skin);
  }
  function pushAll(tanks, players, dt, now, probe, men) {
    const acts = [], near = [];
    for (const t of tanks) { t.hot = false; }
    for (const p of players) {
      if (!tanks.some((t) => { const R = t.cfg.push.range, dx = p.x - t.out.pose.pos.x, dy = p.y - t.out.pose.pos.y; return dx * dx + dy * dy <= R * R && Math.abs(p.z - t.pos.z) <= 260; })) { men.delete(p.id); continue; }
      let m = men.get(p.id);
      if (!m || Math.hypot(p.x - m.x, p.y - m.y, p.z - m.z) > 120) men.set(p.id, m = { x: p.x, y: p.y, z: p.z, free: null, run: 0, pin: 0, stuck: 0, hurt: -1e9, wx: 0, wy: 0, wt: -1e9, deck: '' });
      const mine = now - m.wt < 0.3;                                   // what he runs by himself: his velocity less what we gave him
      near.push({ p, m, id: p.id, team: p.team, x: p.x, y: p.y, z: p.z, vx: num(p.vx), vy: num(p.vy), vz: num(p.vz), ox: num(p.vx) - (mine ? m.wx : 0), oy: num(p.vy) - (mine ? m.wy : 0), alive: true, kind: '', pinned: false, touched: false });
    }
    if (!near.length) return acts;
    const PB = tanks[0].cfg.push, half = PB.half, gap = 2 * half;
    const meet = (a, b) => a.alive && b.alive && Math.abs(a.x - b.x) < gap - 0.01 && Math.abs(a.y - b.y) < gap - 0.01 && Math.abs(a.z - b.z) < PB.tall;
    /** the height he would stand at on (x, y), or null: no floor within reach, no room, or another tank is there */
    const stand = (a, x, y, self) => {
      let z = a.z;
      if (probe && probe.floor) { const fl = probe.floor(x, y, a.z); if (!(fl >= a.z - PB.dropMax) || fl > a.z + 24) return null; z = a.z - fl > 4 ? a.z : fl; }
      if (probe && probe.fits && !probe.fits(a.id, x, y, z)) return null;
      for (const t of tanks) if (t !== self && t.pushOn && inHull(t, x, y, z, 0)) return null;
      return z;
    };
    const undoTo = (u, n) => { while (u.length > n) { const q = u.pop(); q[0].x = q[1]; q[0].y = q[2]; q[0].z = q[3]; q[0].kind = q[4]; } };
    /** set him down at (x, y) and push on whoever stands there; false and nothing changed when that chain ends at a wall */
    const place = (a, x, y, self, depth, undo) => {
      const z = stand(a, x, y, self), n0 = undo.length; if (z === null) return false;
      undo.push([a, a.x, a.y, a.z, a.kind]); a.x = x; a.y = y; a.z = z; a.kind = 'push';
      for (const b of near) {
        if (b === a || !meet(a, b) || undo.some((u) => u[0] === b)) continue;
        if (depth <= 0) { undoTo(undo, n0); return false; }
        const sx = b.x >= a.x ? 1 : -1, sy = b.y >= a.y ? 1 : -1, wx = [sx * (gap - Math.abs(b.x - a.x) + 0.05), 0], wy = [0, sy * (gap - Math.abs(b.y - a.y) + 0.05)];
        let ok = false;
        for (const w of Math.abs(wx[0]) < Math.abs(wy[1]) ? [wx, wy] : [wy, wx]) if (Math.abs(w[0] + w[1]) <= gap + 0.1 && place(b, b.x + w[0], b.y + w[1], self, depth - 1, undo)) { ok = true; break; }
        if (!ok) { undoTo(undo, n0); return false; }
      }
      return true;
    };

    const handled = (t) => {
      const c = t.cfg, P = c.push, H = c.hull, E = [], start = near.map((a) => [a.x, a.y, a.z, a.alive, a.kind, a.vx, a.vy, a.vz]);
      let o = t.out, B = o.pose.basis, pos = o.pose.pos, prevB = null, stop = '', prevT = basis({ pitch: num(o.prev.pitch, t.pitch), yaw: o.prev.yaw, roll: num(o.prev.roll, t.roll) });
      const { c: cy, s: sy } = headOf(t.yaw), wr = t.w * D2R, vF = o.vel.x * cy + o.vel.y * sy, vL = -o.vel.x * sy + o.vel.y * cy;
      const soft = (a) => a.team === t.team || t.noCrush;
      const local = (a) => toLocal(pos, B, a);
      const hurtOnce = new Set();
      /** he is before the end that comes at him: give him speed to the nearer side. Speed only, so the ENGINE moves him and its own sweep stops him at walls and men.
       * A side where he gets nowhere for glideStall ticks is given up for the other one; both blocked = he is simply pushed on (and run over when a wall is behind him) */
      const glide = (a, q, hs) => {
        if (!P.glide || !t.pushOn || hs <= P.creep || !a.alive) return;
        const m = a.m, e = P.half * (Math.abs(cy) + Math.abs(sy)), dir = vF < 0 ? -1 : 1, ahead = dir > 0 ? q.x - H.x1 : H.x0 - q.x, room = H.y + e + P.skin + 0.5;
        if (ahead < -24 || ahead > e + P.skin + hs * dt * P.glideLead || Math.abs(q.y) >= room || q.z >= H.z1 - 6 || q.z + P.tall <= H.z0) return;
        if (now - num(m.gAt, -1e9) > 0.3) { m.gSide = Math.abs(q.y) > 3 ? Math.sign(q.y) : Math.sign(-a.ox * sy + a.oy * cy) || 1; m.gLost = 0; m.gFlip = 0; m.gY = undefined; }
        const v = Math.min(P.glideMax, hs + P.glide);
        if (m.gAt !== now && m.gY !== undefined) {
          m.gLost = m.gSide * (q.y - m.gY) < 0.2 * num(m.gV) * dt ? m.gLost + 1 : 0;
          if (m.gLost >= P.glideStall) { m.gLost = 0; m.gFlip++; m.gSide = -m.gSide; }
        }
        m.gAt = now; m.gY = q.y; if (m.gFlip > 1) { m.gV = 0; return; }
        const want = Math.min(v, (room - m.gSide * q.y) / dt), has = m.gSide * (-a.vx * sy + a.vy * cy); m.gV = want;
        if (has < want) { const k = m.gSide * (want - has); a.vx -= sy * k; a.vy += cy * k; }
        const g = a.gave || [0, 0]; a.gave = [g[0] - sy * m.gSide * want, g[1] + cy * m.gSide * want]; a.glided = true;
      };
      const men0 = near.map((a) => ({ a, q: local(a) })).filter((k) => Math.hypot(k.q.x, k.q.y) < P.range + 40);
      for (let rep = 0; rep < 4 && !stop; rep++) {
        let any = false; const order = [];
        for (const { a } of men0) {
          if (!a.alive) continue; const q = local(a); if (q.z >= H.z1 + 3 || q.z + P.tall <= H.z0) continue;
          const ways = sat(H, cy, sy, q.x, q.y, P.half, P.skin, true); if (ways) order.push({ a, q, ways }); else if (rep === 0 && a.kind === '') glide(a, q, vF < 0 ? -vF : vF);
        }
        order.sort((a, b) => b.ways[0].d - a.ways[0].d);              // the deepest first
        for (const k of order) {
          const a = k.a, q = local(a), ways = rep || a.kind === 'push' ? sat(H, cy, sy, q.x, q.y, P.half, P.skin, true) : k.ways; if (!ways || q.z >= H.z1 + 3) continue;
          const hull = v3(vF - wr * q.y, vL + wr * q.x, 0), hx = hull.x * cy - hull.y * sy, hy = hull.x * sy + hull.y * cy;      // the hull's own speed where he is
          // the top is a fifth face: he stood over it before this tick, or it is the shortest way out for a man who comes down on it
          const up = H.z1 - q.z, before = toLocal(o.prev.pos, prevT, a), ed = P.half * 0.6;
          const over = q.x > H.x0 - ed && q.x < H.x1 + ed && Math.abs(q.y) < H.y + ed;
          if (over && (q.z >= H.z1 - 6 || a.m.deck === t.id && up < 40 || before.z >= H.z1 - 6 || (a.vz < 0 || a.m.vz < -30) && up < 24 && up < ways[0].d + 14)) {
            if (rep === 0) { t.contacts.push({ kind: 'deck', lx: q.x, ly: q.y, x: a.p.x, y: a.p.y, z: a.p.z, other: a.id }); }
            if (!t.pushOn || a.kind === 'carry' || a.kind === 'slide') continue;
            const flat2 = Math.hypot(hull.x, hull.y); let g;
            if (flat2 > P.deckV) { g = toWorld(pos, B, v3(q.x, q.y, H.z1 + 0.05)); a.kind = 'slide'; const s = q.y >= 0 ? 90 : -90; a.vx = hx - sy * s; a.vy = hy + cy * s; }
            else { const was = v3(before.x, before.y, H.z1 + 0.05); g = toWorld(pos, B, was); a.kind = 'carry'; }
            const room = !probe || !probe.fits || probe.fits(a.id, g.x, g.y, g.z);
            if (room) { a.x = g.x; a.y = g.y; }
            a.z = g.z; a.vz = Math.max(0, a.vz); a.on = t.id; continue;
          }
          if (q.z >= H.z1 - 6) continue;                               // beside the deck's edge, above it
          if (rep === 0) { t.contacts.push({ kind: 'player', lx: clamp(q.x, H.x0, H.x1), ly: clamp(q.y, -H.y, H.y), x: a.p.x, y: a.p.y, z: a.p.z, other: a.id }); a.touched = true; }
          if (a.kind === 'carry' || a.kind === 'slide') a.kind = '';
          any = true;
          // how fast the face comes at him. Running away helps for the first runFor seconds only, and running at the hull is never held against him
          const n = ways.reduce((b, w) => w.d <= ways[0].d + 12 && w.x * hx + w.y * hy > b.x * hx + b.y * hy + 1 ? w : b, ways[0]), hs = n.x * hx + n.y * hy;
          if (!hurtOnce.has(a.id)) {
            hurtOnce.add(a.id); a.m.run = hs >= P.crushFrom ? a.m.run + dt : Math.max(0, a.m.run - dt); a.m.seen = now;
            const cs = a.m.run > P.runFor ? hs : hs - Math.max(0, n.x * a.ox + n.y * a.oy);
            if (!soft(a) && cs >= P.lethalAt) { a.alive = false; E.push({ id: a.id, kind: 'crush', why: 'run', damage: 1000, speed: cs }); continue; }
            if (!soft(a) && cs >= P.crushFrom && now - a.m.hurt >= P.cooldown) { a.m.hurt = now; E.push({ id: a.id, kind: 'hurt', damage: Math.round(clamp(P.dmgMin + (100 - P.dmgMin) * (cs - P.crushFrom) / Math.max(1, P.lethalAt - P.crushFrom), P.dmgMin, 100)), speed: cs }); }
          }
          if (!t.pushOn) continue;
          // pushed ahead of the hull for a while (nobody at the keys, or no room to step aside): set down beside it, the tank goes on
          if (rep === 0) a.m.shove = !P.glide && hs > P.creep ? num(a.m.shove) + dt : 0;
          if (a.m.shove > P.shoveFor) { a.m.shove = 0; const g = beside(t, a, true); if (g) { Object.assign(a, g); a.kind = 'push'; a.vx = a.vy = 0; a.gave = [0, 0]; a.eject = true; continue; } }
          let done = false; const fast = 8 + Math.max(0, hs) * dt;
          if (n !== ways[0]) { ways.splice(ways.indexOf(n), 1); ways.unshift(n); }
          for (let r = 0; r < WAYS.length && !done; r++) for (const w of ways) {
            if (w.d > P.squeeze + fast && w !== ways[0]) continue;
            const k0 = WAYS[r], dx = w.x * k0[0] - w.y * k0[1], dy = w.x * k0[1] + w.y * k0[0], u = []; let far = (w.d + 0.02) / k0[0]; if (r && far > P.squeeze + 12) continue;
            for (let i = 0; i < 3 && !done; i++) {                     // again when a tilted hull or a floor of another height brings him back in
              if (!place(a, a.x + dx * far, a.y + dy * far, t, P.chain, u)) break;
              const q2 = local(a), left = q2.z >= H.z1 - 6 || q2.z + P.tall <= H.z0 ? null : sat(H, cy, sy, q2.x, q2.y, P.half, P.skin - 0.05, true);
              if (!left) { done = true; const vn = a.vx * w.x + a.vy * w.y, hn = Math.max(0, hx * w.x + hy * w.y) + 20; if (vn < hn) { a.vx += w.x * (hn - vn); a.vy += w.y * (hn - vn); } a.gave = [w.x * hn, w.y * hn]; break; }
              undoTo(u, 0); const more = left.find((z) => z.x * w.x + z.y * w.y > 0.99) || left[0]; far += (more.d + 0.3) / k0[0]; if (far > (P.squeeze + fast) * 2 + w.d) break;
            }
            if (done) break; undoTo(u, 0);
          }
          if (done) { if (rep === 0) glide(a, q, hs); continue; }
          // nowhere to go
          a.pinned = true; a.m.stuck += dt;
          const sp = Math.max(Math.abs(hs), Math.hypot(hull.x, hull.y));
          if (!soft(a) && sp > P.creep) {
            if (a.m.stuck < P.pinFor) { stop = 'hold'; break; }
            a.alive = false; E.push({ id: a.id, kind: 'crush', why: 'pin', damage: 1000, speed: sp }); continue;
          }
          a.m.pin += dt * 1.25; stop = 'halt'; a.who = true; break;
        }
        if (!any) break;
      }
      if (!stop) { for (const e of E) acts.push(Object.assign(e, { tank: t.id })); return; }
      // the tank stays where it was; everybody who stood free of the old pose is back at his place, except a man pinned too long, who is set down beside the hull
      const who = near.find((a) => a.who); near.forEach((a, i) => { [a.x, a.y, a.z, a.alive, a.kind, a.vx, a.vy, a.vz] = start[i]; a.who = a.glided = false; a.gave = undefined; });
      for (const { a } of men0) if (a.alive) glide(a, local(a), Math.max(80, Math.abs(vF)));      // the hull stands: he still gets out at a brisk walk
      haltTank(t, stop === 'hold'); acts.push({ id: who ? who.id : undefined, tank: t.id, kind: stop }); t.hot = true;
      if (who && who.m.pin > P.ejectAfter) { const g = beside(t, who); if (g) { Object.assign(who, g); who.kind = 'push'; who.vx = who.vy = who.vz = 0; who.gave = [0, 0]; who.m.pin = who.m.stuck = 0; who.eject = true; } }
      for (const a of near) if (a.alive && a !== (who && who.eject ? who : null) && t.pushOn && inHull(t, a.x, a.y, a.z, P.skin * 0.5)) back(a);
    };
    const back = (a) => { const g = a.m.free; if (!g || Math.hypot(g.x - a.x, g.y - a.y) > 60) return; a.x = g.x; a.y = g.y; if (g.z > a.z) a.z = g.z; a.kind = 'push'; a.vx = a.vy = 0; a.vz = Math.max(0, a.vz); a.gave = [0, 0]; };
    const beside = (t, a, back) => {                                       // the nearest of 16 spots round the hull that is free and in sight of the hull's middle
      const H = t.cfg.hull, pos = t.out.pose.pos, B = t.out.pose.basis; let best = null, bd = 1e9;
      for (const [f, l, end] of SPOTS) {
        if (back && f * (t.v < 0 ? -1 : 1) > 70 - (end ? 70 : 0)) continue;       // not in front again
        const g = toWorld(pos, B, end ? v3(f > 0 ? H.x1 + 36 : H.x0 - 36, l, 0) : v3(f, l * (H.y + 34), 0)), d = Math.hypot(g.x - a.x, g.y - a.y); if (d >= bd) continue;
        if (near.some((b) => b !== a && b.alive && Math.abs(b.x - g.x) < gap + 1 && Math.abs(b.y - g.y) < gap + 1)) continue;
        const z = stand(a, g.x, g.y, null); if (z === null || Math.abs(z - a.z) > 60) continue;
        if (probe && probe.line && !probe.line(pos.x, pos.y, pos.z + 60, g.x, g.y, z + 50)) continue;
        bd = d; best = { x: g.x, y: g.y, z };
      }
      return best;
    };

    for (const t of tanks) handled(t);
    // Together: nobody may be inside any hull. Who still is sends the hulls round him back to where they were, and himself to his last free place
    for (let pass = 0; pass < 2; pass++) {
      let bad = false;
      for (const a of near) {
        if (!a.alive) continue; const T2 = tanks.filter((t) => t.pushOn && inHull(t, a.x, a.y, a.z, 0)); if (!T2.length) continue;
        bad = true;
        for (const t of tanks) if (!t.hot && Math.hypot(a.x - t.pos.x, a.y - t.pos.y) < t.cfg.push.range) { haltTank(t); t.hot = true; acts.push({ id: a.id, tank: t.id, kind: 'halt', why: 'both' }); }
        back(a);
      }
      if (!bad) break;
    }
    for (const a of near) {
      const m = a.m;
      if (!a.pinned) { m.pin = Math.max(0, m.pin - dt * 0.25); m.stuck = 0; }
      if (now - num(m.seen, -1e9) > 0.5) m.run = m.shove = 0;
      m.vz = a.vz;
      if (!a.alive) { m.deck = ''; continue; }
      m.deck = a.kind === 'carry' || a.kind === 'slide' ? a.on : '';
      if (a.glided && !a.kind) a.kind = 'push';
      if (a.kind) {
        if (a.glided || Math.hypot(a.x - a.p.x, a.y - a.p.y, a.z - a.p.z) > 0.01 || a.kind === 'slide' || a.vz !== num(a.p.vz)) acts.push({ id: a.id, kind: a.kind, pos: v3(a.x, a.y, a.z), vel: v3(a.vx, a.vy, a.vz), eject: a.eject, tank: a.on });
        if (a.gave) { m.wx = a.gave[0]; m.wy = a.gave[1]; m.wt = now; }
      }
      m.x = a.x; m.y = a.y; m.z = a.z;
      if (!tanks.some((t) => inHull(t, a.x, a.y, a.z, 0))) m.free = v3(a.x, a.y, a.z);
    }
    return acts;
  }
  const pushPlayers = (t, players, dt, now, probe) => pushAll([t], players, dt, now, probe, t.men);

  // ---------------------------------------------------------------- shots against the hull and turret boxes
  const MULT = { front: 0.5, left: 1, right: 1, rear: 1.6, top: 1.4, belly: 1 };
  function slab(pos, B, bx, p0, p1, r) {
    const a = toLocal(pos, B, p0), b = toLocal(pos, B, p1);
    const lo = [bx.x0 - r, -bx.y - r, bx.z0 - r], hi = [bx.x1 + r, bx.y + r, bx.z1 + r], s = [a.x, a.y, a.z], d = [b.x - a.x, b.y - a.y, b.z - a.z];
    let t0 = 0, t1 = 1, ax = -1, sg = 0, inside = true;
    for (let k = 0; k < 3; k++) {
      if (s[k] < lo[k] || s[k] > hi[k]) inside = false;
      if (Math.abs(d[k]) < 1e-9) { if (s[k] < lo[k] || s[k] > hi[k]) return null; continue; }
      let n = (lo[k] - s[k]) / d[k], f = (hi[k] - s[k]) / d[k], g = -1;
      if (n > f) { const x = n; n = f; f = x; g = 1; }
      if (n > t0) { t0 = n; ax = k; sg = g; }
      if (f < t1) t1 = f;
      if (t0 > t1) return null;
    }
    if (inside) {                                                      // began inside: the nearest face
      let m = Infinity; t0 = 0;
      for (let k = 0; k < 3; k++) { if (s[k] - lo[k] < m) { m = s[k] - lo[k]; ax = k; sg = -1; } if (hi[k] - s[k] < m) { m = hi[k] - s[k]; ax = k; sg = 1; } }
    }
    if (ax < 0) return null;
    return { t: t0, face: ax === 0 ? (sg > 0 ? 'front' : 'rear') : ax === 1 ? (sg > 0 ? 'left' : 'right') : sg > 0 ? 'top' : 'belly', normal: dirWorld(B, ax === 0 ? sg : 0, ax === 1 ? sg : 0, ax === 2 ? sg : 0) };
  }
  function hitTank(t, p0, p1, r) {
    r = num(r);
    const o = t.out, c = t.cfg;
    const h = slab(o.pose.pos, o.pose.basis, c.hull, p0, p1, r);
    const b = spin(o.pose.basis, t.tyaw, 0), q = slab(o.turret.pos, b, c.turret, p0, p1, r);
    const w = h && (!q || h.t <= q.t) ? h : q;
    if (!w) return null;
    return { t: w.t, part: w === h ? 'hull' : 'turret', face: w.face, point: v3(p0.x + (p1.x - p0.x) * w.t, p0.y + (p1.y - p0.y) * w.t, p0.z + (p1.z - p0.z) * w.t), normal: w.normal, mult: MULT[w.face] };
  }
  function hitTanks(tanks, p0, p1, r, ignoreId) {
    let best = null;
    for (const t of tanks) {
      if (t.id === ignoreId) continue;
      const h = hitTank(t, p0, p1, r);
      if (h && (!best || h.t < best.t)) { best = h; best.id = t.id; }
    }
    return best;
  }

  // ---------------------------------------------------------------- ways out
  function exitSpots(t) {
    const H = t.cfg.hull, P = t.pos, B = basis(t), m = (x, y, z) => toWorld(P, B, v3(x, y, z));
    return [
      { name: 'left', pos: m(0, H.y + 34, 0) }, { name: 'right', pos: m(0, -H.y - 34, 0) },
      { name: 'left_rear', pos: m(H.x0 + 40, H.y + 34, 0) }, { name: 'right_rear', pos: m(H.x0 + 40, -H.y - 34, 0) },
      { name: 'rear', pos: m(H.x0 - 34, 0, 0) }, { name: 'front', pos: m(H.x1 + 34, 0, 0) }, { name: 'deck', pos: m(H.x0 + 45, 0, H.z1 + 2) },
    ];
  }
  function findExit(t, fits, world) {
    for (const s of exitSpots(t)) {
      const p = s.pos;
      if (s.name !== 'deck' && world) {
        const g = world.ground(p.x, p.y, p.z);
        if (!(g >= p.z - 80 && g <= p.z + 40)) continue;
        p.z = g + 1;
        if (sweep(world, t.pos.x, t.pos.y, t.pos.z + 60, p.x, p.y, p.z + 60) < 1) continue;
      }
      if (!fits || fits(p.x, p.y, p.z)) return s;
    }
    return null;
  }

  // ---------------------------------------------------------------- worlds
  // g.h = height per cell, g.c = clearance per cell. With g.d and g.t (version 2) walls are exact: d = signed distance to the nearest wall face at the cell CORNERS
  // in quarter units (negative inside, clipped), read bilinearly, so a wall at any angle is a straight line; t = the top of that wall per cell (-999 = none near).
  // Without them a wall is a staircase of cells: good for walls along x and y only.
  function makeGridWorld(g) {
    const n = g.nx * g.ny, h = new Float32Array(n), cl = new Uint8Array(n), cs = g.cell, W = g.nx + 1, fine = !!(g.d && g.t), D = fine ? new Float32Array(W * (g.ny + 1)) : null, top = fine ? new Float32Array(n) : null;
    const stats = { ground: 0, blocked: 0, sweep: 0, traces: 0, hits: 0, steps: 0 };
    const fill = (src, dst) => { let k = 0; for (let i = 0; i + 1 < src.length; i += 2) { const e = Math.min(dst.length, k + src[i + 1]); while (k < e) dst[k++] = src[i]; } return k; };
    if (fill(g.h, h) !== n || (g.c && fill(g.c, cl) !== n) || (fine && (fill(g.d, D) !== D.length || fill(g.t, top) !== n))) throw new Error('grid: wrong length');
    const soft = new Uint8Array(n);                                    // cells whose height is the wall's own: the distance speaks for them
    if (fine) { for (let i = 0; i < D.length; i++) D[i] /= 4; for (let k = 0; k < n; k++) { const q = k + Math.floor(k / g.nx); if (top[k] > -900 && Math.abs(h[k] - top[k]) < 1 && D[q] + D[q + 1] + D[q + W] + D[q + W + 1] < 24) soft[k] = 1; } }
    const cell = (x, y) => { const i = Math.floor((x - g.x0) / cs), j = Math.floor((y - g.y0) / cs); return i < 0 || j < 0 || i >= g.nx || j >= g.ny ? -1 : j * g.nx + i; };
    const FAR = 200;
    // how far (x, y) is from something higher than z, as far as a step may go; negative = inside
    const near = (x, y, z) => {
      const u = (x - g.x0) / cs, v = (y - g.y0) / cs, i = Math.floor(u), j = Math.floor(v);
      if (i < 0 || j < 0 || i >= g.nx || j >= g.ny) return -FAR;
      const k = j * g.nx + i, free = cl[k] * 8;
      if (h[k] > z && !soft[k]) return -1;
      if (free >= 48 || !fine || !(top[k] > z)) return Math.max(free, 8);
      const q = j * W + i, fu = u - i, fv = v - j;
      return Math.min(Math.max(free, 8), (D[q] * (1 - fu) + D[q + 1] * fu) * (1 - fv) + (D[q + W] * (1 - fu) + D[q + W + 1] * fu) * fv);
    };
    return {
      name: 'grid', stats, fine,
      ground(x, y, zRef) {
        stats.ground++;
        const k = cell(x, y);
        if (k < 0) return NaN;
        let z = h[k];
        const u = (x - g.x0) / cs - 0.5, v = (y - g.y0) / cs - 0.5, i = Math.floor(u), j = Math.floor(v);
        if (i >= 0 && j >= 0 && i + 1 < g.nx && j + 1 < g.ny) {
          const q = j * g.nx + i, a = h[q], b = h[q + 1], c = h[q + g.nx], d = h[q + g.nx + 1];
          if (Math.max(a, b, c, d) - Math.min(a, b, c, d) <= 20) { const fu = u - i, fv = v - j; z = (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv; }
        }
        return z < zRef - 128 ? NaN : z;
      },
      blocked(x, y, z) { stats.blocked++; return near(x, y, z) < 0; },
      // marches by the distance itself, never less than 4 u, then halves the last step down to 0.1 u
      sweep(ax, ay, az, bx, by, bz, r) {
        stats.sweep++; r = r || 0;
        const L = Math.hypot(bx - ax, by - ay), at = (s) => { const f = L > 0 ? s / L : 0; stats.steps++; return near(ax + (bx - ax) * f, ay + (by - ay) * f, az + (bz - az) * f) - (fine ? r : 0); };
        let s = 0, was = 0;
        for (let guard = 0; guard < 600; guard++) {
          const d = at(s);
          if (d < 0) {
            stats.hits++; if (!s) return 0;
            for (let k = 0; k < 6; k++) { const m = (was + s) / 2; if (at(m) < 0) s = m; else was = m; }
            return Math.min(0.9999, was / L);
          }
          if (s >= L) return 1;
          was = s; s = Math.min(L, s + Math.max(4, d));
        }
        return 1;
      },
      clearance(x, y) { const k = cell(x, y); return k < 0 || !g.c ? 0 : cl[k] * 8; },
    };
  }
  function makeTraceWorld(io) {
    const cache = new Map(), stats = { ground: 0, blocked: 0, sweep: 0, traces: 0, hits: 0 };
    const tr = (ax, ay, az, bx, by, bz, r) => { stats.traces++; return io.trace(ax, ay, az, bx, by, bz, r || 0); };
    return {
      name: 'trace', stats,
      ground(x, y, zRef) {
        stats.ground++;
        const i = Math.floor(x / 8), j = Math.floor(y / 8), key = ((i + 32768) * 65536 + (j + 32768)) * 256 + (Math.floor((zRef + 64) / 128) + 128);
        const had = cache.get(key);
        if (had !== undefined) { stats.hits++; return had < zRef - 128 ? NaN : had; }
        const cx = i * 8 + 4, cy = j * 8 + 4;                          // the cell's centre, so the answer never depends on who asked first
        let r = tr(cx, cy, zRef + 128, cx, cy, zRef - 160), z, world = r.isWorld !== false;
        if (r.solidStart) { r = tr(cx, cy, zRef + 40, cx, cy, zRef - 160); world = world && r.isWorld !== false; }     // low ceiling: try again from below it
        if (r.solidStart) z = zRef + 129; else z = r.hit ? r.z : NaN;
        if (world) { if (cache.size > 40000) cache.clear(); cache.set(key, z); }
        return z < zRef - 128 ? NaN : z;
      },
      blocked(x, y, z) { stats.blocked++; const r = tr(x, y, z, x, y, z + 1); return !!(r.hit || r.solidStart); },
      sweep(ax, ay, az, bx, by, bz, rad) { stats.sweep++; const r = tr(ax, ay, az, bx, by, bz, rad); return r.solidStart ? 0 : r.hit ? clamp(r.fraction, 0, 0.9999) : 1; },
      clear() { cache.clear(); },
    };
  }

  // ---------------------------------------------------------------- autopilot: pure pursuit along the legs of a path
  function makePath(points) {
    return { pts: points.map((p) => Array.isArray(p) ? { x: p[0], y: p[1] } : { x: p.x, y: p.y }), i: 0, step: 1, from: null, pivot: false, done: false };
  }
  function autopilot(t, path, opt, dt) {
    const o = opt || {}, c = t.cfg, N = path.pts.length, arrive = num(o.arrive, 40), over = num(o.pivotOver, 12), top = num(o.speed, c.vmaxRoad);
    const idle = (done) => ({ throttle: 0, steer: 0, brake: true, slow: false, aimPoint: null, done });
    if (path.done || !N) return idle(true);
    if (!path.from) path.from = { x: t.pos.x, y: t.pos.y };
    let to, lx, ly, L, along;
    for (let guard = 0; guard <= N + 1; guard++) {
      to = path.pts[path.i]; lx = to.x - path.from.x; ly = to.y - path.from.y; L = Math.hypot(lx, ly);
      if (L > 1) { lx /= L; ly /= L; }
      along = L > 1 ? (t.pos.x - path.from.x) * lx + (t.pos.y - path.from.y) * ly : 0;
      if (Math.hypot(to.x - t.pos.x, to.y - t.pos.y) > arrive && !(L > 1 && along > L)) break;
      const last = path.i + path.step >= N || path.i + path.step < 0;
      if (last && o.loop !== 'shuttle' && o.loop !== 'ring') { path.done = true; return idle(true); }
      if (last && o.loop === 'shuttle') path.step = -path.step;
      path.from = { x: to.x, y: to.y };
      path.i = last && o.loop === 'ring' ? 0 : clamp(path.i + path.step, 0, N - 1);
    }
    const rest = Math.hypot(to.x - t.pos.x, to.y - t.pos.y);
    path.held = t.blocked && Math.abs(t.v) < 5 && Math.abs(t.w) < 5 ? (path.held || 0) + num(dt) : 0;
    if (path.held > 1 && rest < 200 && path.i + path.step >= N && o.loop !== 'shuttle' && o.loop !== 'ring') { path.done = true; path.short = rest; return idle(true); }     // the hull is longer than the room left
    const ahead = clamp(Math.abs(t.v) * 0.5, 70, 160);
    let gx = to.x - t.pos.x, gy = to.y - t.pos.y;
    if (L > 1 && rest > ahead) { const s = Math.min(L, along + ahead); gx = path.from.x + lx * s - t.pos.x; gy = path.from.y + ly * s - t.pos.y; }
    const err = wrap(Math.atan2(gy, gx) * R2D - t.yaw), R = c.pivotRate;
    if (path.pivot ? Math.abs(err) > 1.5 || Math.abs(t.w) > 6 : Math.abs(err) > over) path.pivot = true; else path.pivot = false;
    if (path.pivot) return { throttle: 0, steer: clamp(Math.sign(err) * Math.sqrt(1.2 * c.yawAccel * Math.abs(err)) / R, -1, 1), brake: Math.abs(t.v) > 1, slow: false, aimPoint: null, done: false };
    // slow down so that it can stop at a sharp corner, less for a shallow one
    const ni = path.i + path.step, q = path.pts[ni >= 0 && ni < N ? ni : o.loop === 'ring' ? 0 : -1];
    const bend = q ? Math.abs(wrap((Math.atan2(q.y - to.y, q.x - to.x) - Math.atan2(gy, gx)) * R2D)) : 180;
    const end = bend > over ? 25 : top, want = Math.min(top, Math.sqrt(end * end + c.brake * 1.1 * Math.max(0, rest - arrive * 0.5)));
    return { throttle: clamp(want / (c.vmaxRoad), 0.06, 1), steer: clamp(err / 8, -1, 1), brake: t.v > want + 25, slow: false, aimPoint: null, done: false };
  }

  return {
    DEFAULTS, makeConfig, makeTank, solve, driveModel, planeFit, aimTurret, applyRecoil, basis, anglesOf, toWorld, toLocal, turretPose, muzzle,
    separateTanks, pushPlayers, pushAll, inHull, PROFILES, setProfile, hitTank, hitTanks, exitSpots, findExit, makeGridWorld, makeTraceWorld, makePath, autopilot,
    resetTank, refresh, haltTank,                                      // beyond the contract: teleport, rebuild out, undo a tick ('halt')
  };
})();
