// arms.mjs: two-bone arms for a rider made of separate props, as plain functions (no engine call), and the turning bar they reach for. Reference for the map script; `node arms.mjs` tests it.
// Vectors are [x, y, z] in ONE space, best the bike's own (origin on the ground between the wheels, +x forward, +y left, +z up); a basis is { f, l, u } = forward, left, up as columns.
// The prop of an arm bone has its origin at its upper joint, +x along the bone to the next joint, +y = the elbow's hinge. The hand's prop has its origin in the middle of the grip and the bike's axes at steer 0.
// AI-generated (Claude) for skink52.
const D = Math.PI / 180, sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], len = (a) => Math.sqrt(dot(a, a)), unit = (a) => { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };

// turns v about the unit axis k by deg (right-handed: + is to the left about an upward axis)
export function spin(v, k, deg) { const c = Math.cos(deg * D), s = Math.sin(deg * D), d = dot(v, k) * (1 - c), x = cross(k, v); return [v[0] * c + x[0] * s + k[0] * d, v[1] * c + x[1] * s + k[1] * d, v[2] * c + x[2] * s + k[2] * d]; }
export const spinAbout = (p, o, k, deg) => add(o, spin(sub(p, o), k, deg));

/** Where the elbow goes, and how both bones stand. sh = shoulder joint, wr = wrist joint, pole = a point the elbow points at, a and b = lengths of upper and lower arm.
 * Answers { el, up, lo, gap }: the elbow, the two bases, and how many u the arm is too short (the elbow is then straight; move the upper arm by `slide` to close it: the shoulder's overlap hides up to 2.5 u).
 * Never NaN: a wrist on the shoulder or a pole on the line gives some elbow, not none. */
export function armSolve(sh, wr, pole, a, b) {
  const w = sub(wr, sh), far = len(w), dir = far > 1e-4 ? unit(w) : [1, 0, 0], most = (a + b) * 0.999, least = Math.abs(a - b) + 0.05, d = Math.min(most, Math.max(least, far));
  let n = sub(pole, sh); n = add(n, dir, -dot(n, dir)); if (len(n) < 1e-3) { n = Math.abs(dir[2]) < 0.9 ? [0, 0, -1] : [0, 1, 0]; n = add(n, dir, -dot(n, dir)); } n = unit(n);      // square to shoulder - wrist, towards the pole
  const x = (a * a - b * b + d * d) / (2 * d), h = Math.sqrt(Math.max(0, a * a - x * x)), gap = Math.max(0, far - most), slide = [dir[0] * gap, dir[1] * gap, dir[2] * gap], s0 = add(sh, slide), el = add(add(s0, dir, x), n, h);
  const y = unit(cross(n, dir)), basis = (f) => ({ f, l: y, u: cross(f, y) });      // the hinge is square to the arm's plane, so it is the same for both bones
  return { el, up: basis(unit(sub(el, s0))), lo: basis(unit(sub(add(s0, dir, d), el))), gap, slide };
}
/** engine angles of a basis: pitch + is nose down, yaw + is to the left, roll + is to the right side down (as QAngle) */
export function anglesOf({ f, l, u }) { const p = Math.asin(Math.max(-1, Math.min(1, -f[2]))); return Math.abs(f[2]) > 0.99999 ? { pitch: p / D, yaw: Math.atan2(-l[0], l[1]) / D, roll: 0 } : { pitch: p / D, yaw: Math.atan2(f[1], f[0]) / D, roll: Math.atan2(l[2], u[2]) / D }; }
export function basisOf({ pitch, yaw, roll }) { const [sp, cp, sy, cy, sr, cr] = [pitch, yaw, roll].flatMap((x) => [Math.sin(x * D), Math.cos(x * D)]); return { f: [cp * cy, cp * sy, -sp], l: [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, sr * cp], u: [cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp] }; }

/** Way B, the one that is used: the carrier's clip for a driver, and the angle the bar must be drawn at so that it lies in his hands. body = letter of his uniform (ride_clips.json "body"; not in there: "S");
 * steer and lean in degrees, + = to the left (S.steer, S.lean). Answers { clip, steer }. */
const LEAN_STEP = 38 / 6, two = (n) => (n < 10 ? "0" : "") + n;
export function driverClip(body, steer, lean) {
  const c = (x, m) => (x < -m ? -m : x > m ? m : x), i = Math.round(c(steer || 0, 40) / 2), a = Math.abs(i * 2), l = c(Math.round((lean || 0) / LEAN_STEP), a <= 14 ? 6 : a <= 24 ? 4 : 2); return { clip: "d" + body + "_s" + two(i + 20) + "_l" + two(l + 6), steer: i * 2 || 0 };
}
export const passengerClip = (body, lean) => "p" + body + "_l" + two(Math.max(-6, Math.min(6, Math.round((lean || 0) / LEAN_STEP))) + 6);

/** Way A. All six arm props of a driver for a steer angle, in the bike's own space. R = one side's block of rider_parts.json: { pivot, axis, L: { shoulder, wrist (at steer 0), grip, pole, a, b }, R }.
 * Answers { L: { uarm: { p, B }, farm, hand, gap }, R }. The script then carries p and B into the world with the bike's own basis, once a tick and only when the steer changed. */
