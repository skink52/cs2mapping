// ------------------------------------------------------------------ 37_bike_core: how a bike moves. No engine call, no global but the config handed in; test/test_bike.mjs runs it alone
// S = { x, y, z, yaw, pitch, lean, steer, v, w, dir: the way it goes, spin, vz, air, ... }. step() answers in S.hit (u/s straight into a wall), S.land (u/s down), S.wet, S.moved, S.stop (what stood in the way).
// env = { clear(x, y), height(x, y), surf(x, y), no(x, y): forbidden ground, boxes: [{ x, y, c, s, hl, hw } | { x, y, r }] }
const BC = (() => {
  const R = Math.PI / 180, wrap = (x) => ((x + 180) % 360 + 360) % 360 - 180, cl = (x, a, b) => (x < a ? a : x > b ? b : x);
  const SURF = ["FIELD", "STREET", "ROAD", "YARD", "FORD"], kind = (n) => SURF[n] || "FORD";      // 6 = deep water: said with S.wet
  function make(C, M, at) {
    const S = { C, M, x: 0, y: 0, z: 0, yaw: 0, pitch: 0, lean: 0, steer: 0, v: 0, w: 0, dir: 0, spin: 0, vz: 0, up: 0, og: 0, air: false, hit: 0, land: 0, wet: false, moved: true, stop: "", ox: 0, oy: 0, oz: 0 };
    return put(S, at);
  }
  function put(S, at) { S.x = S.ox = at.x; S.og = at.z; S.y = S.oy = at.y; S.z = S.oz = at.z; S.yaw = S.dir = wrap(at.yaw || 0); S.pitch = S.lean = S.steer = S.v = S.w = S.vz = S.up = S.hit = S.land = 0; S.air = S.wet = false; S.stop = ""; S.moved = true; return S; }
  // pushes a disc out of walls and boxes: { x, y, nx, ny, what } or null when it is free
  function out(C, x, y, z, env) {
    const r = C.BODY.R + C.SKIN, c = env.clear(x, y); let px = 0, py = 0, d = 0, what = "", vx = 0, vy = 0;
    if (c < r) { const e = 12; let gx = env.clear(x + e, y) - env.clear(x - e, y), gy = env.clear(x, y + e) - env.clear(x, y - e); const l = Math.hypot(gx, gy); if (l > 0.5) { px = gx / l; py = gy / l; } d = r - c; what = "wall"; }
    for (const b of env.boxes) {
      let nx, ny, g; const dx = x - b.x, dy = y - b.y;
      if (b.r) { const l = Math.hypot(dx, dy) || 1; g = r + b.r - l; nx = dx / l; ny = dy / l; }
      else {
        const u = dx * b.c + dy * b.s, w = dy * b.c - dx * b.s, ax = Math.abs(u) - b.hl, ay = Math.abs(w) - b.hw; let lu, lw;
        if (ax > 0 && ay > 0) { const l = Math.hypot(ax, ay); g = r - l; lu = Math.sign(u) * ax / l; lw = Math.sign(w) * ay / l; } else if (ax > ay) { g = r - ax; lu = Math.sign(u) || 1; lw = 0; } else { g = r - ay; lu = 0; lw = Math.sign(w) || 1; }
        nx = lu * b.c - lw * b.s; ny = lu * b.s + lw * b.c;
      }
      if (g > d) { d = g; px = nx; py = ny; what = b.id || "box"; vx = b.vx || 0; vy = b.vy || 0; }
    }
    return d > 0 ? { nx: px, ny: py, d, what, away: Math.min(0, vx * px + vy * py) } : null;      // away: how fast it runs from the bike, <= 0
  }
  function room(S, x, y, z, yaw, env) { const C = S.C, c = Math.cos(yaw * R) * C.BODY.L, s = Math.sin(yaw * R) * C.BODY.L; return !out(C, x + c, y + s, z, env) && !out(C, x - c, y - s, z, env); }
  // i = { fwd -1..1, turn -1..1 (+ = left), slow }; alone = nobody drives
  function step(S, i, dt, env) {
    const C = S.C, wb = S.M.wheelbase / 2; S.ox = S.x; S.oy = S.y; S.oz = S.z; S.hit = 0; S.land = 0; S.stop = ""; S.moved = false;
    if (!S.v && !i.fwd && !S.air && Math.abs(S.lean) < 0.05 && Math.abs(S.steer) < 0.05 && !env.boxes.length) { S.w = 0; S.lean = S.steer = 0; return S; }
    const sf = env.surf(S.x, S.y), k = kind(sf), grip = C.GRIP[k], D = C.DRIVE;
    const hill = -Math.sin(S.pitch * R);                                              // > 0 when the nose points uphill
    let top = C.TOP[k] * (hill < 0 ? 1 - hill * D.DOWN : 1); if (i.slow) top *= 0.5;
    if (!S.air) {
      const want = i.fwd > 0 ? top * i.fwd : i.fwd < 0 ? -C.REV : 0;
      let a; if (!i.fwd) a = D.ROLL; else if (S.v > 0 && i.fwd < 0) a = D.BRAKE * grip; else if (S.v > want) a = D.OVER; else a = D.ACC * (1 - 0.55 * cl(S.v / top, 0, 1));
      const was = S.v; S.v += cl(want - S.v, -a * dt, a * dt); if (was || i.fwd) { S.v -= D.HILL * hill * dt; if (!i.fwd && S.v * was <= 0) S.v = 0; }      // a hill pulls; who lets go stands, he does not roll back
      // only a rolling wheel turns it: as tight as R when slow, as wide as the grip says when fast
      const sp = Math.abs(S.v), sl = i.fwd < 0 && i.turn && S.v > C.SLIDE[0], most = Math.min(C.TURN.RATE, sp / C.TURN.R / R, sp > 1 ? C.TURN.SIDE * grip * (sl ? C.SLIDE[2] : 1) / sp / R : 0); S.slide = !!sl; const to = i.turn * most * (S.v < 0 ? -1 : 1), sw = C.TURN.SWING * dt;
      S.w += cl(to - S.w, -sw, sw); S.w = cl(S.w, -most, most);
    }
    S.yaw = wrap(S.yaw + S.w * dt); S.dir = wrap(S.dir + wrap(S.yaw - S.dir) * (S.air ? 0 : 1 - Math.exp(-C.SLIP * grip * (S.slide ? C.SLIDE[1] : 1) * dt))); if (Math.abs(S.v) < 40) S.dir = S.yaw;
    const lean = cl(Math.atan(S.v * S.w * R / C.LEAN.G) / R, -C.LEAN.MAX, C.LEAN.MAX), q = 1 - Math.exp(-C.LEAN.RATE * dt); S.lean += (lean - S.lean) * q;
    S.steer += (cl(i.turn * (30 - 24 * cl(Math.abs(S.v) / 300, 0, 1)), -30, 30) - S.steer) * Math.min(1, dt * 10); if (Math.abs(S.steer) < 0.04) S.steer = 0; if (Math.abs(S.lean) < 0.04) S.lean = 0;
    let c = Math.cos(S.dir * R), s = Math.sin(S.dir * R), x = S.x + c * S.v * dt, y = S.y + s * S.v * dt;
    // the ground ahead of the wheel that leads: a step, a slope, stairs, forbidden ground
    if (S.v) {
      const g = S.v < 0 ? -1 : 1, hx = x + c * g * wb, hy = y + s * g * wb, h0 = env.height(hx, hy), rise = Math.max(env.height(hx + c * g * 16, hy + s * g * 16) - h0, env.height(hx + c * g * 8, hy + s * g * 8) - env.height(hx - c * g * 8, hy - s * g * 8)), far = env.height(hx + c * g * 48, hy + s * g * 48) - h0, f = env.surf(hx, hy);
      if (!S.air && (rise > C.STEP.MAX || far > 48 * C.STEP.SLOPE + 1)) S.stop = "step"; else if (f === 5 || h0 !== h0) S.stop = "edge"; else if (env.no && env.no(hx, hy)) S.stop = "base";
      if (S.stop) { S.hit = S.stop === "step" ? Math.abs(S.v) : 0; S.v = 0; S.w = 0; x = S.x; y = S.y; } else if (!S.air && rise > C.STEP.KERB && rise - far / 3 > C.STEP.KERB * 0.6) S.v *= 1 - (1 - C.STEP.SLOW) * Math.min(1, dt * 8);
    }
    // walls, wrecks, hulls: two rounds over two discs
    let bad = false; const X = Math.cos(S.yaw * R), Y = Math.sin(S.yaw * R);
    for (let n = 0; n < 3; n++) {
      bad = false; for (const e of [1, -1]) {
        const o = out(C, x + X * C.BODY.L * e, y + Y * C.BODY.L * e, S.z, env); if (!o) continue; bad = true; x += o.nx * o.d; y += o.ny * o.d; S.stop = o.what;
        const into = -(o.nx * c + o.ny * s) * Math.sign(S.v || 1); if (into > 0 && S.v) { S.hit = Math.max(S.hit, Math.abs(S.v) * into + o.away); S.v *= into > 0.8 ? 0 : 1 - into * 0.6; const t = o.nx * -s + o.ny * c; if (into <= 0.8) S.yaw = wrap(S.yaw + Math.sign(t || 1) * Math.sign(S.v || 1) * Math.min(1.5, into * 3)); c = Math.cos(S.dir * R); s = Math.sin(S.dir * R); }
      }
      if (!bad) break;
    }
    S.deep = false; if (bad && (env.clear(x + X * C.BODY.L, y + Y * C.BODY.L) < C.BODY.R - 4 || env.clear(x - X * C.BODY.L, y - Y * C.BODY.L) < C.BODY.R - 4 || env.boxes.length)) { S.deep = !room(S, S.x, S.y, S.z, S.yaw, env); if (!S.deep || env.clear(x, y) < C.BODY.R) { x = S.x; y = S.y; S.v = 0; } }
    S.x = x; S.y = y; S.wet = env.surf(x, y) === 6;
    // the ground under both wheels; it falls when that goes away
    const a = env.height(x + X * wb, y + Y * wb), b = env.height(x - X * wb, y - Y * wb), g = Number.isFinite(a + b) ? (a + b) / 2 : S.z;
    // a crest at speed: the ground falls away faster than the bike does, so it flies on with the climb it had
    if (!S.air && (S.z > g + 6 || (S.up > C.JUMP.UP && Math.abs(S.v) > C.JUMP.V && S.z + (S.up - 800 * dt) * dt > g + 0.5))) { S.air = true; S.vz = S.up; }
    const fall = Math.max(-Math.abs(S.v) * C.STEP.SLOPE, Math.min(0, (g - S.og) / dt)); S.og = g;                      // a landing on ground that falls away as well is a soft one
    if (S.air) { S.vz -= 800 * dt; S.z += S.vz * dt; S.pitch += (cl(-Math.atan2(S.vz, Math.abs(S.v) + 1) / R, -25, 25) - S.pitch) * Math.min(1, 1.5 * dt); if (S.z <= g) { S.land = Math.max(0, fall - S.vz); S.z = g; S.vz = 0; S.up = 0; S.air = false; } } else { S.z += (g - S.z) * (g - S.z > 20 ? 1 : 1 - Math.exp(-30 * dt)); if (Math.abs(g - S.z) < 0.02) S.z = g; S.vz = 0; S.up += ((S.z - S.oz) / dt - S.up) * 0.35; }
    if (!S.air) { const p = Number.isFinite(a + b) ? -Math.atan2(a - b, wb * 2) / R : 0; S.pitch += (cl(p, -40, 40) - S.pitch) * (1 - Math.exp(-20 * dt)); if (Math.abs(p - S.pitch) < 0.02) S.pitch = p; }
    const run = (S.x - S.ox) * X + (S.y - S.oy) * Y; S.spin = wrap(S.spin + run / S.M.wheel_radius / R);
    S.moved = run !== 0 || S.w !== 0 || S.air || S.x !== S.ox || S.y !== S.oy || S.z !== S.oz || S.lean !== 0 || S.steer !== 0; return S;
  }
  return { make, put, step, room, out };
})();
