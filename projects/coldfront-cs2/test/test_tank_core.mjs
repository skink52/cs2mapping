// The tank core (src/31_tank_core.js) against both research test sets: the streets of g3 and the yard of the tank lab, plus men against hulls.
// node test/test_tank_core.mjs [seed=1] [quick]      time: node --jitless test/test_tank_core.mjs time
// AI-generated (Claude) for skink52. "Simulated": no CS2 here.
import { loadCore, boxWorld, bake, box, trueDepth, PLACES, many, rng, wrap, D2R, DT } from "./test_tank_world.mjs";
const args = process.argv.slice(2), seed0 = +(args.find((a) => /^\d+$/.test(a)) || 1), quick = args.includes("quick"), timing = args.includes("time");
const K = loadCore(), { TC, CONFIG, v3 } = K, spec = TC.SPEC(CONFIG.TANK), D = CONFIG.TANK.DRIVE, M = CONFIG.TANK.MEN; const t00 = Date.now();
let pass = 0, fail = 0; const r1 = (x) => Math.round(x * 10) / 10, r2 = (x) => Math.round(x * 100) / 100;
const ok = (n, c, x) => { if (c) pass++; else fail++; console.log(`${c ? "ok  " : "FAIL"} ${n}${x === undefined ? "" : `  (${x})`}`); };
const T = (x, y, yaw, z = 0) => TC.make(spec, { x, y, z, yaw }), B0 = [-3000, -3000, 3000, 3000];
const W = (boxes = [], height, bounds = B0) => { const w = boxWorld(bounds, boxes, height), g = bake(w, 24, 4); return Object.assign(w, { env: { clear: g.clear, surf: () => 1, boxes: [] }, ground: g.height }); };
const OPEN = { height: () => 0, ground: () => 0, solidTop: () => 0, env: { clear: () => 999, surf: () => 1, boxes: [] } };
const FWD = { fwd: 1, turn: 0 };
function run(S, w, secs, inp, o = {}) {
  const dt = 1 / (o.hz || 64), m = { t: 0, dz: 0, pv: 0, step: 0 };
  for (let i = 0; i < secs / dt - 1e-9; i++) { const z = S.z, p = S.pitch, x = S.x, y = S.y; TC.solve(S, typeof inp === "function" ? inp(S, i * dt) : inp, dt, w.env); TC.fit(S, dt, w.ground); m.t += dt; m.dz = Math.max(m.dz, Math.abs(S.z - z)); m.pv = Math.max(m.pv, Math.abs(S.pitch - p) / dt); m.step = Math.max(m.step, Math.hypot(S.x - x, S.y - y)); if (o.each) o.each(S, m.t); if (o.until && o.until(S)) break; }
  return m;
}
const hold = (v) => (S) => ({ fwd: S.v < v ? 1 : 0.3, turn: 0 });