export function driverArms(R, steer) {
  const out = {}; for (const s of ["L", "R"]) {
    const A = R[s], wr = spinAbout(A.wrist, R.pivot, R.axis, steer), g = spinAbout(A.grip, R.pivot, R.axis, steer), turn = (v) => spin(v, R.axis, steer), q = armSolve(A.shoulder, wr, A.pole, A.a, A.b);
    out[s] = { uarm: { p: add(A.shoulder, q.slide), B: q.up }, farm: { p: q.el, B: q.lo }, hand: { p: g, B: { f: turn([1, 0, 0]), l: turn([0, 1, 0]), u: turn([0, 0, 1]) } }, gap: q.gap };
  }
  return out;
}

if (typeof process !== "undefined" && process.argv[1] && /arms\.mjs$/.test(process.argv[1])) {
  let bad = 0, n = 0, worst = 0; const ok = (c, t) => { n++; if (!c) { bad++; if (bad < 12) console.log("FAIL", t); } }, rnd = (a, b) => a + Math.random() * (b - a), near = (a, b, e = 1e-6) => len(sub(a, b)) < e;
  for (let i = 0; i < 20000; i++) {
    const sh = [rnd(-9, 9), rnd(-9, 9), rnd(40, 60)], wr = [rnd(-30, 30), rnd(-30, 30), rnd(20, 70)], pole = [rnd(-40, 40), rnd(-40, 40), rnd(0, 80)], a = rnd(9, 13), b = rnd(9, 13), q = armSolve(sh, wr, pole, a, b), s = add(sh, q.slide), far = len(sub(wr, sh));
    ok(Math.abs(len(sub(q.el, s)) - a) < 1e-6, "upper arm length"); if (far > Math.abs(a - b) + 0.05) { const e = Math.abs(len(sub(wr, q.el)) - b); worst = Math.max(worst, e); ok(e < (q.gap > 0 ? 0.03 : 1e-6), "lower arm length " + e); }
    for (const B of [q.up, q.lo]) { ok(Math.abs(dot(B.f, B.l)) < 1e-9 && Math.abs(len(B.f) - 1) < 1e-9 && near(cross(B.f, B.l), B.u), "right-handed basis"); const C = basisOf(anglesOf(B)); ok(near(C.f, B.f, 1e-4) && near(C.l, B.l, 1e-4) && near(C.u, B.u, 1e-4), "angles and back"); }
    ok(near(q.up.l, q.lo.l), "one hinge"); const dir = unit(sub(wr, sh)), side = (p) => { const v = sub(p, sh); return add(v, dir, -dot(v, dir)); }; ok(dot(side(q.el), side(pole)) >= -1e-6, "elbow on the pole's side");
  }
  for (const [s, w, p] of [[[0, 0, 0], [0, 0, 0], [0, 0, 0]], [[0, 0, 0], [10, 0, 0], [5, 0, 0]], [[0, 0, 0], [0, 0, 22], [0, 0, 9]], [[0, 0, 0], [99, 0, 0], [0, 9, 0]]]) { const q = armSolve(s, w, p, 11, 11), a = anglesOf(q.up); ok([...q.el, ...q.up.f, ...q.lo.f, a.pitch, a.yaw, a.roll].every(Number.isFinite), "finite " + JSON.stringify([s, w, p])); }
  // way B: every clip the script can ask for is one that rigs.mjs writes
  const has = new Set(); for (let d = -40; d <= 40; d += 2) { const m = Math.abs(d) <= 14 ? 6 : Math.abs(d) <= 24 ? 4 : 2; for (let l = -m; l <= m; l++) has.add(`dW_s${String(d / 2 + 20).padStart(2, "0")}_l${String(l + 6).padStart(2, "0")}`); } ok(has.size === 365, "365 clips a body, not " + has.size);
  for (let i = 0; i < 20000; i++) { const s = rnd(-60, 60), l = rnd(-50, 50), c = driverClip("W", s, l); ok(has.has(c.clip) && Math.abs(c.steer - Math.max(-40, Math.min(40, s))) <= 1.0001, "clip " + c.clip); ok(/^pE_l(0\d|1[0-2])$/.test(passengerClip("E", l)), "passenger"); } ok(driverClip("E", 0, 0).clip === "dE_s20_l06" && driverClip("E", NaN, undefined).clip === "dE_s20_l06", "straight on");
  // small steps of the bar make small steps of the arm: no elbow that flips
  const M = { pivot: [13.05, 0, 34], axis: [-0.45399, 0, 0.89101], L: { shoulder: [-3, 7, 54], wrist: [6.5, 14, 44], grip: [9.5, 14.5, 41.5], pole: [-2, 26, 36], a: 11, b: 11 }, R: { shoulder: [-3, -7, 54], wrist: [6.5, -14, 44], grip: [9.5, -14.5, 41.5], pole: [-2, -26, 36], a: 11, b: 11 } };
  let was = null, step = 0, gap = 0; for (let d = -40; d <= 40; d += 0.5) { const q = driverArms(M, d); for (const s of "LR") { gap = Math.max(gap, q[s].gap); if (was) step = Math.max(step, len(sub(q[s].farm.p, was[s].farm.p))); } was = q; } ok(step < 0.5, "elbow jumps " + step);
  const t0 = performance.now(); for (let i = 0; i < 100000; i++) driverArms(M, (i % 81) - 40); const us = (performance.now() - t0) / 100;
  const L = driverArms(M, 20), R = driverArms(M, -20); ok(near([L.L.farm.p[0], -L.L.farm.p[1], L.L.farm.p[2]], R.R.farm.p, 1e-9), "left and right are mirror images");
  console.log(`${n} checks, ${bad} failed; elbow moves at most ${step.toFixed(2)} u for half a degree of steer, arm too short by at most ${gap.toFixed(2)} u; ${us.toFixed(2)} us for both arms in node`); process.exit(bad ? 1 : 0);
}
