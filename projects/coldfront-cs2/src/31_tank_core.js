// ------------------------------------------------------------------ 31_tank_core: the tank as pure maths (docs/SCRIPT_PLAN.md section 5.5, docs/SCRIPT_TANK.md)
// One module out of two research prototypes. From the street solver (g3): nine circles against a baked distance field, the fallbacks, the numbers,
// pushing men in chains. From the lab's core: speed kept ALONG a wall and lost once, a wall that turns the hull but never against the keys, slopes, a
// stabilised gun with parallax, box faces, two hulls sharing a push, ways out at an angle, a man's own speed told from the one we gave him.
// step() is what the game calls: solve() and fit() on ground that is one plane, body() (one stiff body with weight, S.rig) where the ground falls away under the tracks.
// No engine call, no clock, no random. State in degrees; x forward, y left; yaw + = left, pitch + = nose down, roll + = right side down, gpitch + = up.
const TC = (() => {
  const STEP = 1 / 64, EPS = 0.25, num = (v) => (Number.isFinite(v) ? v : 0), toward = (v, t, d) => (v < t ? Math.min(t, v + d) : Math.max(t, v - d));
  /** @param {any} cfg CONFIG.TANK  @param {any} [model] LAYOUT.models.tank_<side> */
  function SPEC(cfg, model) {
    const HL = cfg.BOX.L / 2, HW = cfg.BOX.W / 2, sk = cfg.DRIVE.SKIN, q = 24, e = HL - HW, C = [];
    for (let i = -2; i <= 2; i++) C.push([e * i / 2, 0, HW + sk]);                 // five as wide as the hull, one small in each corner
    for (const a of [-1, 1]) for (const b of [-1, 1]) C.push([a * (HL - q), b * (HW - q), q + sk]);
    const mg = model && model.mg ? [model.mg[0] - cfg.RING[0], model.mg[1], model.mg[2] - cfg.RING[2]] : [5, 18, 56];
    const end = C.map((c, i) => (i < 5 ? -1 : c[0] < 0 ? 0 : 4)), near = C.map((c, i) => (i < 5 ? 0 : Math.hypot(c[0] - C[end[i]][0], c[1]) + c[2] + 8));
    return { cfg, HL, HW, HH: cfg.BOX.H, end, near, DECK: cfg.BOX.DECK, D: cfg.DRIVE, F: cfg.FIT, T: cfg.TURRET, M: cfg.MEN, ring: cfg.RING, trun: cfg.TRUNNION, barrel: cfg.BARREL, mg, box: cfg.TURRET_BOX || [150, 120, 43],
      cx: C.map((c) => c[0]), cy: C.map((c) => c[1]), cr: C.map((c) => c[2]), far: C.map((c) => Math.hypot(c[0], c[1]) + c[2] + 8), n: C.length, L: cfg.FALL || {}, all: Math.max(...C.map((c) => Math.hypot(c[0], c[1]) + c[2])) + 8,
      drop: cfg.GUN.G / (2 * cfg.GUN.V * cfg.GUN.V) };
  }
  const head = (S) => { const a = S.yaw * D2R; S.c = Math.cos(a); S.s = Math.sin(a); };
  const rebase = (S) => { head(S); S.B = angleBasis(S); return S; };
  const keep = (S) => { const o = S.old; o.x = S.x; o.y = S.y; o.z = S.z; o.yaw = S.yaw; o.pitch = S.pitch; o.roll = S.roll; o.c = S.c; o.s = S.s; o.v = S.v; o.w = S.w; };
  function make(spec, at) {
    const S = { spec, x: 0, y: 0, z: 0, yaw: 0, pitch: 0, roll: 0, v: 0, w: 0, tyaw: 0, gpitch: 0, distL: 0, distR: 0, c: 1, s: 0, B: /** @type {any} */ (null), dt: STEP, t: 0,
      blocked: "", impact: 0, touch: 0, grade: 0, onAim: false, settled: false, moved: false, hitBox: "", wallT: 0, wnx: 0, wny: 0,
      rig: false, R: /** @type {any} */ (null), ignore: /** @type {string[]} */ ([]), known: /** @type {string[]} */ ([]), gun: /** @type {any} */ (null), old: /** @type {any} */ ({}) };
    return put(S, at);
  }
  /** @param {any} at { x, y, z, yaw, pitch?, roll? }: at rest at this pose */
  function put(S, at) {
    S.x = num(at.x); S.y = num(at.y); S.z = num(at.z); S.yaw = wrap180(num(at.yaw)); S.pitch = num(at.pitch); S.roll = num(at.roll); S.v = 0; S.w = 0; S.wallT = 0; S.blocked = ""; S.impact = 0; S.gun = null; S.settled = false; S.moved = true; S.rig = false; S.R = null;
    rebase(S); keep(S); return S;
  }

  // ---------------------------------------------------------------- the field: the baked grid, and the boxes of wrecks and rings of forbidden ground
  const W = { pen: 0, x: 0, y: 0 }, A = { x: 0, y: 0, yaw: 0, nx: 0, ny: 0, hit: 0 };
  /** @type {any} */ let E = null;
  /** @type {string[]} */ let skip = [];
  function boxDist(b, x, y) {                      // { x, y, r } is a disc, else { x, y, c, s, hl, hw }
    const dx = x - b.x, dy = y - b.y; if (b.r) return Math.sqrt(dx * dx + dy * dy) - b.r;
    const p = Math.abs(dx * b.c + dy * b.s) - b.hl, q = Math.abs(-dx * b.s + dy * b.c) - b.hw;
    return p > 0 && q > 0 ? Math.sqrt(p * p + q * q) : Math.max(p, q);
  }
  function field(x, y) {
    let d = E.clear(x, y); const L = E.boxes;
    if (L) for (let i = 0; i < L.length; i++) { const b = L[i]; if (skip.length && skip.includes(b.id)) continue; const e = boxDist(b, x, y); if (e < d) d = e; }
    return d;
  }
  const DE = new Float64Array(9);                 // the field at each circle, -1e9 = not asked
  function worst(P, x, y, c, s) {
    W.pen = 0; const L = E.boxes, ask = L && L.length ? field : E.clear, d0 = ask(x, y); if (d0 > P.all) return 0;
    const far = P.far, near = P.near, end = P.end, X = P.cx, Y = P.cy, R = P.cr, n = P.n; let pen = 0;
    for (let i = 0; i < n; i++) {
      if (d0 > far[i]) { DE[i] = -1e9; continue; }
      if (i > 4 && DE[end[i]] > near[i]) continue;                                                      // the end of the hull beside it has room for it
      const a = X[i], b = Y[i], px = x + a * c - b * s, py = y + a * s + b * c, d = ask(px, py), p = R[i] - d; DE[i] = d;
      if (p > pen) { pen = p; W.x = px; W.y = py; }
    }
    return (W.pen = pen);
  }
  // push the candidate A out of what it overlaps. assist = degrees a wall may turn it; keys = the turn the driver wants; way = +-1
  function relax(P, assist, keys, way) {
    for (let k = 0; k < 4; k++) {
      const a = A.yaw * D2R, c = Math.cos(a), s = Math.sin(a);
      if (worst(P, A.x, A.y, c, s) <= EPS) return true;
      const px = W.x, py = W.y, pen = W.pen, h = 6; let gx = field(px + h, py) - field(px - h, py), gy = field(px, py + h) - field(px, py - h);
      const l = Math.sqrt(gx * gx + gy * gy); if (l < 1e-3) return false; gx /= l; gy /= l;
      if (pen > A.hit) A.hit = pen; A.nx = gx; A.ny = gy;
      if (assist > 0) {
        const into = -(gx * c + gy * s) * way, tq = (px - A.x) * gy - (py - A.y) * gx;
        if (into > 0.01 && tq * keys >= 0) { const m = Math.asin(Math.min(1, into)) * R2D * 0.5, t = clampN(clampN(tq * pen / 150, -assist, assist), -m, m); A.yaw += t; assist -= Math.abs(t); }
      }
      A.x += gx * (pen + 0.05); A.y += gy * (pen + 0.05);
    }
    const a = A.yaw * D2R; return worst(P, A.x, A.y, Math.cos(a), Math.sin(a)) <= EPS;
  }
  /** is there room for the hull at this place and heading, a little aside perhaps? The answer's place is in A */
  function seek(P, x, y, yaw) { A.x = x; A.y = y; A.yaw = yaw; A.hit = 0; A.nx = 0; A.ny = 0; return relax(P, 0, 0, 1); }
  // overlap of the hull with one box or disc, by the circles
  function boxPen(S, b) { const P = S.spec; let m = -1e9; for (let i = 0; i < P.n; i++) m = Math.max(m, P.cr[i] - boxDist(b, S.x + P.cx[i] * S.c - P.cy[i] * S.s, S.y + P.cx[i] * S.s + P.cy[i] * S.c)); return m; }
  // a wreck or a ring that appears round a hull is ignored until the hull is clear of it
  function mind(S) {
    const L = E.boxes || [], I = S.ignore, N = S.known;
    if (!L.length && !N.length && !I.length) return;
    for (let i = I.length - 1; i >= 0; i--) { const b = L.find((q) => q.id === I[i]); if (!b || boxPen(S, b) <= 0) I.splice(i, 1); }
    for (const b of L) if (!I.includes(b.id) && boxPen(S, b) > (N.includes(b.id) ? 20 : 1)) I.push(b.id);
    if (N.length !== L.length || L.some((b, i) => N[i] !== b.id)) { N.length = 0; for (const b of L) N.push(b.id); }
  }

  /** One tick. inp = { fwd, turn: -1..1 (+ = left), slow, stop: brake hard, k: share of the top speed, acc?: of the pull }; env = { clear(x, y), surf(x, y), boxes }. Changes S, allocates nothing */
  function solve(S, inp, dt, env) {
    dt = Math.min(num(dt), 0.05); keep(S); S.blocked = ""; S.impact = 0; S.touch = 0; S.moved = false; if (S.wallT <= 0) S.hitBox = ""; if (!(dt > 0)) return S;
    const P = S.spec, D = P.D, fwd = clampN(num(inp.fwd), -1, 1), turn = clampN(num(inp.turn), -1, 1); S.dt = dt; S.t += dt;
    if (!fwd && !turn && !S.v && !S.w && S.settled && !(env.boxes && env.boxes.length)) return S;      // parked
    E = env; skip = S.ignore; mind(S);
    // ---- speed and turn rate
    const v0 = S.v, w0 = S.w, sf = env.surf ? env.surf(S.x, S.y) : 1, way0 = fwd ? Math.sign(fwd) : Math.sign(v0), up = -Math.sin(S.pitch * D2R), climb = up * way0;
    let top = fwd < 0 ? D.REV : sf === 0 ? D.FIELD : sf === 2 ? D.ROAD : D.STREET; if (sf === 6) top *= P.L.WADE; if (inp.slow) top = Math.min(top, D.SLOW); top *= inp.k === undefined ? 1 : inp.k;
    if (climb > 0) top *= clampN(1 - 1.2 * climb, 0.3, 1);
    const wall = S.wallT > 0.17; let into = wall ? -(S.wnx * S.c + S.wny * S.s) * way0 : 0;
    if (into > 0.02) top *= Math.sqrt(1 - Math.min(1, into * into)) * (1 - D.SCRAPE * into);           // on a wall only the part along it drives
    const n = Math.max(1, Math.ceil(dt / STEP - 1e-6)), h = dt / n, acc = inp.acc === undefined ? 1 : inp.acc;
    for (let k = 0; k < n; k++) {
      const wm = D.PIVOT + (D.WFAST - D.PIVOT) * Math.min(1, Math.abs(S.v) / D.ROAD), wr = Math.min(1, Math.abs(S.w) / wm);
      const want = inp.stop ? 0 : fwd * top * (1 - D.TURN_DROP * wr * wr); let a;                      // the hull's own turning costs speed, a tap does not
      if (inp.stop || want * S.v < 0) a = D.BRAKE; else if (!fwd) a = Math.max(D.COAST, D.GRAV * Math.abs(up) + 30); else a = Math.abs(want) > Math.abs(S.v) ? D.ACC * acc : D.COAST;
      if (climb > Math.sin(D.CLIMB * D2R) && fwd && !inp.stop) { a = 0; S.blocked = "slope"; }
      let v = toward(S.v, want, a * h); if (v * S.v < 0) v = 0;                                         // to rest first, then the other way
      if ((fwd && !inp.stop) || Math.abs(v) > 5) {
        if (Math.abs(up) > 0.005) { const lim = Math.max(top * 1.15, Math.abs(v)); v = clampN(v - D.GRAV * up * h, -lim, lim); }
      } else v = 0;
      S.v = v; S.w = toward(S.w, turn * wm, (turn * S.w <= 0 ? D.WSTOP : D.WACC) * h);
    }
    // ---- the way of this tick: straight on, or along the wall it leans on
    const vm = (v0 + S.v) / 2, wd = (w0 + S.w) / 2 * dt, my = (S.yaw + wd / 2) * D2R, fx = Math.cos(my), fy = Math.sin(my), way = Math.sign(vm), run = Math.abs(vm) * dt;
    let dx = fx * vm * dt, dy = fy * vm * dt; into = wall && way ? -(S.wnx * fx + S.wny * fy) * way : 0;
    if (into > 0.02 && into < 0.97) {
      const tx = fx * way + S.wnx * into, ty = fy * way + S.wny * into, l = Math.sqrt(tx * tx + ty * ty), p = Math.min(0.6, run * into);
      dx = tx / l * run - S.wnx * p; dy = ty / l * run - S.wny * p;
    }
    const full = Math.sqrt(dx * dx + dy * dy);
    A.x = S.x + dx; A.y = S.y + dy; A.yaw = S.yaw + wd; A.hit = 0; A.nx = 0; A.ny = 0;
    let ok = relax(P, Math.abs(S.v) > 15 ? D.ASSIST * dt : 0, turn, way || 1), out = false;
    if (!ok) { A.x = S.x + dx; A.y = S.y + dy; A.yaw = S.yaw; ok = relax(P, 0, 0, 1); if (ok) S.w = 0; }                        // with the old heading
    if (!ok) { A.x = S.x; A.y = S.y; A.yaw = S.yaw + wd; ok = relax(P, 0, 0, 1); if (ok) { S.impact = Math.abs(S.v); S.v = 0; } } // only turn
    if (!ok) {                                                                                                                  // stay, or back out of what is inside us
      const hit = Math.max(A.hit, 1); A.x = S.x; A.y = S.y; A.yaw = S.yaw;
      if (worst(P, S.x, S.y, S.c, S.s) > EPS) { relax(P, 0, 0, 1); const ex = A.x - S.x, ey = A.y - S.y, l = Math.sqrt(ex * ex + ey * ey), m = Math.min(1, 4 / (l || 1)); A.x = S.x + ex * m; A.y = S.y + ey * m; A.yaw = S.yaw; out = l > 0.01; }
      S.impact = Math.abs(S.v); S.v = 0; S.w = 0; A.hit = hit;
    }
    // a wall never carries the hull further than it drove plus a little: no pops where two cells of the grid meet
    let ex = A.x - S.x, ey = A.y - S.y, went = Math.sqrt(ex * ex + ey * ey);
    if (!out && went > full + Math.abs(wd) * D2R * 170 + 2) {
      const in0 = worst(P, S.x, S.y, S.c, S.s) > EPS, k = in0 ? 4 / went : 0; if (!in0) S.impact = Math.abs(S.v);      // it stood inside something already: out, 4 u a tick
      A.x = S.x + ex * k; A.y = S.y + ey * k; A.yaw = S.yaw; S.v = 0; S.w = 0; went *= k;
    }
    S.wallT = Math.max(0, S.wallT - dt);
    if (A.hit > EPS) {
      S.touch = 1; if (!S.blocked) S.blocked = "wall";
      const a = A.yaw * D2R, sg = Math.sign(S.v) || 1, cx = Math.cos(a) * sg, cy = Math.sin(a) * sg, k = -(A.nx * cx + A.ny * cy);
      if (k > 0.02) {
        const c = Math.sqrt(1 - Math.min(1, k * k));
        if (S.wallT <= 0) { S.impact = Math.max(S.impact, Math.abs(S.v) * k); S.v *= c < 0.24 ? 0 : c; }           // what goes into the wall is lost once
        else { const turned = Math.abs(S.wnx * A.nx + S.wny * A.ny); if (turned < 0.995) S.v *= turned; else if (c < 0.24) S.v = 0; }
        S.wnx = A.nx; S.wny = A.ny; S.wallT = 0.25;
        if (went < 0.5 * full * c && Math.abs(S.v) > 20) S.v = sg * Math.min(Math.abs(S.v), went / dt + 10);
      }
      if (E.boxes && E.boxes.length) { let m = -8; for (const b of E.boxes) { const p = boxPen(S, b); if (p > m && !S.ignore.includes(b.id)) { m = p; S.hitBox = b.id; } } }
    }
    S.moved = went > 1e-4 || Math.abs(A.yaw - S.yaw) > 1e-5; S.x = A.x; S.y = A.y; S.yaw = wrap180(A.yaw); if (S.moved) S.settled = false;
    const side = S.w * D2R * 52; S.distL += (S.v - side) * dt; S.distR += (S.v + side) * dt;
    head(S); return S;
  }

  // ---------------------------------------------------------------- the ground under two rows of six samples: height, pitch, roll
  const ROW = [-120, -72, -24, 24, 72, 120], Z = new Float64Array(12), DEN = 41472, GAUGE = 52; let kDt = -1, kFit = 0, PLd = false;      // PLd: step() has just asked plane() for this pose
  const PL = { mean: 0, m: 0, q: 0, lift: 0 };
  function plane(S, height) {
    const c = S.c, s = S.s, F = S.spec.F; let ml = 0, mr = 0, sl = 0, sr = 0;
    for (let i = 0; i < 6; i++) {
      const a = ROW[i], bx = S.x + a * c, by = S.y + a * s; let l = height(bx - GAUGE * s, by + GAUGE * c), r = height(bx + GAUGE * s, by - GAUGE * c);
      if (!(l > -1e9)) l = S.z; if (!(r > -1e9)) r = S.z;
      Z[i] = l; Z[i + 6] = r; ml += l; mr += r; sl += l * a; sr += r * a;
    }
    const mean = (ml + mr) / 12, m = (sl + sr) / (2 * DEN), q = (ml - mr) / 6 / (2 * GAUGE); let lift = 0;
    for (let i = 0; i < 6; i++) { const b = mean + m * ROW[i]; lift = Math.max(lift, Z[i] - b - q * GAUGE - F.SINK, Z[i + 6] - b + q * GAUGE - F.SINK); }      // a stiff hull rests on the high points
    PL.mean = mean; PL.m = m; PL.q = q; PL.lift = lift;
  }
  /** flat(x, y) (may be left out) = the height when all the ground a hull can touch there has the same one, else NaN */
  function fit(S, dt, height, flat) {
    if (S.settled) return S;
    const F = S.spec.F; dt = Math.min(num(dt), 0.05); if (dt !== kDt) { kDt = dt; kFit = 1 - Math.exp(-dt / F.TAU); }
    if (flat) {
      const h = flat(S.x, S.y); if (h === h) {
        const zm = F.VZ * dt, pm = F.VP * dt; S.z += clampN((h - S.z) * kFit, -zm, zm); S.pitch += clampN(-S.pitch * kFit, -pm, pm); S.roll += clampN(-S.roll * kFit, -pm, pm); S.grade = 0;
        S.settled = !S.v && !S.w && !S.moved && Math.abs(h - S.z) < 0.02 && Math.abs(S.pitch) < 0.01 && Math.abs(S.roll) < 0.01; if (!S.settled) S.moved = true;
        if (Math.abs(S.pitch) < 1e-10 && Math.abs(S.roll) < 1e-10) { S.pitch = 0; S.roll = 0; S.B = { f: v3(S.c, S.s, 0), l: v3(-S.s, S.c, 0), u: v3(0, 0, 1) }; } else S.B = angleBasis(S);
        return S;
      }
    }
    if (!PLd) plane(S, height); PLd = false; const m = PL.m, q = PL.q, k = kFit, tz = PL.mean + PL.lift, tp = -Math.atan(m) * R2D, tr = Math.atan(q) * R2D, zm = F.VZ * dt, pm = F.VP * dt, ff = S.v * m * dt;
    S.z += clampN((tz - S.z - ff) * k + ff, -zm, zm); S.pitch += clampN((tp - S.pitch) * k, -pm, pm); S.roll += clampN((tr - S.roll) * k, -pm, pm); S.grade = m;
    if (!S.v && !S.w && !S.moved && Math.abs(tz - S.z) < 0.02 && Math.abs(tp - S.pitch) < 0.01 && Math.abs(tr - S.roll) < 0.01) S.settled = true; else S.moved = true;
    S.B = angleBasis(S); return S;
  }

  // ---------------------------------------------------------------- the hull as one stiff body: holes, trenches, edges, slides, falls, roof down
  // Points of the hull (two belts of 13, the corners of the deck, the turret's roof) stand on the ground, contacts are solved as impulses, a few rounds a tick, from the last tick's
  // answer. The belts pull along the ground they touch: on a wall ahead they climb, as far as GRIP and the weight behind them carry. S.R = { vx .. vz of the centre of mass, wx .. wz rad/s
  // about the world's axes, l: last impulses, rest, sv: S.v as it was left }. The box: 300 x 146 x 80 of even weight, mass 1.
  const IF = 1 / 2309, IL = 1 / 8033, IU = 1 / 9276, TN = 26, PX = [], PY = [], PZ = [], CMAX = 34, ROUNDS = 6, BELT = 62, SLIP = 60, LIP = 8;
  for (const b of [BELT, -BELT]) { for (const [a, z] of [[-150, 30], [-136, 13]]) { PX.push(a); PY.push(b); PZ.push(z); } for (let a = -120; a <= 120; a += 30) { PX.push(a); PY.push(b); PZ.push(0); } for (const [a, z] of [[136, 13], [150, 30]]) { PX.push(a); PY.push(b); PZ.push(z); } }
  for (const a of [-150, 150]) for (const b of [-73, 73]) { PX.push(a); PY.push(b); PZ.push(62); } for (const a of [-70, 80]) for (const b of [-60, 60]) { PX.push(a); PY.push(b); PZ.push(105); }
  const CI = new Int32Array(CMAX), CX = new Float64Array(CMAX), CY = new Float64Array(CMAX), CZ = new Float64Array(CMAX), NX = new Float64Array(CMAX), NY = new Float64Array(CMAX), NZ = new Float64Array(CMAX), CD = new Float64Array(CMAX), MU = new Float64Array(CMAX);
  const Q = new Float64Array(CMAX * 3 * 12);      // a row for each of the three ways of a contact: direction 3, r x d 3, that through the inertia 3, 1 / mass, speed wanted, impulse
  const tilt = (S) => Math.acos(clampN(S.B.u.z, -1, 1)) * R2D;
  /** the hull's middle on the ground: where its origin is while it stands upright. For the camera and the ways out */
  function mid(S, rig) { if (!(rig || S.rig)) return S; const h = S.spec.L.MASS_Z, u = S.B.u; return v3(S.x + u.x * h, S.y + u.y * h, S.z + (u.z - 1) * h); }
  /** a man with his feet here: does he stand in the hull or the turret, however it lies? */
  // (his head may be up to 12 u under its belly: a man on the floor of a trench it bridges stays there)
  function within(S, x, y, z, skin) {
    const B = S.B, f = B.f, l = B.l, u = B.u, dx = x - S.x, dy = y - S.y, P = S.spec, m = 15 + skin; if (dx > 240 || dx < -240 || dy > 240 || dy < -240) return false;
    for (let h = 4; h < 60; h += 18) {
      const dz = z + h - S.z, w = dx * u.x + dy * u.y + dz * u.z; if (w < -2 || w > P.HH) continue; const a = dx * f.x + dy * f.y + dz * f.z, b = dx * l.x + dy * l.y + dz * l.z;
      if (w < P.DECK - 1 ? Math.abs(a) < P.HL + m && Math.abs(b) < P.HW + m : u.z < 0.7 && Math.abs(a - P.ring[0]) < P.box[0] / 2 + m && Math.abs(b) < P.box[1] / 2 + m) return true;
    }
    return false;
  }
  function wake(S, dt) {                          // from the pose before this tick's solve(), with the speed it has
    const o = S.old, B = S.B = angleBasis(o), v = S.v, w = S.w * D2R; S.x = o.x; S.y = o.y; S.z = o.z; S.yaw = o.yaw; S.pitch = o.pitch; S.roll = o.roll; S.c = o.c; S.s = o.s; S.t -= dt; S.rig = true; S.settled = false;
    const u = B.u, h = S.spec.L.MASS_Z, vz = clampN((o.z - (S.R ? S.R.z0 : o.z)) / dt, -120, 10);
    S.R = { vx: B.f.x * v + w * -u.y * h, vy: B.f.y * v + w * u.x * h, vz: Math.abs(B.f.z * v) > Math.abs(vz) ? B.f.z * v : vz, wx: u.x * w, wy: u.y * w, wz: u.z * w, l: new Float64Array(CMAX), rest: 0, sv: v, on: 0, air: 0, hit: 0, z0: o.z };
  }
  // the ground at the hull's points: which touch or are about to, how deep, and which way the ground faces there
  const even = (a, b) => (a * b > 0 ? (Math.abs(a) < Math.abs(b) ? a : b) / 5 : 0);      // the flatter side of a crease: a belt that passes over an edge is not held by the face under it (one that is deep in a face is, so it is never lifted up a wall)
  function touch(S, height, com) {
    const P = S.spec, L = P.L, B = S.B, f = B.f, l = B.l, u = B.u, n = u.z < 0.92 ? CMAX : TN; let k = 0;
    for (let i = 0; i < n; i++) {
      const a = PX[i], b = PY[i], c = PZ[i], x = S.x + f.x * a + l.x * b + u.x * c, y = S.y + f.y * a + l.y * b + u.y * c, z = S.z + f.z * a + l.z * b + u.z * c, h = height(x, y), d = h - z; if (!(d > -10)) continue;
      const w = h - height(x - 5, y), o = height(x + 5, y) - h, s = h - height(x, y - 5), t = height(x, y + 5) - h; let e = d, nx = d > LIP ? (w + o) / -10 : -even(w, o), ny = d > LIP ? (s + t) / -10 : -even(s, t), nz = 1 / Math.sqrt(1 + nx * nx + ny * ny);
      let mu = L.GRIP; if (nz < 0.57) { const g = 16 / Math.sqrt(nx * nx + ny * ny), r = height(x - nx * g, y - ny * g) - z; mu = r > L.STEP - 30 ? 0.1 : L.WALL; if (r < LIP) { mu = L.GRIP; if (d <= 0) continue; nx = ny = 0; nz = 1; } }      // the edge of a face, hardly over the belt: it rolls onto it
      nx *= nz; ny *= nz; e = d * nz; if (e < -5) continue; CI[k] = i; CX[k] = x - com.x; CY[k] = y - com.y; CZ[k] = z - com.z; NX[k] = nx; NY[k] = ny; NZ[k] = nz; CD[k] = e; MU[k] = i < TN ? mu : L.BODY; k++;
    }
    // the middle ones of a belt that lies on one plane carry nothing the ends do not
    let m = 0; for (let j = 0; j < k; j++) {
      const i = CI[j]; if (j > 0 && j < k - 1 && i < TN && i % 13 > 2 && i % 13 < 10 && i % 13 !== 6 && CI[j - 1] >= i - 4 && CI[j + 1] === i + 1 && NZ[j] === NZ[j + 1] && NX[j] === NX[j + 1] && m && Math.abs(NZ[m - 1] - NZ[j]) < 1e-6 && Math.abs(CD[j] - CD[j + 1]) < 0.4) continue;
      if (m !== j) { CI[m] = i; CX[m] = CX[j]; CY[m] = CY[j]; CZ[m] = CZ[j]; NX[m] = NX[j]; NY[m] = NY[j]; NZ[m] = NZ[j]; CD[m] = CD[j]; MU[m] = MU[j]; } m++;
    }
    return m;
  }
  function row(q, B, rx, ry, rz, dx, dy, dz, want, lam) {
    const ax = ry * dz - rz * dy, ay = rz * dx - rx * dz, az = rx * dy - ry * dx, f = B.f, l = B.l, u = B.u, kf = (ax * f.x + ay * f.y + az * f.z) * IF, kl = (ax * l.x + ay * l.y + az * l.z) * IL, ku = (ax * u.x + ay * u.y + az * u.z) * IU;
    const bx = kf * f.x + kl * l.x + ku * u.x, by = kf * f.y + kl * l.y + ku * u.y, bz = kf * f.z + kl * l.z + ku * u.z;
    Q[q] = dx; Q[q + 1] = dy; Q[q + 2] = dz; Q[q + 3] = ax; Q[q + 4] = ay; Q[q + 5] = az; Q[q + 6] = bx; Q[q + 7] = by; Q[q + 8] = bz; Q[q + 9] = 1 / (1 + ax * bx + ay * by + az * bz); Q[q + 10] = want; Q[q + 11] = lam;
  }
  /** one tick of the stiff body. The same keys, top speeds and turn rates as solve(); what comes of them is up to the ground */
  function body(S, inp, dt, env, height) {
    dt = Math.min(num(dt), 0.05); keep(S); S.blocked = ""; S.impact = 0; S.touch = 0; S.moved = false; if (S.wallT <= 0) S.hitBox = ""; if (!(dt > 0)) return S;
    const P = S.spec, D = P.D, L = P.L, R = S.R, fwd = clampN(num(inp.fwd), -1, 1), turn = clampN(num(inp.turn), -1, 1); S.dt = dt; S.t += dt;
    if (S.settled && !fwd && !turn) return S; S.settled = false; E = env; skip = S.ignore; mind(S);
    // ---- the belts: what they want to do, whatever the hull does
    if (S.v !== R.sv) { const d = S.v - R.sv, f = S.B.f; R.vx += f.x * d; R.vy += f.y * d; R.vz += f.z * d; }      // another hull or the guard changed it
    const sf = env.surf ? env.surf(S.x, S.y) : 1, up = S.B.f.z * (fwd ? Math.sign(fwd) : Math.sign(S.v)); let top = fwd < 0 ? D.REV : sf === 0 ? D.FIELD : sf === 2 ? D.ROAD : D.STREET; if (sf === 6) top *= L.WADE; if (inp.slow) top = Math.min(top, D.SLOW); top *= inp.k === undefined ? 1 : inp.k; if (up > 0) top *= clampN(1 - 1.2 * up, 0.3, 1);
    const wm = D.PIVOT + (D.WFAST - D.PIVOT) * Math.min(1, Math.abs(S.v) / D.ROAD), wr = Math.min(1, Math.abs(S.w) / wm), want = inp.stop ? 0 : fwd * top * (1 - D.TURN_DROP * wr * wr), a = inp.stop || want * S.v < 0 ? D.BRAKE : Math.abs(want) > Math.abs(S.v) ? D.ACC * (inp.acc === undefined ? 1 : inp.acc) : D.COAST;
    let v = toward(S.v, want, a * dt); if (v * S.v < 0) v = 0; S.v = v; S.w = toward(S.w, turn * wm, (turn * S.w <= 0 ? D.WSTOP : D.WACC) * dt);
    // ---- contacts
    const B = S.B, u = B.u, h = L.MASS_Z, com = v3(S.x + u.x * h, S.y + u.y * h, S.z + u.z * h), n = touch(S, height, com), w = S.w * D2R, lam = R.l;
    let vx = R.vx, vy = R.vy, vz = R.vz - L.G * dt, wx = R.wx, wy = R.wy, wz = R.wz, hit = 0, on = 0;
    for (let k = 0; k < n; k++) {
      const i = CI[k], x = CX[k], y = CY[k], z = CZ[k], nx = NX[k], ny = NY[k], nz = NZ[k], q = k * 36, vn = nx * (R.vx + R.wy * z - R.wz * y) + ny * (R.vy + R.wz * x - R.wx * z) + nz * (R.vz + R.wx * y - R.wy * x), e = CD[k]; if (-vn > hit && (e > -1 || vn * dt < e)) hit = -vn;
      let tx = B.l.y * nz - B.l.z * ny, ty = B.l.z * nx - B.l.x * nz, tz = B.l.x * ny - B.l.y * nx, t = Math.sqrt(tx * tx + ty * ty + tz * tz), belt = i < TN && t > 0.3; if (belt) on++;      // along the belt, on the ground: l x n
      if (t > 0.3) { t = 1 / t; tx *= t; ty *= t; tz *= t; } else { tx = B.f.x; ty = B.f.y; tz = B.f.z; t = tx * nx + ty * ny + tz * nz; tx -= nx * t; ty -= ny * t; tz -= nz * t; t = 1 / (Math.sqrt(tx * tx + ty * ty + tz * tz) || 1); tx *= t; ty *= t; tz *= t; }
      const sx = ny * tz - nz * ty, sy = nz * tx - nx * tz, sz = nx * ty - ny * tx, l0 = lam[i] * 0.8;
      row(q, B, x, y, z, nx, ny, nz, e < 0 ? e / dt : 0, l0); row(q + 12, B, x, y, z, tx, ty, tz, belt ? v - w * PY[i] : 0, 0); row(q + 24, B, x, y, z, sx, sy, sz, belt ? w * PX[i] * (sx * B.l.x + sy * B.l.y + sz * B.l.z) : 0, 0);
      if (l0) { vx += nx * l0; vy += ny * l0; vz += nz * l0; wx += Q[q + 6] * l0; wy += Q[q + 7] * l0; wz += Q[q + 8] * l0; }
    }
    for (let r = 0; r < ROUNDS; r++) for (let c = 0; c < n; c++) {
      const k = r & 1 ? n - 1 - c : c, q = k * 36;                                                     // there and back, so neither belt is always the first
      let j = (Q[q + 10] - (Q[q] * vx + Q[q + 1] * vy + Q[q + 2] * vz + Q[q + 3] * wx + Q[q + 4] * wy + Q[q + 5] * wz)) * Q[q + 9]; const o = Q[q + 11], s = o + j > 0 ? o + j : 0; j = s - o;
      if (j) { Q[q + 11] = s; vx += Q[q] * j; vy += Q[q + 1] * j; vz += Q[q + 2] * j; wx += Q[q + 6] * j; wy += Q[q + 7] * j; wz += Q[q + 8] * j; } if (!s && !Q[q + 23] && !Q[q + 35]) continue;
      const p = q + 12, m = q + 24, a0 = Q[p + 11], b0 = Q[m + 11], lim = MU[k] * s;
      let a1 = a0 + (Q[p + 10] - (Q[p] * vx + Q[p + 1] * vy + Q[p + 2] * vz + Q[p + 3] * wx + Q[p + 4] * wy + Q[p + 5] * wz)) * Q[p + 9], b1 = b0 + (Q[m + 10] - (Q[m] * vx + Q[m + 1] * vy + Q[m + 2] * vz + Q[m + 3] * wx + Q[m + 4] * wy + Q[m + 5] * wz)) * Q[m + 9]; const g = a1 * a1 + b1 * b1;
      if (g > lim * lim) { const c = lim / Math.sqrt(g); a1 *= c; b1 *= c; } Q[p + 11] = a1; Q[m + 11] = b1; const ja = a1 - a0, jb = b1 - b0;
      vx += Q[p] * ja + Q[m] * jb; vy += Q[p + 1] * ja + Q[m + 1] * jb; vz += Q[p + 2] * ja + Q[m + 2] * jb; wx += Q[p + 6] * ja + Q[m + 6] * jb; wy += Q[p + 7] * ja + Q[m + 7] * jb; wz += Q[p + 8] * ja + Q[m + 8] * jb;
    }
    // what stands in the ground is lifted out of it, by place and not by speed: a hull that leans on a wall does not bounce off it
    let px = 0, py = 0, pz = 0; for (let k = 0; k < n; k++) { const e = Math.min(2.5, (CD[k] - 0.3) * 0.3) - (px * NX[k] + py * NY[k] + pz * NZ[k]); if (CD[k] > 0.3 && e > 0) { px += NX[k] * e; py += NY[k] * e; pz += NZ[k] * e; } }
    lam.fill(0); for (let k = 0; k < n; k++) lam[CI[k]] = Q[k * 36 + 11];
    if (!(Math.abs(vx) + Math.abs(vy) + Math.abs(vz) < 6000 && Math.abs(wx) + Math.abs(wy) + Math.abs(wz) < 60)) { vx = vy = vz = 0; wx = wy = wz = 0; }      // never: a number gone wild ends here
    // ---- still, with nothing asked of it: locked where it is, until somebody drives or shoves it
    const V2 = vx * vx + vy * vy + vz * vz, W2 = wx * wx + wy * wy + wz * wz; R.rest = fwd || turn || S.v || S.w || n < 3 || V2 > 36 || W2 > 0.01 ? 0 : R.rest + (V2 < 9 && W2 < 0.0016 ? dt : dt * 0.25); R.on = on; R.air = n ? 0 : R.air + dt; R.hit = hit;
    if (R.rest > 0.25) { R.vx = R.vy = R.vz = R.wx = R.wy = R.wz = 0; R.sv = 0; S.settled = true; S.wallT = 0; return S; }
    // ---- move and turn
    let fx = B.f.x + (wy * B.f.z - wz * B.f.y) * dt, fy = B.f.y + (wz * B.f.x - wx * B.f.z) * dt, fz = B.f.z + (wx * B.f.y - wy * B.f.x) * dt, lx = B.l.x + (wy * B.l.z - wz * B.l.y) * dt, ly = B.l.y + (wz * B.l.x - wx * B.l.z) * dt, lz = B.l.z + (wx * B.l.y - wy * B.l.x) * dt;
    let q = 1 / Math.sqrt(fx * fx + fy * fy + fz * fz); fx *= q; fy *= q; fz *= q; q = fx * lx + fy * ly + fz * lz; lx -= fx * q; ly -= fy * q; lz -= fz * q; q = 1 / Math.sqrt(lx * lx + ly * ly + lz * lz); lx *= q; ly *= q; lz *= q;
    let f = v3(fx, fy, fz), l = v3(lx, ly, lz), n3 = v3(fy * lz - fz * ly, fz * lx - fx * lz, fx * ly - fy * lx); const ang = anglesFromBasis(f, l, n3); let x = com.x + vx * dt - n3.x * h + px, y = com.y + vy * dt - n3.y * h + py; const z = com.z + vz * dt - n3.z * h + pz;
    // ---- walls: the hull seen from above keeps off them as ever, the speed into them is lost. No room there: the new place with the old heading, the old place with the new one, else it stays (as solve() does)
    S.wallT = Math.max(0, S.wallT - dt); let room = seek(P, x, y, ang.yaw), kept = false;
    if (!room) {
      if (seek(P, x, y, S.yaw)) room = kept = true; else if (seek(P, S.x, S.y, ang.yaw)) { room = true; x = S.x; y = S.y; vx = vy = 0; } else { kept = true; x = S.x; y = S.y; vx = vy = 0; }
      if (kept) {                                                                                      // turned back about the world's upright axis: pitch and roll go on
        const d = (S.yaw - ang.yaw) * D2R, c = Math.cos(d), s = Math.sin(d); f = v3(f.x * c - f.y * s, f.x * s + f.y * c, f.z); l = v3(l.x * c - l.y * s, l.x * s + l.y * c, l.z); n3 = v3(n3.x * c - n3.y * s, n3.x * s + n3.y * c, n3.z); ang.yaw = S.yaw; wz = 0; S.w = 0;
      }
      S.blocked = "wall"; if (!room && worst(P, S.x, S.y, S.c, S.s) > EPS) { seek(P, S.x, S.y, S.yaw); const ex = A.x - S.x, ey = A.y - S.y, m = Math.min(1, 4 / (Math.sqrt(ex * ex + ey * ey) || 1)); x += ex * m; y += ey * m; }      // something is inside it already: out, 4 u a tick
    }
    if (room && A.hit > EPS) { const ex = A.x - x, ey = A.y - y, e = Math.sqrt(ex * ex + ey * ey), k = Math.min(1, 6 / (e || 1)), i = -(vx * A.nx + vy * A.ny); x += ex * k; y += ey * k; if (i > 0) { vx += A.nx * i; vy += A.ny * i; if (S.wallT <= 0) S.impact = i; } S.blocked = "wall"; S.wallT = 0.25; S.wnx = A.nx; S.wny = A.ny; S.touch = 1; if (E.boxes && E.boxes.length) { let m = -8; for (const b of E.boxes) { const p = boxPen(S, b); if (p > m && !S.ignore.includes(b.id)) { m = p; S.hitBox = b.id; } } } }
    if (hit > L.THUD) S.impact = Math.max(S.impact, hit);
    R.z0 = S.z; S.x = x; S.y = y; S.z = z; S.yaw = wrap180(ang.yaw); S.pitch = ang.pitch; S.roll = ang.roll; head(S); S.B = { f, l, u: n3 }; S.moved = true; S.grade = 0;
    R.vx = vx; R.vy = vy; R.vz = vz; R.wx = wx; R.wy = wy; R.wz = wz; const go = vx * f.x + vy * f.y + vz * f.z; if (on) S.v = clampN(S.v, go - SLIP, go + SLIP); if (!fwd && Math.abs(S.v) < 1) S.v = 0; R.sv = S.v;
    const side = S.w * D2R * 52; S.distL += (S.v - side) * dt; S.distR += (S.v + side) * dt;
    // ---- on its tracks again, on ground that is one plane: the plain way takes over
    if (n3.z > 0.85 && on > 3 && Math.abs(wx * n3.x + wy * n3.y + wz * n3.z - S.w * D2R) < 0.3 && wx * wx + wy * wy < 0.02) {
      plane(S, height); if (PL.lift < L.LIFT * 0.5 && PL.m * PL.m + PL.q * PL.q < 0.36 && Math.abs(PL.mean + PL.lift - S.z) < 4 && Math.abs(Math.atan(PL.m) * R2D + S.pitch) < 2.5 && Math.abs(Math.atan(PL.q) * R2D - S.roll) < 2.5 && !nose(S, height)) { S.rig = false; S.v = Math.abs(go) < 5 && !fwd ? 0 : go; }
    }
    return S;
  }
  /** One tick of a tank. rough(x, y): may there be a drop under a hull here? Where not, this is solve() and fit() and nothing else */
  // a face right before the nose or the tail, higher than the belt's front: the samples of plane() end before it
  function nose(S, height) { for (let a = -146; a < 150; a += 292) for (let b = -GAUGE; b < 60; b += 2 * GAUGE) if (height(S.x + a * S.c - b * S.s, S.y + a * S.s + b * S.c) > S.z + a * S.B.f.z + 20) return true; return false; }
  function step(S, inp, dt, env, height, flat, rough) {
    if (S.rig) return body(S, inp, dt, env, height); const dl = S.distL, dr = S.distR; solve(S, inp, dt, env); if (S.settled) return S;
    if (rough && S.spec.L.ON !== false && rough(S.x, S.y)) {
      plane(S, height); const L = S.spec.L, z = PL.mean + PL.lift; if (PL.lift > L.LIFT || PL.m * PL.m + PL.q * PL.q > 0.45 || z < S.z - 12 || nose(S, height)) { wake(S, dt); S.distL = dl; S.distR = dr; return body(S, inp, dt, env, height); } PLd = true;
    }
    return fit(S, dt, height, flat);
  }
  // men at a hull that falls, leans or lies: it is never held back by them. An enemy under it or before it dies, a friend is put beside it, at the height of the ground there; with no place he is left alone
  // for this tick, for nothing in the engine holds him in it. Its belly on his head kills at any speed, else CRUSH u/s downwards or M.KILL sideways
  function fall(S, men, team, free, out, height) {
    const M = S.spec.M, L = S.spec.L, R = S.R, o = S.old, dt = S.dt || STEP, c = mid(S), now = out.now, ux = (S.x - o.x) / dt, uy = (S.y - o.y) / dt, live = !S.settled; RD = out.vel; left = M.TRIES;
    for (let i = 0; i < men.length; i++) {
      const m = men[i]; if (m.dead || !within(S, m.x, m.y, m.z, 1)) continue; m.clr = false; if (m.friend) m.team = team; if (m.ask) speed(m);
      const rx = m.x - c.x, ry = m.y - c.y, rz = m.z + 36 - c.z - 36, B = S.B, hx = live ? R.vx + R.wy * rz - R.wz * ry : 0, hy = live ? R.vy + R.wz * rx - R.wx * rz : 0, hz = live ? R.vz + R.wx * ry - R.wy * rx : 0;
      const w = (m.x - S.x) * B.u.x + (m.y - S.y) * B.u.y + (m.z - S.z) * B.u.z, flat = Math.max(1, Math.hypot(rx, ry)), cs = Math.max(0, (hx * rx + hy * ry) / flat - Math.max(0, (m.ox * rx + m.oy * ry) / flat));
      if (B.u.z > 0.7 && w > S.spec.DECK - 12) { const k = B.l.z > 0.02 ? -1 : B.l.z < -0.02 ? 1 : (rx * B.l.x + ry * B.l.y >= 0 ? 1 : -1), z = m.z + (S.spec.DECK - w) / B.u.z + 0.5; if (free(m.x, m.y, z, m.slot)) { m.kind = "deck"; m.z = z; m.vx = hx + B.l.x * k * M.SLIDE; m.vy = hy + B.l.y * k * M.SLIDE; m.vz = Math.max(0, hz); continue; } }
      if (m.team !== team && ((hz < -L.CRUSH && w < S.spec.DECK) || (hz < -10 && w < -8) || cs >= M.KILL)) { m.dead = true; out.acts.push({ slot: m.slot, kind: "kill", why: "run", x: m.x, y: m.y, z: m.z, dmg: 1000 }); continue; }
      if (m.team !== team && cs >= M.HURT && now - m.hurt >= M.COOL) { m.hurt = now; out.acts.push({ slot: m.slot, kind: "hurt", why: "run", x: m.x, y: m.y, z: m.z, dmg: Math.round(40 + 60 * (cs - M.HURT) / (M.KILL - M.HURT)) }); }
      // out on the shortest way: along the sides of the hull as it lies, in steps of 12 u, on the ground that is there
      let best = null, bd = 1e9; for (const [ax, ay] of [[-S.s, S.c], [S.s, -S.c], [S.c, S.s], [-S.c, -S.s]]) for (let d = 6; d <= 210 && d < bd && left > 0; d += d < 30 ? 6 : 20) {
        const x = m.x + ax * d, y = m.y + ay * d, g = height(x, y), z = Math.abs(g - m.z) < 130 ? g : m.z; if (within(S, x, y, z, 2)) continue; left--; if (!free(x, y, z, m.slot)) continue; let ok = true; for (const b of out.all || men) if (b !== m && !b.dead && Math.abs(b.x - x) < 32 && Math.abs(b.y - y) < 32 && Math.abs(b.z - z) < 72) { ok = false; break; } if (ok) { bd = d; best = v3(x, y, z); } break;
      }
      if (best) { m.x = best.x; m.y = best.y; m.z = best.z; m.kind = "move"; m.vx = ux; m.vy = uy; m.vz = 0; m.wx = ux; m.wy = uy; m.wt = now; }
      else if (m.team !== team && Math.hypot(hx, hy, hz) > M.CREEP * 2) { m.dead = true; out.acts.push({ slot: m.slot, kind: "kill", why: "pin", x: m.x, y: m.y, z: m.z, dmg: 1000 }); }
      else m.kind = "";
    }
    return S;
  }
  // ---------------------------------------------------------------- turret and gun
  // B turned left by yaw degrees, then its nose raised by up degrees
  function spin(B, yaw, up) {
    let c = Math.cos(yaw * D2R), s = Math.sin(yaw * D2R); const f = v3(B.f.x * c + B.l.x * s, B.f.y * c + B.l.y * s, B.f.z * c + B.l.z * s), l = v3(B.l.x * c - B.f.x * s, B.l.y * c - B.f.y * s, B.l.z * c - B.f.z * s), u = B.u;
    if (!up) return { f, l, u };
    c = Math.cos(up * D2R); s = Math.sin(up * D2R); return { f: v3(f.x * c + u.x * s, f.y * c + u.y * s, f.z * c + u.z * s), l, u: v3(u.x * c - f.x * s, u.y * c - f.y * s, u.z * c - f.z * s) };
  }
  // the turret's and the gun's axes, worked out once for a pose: turret(), the parts, the boxes, the muzzle and the roof gun all ask in one tick
  function ringB(S) { if (S.tb && S.tbB === S.B && S.tbY === S.tyaw) return S.tb; S.tbB = S.B; S.tbY = S.tyaw; S.gb = null; return (S.tb = spin(S.B, S.tyaw, 0)); }
  function gunB(S) {
    const t = ringB(S), up = S.gpitch; if (!up) return t; if (S.gb && S.gbP === up) return S.gb;
    const c = Math.cos(up * D2R), s = Math.sin(up * D2R), f = t.f, u = t.u; S.gbP = up;
    return (S.gb = { f: v3(f.x * c + u.x * s, f.y * c + u.y * s, f.z * c + u.z * s), l: t.l, u: v3(u.x * c - f.x * s, u.y * c - f.y * s, u.z * c - f.z * s) });
  }
  /** aim = a world point, or null: the gun stays where it is on the hull. Between two calls the gun keeps its direction in the world, as a stabiliser does */
  function turret(S, dt, aim) {
    const P = S.spec, T = P.T, B = S.B; if (!aim || !Number.isFinite(aim.x + aim.y + aim.z)) { S.gun = null; S.onAim = false; return S; }
    if (S.gun && S.moved) {
      const g = S.gun, ty = Math.atan2(vdot(g, B.l), vdot(g, B.f)) * R2D;
      if (Math.abs(wrap180(ty - S.tyaw)) < 10) { S.tyaw = wrap180(ty); S.gpitch = clampN(Math.asin(clampN(vdot(g, B.u), -1, 1)) * R2D, -T.DOWN, T.UP); }
    }
    const R = P.ring, dx = aim.x - S.x, dy = aim.y - S.y, dz = aim.z - S.z, x = dx * B.f.x + dy * B.f.y + dz * B.f.z - R[0], y = dx * B.l.x + dy * B.l.y + dz * B.l.z - R[1], z = dx * B.u.x + dy * B.u.y + dz * B.u.z - R[2];
    const flat = Math.max(120, Math.sqrt(x * x + y * y)), to = Math.atan2(y, x) * R2D; S.tyaw = wrap180(S.tyaw + clampN(wrap180(to - S.tyaw), -T.YAW * dt, T.YAW * dt));
    const far = flat - P.trun[0], want = Math.atan2(z - P.trun[1] + far * far * P.drop, far) * R2D; S.gpitch = toward(S.gpitch, clampN(want, -T.DOWN, T.UP), T.PITCH * dt);      // drop: the shell falls a little on its way
    S.onAim = Math.abs(wrap180(to - S.tyaw)) < T.ON && Math.abs(want - S.gpitch) < T.ON;
    S.gun = gunB(S).f; return S;
  }
  const at = (S) => local(S, S.B, S.spec.ring), angles = (B) => B.a || (B.a = anglesFromBasis(B.f, B.l, B.u));
  function turretPose(S) { const B = ringB(S); return { pos: at(S), ang: angles(B), B }; }
  function barrelPose(S) { const T = S.spec.trun, t = ringB(S), B = gunB(S); return { pos: local(at(S), t, [T[0], 0, T[1]]), ang: angles(B), B }; }
  function muzzle(S) { const T = S.spec.trun, B = gunB(S), p = local(at(S), ringB(S), [T[0], 0, T[1]]); return { pos: vadd(p, B.f, S.spec.barrel), dir: B.f, trunnion: p }; }
  /** the roof gun: its place on the turret, turned to yaw and pitch of the world */
  function mgPose(S, yaw, pitch) { const ang = { pitch, yaw, roll: 0 }; return { pos: mgPos(S), ang, B: angleBasis(ang) }; }
  function mgPos(S) { return local(at(S), ringB(S), S.spec.mg); }
  /** where turret, barrel and roof gun are, for the entities: { t, ta, b, ba, m }. The same object at every call */
  const PT = { t: /** @type {any} */ (null), ta: /** @type {any} */ (null), b: /** @type {any} */ (null), ba: /** @type {any} */ (null), m: /** @type {any} */ (null) };
  function parts(S) {
    const P = S.spec, T = P.trun, M = P.mg, B = ringB(S), G = gunB(S), p = at(S), f = B.f, l = B.l, u = B.u, x = p.x, y = p.y, z = p.z; PT.t = p; PT.ta = angles(B); PT.ba = angles(G);
    PT.b = v3(x + f.x * T[0] + u.x * T[1], y + f.y * T[0] + u.y * T[1], z + f.z * T[0] + u.z * T[1]); PT.m = v3(x + f.x * M[0] + l.x * M[1] + u.x * M[2], y + f.y * M[0] + l.y * M[1] + u.y * M[2], z + f.z * M[0] + l.z * M[1] + u.z * M[2]);
    return PT;
  }

  // ---------------------------------------------------------------- boxes for shots
  function boxes(S) {
    const P = S.spec, b = P.box, t = ringB(S); if (S.bx && S.bxT === t && S.bxX === S.x && S.bxY === S.y && S.bxZ === S.z) return S.bx; S.bxT = t; S.bxX = S.x; S.bxY = S.y; S.bxZ = S.z;
    return S.bx = [{ key: "hull", o: vadd(S, S.B.u, P.DECK / 2), B: S.B, h: [P.HL, P.HW, P.DECK / 2] }, { key: "turret", o: vadd(at(S), t.u, b[2] / 2), B: t, h: [b[0] / 2, b[1] / 2, b[2] / 2] }];
  }
  /** the plate a shooter sees. hit = { axis: 0 front/back, 1 side, 2 top, sign, B: the box's }; dir = the way the round flies. A flat shot that skims the roof counts for the plate under it */
  function face(hit, dir) {
    if (hit.axis === 0) return hit.sign > 0 ? "front" : "rear"; if (hit.axis === 1) return "side";
    const f = vdot(dir, hit.B.f), l = vdot(dir, hit.B.l), u = vdot(dir, hit.B.u);
    return u <= -Math.SQRT1_2 * vlen(dir) + 1e-9 ? "top" : Math.abs(l) * 2 > Math.abs(f) ? "side" : f < 0 ? "front" : "rear";
  }

  // ---------------------------------------------------------------- the hull and a man (32 x 32 x 72, on the world's axes)
  const H = 16, TALL = 72, UNDER = 60, O = [0, 1, 2, 3].map(() => ({ x: 0, y: 0, d: 0 }));
  // the four of them by depth, equal ones as they were
  function order() { for (let i = 1; i < 4; i++) { const q = O[i], d = q.d; let j = i - 1; while (j >= 0 && O[j].d > d) { O[j + 1] = O[j]; j--; } O[j + 1] = q; } }
  function ways(c, s, dx, dy, f, l, d0, d1, d2, d3) {
    const sf = f < 0 ? -1 : 1, sl = l < 0 ? -1 : 1, a = O[0], b = O[1], e = O[2], g = O[3];
    a.x = c * sf; a.y = s * sf; a.d = d0; b.x = -s * sl; b.y = c * sl; b.d = d1; e.x = dx < 0 ? -1 : 1; e.y = 0; e.d = d2; g.x = 0; g.y = dy < 0 ? -1 : 1; g.d = d3; order();
  }
  /** depth of the overlap seen from above, 0 = none; with list also the four ways out in O, the shortest first. q = a pose with c and s */
  function sat(P, q, px, py, skin, list) {
    const c = q.c, s = q.s, dx = px - q.x, dy = py - q.y, L = P.HL + skin, Q = P.HW + skin, ac = Math.abs(c), as = Math.abs(s), m = H * (ac + as), f = dx * c + dy * s, l = -dx * s + dy * c;
    const d0 = L + m - Math.abs(f); if (d0 <= 0) return 0; const d1 = Q + m - Math.abs(l); if (d1 <= 0) return 0;
    const d2 = L * ac + Q * as + H - Math.abs(dx); if (d2 <= 0) return 0; const d3 = L * as + Q * ac + H - Math.abs(dy); if (d3 <= 0) return 0;
    if (list) ways(c, s, dx, dy, f, l, d0, d1, d2, d3);
    return Math.min(d0, d1, d2, d3);
  }
  // height of the hull's plane under a point (the hull may stand on a slope)
  function deckZ(S, x, y) {
    if (S.tnP !== S.pitch) { S.tnP = S.pitch; S.tnA = Math.tan(S.pitch * D2R); } if (S.tnR !== S.roll) { S.tnR = S.roll; S.tnB = Math.tan(S.roll * D2R); }
    const dx = x - S.x, dy = y - S.y; return S.z - (dx * S.c + dy * S.s) * S.tnA + (dy * S.c - dx * S.s) * S.tnB;
  }
  /** is a man with his feet here inside the hull? */
  function inHull(S, x, y, z, skin) { if (S.rig) return within(S, x, y, z, skin || 0); if (!sat(S.spec, S, x, y, skin || 0, false)) return false; const b = deckZ(S, x, y); return z + UNDER > b && z < b + S.spec.DECK - 1; }

  // ---------------------------------------------------------------- tanks against men. men: objects the caller keeps from tick to tick for everyone near a tank
  // man() sets { slot, x, y, z, vx, vy, vz, team } anew each tick; everything else on them is this module's memory. vx = NaN: his speed is asked with out.vel(slot)
  // when something needs it, so for a man who only stands near no engine call is made.
  // free(x, y, z, slot) = may he stand there? Walls, and the hulls of the OTHER tanks. out = { acts: [], now }
  // push() once for every tank that is near men (also a parked one), then settle() once for all: it writes one "move" for each man who was moved.
  function man(m, slot, x, y, z, vx, vy, vz, team, now) {
    if (m.slot !== slot || Math.abs(x - m.x) + Math.abs(y - m.y) > 150 || now - m.at > 0.5 || m.dead) { m.slot = slot; m.gx = x; m.gy = y; m.gz = z; m.good = false; m.run = 0; m.pin = 0; m.stuck = 0; m.shove = 0; m.hurt = -99; m.wx = 0; m.wy = 0; m.wt = -99; m.slAt = -99; }
    const mine = now - m.wt < 0.3; m.ask = vx !== vx; m.mx = mine ? m.wx : 0; m.my = mine ? m.wy : 0; m.ox = vx - m.mx; m.oy = vy - m.my;      // what he runs himself: without the speed we gave him
    m.x = x; m.y = y; m.z = z; m.vx = vx; m.vy = vy; m.vz = vz; m.team = team; m.at = now; m.dead = false; m.kind = ""; m.mk = false; m.clr = true; m.pinned = false; m.run0 = false; m.glide = false; m.px = x; m.py = y; m.pz = z; return m;
  }
  /** @type {any} */ let RD = null;               // out.vel of the push() or settle() that runs
  function speed(m) { m.ask = false; const w = RD(m.slot); m.vx = w.x; m.vy = w.y; m.vz = w.z; m.ox = w.x - m.mx; m.oy = w.y - m.my; if (m.mk) { m.s5 = w.x; m.s6 = w.y; m.s7 = w.z; } }
  /** @type {any[]} */ const undo = [];
  const back = (n) => { while (undo.length > n) { const y = undo.pop(), x = undo.pop(), kd = undo.pop(), m = undo.pop(); m.x = x; m.y = y; m.kind = kd; } };
  let left = 0;                                  // tries this push() still has: a crowd in a dead end would ask thousands of times
  // set him down at (x, y) and push on whoever stands there; false and nothing changed when the chain ends at a wall
  function place(men, a, x, y, free, depth) {
    const n0 = undo.length; if (left <= 0) return false; left--; if (!free(x, y, a.z, a.slot)) return false;
    a.clr = false; if (!a.mk) mark(a); undo.push(a, a.kind, a.x, a.y); a.x = x; a.y = y; a.kind = "move"; const LIM = 2 * H - 0.01, n = men.length;
    for (let j = 0; j < n; j++) {
      const b = men[j], bx = b.x - x; if (bx >= LIM || bx <= -LIM) continue; const by = b.y - y; if (by >= LIM || by <= -LIM || b === a || b.dead || Math.abs(a.z - b.z) >= TALL) continue;
      let seen = false; for (let i = 0; i < undo.length; i += 4) if (undo[i] === b) { seen = true; break; } if (seen) continue;      // moved in this chain already: solved next tick
      if (depth <= 0) { back(n0); return false; }
      const ox = 2 * H - Math.abs(b.x - a.x) + 0.05, oy = 2 * H - Math.abs(b.y - a.y) + 0.05, sx = b.x >= a.x ? ox : -ox, sy = b.y >= a.y ? oy : -oy, first = ox < oy;
      if (!(place(men, b, b.x + (first ? sx : 0), b.y + (first ? 0 : sy), free, depth - 1) || place(men, b, b.x + (first ? 0 : sx), b.y + (first ? sy : 0), free, depth - 1))) { back(n0); return false; }
    }
    return true;
  }
  const WAYS = [0, 35, -35, 60, -60, 75, -75].map((a) => [Math.cos(a * D2R), Math.sin(a * D2R)]);
  const SPOTS = []; for (const f of [-130, -65, 0, 65, 130]) SPOTS.push([f, 102], [f, -102]); for (const l of [-50, 0, 50]) SPOTS.push([-184, l], [184, l]);
  // the nearest free spot round the hull; behind = none ahead of it
  function beside(S, men, a, free, behind) {
    let best = null, bd = 1e9; const w = S.v < 0 ? -1 : 1;
    for (const [f, l] of SPOTS) {
      if (behind && f * w > 70) continue; const x = S.x + f * S.c - l * S.s, y = S.y + f * S.s + l * S.c, d = Math.hypot(x - a.x, y - a.y); if (d >= bd) continue;
      let ok = true; for (const b of men) if (b !== a && !b.dead && Math.abs(b.x - x) < 33 && Math.abs(b.y - y) < 33) { ok = false; break; }
      if (ok && free(x, y, a.z, a.slot)) { bd = d; best = v3(x, y, a.z); }
    }
    return best;
  }
  const mark = (m) => { m.mk = true; m.s0 = m.x; m.s1 = m.y; m.s2 = m.z; m.s3 = m.dead; m.s4 = m.kind; m.s5 = m.vx; m.s6 = m.vy; m.s7 = m.vz; };
  const unmark = (m) => { m.x = m.s0; m.y = m.s1; m.z = m.s2; m.dead = m.s3; m.kind = m.s4; m.vx = m.s5; m.vy = m.s6; m.vz = m.s7; m.glide = false; };
  const toGood = (m) => { if (!m.good) return; if (m.ask) speed(m); m.x = m.gx; m.y = m.gy; if (m.gz > m.z) m.z = m.gz; m.vx = 0; m.vy = 0; m.vz = Math.max(0, m.vz); m.kind = "move"; m.wx = 0; m.wy = 0; };
  /** the tank goes back to where it was before solve(); hold = it keeps its speed (a stall of a few ticks) */
  function restore(S, hold) {
    const o = S.old; S.x = o.x; S.y = o.y; S.z = o.z; S.yaw = o.yaw; S.pitch = o.pitch; S.roll = o.roll; rebase(S); S.blocked = "man"; if (S.R) { const R = S.R; R.vx = R.vy = R.vz = R.wx = R.wy = R.wz = 0; } if (!hold) { S.impact = Math.max(S.impact, Math.abs(S.v)); S.v = 0; S.w = 0; } S.settled = false; return S;
  }
  // he is before the end that comes at him: he gets speed to the nearer side, from LEAD ticks before the touch. Speed only: the engine moves him and stops him at walls.
  // A side where he gets nowhere for STALL ticks is given up for the other one; both blocked = he is pushed on
  function glide(S, m, vf, hs, dt, now) {
    const P = S.spec, M = P.M; if (!M.GLIDE || hs <= M.CREEP) return;
    const c = S.c, s = S.s, f = (m.x - S.x) * c + (m.y - S.y) * s, l = -(m.x - S.x) * s + (m.y - S.y) * c, e = H * (Math.abs(c) + Math.abs(s)), ahead = (vf < 0 ? -f : f) - P.HL, room = P.HW + e + M.SKIN + 0.5;
    if (ahead < -24 || ahead > e + M.SKIN + hs * dt * M.LEAD || Math.abs(l) >= room) return;
    if (m.ask) speed(m);
    if (now - m.slAt > 0.3) { m.slSide = Math.abs(l) > 3 ? Math.sign(l) : Math.sign(m.oy * c - m.ox * s) || 1; m.slLost = 0; m.slFlip = 0; m.slV = 0; }
    else if (m.slAt !== now) { m.slLost = m.slSide * (l - m.slL) < 0.2 * m.slV * dt ? m.slLost + 1 : 0; if (m.slLost >= M.STALL) { m.slLost = 0; m.slFlip++; m.slSide = -m.slSide; } }
    m.slAt = now; m.slL = l; if (m.slFlip > 1) { m.slV = 0; return; } if (!m.mk) mark(m);
    const want = Math.min(M.GLIDE_MAX, hs + M.GLIDE, (room - m.slSide * l) / dt), k = m.slSide * (want - m.slSide * (m.vy * c - m.vx * s)); m.slV = want;
    if (m.slSide * k > 0) { m.vx -= s * k; m.vy += c * k; }
    const had = m.wt === now; m.wx = (had ? m.wx : 0) - s * m.slSide * want; m.wy = (had ? m.wy : 0) + c * m.slSide * want; m.wt = now; m.glide = true;
  }
  /** men = who may be touched, near this hull: farther than NEAR + 200 from it nobody has a part in it. out.all = everybody of this tick, when men is only a part of them */
  /** @type {any[]} */ const IN = [];           // the men within NEAR of the hull that push() works on
  function push(o, S, men, team, free, out) {
    const P = S.spec, M = P.M, dt = S.dt || STEP, now = out.now, R2 = M.NEAR * M.NEAR, x0 = S.x, y0 = S.y, N = men.length; let near = 0; RD = out.vel; IN.length = 0;
    for (let i = 0; i < N; i++) { const m = men[i]; m.mk = false; m.run0 = false; const dx = m.x - x0, dy = m.y - y0; if (m.friend) m.team = team; if ((m.in = !m.dead && dx * dx + dy * dy < R2)) { IN.push(m); near++; } }
    if (!near) return S;
    const ux = (S.x - o.x) / dt, uy = (S.y - o.y) / dt, vf = ux * S.c + uy * S.s, ow = wrap180(S.yaw - o.yaw) * D2R / dt, n0 = out.acts.length; let stop = 0, who = null; left = M.TRIES;
    // the hull stands still while it pushes: the sums of sat() and glide() that are the same for every man
    const c = S.c, s = S.s, ac = Math.abs(c), as = Math.abs(s), hm = H * (ac + as), L = P.HL + M.SKIN, Q = P.HW + M.SKIN, e0 = L + hm, e1 = Q + hm, e2 = L * ac + Q * as + H, e3 = L * as + Q * ac + H, av = Math.abs(vf), rolls = av > M.CREEP && M.GLIDE > 0, lead = hm + M.SKIN + av * dt * M.LEAD, room = P.HW + hm + M.SKIN + 0.5;
    for (let rep = 0; rep < 4 && !stop; rep++) {
      let any = false;
      for (let i = 0; i < near; i++) {
        const m = IN[i]; if (m.dead || (rep ? m.kind !== "move" : m.kind === "deck")) continue;       // after the first round only who was moved can touch the hull anew
        const dx = m.x - x0, dy = m.y - y0, f = dx * c + dy * s, l0 = -dx * s + dy * c, d0 = e0 - Math.abs(f), d1 = e1 - Math.abs(l0), d2 = e2 - Math.abs(dx), d3 = e3 - Math.abs(dy);
        if (d0 <= 0 || d1 <= 0 || d2 <= 0 || d3 <= 0) {
          if (!rep && rolls && l0 < room && l0 > -room) { const ahead = (vf < 0 ? -f : f) - P.HL; if (ahead >= -24 && ahead <= lead && m.z < S.z + 90 && m.z > S.z - 90) glide(S, m, vf, av, dt, now); }
          continue;
        }
        const base = deckZ(S, m.x, m.y), top = base + P.DECK; if (m.z >= top + 2 || m.z + UNDER <= base) continue; m.clr = false; if (m.ask) speed(m); ways(c, s, dx, dy, f, l0, d0, d1, d2, d3);
        const hx = ux - ow * (m.y - S.y), hy = uy + ow * (m.x - S.x);                                  // the hull's own speed where he is
        if (m.z > top - 8 || (m.vz < -30 && m.z > top - 34)) {                                         // the top: he slides off to the nearer side, never through the tank
          const l = l0, k = l >= 0 ? 1 : -1; if (free(m.x, m.y, top + 0.05, m.slot)) { if (!m.mk) mark(m); m.kind = "deck"; m.z = top + 0.05; m.vx = hx - S.s * k * M.SLIDE; m.vy = hy + S.c * k * M.SLIDE; m.vz = 0; continue; }
        }
        any = true; let hs = O[0].x * hx + O[0].y * hy, nx = O[0].x, ny = O[0].y; const D0 = O[0].d;
        for (let k = 1; k < 4; k++) if (O[k].d <= D0 + 12 && O[k].x * hx + O[k].y * hy > hs + 1) { hs = O[k].x * hx + O[k].y * hy; nx = O[k].x; ny = O[k].y; }      // at a corner: the face that comes at him
        if (!m.run0) {                                                                                 // once a tick and tank: running away helps for RUN seconds, running at it never counts against him
          m.run0 = true; m.run = hs >= M.HURT ? m.run + dt : Math.max(0, m.run - dt);
          const cs = m.run > M.RUN ? hs : hs - Math.max(0, nx * m.ox + ny * m.oy);
          if (m.team !== team && cs >= M.KILL) { if (!m.mk) mark(m); m.dead = true; out.acts.push({ slot: m.slot, kind: "kill", why: "run", x: m.x, y: m.y, z: m.z, dmg: 1000 }); continue; }
          if (m.team !== team && cs >= M.HURT && now - m.hurt >= M.COOL) { m.hurt = now; out.acts.push({ slot: m.slot, kind: "hurt", why: "run", x: m.x, y: m.y, z: m.z, dmg: Math.round(40 + 60 * (cs - M.HURT) / (M.KILL - M.HURT)) }); }
          m.shove = hs > M.CREEP && !M.GLIDE ? m.shove + dt : 0;
        }
        if (m.shove > M.SHOVE) { m.shove = 0; const g = beside(S, men, m, free, true); if (g) { if (!m.mk) mark(m); m.x = g.x; m.y = g.y; m.vx = 0; m.vy = 0; m.kind = "move"; continue; } }      // pushed ahead for a second: set down beside it
        const fast = 8 + Math.max(0, hs) * dt; let done = false;
        for (let r = 0; r < WAYS.length && !done; r++) for (let k = 0; k < 4 && !done; k++) {
          const q = O[k], wx = q.x, wy = q.y, wd = q.d; if (wd > D0 && wd > M.SQUEEZE + fast) break;
          const ca = WAYS[r][0], sa = WAYS[r][1], x = wx * ca - wy * sa, y = wx * sa + wy * ca, far = (wd + 0.02) / ca; if (r && far > M.SQUEEZE + 12) continue;
          undo.length = 0; if (!place(men, m, m.x + x * far, m.y + y * far, free, M.CHAIN)) continue;
          done = true; const vn = m.vx * wx + m.vy * wy, hn = Math.max(0, hx * wx + hy * wy) + 20; if (vn < hn) { m.vx += wx * (hn - vn); m.vy += wy * (hn - vn); } m.wx = wx * hn; m.wy = wy * hn; m.wt = now;
        }
        if (done) { if (!rep) glide(S, m, vf, hs, dt, now); continue; }
        m.pinned = true; if (left <= 0) { m.pin += dt * 1.25; stop = 1; who = m; out.capped = (out.capped || 0) + 1; break; }      // no more tries: the tank waits a tick, nobody is crushed for it
        m.stuck++; const sp = Math.max(Math.abs(hs), Math.sqrt(hx * hx + hy * hy));     // nowhere to go
        if (m.team !== team && sp > M.CREEP) { if (m.stuck < M.HOLD) { stop = 1; break; } if (!m.mk) mark(m); m.dead = true; out.acts.push({ slot: m.slot, kind: "kill", why: "pin", x: m.x, y: m.y, z: m.z, dmg: 1000 }); continue; }
        m.pin += dt * 1.25; stop = 2; who = m; break;
      }
      if (!any) break;
      if (rep === 3 && !stop) for (let i = 0; i < men.length; i++) { const m = men[i]; if (m.in && !m.dead && m.kind !== "deck" && inHull(S, m.x, m.y, m.z, 0)) { stop = 2; who = m; break; } }
    }
    if (!stop) return S;
    // the tank stays where it was, everybody is back at his place; a man pinned for too long is set down beside it
    out.acts.length = n0; const all = out.all || men; for (let i = 0; i < all.length; i++) all[i].glide = false; for (let i = 0; i < N; i++) if (men[i].mk) unmark(men[i]); const sp = Math.max(80, Math.abs(vf)); restore(S, stop === 1); out.halts = (out.halts || 0) + 1;
    for (let i = 0; i < men.length; i++) { const m = men[i]; if (m.in && !m.dead && m.kind !== "deck" && m.z < S.z + 90 && m.z > S.z - 90) glide(S, m, vf, sp, dt, now); }      // everybody before it steps aside at a brisk walk
    if (who && who.pin > M.EJECT) { const g = beside(S, men, who, free, false); if (g) { who.x = g.x; who.y = g.y; who.vx = 0; who.vy = 0; who.kind = "move"; who.pin = 0; who.stuck = 0; } }
    for (let i = 0; i < men.length; i++) { const m = men[i]; if (m.in && !m.dead && m.kind !== "deck" && inHull(S, m.x, m.y, m.z, M.SKIN * 0.5)) toGood(m); }
    return S;
  }
  /** after push() for all: nobody may be inside ANY hull. Who still is sends the tanks round him back, and himself to his last good place. tanks: S[] */
  function settle(tanks, men, out) {
    const nt = tanks.length, inside = (m) => { const x = m.x, y = m.y; for (let i = 0; i < nt; i++) { const S = tanks[i], dx = S.x - x; if (dx >= 200 || dx <= -200) continue; const dy = S.y - y; if (dy < 200 && dy > -200 && inHull(S, x, y, m.z, 0)) return true; } return false; };
    RD = out.vel; let clean = false;               // clean: the first look found nobody inside, and nothing has moved since
    for (let pass = 0; pass < 2; pass++) {
      let bad = false;
      for (let i = 0; i < men.length; i++) {
        const m = men[i]; if (m.dead || m.kind === "deck" || (m.clr && !out.halts && !out.both) || !inside(m)) continue;      // clr: no hull touched him, and none was set back: he is in none
        bad = true; out.both = (out.both || 0) + 1; for (const S of tanks) if (!S.rig && Math.hypot(S.x - m.x, S.y - m.y) < 260 && S.blocked !== "man") restore(S, false); toGood(m);
      }
      if (!bad) { clean = !pass; break; }
    }
    for (let i = 0; i < men.length; i++) {
      const m = men[i]; if (!m.pinned) { m.pin = Math.max(0, m.pin - 0.004); m.stuck = 0; } if (m.dead) continue; const deck = m.kind === "deck";
      if (m.kind && (deck || Math.abs(m.x - m.px) + Math.abs(m.y - m.py) + Math.abs(m.z - m.pz) > 0.01)) { if (m.ask) speed(m); out.acts.push({ slot: m.slot, kind: m.kind, x: m.x, y: m.y, z: m.z, vx: m.vx, vy: m.vy, vz: m.vz, dmg: 0 }); }
      else if (m.glide) out.acts.push({ slot: m.slot, kind: "glide", x: m.x, y: m.y, z: m.z, vx: m.vx, vy: m.vy, vz: m.vz, dmg: 0 });
      if ((clean && !deck) || !inside(m)) { m.gx = m.x; m.gy = m.y; m.gz = m.z; m.good = true; }
    }
    return out;
  }

  // ---------------------------------------------------------------- two hulls. ka, kb = weights; env as in solve(): the one with a wall behind it does not give way
  function pair(a, b, env, ka, kb) {
    let rel = 0; const P = a.spec;
    for (let pass = 0; pass < 2; pass++) {
      const dx = b.x - a.x, dy = b.y - a.y; if (dx * dx + dy * dy > 335 * 335 || Math.abs(b.z - a.z) > P.HH) return rel;
      let best = 1e9, nx = 0, ny = 0;
      for (let k = 0; k < 4; k++) {
        const S = k < 2 ? a : b, x = k & 1 ? -S.s : S.c, y = k & 1 ? S.c : S.s, d = dx * x + dy * y;
        const e = P.HL * (Math.abs(a.c * x + a.s * y) + Math.abs(b.c * x + b.s * y)) + P.HW * (Math.abs(-a.s * x + a.c * y) + Math.abs(-b.s * x + b.c * y)) - Math.abs(d);
        if (e <= 0) return rel; if (e < best) { best = e; const s = d < 0 ? -1 : 1; nx = x * s; ny = y * s; }
      }
      const need = a.rig || b.rig ? Math.min(best + 0.05, 8) : best + 0.05, fits = (S, k) => { skip = S.ignore; return worst(P, S.x + nx * need * k, S.y + ny * need * k, S.c, S.s) <= 1; };
      let sa = (kb || 1) / ((ka || 1) + (kb || 1)), sb = 1 - sa; rel = Math.max(rel, 0.01);
      const fa = a.c * nx + a.s * ny, fb = b.c * nx + b.s * ny, va = a.v * fa, vb = b.v * fb, slow = P.cfg.PAIR.PUSH;
      if (va > 0 && vb > -1 && va > vb) { sb = Math.max(sb, Math.min(1, (Math.min(va, slow) - vb) / (va - vb))); sa = 1 - sb; }      // one that stands is shoved on slowly, however heavy it is
      else if (vb < 0 && va < 1 && va > vb) { sa = Math.max(sa, Math.min(1, (va - Math.max(vb, -slow)) / (va - vb))); sb = 1 - sa; }
      if (env) {
        E = env;
        if (!fits(a, -sa) || !fits(b, sb)) {
          if (fits(a, -1)) { sa = 1; sb = 0; } else if (fits(b, 1)) { sa = 0; sb = 1; } else { restore(a, false); restore(b, false); a.blocked = b.blocked = "tank"; return Math.max(rel, 1); }
        }
      }
      const r = Math.max(0, va - vb); rel = Math.max(rel, r);
      if (r > 0) { const vc = !sb ? 0 : !sa ? va : va * sb + vb * sa; a.v += (vc - va) * fa; b.v += (Math.max(vc, vb) - vb) * fb; }
      a.x -= nx * need * sa; a.y -= ny * need * sa; b.x += nx * need * sb; b.y += ny * need * sb; if (sa) { a.moved = true; a.settled = false; } if (sb) { b.moved = true; b.settled = false; }
      if (!a.blocked) a.blocked = "tank"; if (!b.blocked) b.blocked = "tank"; if (r > 5) { a.impact = Math.max(a.impact, r); b.impact = Math.max(b.impact, r); }
    }
    return rel;
  }

  // ---------------------------------------------------------------- where a crewman gets out: twelve places, the sides first
  const OUT = [[60, 102], [-20, 102], [-100, 102], [60, -102], [-20, -102], [-100, -102], [-184, 0], [-184, 45], [-184, -45], [184, 0], [184, 45], [184, -45]];
  const FIRST = { driver: [0, 1, 3, 4, 2, 5, 6, 7, 8, 9, 10, 11], mg: [1, 4, 2, 5, 6, 7, 8, 0, 3, 9, 10, 11] };
  // round a hull in a hole or on its side: the same places and a ring farther out, on the ground that is there, up to 150 u above it or below; last the deck behind the turret
  const FAR = [[60, 150], [-60, 150], [60, -150], [-60, -150], [-240, 0], [240, 0], [-240, 70], [-240, -70], [0, 210], [0, -210]];
  function exits(S, seat, height) {
    if (S.rig) {
      const L = [], m = mid(S), u = S.B.u.z; for (const q of [...(FIRST[seat && seat.key] || FIRST.driver).map((i) => OUT[i]), ...FAR]) { const x = m.x + q[0] * S.c - q[1] * S.s, y = m.y + q[0] * S.s + q[1] * S.c, g = height ? height(x, y) : NaN; if (Math.abs(g - m.z) < 150) L.push(v3(x, y, g)); }
      if (u > 0.75) for (const f of [-100, 110]) L.push(local(S, S.B, [f, 0, S.spec.DECK + 4 + 16 * (1 - u) / 0.25])); return L;
    }
    return (FIRST[seat && seat.key] || FIRST.driver).map((i) => { const f = OUT[i][0], l = OUT[i][1], x = S.x + f * S.c - l * S.s, y = S.y + f * S.s + l * S.c, g = height ? height(x, y) : NaN, b = deckZ(S, x, y); return v3(x, y, Number.isFinite(g) && Math.abs(g - b) < 80 ? g : b); });
  }
  return { SPEC, make, put, step, solve, fit, body, mid, within, fall, tilt, turret, turretPose, barrelPose, muzzle, mgPose, mgPos, parts, boxes, face, man, push, settle, restore, pair, exits, inHull, sat, spin, boxPen, rebase, deckZ };
})();