if (timing) {      // solve + fit in one of the tight streets, jitless
  const w = PLACES["corner 90, 440"](), g = bake(w), env = { clear: g.clear, surf: g.surf, boxes: [] }, S = T(-800, 0, 0), a = [], b = []; let k = 0;
  for (let i = 0; i < 6000; i++) { const inp = { fwd: i % 1200 < 700 ? 1 : -1, turn: Math.sin(i / 90) }; const t0 = process.hrtime.bigint(); TC.solve(S, inp, DT, env); const t1 = process.hrtime.bigint(); TC.fit(S, DT, g.height); const t2 = process.hrtime.bigint(); if (S.touch) k++; a.push(Number(t2 - t0) / 1000); b.push(Number(t2 - t1) / 1000); }
  const q = (L, p) => r1(L.slice().sort((x, y) => x - y)[Math.floor(L.length * p)]); console.log(`solve + fit: median ${q(a, 0.5)} us, p95 ${q(a, 0.95)}, p99 ${q(a, 0.99)}; fit alone ${q(b, 0.5)}; ${k} of 6000 ticks at a wall`);
  const men = [], s2 = T(0, 0, 0), out = { acts: [], now: 0 }, c = []; s2.v = 100; for (let i = 0; i < 8; i++) men.push({}); for (let n = 0; n < 2000; n++) { out.now = n * DT; out.acts.length = 0; TC.solve(s2, FWD, DT, OPEN.env); men.forEach((m, i) => TC.man(m, i, s2.x + 175 + (i % 4) * 34, s2.y - 60 + 40 * (i >> 1), 0, 0, 0, 0, 2, out.now)); const t0 = process.hrtime.bigint(); TC.push(s2.old, s2, men, 2, () => true, out); TC.settle([s2], men, out); c.push(Number(process.hrtime.bigint() - t0) / 1000); }
  console.log(`push + settle, 8 men at the bow: median ${q(c, 0.5)} us, p95 ${q(c, 0.95)}`); process.exit(0);
}
// ---------------------------------------------------------------- g3: streets, three drivers
{
  const wall = [], n = quick ? 8 : 40, clean = {};
  for (const [name, f] of Object.entries(PLACES)) {
    const w = f(), g = bake(w), env = { clear: g.clear, surf: g.surf, boxes: [] };
    const core = { start: (x, y, yaw) => T(x, y, yaw), fits: (S) => { const x = S.x, y = S.y; TC.solve(S, {}, DT, env); return Math.hypot(S.x - x, S.y - y) < 0.1; }, step: (S, i, dt) => TC.solve(S, i, dt, env), xy: (S) => S };
    for (const mode of ["pp", "human", "reckless"]) { const r = many(w, core, mode, mode === "pp" ? 1 : n); clean[name + mode] = r.clean; if (r.through < 1 || r.stuck || r.depth > 10 || r.step > 6.5 || (mode === "pp" && r.clean < 1)) wall.push(`${name} ${mode}: through ${r.through} stuck ${r.stuck} deep ${r.depth} step ${r1(r.step)}`); }
  }
  ok(`g3 streets: ${Object.keys(PLACES).length} places, three drivers, all through, never stuck, at most 10 u deep, the good driver touches nothing`, !wall.length, wall.join("; ") || undefined);
  ok("g3: a person takes the 420 corner clean 6 times of 10, the 520 one always", clean["corner 90, 420human"] >= 0.6 && clean["corner 90, 520human"] === 1, `${clean["corner 90, 420human"]} ${clean["corner 90, 520human"]}`);
}
{ // any pose of a tight place that is free can be driven out of
  const R = rng(seed0), bad = []; let n = 0, deep = 0;
  for (const name of ["corner 90, 440", "wagon gap 300", "gate 260 after a corner", "street 260"]) { const w = PLACES[name](), g = bake(w), env = { clear: g.clear, surf: g.surf, boxes: [] };
    for (let k = 0; k < (quick ? 40 : 160); k++) { const x = w.box[0] + R() * (w.box[2] - w.box[0]), y = w.box[1] + R() * (w.box[3] - w.box[1]), S = T(x, y, R() * 360 - 180); if (trueDepth(w, S) > 0) continue; TC.solve(S, {}, DT, env); n++; let far = 0; const x0 = S.x, y0 = S.y, a0 = S.yaw; let turned = 0;
      for (const [f, t] of [[1, 0], [-1, 0], [0, 1], [1, 1], [-1, -1], [0, -1], [1, -1], [-1, 1]]) for (let i = 0; i < 64; i++) { TC.solve(S, { fwd: f, turn: t }, DT, env); far = Math.max(far, Math.hypot(S.x - x0, S.y - y0)); turned = Math.max(turned, Math.abs(wrap(S.yaw - a0))); if (i % 8 === 0) deep = Math.max(deep, trueDepth(w, S)); }
      if (far < 40 && turned < 15) bad.push(`${name} ${r1(x)} ${r1(y)}`); } }
  ok(`g3: ${n} random free poses, none is a trap`, !bad.length && deep <= 10, `deepest ${deep}; ${bad.slice(0, 3).join("; ")}`);
}
// ---------------------------------------------------------------- speed, tick rate, junk
{
  const S = T(0, 0, 0); let t95 = 0; run(S, OPEN, 12, FWD, { each: (q, s) => { if (!t95 && q.v > 0.95 * D.STREET) t95 = s; } }); ok("95 % of the top speed in 1.2-3 s, straight and flat", t95 > 1.2 && t95 < 3 && Math.abs(S.y) < 1e-6 && Math.abs(S.z) < 0.01, r2(t95) + " s");
  const x = S.x, m = run(S, OPEN, 3, { stop: true }, { until: (q) => !q.v }); ok("brakes from 300 in under 1 s", m.t < 1 && S.x - x < 130, `${r2(m.t)} s, ${r1(S.x - x)} u`);
  const top = (sf, inp) => { const q = T(0, 0, 0); run(q, { ...OPEN, env: { ...OPEN.env, surf: () => sf } }, 9, inp); return Math.round(q.v); }; ok("field, street, road, reverse, slow, limp", top(0, FWD) === 240 && top(1, FWD) === 300 && top(2, FWD) === 400 && top(1, { fwd: -1 }) === -150 && top(1, { fwd: 1, slow: true }) === 110 && top(1, { fwd: 1, k: 0.35 }) === 105, [top(0, FWD), top(1, FWD), top(2, FWD), top(1, { fwd: -1 })].join(" "));
  const p = T(0, 0, 0); run(p, OPEN, 1.5, { turn: 1 }); const y = p.yaw, L = p.distL, Q = p.distR; run(p, OPEN, 1, { turn: 1 }); ok("pivot at 45 deg/s on the spot, tracks opposite", Math.abs(wrap(p.yaw - y) - 45) < 1 && p.distL < L - 30 && p.distR > Q + 30 && Math.hypot(p.x, p.y) < 0.01);
  const f = T(0, 0, 0); run(f, OPEN, 5, { fwd: 1, turn: 1 }); const y1 = f.yaw; run(f, OPEN, 1, { fwd: 1, turn: 1 }); ok("full turn costs speed and turn rate", f.v < 0.6 * D.STREET && wrap(f.yaw - y1) < 45 && wrap(f.yaw - y1) > 30, `${r1(f.v)} u/s, ${r1(wrap(f.yaw - y1))} deg/s`);
  const pose = (hz) => { const q = T(0, 0, 0), w = W([box(420 + 48, 0, 0, 48, 2900, 160)]); run(q, { ...w, ground: () => 0 }, 6, (_, s) => s < 1.2 ? FWD : s < 4 ? { fwd: 1, turn: 0.7 } : { stop: true }, { hz }); return q; }, a = pose(64), len = Math.hypot(a.x, a.y), d = [32, 128].map((h) => { const b = pose(h); return Math.hypot(b.x - a.x, b.y - a.y) / len; }); ok("32 and 128 ticks end within 5 % of 64", d.every((v) => v < 0.05), d.map((v) => r2(v * 100) + " %").join(", "));
  const c = T(0, 0, 0); c.v = 300; TC.solve(c, FWD, 5, OPEN.env); ok("dt clamped to 0.05", c.x < 300 * 0.0531); const s = JSON.stringify([c.x, c.y, c.yaw, c.v]); for (const dt of [0, -1, NaN]) TC.solve(c, FWD, dt, OPEN.env); ok("dt 0, negative, NaN: nothing", JSON.stringify([c.x, c.y, c.yaw, c.v]) === s);
  for (const i of [{ fwd: NaN, turn: undefined }, {}, { fwd: 9e9, turn: -9e9 }]) { TC.solve(c, i, DT, OPEN.env); TC.fit(c, DT, () => NaN); TC.turret(c, DT, { x: NaN, y: 0, z: 0 }); TC.turret(c, DT, { x: c.x, y: c.y, z: c.z }); } ok("junk makes no NaN", [c.x, c.y, c.z, c.yaw, c.pitch, c.roll, c.v, c.w, c.tyaw, c.gpitch].every(Number.isFinite) && Math.abs(c.v) <= 330);
}
// ---------------------------------------------------------------- kerbs and ramps
{
  const bad = []; let dz = 0, pv = 0;
  for (const h of [8, 16, 24]) for (const v of [60, 150, 300]) { const w = W([], (x) => (x > 600 && x < 700 ? h : 0)), S = T(250, 0, 0); S.v = v; const m = run(S, w, 900 / v, v === 300 ? FWD : hold(v)); dz = Math.max(dz, m.dz); pv = Math.max(pv, m.pv); if (S.x < 900 || m.dz > 2.5 || m.pv > 91) bad.push(`${h}@${v} x ${r1(S.x)} dz ${r2(m.dz)}`); }
  ok("kerbs of 8, 16, 24 at 60, 150, 300: over, no jolt", !bad.length, bad[0] || `${r2(dz)} u and ${r2(pv / 64)} deg in a tick`);
  const rb = []; for (const deg of [10, 20, 30]) { const k = Math.tan(deg * D2R), w = W([], (x) => Math.max(0, Math.min(300, (x - 200) * k))), S = T(-200, 0, 0); run(S, w, 14, FWD, { until: (q) => q.z > 200 }); const p = S.pitch, z = S.z, v = S.v; run(S, w, 1.5, { stop: true }); const x = S.x; run(S, w, 5, {}); if (z < 200 || Math.abs(p + deg) > 2 || Math.abs(S.x - x) > 1 || v < 60) rb.push(`${deg}: z ${r1(z)} pitch ${r1(p)} v ${r1(v)} drift ${r1(S.x - x)}`); }
  ok("ramps of 10, 20, 30 deg climbed, held at rest", !rb.length, rb.join("; ") || undefined);
  const k = Math.tan(40 * D2R), S = T(-200, 0, 0); run(S, W([], (x) => Math.max(0, Math.min(900, (x - 200) * k))), 10, FWD); ok("40 deg refused", S.z < 300, `height ${r1(S.z)}`);
  const c = T(0, 0, 0), w = W([], (x, y) => y * Math.tan(12 * D2R)); run(c, w, 3, {}); ok("side slope: rolls to it, left side up", Math.abs(c.roll - 12) < 1 && Math.abs(c.pitch) < 0.5, `roll ${r1(c.roll)}`);
}
// ---------------------------------------------------------------- walls
{
  const w = { ...W([box(640, 0, 0, 40, 2900, 160)]), ground: () => 0 }; let deep = 0; const bad = [];
  for (let a = -90; a <= 90; a += 5) { const S = T(300, 0, a), imp = []; S.v = 200; let y3 = 0; run(S, w, 5, FWD, { each: (q, s) => { if (Math.round(s * 64) % 8 === 0) deep = Math.max(deep, trueDepth(w, q)); if (s <= 3) y3 = q.y; if (q.impact) imp.push(q.impact); } }); const v = Math.abs(S.y - y3) / 2; if ((Math.abs(a) >= 25 && v < 15) || S.x > 600 || imp.length > 3) bad.push(`${a}: ${r1(v)} u/s, ${imp.length} thuds, x ${r1(S.x)}`); }
  ok("slides along a wall at every angle, at most 6 u deep, few thuds", !bad.length && deep <= 6, `deepest ${deep}; ${bad.slice(0, 3).join("; ")}`);
  const h = T(300, 0, 0); let n = 0; h.v = 300; run(h, w, 4, FWD, { each: (q) => { if (q.impact) n++; } }); ok("head-on: stands at the wall after one thud", n === 1 && h.v < 5 && h.x + 150 < 602 && h.x + 150 > 585, `nose ${r1(h.x + 150)} of 600, ${n}`); run(h, w, 3, { turn: 1 }); ok("  and can turn out of it", h.yaw > 60, r1(h.yaw));
  const after = (deg, hz) => { const a = deg * D2R, S = T(600 - 73 * Math.cos(a) - 200 * Math.sin(a), -1000, 90 - deg); S.v = 300; let v = 0; run(S, w, 4, FWD, { hz, each: (q) => { if (!v && q.touch) v = q.v; }, until: () => v }); return v; }, V = []; let up = 0, off = 0; for (let a = 2; a <= 40; a += 2) { const v = after(a, 64); if (V.length && v > V[V.length - 1] + 3) up++; V.push(v); for (const hz of [32, 128]) off = Math.max(off, Math.abs(after(a, hz) - v) / v); } ok("a glancing wall takes speed once, more with the angle, alike at 32 / 64 / 128", !up && off < 0.06 && V[0] > 285, `${V.map(Math.round).filter((_, i) => i % 4 === 0).join(" ")}, ${r2(off * 100)} %`);
  const s = T(300, -900, 70); s.v = 200; run(s, w, 4, FWD); const s2 = T(300, -900, 70); s2.v = 200; run(s2, w, 4, { fwd: 1, turn: -0.5 }); ok("the wall lines the hull up, but never against the keys", s.yaw > 88 && s.yaw < 91 && s2.yaw < 60, `${r1(s.yaw)}, ${r1(s2.yaw)}`);
  const pb = []; for (const sz of [24]) for (const hz of [20, 32, 64]) for (const y of [0, 7, -33, 60, 65]) for (const v of [300, -150]) { const x = v > 0 ? 600 : -600, q = W([box(x, y, 0, sz / 2, sz / 2, 200)]), S = T(0, 0, 0); S.v = v; let d = 0; run(S, q, 3, { fwd: Math.sign(v) }, { hz, each: (k) => { d = Math.max(d, trueDepth(q, k)); } }); const x1 = S.x; run(S, q, 2.5, { fwd: -Math.sign(v) }, { hz }); if (d > 10 || Math.abs(S.x - x1) < 60) pb.push(`${hz} y${y} v${v}: deep ${d}, back ${r1(S.x - x1)}`); } ok("posts of 24 u at 20, 32, 64 ticks, 30 ways: never run over, always a way back", !pb.length, pb.slice(0, 3).join("; ") || undefined);
  const wi = T(490, 0, 0); run(wi, w, 1.5, {}); const wi2 = wi.x; run(wi, w, 3, { fwd: -1 }); ok("put 40 u deep into a wall it backs out", wi2 < 470 && wi.x < 300, r1(wi2));
}
{ // boxes: a wreck in the way, one that appears round the hull, a ring of forbidden ground
  const S = T(0, 0, 0), wr = { id: "w", x: 700, y: 0, c: 0, s: 1, hl: 150, hw: 73 }, w = { ...OPEN, env: { ...OPEN.env, boxes: [wr] } }; run(S, w, 5, FWD); ok("stops at a wreck and says which", S.x + 150 < 630 && S.hitBox === "w" && S.v < 5, `nose ${r1(S.x + 150)} of 627`);
  const q = T(700, 20, 90); run(q, w, 3, { fwd: 1 }); ok("a wreck that appears round it does not hold it", q.y > 300);
  const g = T(0, 100, 0), ring = { id: "r", x: 1200, y: 0, r: 500 }; run(g, { ...OPEN, env: { ...OPEN.env, boxes: [ring] } }, 12, FWD); ok("slides round forbidden ground, never in", Math.hypot(g.x - 1200, g.y) > 560, `${Math.round(g.x)} ${Math.round(g.y)}`);
}
// ---------------------------------------------------------------- turret, faces
{
  const S = T(0, 0, 0), aim = v3(1500, 900, 40); let worst = 0, n = 0; for (let i = 0; i < 640; i++) { TC.solve(S, { fwd: 0.4, turn: 0.5 }, DT, OPEN.env); TC.fit(S, DT, () => 0); TC.turret(S, DT, aim); if (S.onAim) { const m = TC.muzzle(S), k = (aim.x - m.pos.x) / m.dir.x, t = Math.hypot(aim.x - m.pos.x, aim.y - m.pos.y) / 4500; worst = Math.max(worst, Math.abs(m.pos.y + m.dir.y * k - aim.y), Math.abs(m.pos.z + m.dir.z * t * 4500 - 150 * t * t - aim.z)); n++; } } ok("the turret holds a point while the hull turns; the shell lands there", n > 100 && worst < 25, `${n} ticks on aim, off by ${r1(worst)} u`);
  const h = T(0, 0, 0); let t = 0; TC.turret(h, DT, v3(-3000, 1, 60)); while (!h.onAim && t < 9) { TC.turret(h, DT, v3(-3000, 1, 60)); t += DT; } ok("half a turn takes 4.5 s", Math.abs(t - 4.5) < 0.2, r2(t)); for (let i = 0; i < 200; i++) TC.turret(h, DT, v3(-300, 0, 3000)); const up = h.gpitch; for (let i = 0; i < 200; i++) TC.turret(h, DT, v3(-300, 0, -900)); ok("gun limits", Math.abs(up - 18) < 0.01 && Math.abs(h.gpitch + 8) < 0.01 && !h.onAim);
  const m = TC.muzzle(T(0, 0, 0)); ok("muzzle where the model has it", Math.abs(m.pos.x - 285) < 0.01 && Math.abs(m.pos.z - 80) < 0.01, `${r1(m.pos.x)} ${r1(m.pos.z)}`);
  const bx = TC.boxes(T(0, 0, 0)), R = rng(seed0 + 9); let bad = 0; const seen = {}, bs = TC.boxes(Object.assign(T(100, 50, 30), {}));
  for (let i = 0; i < 4000; i++) { const b = bs[i & 1], from = v3(b.o.x + (R() - 0.5) * 2000, b.o.y + (R() - 0.5) * 2000, b.o.z + R() * 900 - 200), to = v3(b.o.x + (R() - 0.5) * 300, b.o.y + (R() - 0.5) * 300, b.o.z + (R() - 0.5) * 80), h1 = K.vehSegBox(from, to, b, 0); let tb = 2; for (let k = 0; k <= 800; k++) { const f = k / 800, q = K.toLocal(b.o, b.B, v3(from.x + (to.x - from.x) * f, from.y + (to.y - from.y) * f, from.z + (to.z - from.z) * f)); if (Math.abs(q[0]) <= b.h[0] && Math.abs(q[1]) <= b.h[1] && Math.abs(q[2]) <= b.h[2]) { tb = f; break; } } if ((h1 ? h1.t : 2) > tb + 0.002 || (h1 && tb < 2 && h1.t < tb - 0.002)) bad++; if (h1) seen[TC.face({ axis: h1.axis, sign: h1.sign, B: b.B }, v3(to.x - from.x, to.y - from.y, to.z - from.z))] = 1; } ok("box hits as brute force, all four plates", !bad && Object.keys(seen).length === 4, `${bad} of 4000 differ`);
  const F = (axis, sign, d) => TC.face({ axis, sign, B: bx[0].B }, d); ok("plates: 30 deg down on the roof counts for the plate under it, 60 deg for the top", F(2, 1, v3(-0.87, 0, -0.5)) === "front" && F(2, 1, v3(0.87, 0, -0.5)) === "rear" && F(2, 1, v3(0, 0.87, -0.5)) === "side" && F(2, 1, v3(0.5, 0, -0.87)) === "top" && F(0, 1, v3(-1, 0, 0)) === "front" && F(1, 1, v3(0, -1, 0)) === "side");
}
// ---------------------------------------------------------------- men. The engine's part: legs, friction, gravity, walls and other men stop them; hulls do NOT (form "excl")
const wallFree = (w, x, y, z, h = 16) => { if (!w.boxes) return true; for (let i = 0; i <= 8; i++) for (let j = 0; j <= 8; j += i % 8 ? 8 : 1) if (w.solidTop(x - h + i * h / 4, y - h + j * h / 4) > z + 18) return false; return w.solidTop(x, y) <= z + 18; };
function crowd(tanks, w, secs, men, o = {}) {
  const dt = 1 / (o.hz || 64), out = { kinds: {}, inside: 0, close: 1e9, dead: 0, step: 0, wall: 0, halts: 0, hurts: 0, both: 0, why: "", died: 99 }, mem = new Map(men.map((p) => [p, {}]));
  for (let i = 0; i < secs / dt; i++) {
    const now = i * dt, L = men.filter((p) => !p.dead);
    for (const p of L) {
      const g = w.height(p.x, p.y), air = p.z > g + 0.1; if (p.walk && !air) { p.vx = p.walk[0]; p.vy = p.walk[1]; if (p.pushed > now) { p.vx = p.gx; p.vy = p.gy; } } else if (!air) { p.vx *= 0.92; p.vy *= 0.92; }
      const free = (x, y) => wallFree(w, x, y, p.z) && !L.some((q) => q !== p && Math.abs(q.z - p.z) < 72 && Math.abs(q.x - x) < 32 && Math.abs(q.y - y) < 32 && Math.hypot(q.x - x, q.y - y) < Math.hypot(q.x - p.x, q.y - p.y));
      const nx = p.x + p.vx * dt, ny = p.y + p.vy * dt; if (free(nx, p.y)) p.x = nx; else p.vx = 0; if (free(p.x, ny)) p.y = ny; else p.vy = 0; if (air) p.vz -= 800 * dt; p.z += p.vz * dt; if (p.z < g) { p.z = g; p.vz = 0; }
    }
    for (const S of tanks) { if (S.hold) S.v = S.hold; TC.solve(S, typeof S.inp === "function" ? S.inp(S, now) : S.inp || {}, dt, w.env); TC.fit(S, dt, w.height); }
    if (tanks.length > 1) for (let a = 0; a < tanks.length; a++) for (let b = a + 1; b < tanks.length; b++) TC.pair(tanks[a], tanks[b], w.env, 1, 1);
    const O = { acts: [], now }, ms = L.map((p) => TC.man(mem.get(p), p.id, p.x, p.y, p.z, p.vx, p.vy, p.vz, p.team, now));
    for (const S of tanks) TC.push(S.old, S, ms, S.team || 2, (x, y, z) => wallFree(w, x, y, z) && !tanks.some((q) => q !== S && TC.inHull(q, x, y, z, 0)), O); TC.settle(tanks, ms, O);
    out.halts += O.halts || 0; out.both += O.both || 0; const got = new Set();
    for (const a of O.acts) { const p = L.find((q) => q.id === a.slot), key = a.kind + (a.why ? ":" + a.why : ""); out.kinds[key] = (out.kinds[key] || 0) + 1; if (a.kind === "hurt") { out.hurts++; p.hp = (p.hp || 100) - a.dmg; if (p.hp <= 0) a.kind = "kill"; } if (a.kind === "kill") { p.dead = true; out.dead++; out.died = Math.min(out.died, now); out.why = a.why; } else if (a.kind !== "hurt") { if (got.has(p)) out.twice = 1; got.add(p); out.step = Math.max(out.step, Math.hypot(a.x - p.x, a.y - p.y)); p.x = a.x; p.y = a.y; p.z = a.z; p.vx = p.gx = a.vx; p.vy = p.gy = a.vy; p.vz = a.vz; p.pushed = now + 0.05; } }
    const A = L.filter((p) => !p.dead); for (const p of A) { if (tanks.some((q) => TC.inHull(q, p.x, p.y, p.z, -0.05))) out.inside++; if (!wallFree(w, p.x, p.y, p.z, 13)) out.wall++; } for (let a = 0; a < A.length; a++) for (let b = a + 1; b < A.length; b++) if (Math.abs(A[a].z - A[b].z) < 60) out.close = Math.min(out.close, Math.max(Math.abs(A[a].x - A[b].x), Math.abs(A[a].y - A[b].y)));
    if (o.each) o.each(now);
  }
  return out;
}
let nid = 0; const man = (x, y, team, o) => Object.assign({ id: nid++, x, y, z: 0, vx: 0, vy: 0, vz: 0, team, dead: false }, o), tank = (x, y, yaw, inp, o) => Object.assign(T(x, y, yaw), { inp, team: 2 }, o), J = (o) => JSON.stringify(o).replace(/"/g, "");
{
  const R = rng(seed0 * 31 + 5), bad = []; for (const [n, v, tn] of [["still", 0, 0], ["60", 60, 0], ["150", 150, 0], ["300", 300, 0], ["pivot", 0, 45]]) { let ins = 0, beh = 0; for (let k = 0; k < (quick ? 800 : 5000); k++) { const S = T(0, 0, 30), ed = R() * 14; S.v = v; S.w = tn; TC.solve(S, { fwd: v ? 1 : 0, turn: tn ? 1 : 0 }, DT, OPEN.env); const f = k % 2 ? (R() < 0.5 ? 1 : -1) * (174 - ed) : R() * 300 - 150, l = k % 2 ? R() * 146 - 73 : (R() < 0.5 ? 1 : -1) * (97 - ed), m = TC.man({}, 1, S.x + f * S.c - l * S.s, S.y + f * S.s + l * S.c, 0, R() * 500 - 250, R() * 500 - 250, 0, R() < 0.5 ? 2 : 3, k), O = { acts: [], now: k }; TC.push(S.old, S, [m], 2, () => true, O); TC.settle([S], [m], O); if (m.dead) continue; if (TC.inHull(S, m.x, m.y, m.z, -0.05)) ins++; if (f > 130 && (m.x - S.x) * S.c + (m.y - S.y) * S.s < -150) beh++; } if (ins || beh) bad.push(`${n}: ${ins} inside, ${beh} behind`); } ok("25,000 men at the outline of a still, slow, fast and turning hull: none left inside, none thrown behind", !bad.length, bad.join("; ") || undefined);
}
{
  const bad = []; let far = 0, inwall = 0;
  for (const v of [40, 60, 110, 139, 200, 300]) for (const y of [-70, -30, 0, 1, 40, 76]) for (const yaw of [0, 30, 45, 73]) { const c = Math.cos(yaw * D2R), s = Math.sin(yaw * D2R), S = tank(0, 0, yaw, FWD, { hold: v }), p = man(190 * c - y * s, 190 * s + y * c, 2), r = crowd([S], OPEN, 2.4, [p]); const f = (p.x - S.x) * c + (p.y - S.y) * s, l = -(p.x - S.x) * s + (p.y - S.y) * c; far = Math.max(far, r.step); if (r.inside || p.dead || (f > -150 && Math.abs(l) < 73)) bad.push(`${v}/${y}/${yaw} ${J(r.kinds)} f ${r1(f)} l ${r1(l)} in ${r.inside}`); }
  ok("glide: 144 passes over a standing team-mate: out to the side, never in the hull, no long step", !bad.length && far < 13, `longest step ${r1(far)}; ${bad.slice(0, 3).join("; ")}`);
  const st = (v, team, x, o) => { const S = tank(0, 0, 0, FWD, { hold: v }), p = man(260, 5, team, o), r = crowd([S], OPEN, 4, [p]); return { p, r }; }, a = st(203, 3), b = st(170, 3), c = st(130, 3), d = st(300, 2); ok("bands: at 200 dead, at 170 hurt once and out, at 130 only pushed, a friend never", a.p.dead && a.r.died < 1.6 && !b.p.dead && b.r.hurts === 1 && !c.p.dead && !c.r.hurts && !d.p.dead && !d.r.hurts, `${r2(a.r.died)} s, ${J(b.r.kinds)}`);
  const run3 = (() => { const S = tank(0, 0, 0, FWD, { hold: 225 }), p = man(185, 5, 3, { walk: [210, 0] }), r = crowd([S], OPEN, 6, [p]); return { p, r }; })(); ok("running ahead of it saves him for a moment only", run3.p.dead || Math.abs(run3.p.y) > 80, J(run3.r.kinds));
  const pk = (v) => { const S = tank(0, 0, 0, {}, v ? { inp: FWD, hold: v } : {}), p = man(230, 0, 3, { walk: [-250, 0] }), r = crowd([S], OPEN, 1.5, [p]); return !p.dead && !r.hurts && !r.inside; }; ok("running into a parked or a slow tank does not hurt and does not get him in", pk(0) && pk(80));
  const wall = { ...W([box(340, 0, 0, 20, 500, 200)]), height: () => 0 }, side = [3, 2].map((team) => { const S = tank(0, 0, 0, { fwd: 0.4 }), p = man(240, 0, team); S.v = 100; return { p, r: crowd([S], wall, 4, [p]) }; }); ok("against a wall with free sides: enemy and friend both glide out", side.every(({ p, r }) => !p.dead && !r.inside && !r.wall && Math.abs(p.y) > 80), side.map(({ p, r }) => `y ${r1(p.y)} step ${r1(r.step)}`).join("; "));
  const alley = { ...W([box(340, 0, 0, 20, 500, 200), box(-300, 110, 0, 620, 20, 200), box(-300, -110, 0, 620, 20, 200)]), height: () => 0 }, end = [3, 2].map((team) => { const S = tank(-250, 0, 0, { fwd: 0.3 }), p = man(40, 0, team); S.v = 80; return { p, S, r: crowd([S], alley, 6, [p]) }; }); ok("dead end, both sides blocked: the enemy is run over, the friend lives and is never in the hull or the wall", end[0].p.dead && end[0].r.why === "pin" && !end[1].p.dead && !end[1].r.inside && !end[1].r.wall, `${J(end[0].r.kinds)} ${J(end[1].r.kinds)}`);
}
{ // the deck
  const bad = []; for (const v of [0, 60, 200, 300]) for (const team of [2, 3]) for (const [x, y] of [[0, 0], [-120, 40], [100, -55], [-60, 62]]) { const S = tank(0, 0, 0, v ? FWD : {}, v ? { hold: v } : {}), p = man(x, y, team, { z: 220, vx: v }), r = crowd([S], OPEN, 2.2, [p]); if (r.inside || p.dead || p.z > 1) bad.push(`${v}/${team}/${x},${y} z ${r1(p.z)} in ${r.inside} dead ${p.dead} ${J(r.kinds)}`); } ok("32 falls on the tank: he slides off beside it, never inside or crushed", !bad.length, bad.slice(0, 3).join("; ") || undefined);
  let ins = 0; for (const v of [100, 200, 300]) for (const x of [40, 90, 140, 190, 240]) for (const z of [70, 100, 130, 170]) ins += crowd([tank(0, 0, 0, FWD, { hold: v })], OPEN, 1, [man(x, 15, 2, { z })]).inside; ok("60 ways under a falling friend: never inside", !ins, ins);
}
{ // streets, corners, crowds, two tanks
  const st = { ...W([box(0, 150, 0, 2900, 20, 160), box(0, -150, 0, 2900, 20, 160)]), height: () => 0 }, res = [[112, 0], [112, 50], [-112, -50], [60, 40]].map(([y, y0]) => { const S = tank(0, y0, 0, FWD), p = man(330, y, 2); S.v = 150; let past = 99; const r = crowd([S], st, 6, [p], { each: (t) => { if (past > 90 && S.x - 150 > p.x + 16) past = t; } }); return [past, r.inside + r.wall, p.dead]; }); ok("street 260, a friend at the wall or in the way: past him within 4 s", res.every((q) => q[0] < 4 && !q[1] && !q[2]), res.map((q) => r2(q[0])).join(" ") + " s");
  const cb = []; for (const deg of [3, 6, 10, 20]) for (const team of [2, 3]) for (const rot of [0, 33]) { const a = rot * D2R, c = Math.cos(a), s = Math.sin(a), at = (x, y) => [x * c - y * s, x * s + y * c], w = { ...W([box(-140 * s, 140 * c, rot, 1900, 40, 160)]), height: () => 0 }, [tx, ty] = at(0, -22), py = 100 - 16 * (c + s) - 6, [px, pp] = at(215, py), S = tank(tx, ty, deg + rot, { fwd: 0.2 }), p = man(px, pp, team), r = crowd([S], w, 2.5, [p]); if (p.dead || r.inside || r.wall) cb.push(`${deg}/${team}/${rot} ${J(r.kinds)} in ${r.inside} wall ${r.wall}`); } ok("a crawl past a man at a side wall, 16 ways: nobody crushed", !cb.length, cb.slice(0, 3).join("; ") || undefined);
  const R = rng(seed0 * 97 + 3), yard = { ...W([box(0, -590, 0, 600, 20, 160), box(0, 590, 0, 600, 20, 160), box(-590, 0, 0, 20, 600, 160), box(590, 0, 0, 20, 600, 160)]), height: () => 0 }; let ins = 0, cl = 1e9, wl = 0, dead = 0, step = 0; const t0 = {};
  for (let n = 0; n < (quick ? 4 : 16); n++) { const S = tank(0, 0, n * 30, (q, t) => ({ fwd: Math.floor(t / 2.2) % 2 ? -0.6 : 0.6, turn: Math.floor(t) % 3 - 1 })), men = []; for (let k = 0; men.length < 14 && k < 400; k++) { const x = R() * 1000 - 500, y = R() * 1000 - 500; if (Math.hypot(x, y) > 210 && !men.some((p) => Math.abs(p.x - x) < 34 && Math.abs(p.y - y) < 34)) men.push(man(x, y, 2, R() < 0.4 ? { walk: [R() * 300 - 150, R() * 300 - 150] } : {})); } const r = crowd([S], yard, 7, men); ins += r.inside; cl = Math.min(cl, r.close); wl += r.wall; dead += r.dead; step = Math.max(step, r.step); for (const k in r.kinds) t0[k] = (t0[k] || 0) + r.kinds[k]; } ok("14 friends in a yard: nobody in the hull, in a wall or in another man, nobody dies", !ins && !wl && !dead && cl > 26, `inside ${ins}, wall ${wl}, closest ${r1(cl)}, longest step ${r1(step)}, ${J(t0)}`);
  let i2 = 0, both = 0, c2 = 1e9; for (let n = 0; n < (quick ? 8 : 40); n++) { const a = tank(-280 - R() * 60, R() * 80 - 40, R() * 20 - 10, { fwd: 0.7 }), b = tank(280 + R() * 60, R() * 80 - 40, 180 + R() * 60 - 30, { fwd: 0.7 }), r = crowd([a, b], OPEN, 3, [man(0, 0, 2), man(6, 36, 2), man(-8, -40, 2), man(30, 74, 2)]); i2 += r.inside; both += r.both; c2 = Math.min(c2, r.close); } ok("two tanks meet over four men: nobody inside either", !i2 && c2 > 26, `inside ${i2}, closest ${r1(c2)}, last check used ${both} times`);
}
{ // the fuzz: two tanks, twenty men who walk at random, both teams, a yard with posts and walls
  const R = rng(seed0 * 7 + 1); let ticks = 0, ins = 0, wl = 0, frd = 0, over = 0, deep = 0, step = 0, kill = 0, both = 0; const runs = quick ? 6 : 40, big = [];
  for (let n = 0; n < runs; n++) {
    const bs = [box(0, 1220, 0, 1240, 20), box(0, -1220, 0, 1240, 20), box(1220, 0, 0, 20, 1240), box(-1220, 0, 0, 20, 1240)]; for (let k = 0; k < 7; k++) bs.push(box(R() * 1600 - 800, R() * 1600 - 800, R() * 90, 30 + R() * 160, 14 + R() * 60)); const w = { ...W(bs, null, [-1300, -1300, 1300, 1300]), height: () => 0 };
    const spot = (r) => { for (let k = 0; k < 500; k++) { const x = R() * 2000 - 1000, y = R() * 2000 - 1000; if (w.env.clear(x, y) > r) return [x, y]; } return [0, 0]; }, ts = [2, 3].map((team) => { const [x, y] = spot(180); let inp = FWD, next = 0; return tank(x, y, R() * 360, (S, t) => { if (t >= next) { next = t + 0.4 + R() * 1.6; const k = R(); inp = { fwd: k < 0.65 ? 1 : k < 0.85 ? -1 : 0, turn: [-1, 0, 0, 1][Math.floor(R() * 4)], stop: k > 0.95 }; } return inp; }, { team }); });
    if (Math.hypot(ts[0].x - ts[1].x, ts[0].y - ts[1].y) < 340) continue; const men = []; for (let k = 0; men.length < 20 && k < 900; k++) { const [x, y] = spot(24); if (ts.some((S) => TC.inHull(S, x, y, 0, 20)) || men.some((p) => Math.abs(p.x - x) < 34 && Math.abs(p.y - y) < 34)) continue; men.push(man(x, y, 2 + men.length % 2, { walk: [0, 0] })); }
    const F = { 2: 0, 3: 0 }; const r = crowd(ts, w, 20, men, { each: (t) => { for (const p of men) if (R() < 0.02) { const a = R() * 6.28, v = R() < 0.3 ? 0 : 230; p.walk = [Math.cos(a) * v, Math.sin(a) * v]; } if (Math.round(t * 64) % 8 === 0) for (const S of ts) deep = Math.max(deep, trueDepth(w, S)); const c = { ...ts[0], blocked: "", old: {} }, d = { ...ts[1], blocked: "", old: {} }; if (TC.pair(c, d, null, 1, 1) > 0 && Math.hypot(c.x - ts[0].x, c.y - ts[0].y) > 3) over++; } });
    ins += r.inside; wl += r.wall; step = Math.max(step, r.step); kill += r.dead; both += r.both; ticks += 20 * 64 * 20; if (r.inside) big.push(`run ${n}: ${r.inside}`);
  }
  ok(`fuzz: 2 tanks, 20 walking men, posts and walls, ${Math.round(ticks / 1000)} thousand man-ticks: nobody inside a hull`, !ins && !over, `${big.slice(0, 3).join("; ")} hulls overlap ${over}, run over ${kill}, last check used ${both}`);
  ok("  nobody is pushed into a wall, no hull over 10 u deep in one", wl === 0 && deep <= 10, `wall ${wl}, deep ${deep}, longest step ${r1(step)} u`);
}
{ // a crowd in a dead end: the chain of pushes has a limit, so one tick cannot run away (review 1, number 34)
  const w = W([box(0, 160, 0, 900, 50, 200), box(0, -160, 0, 900, 50, 200), box(760, 0, 0, 20, 220, 200)]), res = []; let top = 0, calls = 0, inn = 0, dead = 0;
  for (const team of [2, 3]) for (const n of [24, 30]) {
    const S = T(-300, 0, 0), men = [], out = { acts: [], now: 0 }; for (let i = 0; i < n; i++) men.push({ px0: 330 + Math.floor(i / 6) * 36, py0: -90 + (i % 6) * 36 }); for (const m of men) { m.X = m.px0; m.Y = m.py0; } let most = 0, sum = 0;
    for (let k = 0; k < 64 * 12; k++) {
      out.now = k * DT; out.acts.length = 0; TC.solve(S, FWD, DT, w.env); men.forEach((m, i) => { const d = m.dead; TC.man(m, i, m.X, m.Y, 0, 0, 0, 0, team, out.now); if (d) m.dead = true; }); calls = 0;
      TC.push(S.old, S, men, 2, (x, y) => { calls++; return Math.abs(y) < 110 - 16 && x < 740 - 16; }, out); most = Math.max(most, calls); sum += calls; TC.settle([S], men, out);
      for (const a of out.acts) { const m = men[a.slot]; if (a.kind === "kill") { m.dead = true; dead++; } else if (a.kind === "move") { m.X = a.x; m.Y = a.y; } else if (a.kind === "glide") { const y = m.Y + a.vy * DT, x = m.X + a.vx * DT; if (Math.abs(y) < 94 && !men.some((q) => q !== m && !q.dead && Math.abs(q.X - x) < 32 && Math.abs(q.Y - y) < 32)) { m.X = x; m.Y = y; } } }
      for (const m of men) if (!m.dead && TC.inHull(S, m.X, m.Y, 0, 0)) inn++;
    }
    top = Math.max(top, most); res.push(`${n} of side ${team}: ${most} tries at most, ${r1(sum / 768)} on average`);
  }
  ok("24 to 30 men in a dead end of 220 u: at most " + (M.TRIES + 60) + " places tried in a tick, nobody inside the hull", top <= M.TRIES + 60 && !inn, res.join("; ") + `; inside ${inn}, dead ${dead}`);
}
// ---------------------------------------------------------------- two hulls, ways out
{
  const bad = []; for (const [x2, y2, yaw, ta, tb] of [[700, 0, 180, 1, 1], [700, 0, 90, 1, 0], [600, 60, 200, 1, 1], [340, 0, 0, 1, 0.4]]) { const a = T(0, 0, 0), b = T(x2, y2, yaw); for (let i = 0; i < 320; i++) { TC.solve(a, { fwd: ta }, DT, OPEN.env); TC.solve(b, { fwd: tb }, DT, OPEN.env); TC.pair(a, b, OPEN.env, 1, 1); } const c = { ...a, old: {} }, d = { ...b, old: {} }; TC.pair(c, d, null, 1, 1); if (Math.hypot(c.x - a.x, c.y - a.y) > 0.6 || (a.x > b.x && Math.abs(a.y - b.y) < 100)) bad.push(yaw); } ok("two tanks never overlap or pass through, 4 meetings", !bad.length, bad.join() || undefined);
  const w = W([box(540, 0, 0, 20, 900, 200)]), a = T(0, 0, 0), b = T(355, 0, 0); for (let i = 0; i < 256; i++) { TC.solve(a, FWD, DT, w.env); TC.solve(b, {}, DT, w.env); TC.pair(a, b, w.env, 1, 3); } ok("a tank with a wall behind it is not pushed in", b.x + 150 < 524 && a.x + 150 < b.x - 149, `nose ${r1(b.x + 150)} of 520`);
  const c = T(0, 0, 0), d = T(320, 0, 90); for (let i = 0; i < 256; i++) { TC.solve(c, FWD, DT, OPEN.env); TC.solve(d, {}, DT, OPEN.env); TC.pair(c, d, OPEN.env, 1, 3); } ok("a parked tank is shoved aside slowly", d.x > 325 && d.x < 900 && c.v < 250, `${r1(d.x - 320)} u in 4 s`);
  const S = T(0, 0, 45); ok("ways out are clear of the hull at 45 deg, sides first", TC.exits(S, { key: "driver" }).every((q) => !TC.inHull(S, q.x, q.y, q.z, 0)) && TC.exits(S, { key: "mg" }).length === 12);
}
console.log(`\n${pass} passed, ${fail} failed, ${r1((Date.now() - t00) / 1000)} s, seed ${seed0}`); process.exit(fail ? 1 : 0);
