// Tests for src/tank_core.js in small analytic worlds (CONTRACT.md 2.7). Simulated only: this proves the maths, not CS2.
//   node test/core.test.mjs [seed] [-v]      one line per check, a table of feel numbers, exit 1 on a failure
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const src = fs.readFileSync(fileURLToPath(new URL('../src/tank_core.js', import.meta.url)), 'utf8');
const T = new Function(src + '\n;return TankCore;')();
const D2R = Math.PI / 180, seed0 = Number(process.argv.slice(2).find((a) => /^\d+$/.test(a)) || 1), VERB = process.argv.includes('-v');
let fails = 0, passes = 0;
const t0 = Date.now();
function ok(name, cond, note) { if (cond) passes++; else fails++; console.log(`${cond ? 'ok  ' : 'FAIL'} ${name}${note !== undefined ? '  [' + note + ']' : ''}`); }
const r1 = (v) => Math.round(v * 10) / 10, r2 = (v) => Math.round(v * 100) / 100;
function rng(s) { let a = s >>> 0; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

// ---- a world of boxes and wedges. solid = {a:[x,y,z], b:[x,y,z], rise?:'+x'|'-x'} (wedge: full height at its rise side), rot? = yaw about its centre
function world(solids) {
  const st = { ground: 0, blocked: 0, sweep: 0, traces: 0, hits: 0 };
  for (const s of solids) { s.c = [(s.a[0] + s.b[0]) / 2, (s.a[1] + s.b[1]) / 2]; s.cs = Math.cos((s.rot || 0) * D2R); s.sn = Math.sin((s.rot || 0) * D2R); s.R = Math.hypot(s.b[0] - s.a[0], s.b[1] - s.a[1]) / 2; }
  const loc = (s, x, y) => { const dx = x - s.c[0], dy = y - s.c[1]; return [s.c[0] + dx * s.cs + dy * s.sn, s.c[1] - dx * s.sn + dy * s.cs]; };
  const top = (s, x) => !s.rise ? s.b[2] : s.a[2] + (s.b[2] - s.a[2]) * (s.rise === '+x' ? (x - s.a[0]) : (s.b[0] - x)) / (s.b[0] - s.a[0]);
  const inside = (s, x, y, z) => { if (z <= s.a[2] || z >= s.b[2]) return false; const [lx, ly] = loc(s, x, y); return lx > s.a[0] && lx < s.b[0] && ly > s.a[1] && ly < s.b[1] && z < top(s, lx); };
  const sweep1 = (s, p, q, r = 0) => {                 // r: every face moved out by it, as a thick line sees the box (corners stay sharp)
    const A = loc(s, p[0], p[1]), B = loc(s, q[0], q[1]), a = [A[0], A[1], p[2]], d = [B[0] - A[0], B[1] - A[1], q[2] - p[2]];
    let lo = 0, hi = 1;
    const half = (n0, nd) => { if (Math.abs(nd) < 1e-12) return n0 < 0; const f = -n0 / nd; if (nd < 0) lo = Math.max(lo, f); else hi = Math.min(hi, f); return lo < hi; };   // keep n0 + nd*f < 0
    for (let k = 0; k < 3; k++) { if (!half(s.a[k] - r - a[k], -d[k])) return 1; if (!(k === 2 && s.rise) && !half(a[k] - r - s.b[k], d[k])) return 1; }
    if (s.rise) { const m = (s.b[2] - s.a[2]) / (s.b[0] - s.a[0]) * (s.rise === '+x' ? 1 : -1); if (!half(a[2] - top(s, a[0]) - r * Math.hypot(1, m), d[2] - m * d[0])) return 1; }
    return lo < hi ? lo : 1;
  };
  return {
    name: 'test', stats: st, solids,
    ground(x, y, zr) { st.ground++; let g = NaN; for (const s of solids) { if (Math.abs(x - s.c[0]) > s.R || Math.abs(y - s.c[1]) > s.R) continue; const [lx, ly] = loc(s, x, y); if (lx < s.a[0] || lx > s.b[0] || ly < s.a[1] || ly > s.b[1]) continue; const z = top(s, lx); if (z <= zr + 128 && z >= zr - 128 && !(z <= g)) g = z; } return g; },
    blocked(x, y, z) { st.blocked++; return solids.some((s) => inside(s, x, y, z)); },
    sweep(ax, ay, az, bx, by, bz, r = 0) { st.sweep++; let f = 1; for (const s of solids) { const mx = Math.max(Math.min(ax, bx) - s.c[0], s.c[0] - Math.max(ax, bx)), my = Math.max(Math.min(ay, by) - s.c[1], s.c[1] - Math.max(ay, by)); if (mx > s.R + r || my > s.R + r) continue; f = Math.min(f, sweep1(s, [ax, ay, az], [bx, by, bz], r)); } return f; },
  };
}
const box = (x0, y0, z0, x1, y1, z1, rot) => ({ a: [x0, y0, z0], b: [x1, y1, z1], rot });
const wedge = (x0, y0, z0, x1, y1, z1, rise) => ({ a: [x0, y0, z0], b: [x1, y1, z1], rise });
const floor = (x0 = -9000, x1 = 9000) => box(x0, -9000, -300, x1, 9000, 0);
const tank = (x, y, yaw, over, z) => T.makeTank('t', T.makeConfig(over), { pos: { x, y, z: z || 0 }, yaw });

// ---- one run with the usual measures
function run(t, w, secs, input, o = {}) {
  const hz = o.hz || 64, dt = 1 / hz, n = Math.round(secs * hz), m = { dz: 0, pv: 0, pmax: 0, lag: 0, sink: 0, z: [], t: 0, rebound: 0 };
  for (let i = 0; i < n; i++) {
    const z = t.pos.z, inp = typeof input === 'function' ? input(t, i * dt) : input;
    T.solve(t, inp, dt, w);
    m.dz = Math.max(m.dz, Math.abs(t.pos.z - z)); m.pv = Math.max(m.pv, Math.abs(t.pitchV)); m.pmax = Math.max(m.pmax, Math.abs(t.pitch)); m.t = (i + 1) * dt;
    for (const x of t.cfg.cols) { const c = Math.cos(t.yaw * D2R), s = Math.sin(t.yaw * D2R), pl = t.pos.z - Math.tan(t.pitch * D2R) * x, g = w.ground(t.pos.x + c * x, t.pos.y + s * x, pl); if (g > pl) m.sink = Math.max(m.sink, g - pl); }
    if (o.each) o.each(t, m.t);
    if (o.until && o.until(t)) break;
  }
  return m;
}
const FWD = { throttle: 1, steer: 0 };
const feel = [];
// steady speed s: throttle that holds it
const hold = (s) => (t) => ({ throttle: Math.abs(t.v) < s ? 1 : Math.max(0.02, s / 330 * 0.98), steer: 0 });

// ======================================================================= maths
{
  const R = rng(seed0); let worst = 0, wt = 0;
  for (let i = 0; i < 2000; i++) {
    const a = { pitch: R() * 170 - 85, yaw: R() * 720 - 360, roll: R() * 340 - 170 }, b = T.anglesOf(T.basis(a), a);
    worst = Math.max(worst, Math.abs(a.pitch - b.pitch), Math.abs(a.yaw - b.yaw), Math.abs(a.roll - b.roll));
    const p = { x: R() * 500, y: R() * 500, z: R() * 500 }, B = T.basis(a), q = T.toLocal(p, B, T.toWorld(p, B, { x: 3, y: -7, z: 11 }));
    wt = Math.max(wt, Math.abs(q.x - 3), Math.abs(q.y + 7), Math.abs(q.z - 11));
  }
  ok('basis round trip', worst < 1e-6 && wt < 1e-9, `worst ${worst.toExponential(1)} deg`);
  const f = T.planeFit([[0, 0], [10, 0], [0, 10], [10, 10]].map(([x, y]) => ({ x, y, z: 5 + 0.2 * x - 0.1 * y })));
  ok('plane fit exact', Math.abs(f.c - 5) + Math.abs(f.m - 0.2) + Math.abs(f.n + 0.1) < 1e-9 && T.planeFit([{ x: 0, y: 0, z: 0 }]) === null);
  const c = T.makeConfig({ vmaxRoad: 400, push: { half: 20 } });
  ok('config merges over a copy', c.vmaxRoad === 400 && c.push.half === 20 && c.push.tall === 72 && T.DEFAULTS.push.half === 16 && c.cols !== T.DEFAULTS.cols);
}

// ======================================================================= speed, brakes, turning
const flat = world([floor()]);
{
  const t = tank(0, 0, 0); let t50 = 0, t95 = 0;
  run(t, flat, 12, FWD, { each: (q, s) => { if (!t50 && q.v > 165) t50 = s; if (!t95 && q.v > 0.95 * 330) t95 = s; } });
  ok('95 % of top speed in 3-9 s', t95 >= 3 && t95 <= 9, `${r2(t95)} s, top ${r1(t.v)}`);
  ok('straight stays straight and flat', Math.abs(t.pos.y) < 1e-6 && Math.abs(t.pos.z) < 0.01 && Math.abs(t.pitch) < 0.01);
  const x = t.pos.x; t.v = 330; const m = run(t, flat, 3, { throttle: 0, steer: 0, brake: true }, { until: (q) => q.v === 0 });
  ok('brakes from 330 in under 1.2 s', m.t < 1.2 && t.v === 0, `${r2(m.t)} s, ${r1(t.pos.x - x)} u`);
  feel.push(['0 to half speed', r2(t50) + ' s'], ['0 to 95 %', r2(t95) + ' s'], ['top speed road', r1(330) + ' u/s'], ['brake from 330', `${r2(m.t)} s, ${r1(t.pos.x - x)} u`]);
  t.v = 330; const x2 = t.pos.x, mc = run(t, flat, 9, { throttle: 0, steer: 0 }, { until: (q) => q.v === 0 }); feel.push(['coast from 330', `${r2(mc.t)} s, ${r1(t.pos.x - x2)} u`]);
  t.v = 0; run(t, flat, 9, { throttle: 1, steer: 0, surface: 'field' }); feel.push(['top speed field', r1(t.v)]); const fld = t.v;
  t.v = 0; run(t, flat, 9, { throttle: -1, steer: 0 }); feel.push(['top speed reverse', r1(t.v)]);
  ok('field and reverse limits', Math.abs(fld - 240) < 6 && Math.abs(t.v + 140) < 4, `${r1(fld)}, ${r1(t.v)}`);
}
{
  const t = tank(0, 0, 0); run(t, flat, 1.5, { throttle: 0, steer: 1 }); const y = t.yaw; run(t, flat, 1, { throttle: 0, steer: 1 });
  ok('pivot 40 deg/s, tracks opposite', Math.abs(t.yaw - y - 40) < 1 && t.trackL < -30 && t.trackR > 30 && Math.hypot(t.pos.x, t.pos.y) < 0.01, `${r1(t.yaw - y)} deg/s, tracks ${r1(t.trackL)} ${r1(t.trackR)}`);
  const y0 = t.yaw; run(t, flat, 1, { throttle: 0, steer: 0 }); feel.push(['pivot rate', '40 deg/s, corner ' + r1(158 * 40 * D2R) + ' u/s'], ['pivot runs on after release', r1(t.yaw - y0) + ' deg']);
  const q = tank(0, 0, 0); run(q, flat, 9, { throttle: 1, steer: 1 }); const y1 = q.yaw, v = q.v; run(q, flat, 1, { throttle: 1, steer: 1 });
  ok('turn rate falls with speed', q.yaw - y1 < 32 && q.yaw - y1 > 20, `${r1(q.yaw - y1)} deg/s at ${r1(v)} u/s`);
  feel.push(['full turn at speed', `${r1(q.yaw - y1)} deg/s at ${r1(v)} u/s, radius ${Math.round(v / ((q.yaw - y1) * D2R))} u`]);
  const z = tank(0, 0, 0); run(z, flat, 4, { throttle: -1, steer: 1 }); ok('steer left turns left in reverse too', z.yaw > 40 && z.v < 0);
}

// ======================================================================= tick rates
{
  const pose = (hz) => {
    const t = tank(0, 0, 0), w = world([floor(), box(420, -9000, 0, 516, 9000, 16)]);
    run(t, w, 8, (q, s) => s < 3 ? FWD : s < 5.5 ? { throttle: 1, steer: 0.7 } : { throttle: 0, steer: 0, brake: true }, { hz });
    return t;
  };
  const a = pose(64), len = Math.hypot(a.pos.x, a.pos.y), d = [32, 128].map((h) => { const b = pose(h); return Math.max(Math.hypot(b.pos.x - a.pos.x, b.pos.y - a.pos.y) / len, Math.abs(b.yaw - a.yaw) / Math.abs(a.yaw)); });
  ok('32 and 128 ticks end within 5 % of 64', d.every((x) => x < 0.05), d.map((x) => r2(x * 100) + ' %').join(', '));
  const t = tank(0, 0, 0), x = t.pos.x; t.v = 300; T.solve(t, FWD, 5, flat); ok('dt clamped to 0.05', t.pos.x - x < 330 * 0.0501, r1(t.pos.x - x) + ' u');
  const s = JSON.stringify(t); T.solve(t, FWD, 0, flat); T.solve(t, FWD, -1, flat); T.solve(t, FWD, NaN, flat); ok('dt 0, negative, NaN: nothing', JSON.stringify(t) === s);
  T.solve(t, { throttle: NaN, steer: undefined, aimPoint: { x: NaN, y: 0, z: 0 } }, 1 / 64, flat); T.solve(t, null, 1 / 64, flat);
  const same = () => { const q = tank(0, 0, 10), k = world([floor(), box(500, -900, 0, 540, 900, 160)]); run(q, k, 4, FWD); return JSON.stringify(q); }; ok('same input, same output', same() === same());
  ok('junk input makes no NaN', [t.pos.x, t.pos.y, t.pos.z, t.yaw, t.v, t.w, t.tyaw, t.gpitch].every(isFinite));
}

// ======================================================================= kerbs
for (const h of [8, 16, 24]) for (const v of [60, 150, 330]) {
  const w = world([floor(), box(600, -900, 0, 696, 900, h)]), t = tank(250, 0, 0); t.v = v;
  const inp = v === 330 ? FWD : hold(v), m = run(t, w, 1000 / v, inp);
  let lag = 0; { const q = tank(250, 0, 0); q.v = v; let c = 0; run(q, w, 1000 / v, inp, { each: (k) => { c = T.planeFit([-126, -63, 0, 63, 126].flatMap((x) => [52, -52].map((y) => ({ x, y, z: w.ground(k.pos.x + x, y, 0) })))).c; lag = Math.max(lag, Math.abs(k.pos.z - c)); } }); }
  ok(`kerb ${h} at ${v}`, t.pos.x > 900 && m.dz <= 1.2 && m.pv <= 45, `height/tick ${r2(m.dz)}, pitch ${r1(m.pmax)} deg at ${r1(m.pv)} deg/s, lag ${r1(lag)}, sinks ${r1(m.sink)}`);
  if (v === 330) feel.push([`kerb ${h} at 330`, `pitch ${r1(m.pmax)} deg, ${r1(m.pv)} deg/s, height lag ${r1(lag)}, tracks sink ${r1(m.sink)}, speed after ${r1(t.v)}`]);
}
for (const v of [60, 330]) {
  const w = world([floor(), box(600, -900, 0, 696, 900, 32)]), t = tank(250, 0, 0); t.v = v; let imp = 0, seen = 0;
  const m = run(t, w, 8, v === 330 ? FWD : hold(60), { each: (q) => { imp = Math.max(imp, q.impact); if (q.impact) seen++; } });
  ok(`kerb 32 refused at ${v}`, t.pos.x + 144 <= 600.01 && t.pos.x + 144 > 594 && t.blocked && m.pmax < 8 && seen === 1, `nose at ${r1(t.pos.x + 144)} of 600, pitch ${r1(m.pmax)}, impact ${r1(imp)} x${seen}`);
  const x = t.pos.x; run(t, w, 2, { throttle: -1, steer: 0 }); ok(`  and backs off`, t.pos.x < x - 80);
}
{ // a kerb met by one track only, and at an angle, and stairs
  const w = world([floor(), box(600, 10, 0, 760, 900, 24)]), t = tank(250, 0, 0); let rm = 0; run(t, w, 5, FWD, { each: (q) => { rm = Math.max(rm, Math.abs(q.roll)); } });
  ok('one track over a 24 kerb', t.pos.x > 900 && rm > 4 && rm < 16, `roll ${r1(rm)} deg`);
  const w2 = world([floor(), box(600, -2000, 0, 696, 2000, 24)]), q = tank(250, -100, 35); const m = run(q, w2, 5, FWD);
  ok('24 kerb at 35 degrees', q.pos.x > 900 && m.dz < 1.2, `height/tick ${r2(m.dz)}`);
}

// ======================================================================= ramps
const ramp = (deg, h = 128) => { const L = h / Math.tan(deg * D2R); return { w: world([floor(), wedge(600, -160, 0, 600 + L, 160, h, '+x'), box(600 + L, -160, 0, 1000 + L, 160, h), wedge(1000 + L, -160, 0, 1000 + 2 * L, 160, h, '-x')]), L }; };
for (const deg of [10, 20, 30]) {
  // long ramp: pitch and holding; yard-size ramp: over it and down
  const long = world([floor(), wedge(600, -160, 0, 600 + 900 / Math.tan(deg * D2R), 160, 900, '+x')]), t = tank(300, 0, 0);
  const m = run(t, long, 14, FWD, { until: (q) => q.pos.x > 1150 }), pi = t.pitch, v = t.v;
  ok(`ramp ${deg} climbed, pitch right`, t.pos.x > 1150 && Math.abs(pi + deg) < 1 && Math.abs(t.pos.z - (t.pos.x - 600) * Math.tan(deg * D2R)) < 3, `pitch ${r1(pi)}, ${r1(v)} u/s, pitch speed ${r1(m.pv)}`);
  run(t, long, 2, { throttle: 0, steer: 0 }); const x = t.pos.x; run(t, long, 10, { throttle: 0, steer: 0 });
  ok(`  holds on ${deg} for 10 s`, Math.abs(t.pos.x - x) < 1, `drift ${r2(t.pos.x - x)} u`);
  run(t, long, 1, { throttle: -1, steer: 0 }); const down = t.v; ok(`  reverses down ${deg}`, down < -60 && down > -162, r1(down));
  const { w, L } = ramp(deg), q = tank(200, 0, 0), k = run(q, w, 30, { throttle: 1, steer: 0, surface: 'field' }, { until: (z) => z.pos.x > 1300 + 2 * L });
  ok(`  over and down (128 high)`, q.pos.x > 1300 + 2 * L && Math.abs(q.pos.z) < 1 && k.dz < 3.5 && k.pv < 60, `height/tick ${r2(k.dz)}, pitch speed ${r1(k.pv)}, sinks ${r1(k.sink)}`);
  feel.push([`ramp ${deg}`, `climbs at ${r1(v)} u/s, pitch speed ${r1(m.pv)} deg/s, over the top: pitch speed ${r1(k.pv)}, tracks sink ${r1(k.sink)}`]);
}
{
  const { w } = ramp(40);
  for (const v of [60, 330]) { const t = tank(300, 0, 0); t.v = v; let mz = 0, w2 = 0; run(t, w, 10, FWD, { each: (q, s) => { mz = Math.max(mz, q.pos.z); if (s > 4) w2 = Math.max(w2, Math.abs(q.v)); } }); ok(`ramp 40 refused at ${v}`, t.pos.x < 700 && t.blocked === 'slope' && w2 < 5, `centre at ${r1(t.pos.x - 600)} from the foot, height ${r1(mz)}, pitch ${r1(t.pitch)}`); const x = t.pos.x; run(t, w, 2, { throttle: -1, steer: 0 }); ok('  and backs off', t.pos.x < x - 60); }
  const long = world([floor(), wedge(600, -900, 0, 600 + 1200 / Math.tan(38 * D2R), 900, 1200, '+x')]), t = T.makeTank('t', T.makeConfig(), { pos: { x: 1100, y: 0, z: 500 * Math.tan(38 * D2R) }, yaw: 0, pitch: -38 });
  run(t, long, 2, FWD); ok('put on 38 degrees it slides back', t.v < -20 && isFinite(t.pos.z), `v ${r1(t.v)}`);
}

// ======================================================================= trench, pit, drops
{
  const cut = (x0, x1, d) => world([floor(-9000, x0), floor(x1, 9000), box(x0, -9000, -300, x1, 9000, -d)]);
  for (const v of [80, 240]) { const t = tank(200, 0, 0); t.v = v; const m = run(t, cut(600, 696, 72), 1100 / v, hold(v)); ok(`trench 96 x 72 crossed at ${v}`, t.pos.x > 1000 && Math.abs(t.pos.z) < 1, `pitch ${r1(m.pmax)} at ${r1(m.pv)} deg/s, sinks ${r1(m.sink)}`); if (v === 240) feel.push(['trench 96 at 240', `pitch ${r1(m.pmax)} deg, ${r1(m.pv)} deg/s, tracks sink ${r1(m.sink)}`]); }
  for (const v of [60, 330]) for (const back of [0, 1]) {
    const w = cut(600, 856, 96), t = tank(back ? 1200 : 200, 0, 0); t.v = back ? -Math.min(v, 140) : v; let e = false;
    run(t, w, 8, back ? { throttle: -1, steer: 0 } : v === 60 ? hold(60) : FWD, { each: (q) => { e = e || q.edge; } });
    ok(`pit 256 holds it at ${v}${back ? ' in reverse' : ''}`, e && t.blocked === 'edge' && (back ? t.pos.x > 856 : t.pos.x < 600) && Math.abs(t.pos.z) < 6 && Math.abs(t.v) < 3, `centre ${r1(back ? t.pos.x - 856 : 600 - t.pos.x)} from the edge, pitch ${r1(t.pitch)}`);
    const x = t.pos.x; run(t, w, 2, { throttle: back ? 1 : -1, steer: 0 }); ok('  and backs off', Math.abs(t.pos.x - x) > 80);
  }
  // pivot with the edge beside it, and slow driving along the edge at every heading
  let low = 0; for (let a = 0; a < 360; a += 15) { const w = world([box(-9000, -9000, -300, 0, 9000, 0)]), t = tank(-150, 0, a); run(t, w, 12, { throttle: 0.3, steer: a % 30 ? 1 : -1 }); low = Math.min(low, t.pos.z); }
  ok('a cliff never takes the tank, 24 headings', low > -8, `lowest ${r1(low)}`);
  for (const v of [80, 330]) {
    const w = world([box(-9000, -900, -300, 600, 900, 64), floor(600)]), t = tank(100, 0, 0, null, 64); t.v = v; let mn = 0, landed = false, hi = -99, lo = 99;
    const m = run(t, w, v === 80 ? 14 : 6, v === 80 ? hold(80) : FWD, { each: (q) => { if (landed) hi = Math.max(hi, q.pos.z); if (q.pos.x > 650 && q.pos.z < 2 && !landed) landed = true; lo = Math.min(lo, q.pos.z); mn = Math.min(mn, q.pos.z); } });
    ok(`dock 64 dropped at ${v}`, t.pos.x > 800 && landed && Math.abs(t.pos.z) < 1 && hi - Math.min(0, lo) < 6 + Math.abs(lo) && hi < 6, `rebound ${r1(hi)}, dips ${r1(-lo)}, pitch ${r1(m.pmax)} at ${r1(m.pv)} deg/s, sinks ${r1(m.sink)}`);
  }
  const t = tank(0, 0, 0, null, 400); run(t, flat, 3, null); ok('falls 400 and settles', Math.abs(t.pos.z) < 0.1 && t.grounded, r2(t.pos.z));
  const v = tank(0, 0, 0); run(v, world([]), 2, FWD); ok('no ground at all: falls, no NaN', v.pos.z < -300 && isFinite(v.pitch) && v.air);
}

// ======================================================================= walls
const wallsIn = (t, w) => { // how deep the hull is inside solids: points of a 12-u lattice in the hull box at the wall heights, minus the shortest way out along the hull
  const H = t.cfg.hull, B = T.basis(t); let worst = 0;
  const hit = (x, y, z) => { const p = T.toWorld(t.pos, B, { x, y, z }); return w.blocked(p.x, p.y, p.z); };
  for (const z of [46, 80]) for (let k = 0; k <= 60; k++) {
    const f = k / 60, E = [[H.x1, -H.y + 2 * H.y * f, -1, 0], [H.x0, -H.y + 2 * H.y * f, 1, 0], [H.x0 + (H.x1 - H.x0) * f, H.y, 0, -1], [H.x0 + (H.x1 - H.x0) * f, -H.y, 0, 1]];
    for (const [x, y, nx, ny] of E) { if (!hit(x, y, z)) continue; let d = 0; while (d < 40 && hit(x + nx * d, y + ny * d, z)) d += 1; worst = Math.max(worst, Math.min(d, edgeOut(t, w, B, x, y, z))); }
  }
  return worst;
};
function edgeOut(t, w, B, x, y, z) { for (let d = 1; d < 40; d++) for (let a = 0; a < 360; a += 45) { const p = T.toWorld(t.pos, B, { x: x + d * Math.cos(a * D2R), y: y + d * Math.sin(a * D2R), z }); if (!w.blocked(p.x, p.y, p.z)) return d; } return 40; }
{
  const w = world([floor(), box(600, -3000, 0, 640, 3000, 160)]); let worst = 0, stuck = [], through = 0, table = [];
  for (let a = -90; a <= 90; a += 5) {
    const t = tank(300, 0, a); t.v = 200; let y3 = 0; const y0 = t.pos.y, imp = [];
    run(t, w, 6, FWD, { each: (q, s) => { worst = Math.max(worst, wallsIn(q, w)); if (q.pos.x > 600) through++; if (s < 3.01) y3 = q.pos.y; if (q.impact) imp.push(r1(q.impact)); } });
    const along = Math.abs(t.pos.y - y3) / 3, want = Math.abs(a) >= 25; if (want && along < 15) stuck.push(a);
    if (a >= 0 && a % 15 === 0) table.push(`${90 - a}:${Math.round(along)}`);
    if (imp.length > 3) stuck.push(`${a}(${imp.length} hits)`);
  }
  ok('slides along a wall, headings to 65 deg into it', !stuck.length && worst <= 6 && !through, `deepest ${worst} u; angle to wall:speed along it ${table.join(' ')}${stuck.length ? '; stuck ' + stuck.join(' ') : ''}`);
  feel.push(['wall slide (deg into wall : u/s)', table.join('  ')]);
  const t = tank(300, 0, 0); t.v = 330; let imp = 0, n = 0; run(t, w, 4, FWD, { each: (q) => { imp = Math.max(imp, q.impact); if (q.impact) n++; } });
  ok('head-on: stops at the wall, one thud', t.pos.x + 144 <= 600.5 && t.pos.x + 144 > 594 && n === 1 && t.v < 5, `nose at ${r1(t.pos.x + 144)}, impact ${r1(imp)} x${n}`);
  run(t, w, 3, { throttle: 0, steer: 1 }); ok('  can pivot out of it', t.yaw > 60 && wallsIn(t, w) <= 6, `yaw ${r1(t.yaw)} after 3 s`);
  let jit = 0, prev = null; const q = tank(300, 0, 65); run(q, w, 8, FWD, { each: (k, s) => { if (s > 5) { const o = [k.out.vel.x, k.out.vel.y]; if (prev) jit = Math.max(jit, Math.hypot(o[0] - prev[0], o[1] - prev[1])); prev = o; } } });
  ok('slide is smooth', jit < 40, `greatest speed change between ticks ${r1(jit)} u/s`);
  const p = tank(530, 0, 90); run(p, w, 2, { throttle: 0, steer: -1 }); ok('pivots beside a wall (4 u gap)', p.yaw < 40 && wallsIn(p, w) <= 6, `yaw ${r1(p.yaw)}, pushed to ${r1(p.pos.x)}`);
  const al = world([floor(), box(-900, 95, 0, 900, 140, 160), box(-900, -140, 0, 900, -95, 160)]), s = tank(0, 0, 0); let bad = 0; run(s, al, 3, { throttle: 0, steer: 1 }, { each: (k) => { bad = Math.max(bad, wallsIn(k, al)); } }); const y = s.yaw; run(s, al, 6, FWD);
  ok('alley 190: cannot turn round, still drives out', y < 40 && bad <= 6 && s.pos.x > 700, `yaw ${r1(y)} at most, then x ${r1(s.pos.x)}`);
  const low = world([floor(), box(500, -900, 135, 700, 900, 300)]), u = tank(0, 0, 0); run(u, low, 6, FWD); ok('drives under 135 clear height', u.pos.x > 900);
  const jw = world([floor(), box(600, -3000, 0, 640, 3000, 160)]), jt = tank(400, 0, 2); run(jt, jw, 4, FWD); const j0 = jw.stats.sweep; run(jt, jw, 2, FWD); ok('held against a wall: few traces', (jw.stats.sweep - j0) / 128 < 24, `${r1((jw.stats.sweep - j0) / 128)} sweeps a tick`); feel.push(['sweeps a tick, pushing on a wall', r1((jw.stats.sweep - j0) / 128)]);
  const thin = world([floor(), box(600, -4, 0, 608, 4, 200)]), z = tank(300, 0, 0); z.v = 330; run(z, thin, 3, FWD); ok('stopped by an 8-u post in the middle', z.pos.x + 144 < 602, r1(z.pos.x + 144));
}

{ // posts thinner than a tick is long (finding 12), at every tick rate, met by the front, the corner, the side of a turning hull; and a way out afterwards
  const bad = []; let n = 0; const within = (t, x, y, s) => { const q = T.toLocal(t.pos, T.basis(t), { x, y, z: 0 }), H = t.cfg.hull, m = s / 2 + 0.5; return q.x > H.x0 + m && q.x < H.x1 - m && Math.abs(q.y) < H.y - m; };
  for (const s of [2, 4, 8]) for (const hz of [20, 32, 64]) for (const y of [0, 7.3, -33, 60, 65]) for (const v of [330, -140]) {
    const x = v > 0 ? 600 : -600, w = world([floor(), box(x - s / 2, y - s / 2, 0, x + s / 2, y + s / 2, 200)]), t = tank(0, 0, 0); t.v = v; n++; let hid = 0;
    const swallowed = () => within(t, x, y, s);
    run(t, w, 3, { throttle: Math.sign(v), steer: 0 }, { hz, each: () => { if (swallowed()) hid++; } }); if (hid) bad.push(`${s} u at ${hz}, y ${y}, v ${v}: ${hid} ticks inside`);
    run(t, w, 1.5, { throttle: 0, steer: 0, brake: true }, { hz }); const x2 = t.pos.x; run(t, w, 2, { throttle: -Math.sign(v), steer: 0 }, { hz }); if (Math.abs(t.pos.x - x2) < 60) bad.push(`${s} u at ${hz}, y ${y}, v ${v}: no way back`);
  }
  for (const s of [2, 8]) for (const hz of [20, 64]) for (const at of [100, 130]) { const w = world([floor(), box(at, 100, 0, at + s, 100 + s, 200)]), t = tank(0, 0, 0); let hid = 0; run(t, w, 4, { throttle: 0, steer: 1 }, { hz, each: () => { if (within(t, at + s / 2, 100 + s / 2, s)) hid++; } }); const y0 = t.yaw; n++; if (hid) bad.push(`pivot swept a post of ${s} at ${hz}`); run(t, w, 1.5, { throttle: 0, steer: -1 }, { hz }); if (t.yaw > y0 - 20) bad.push(`pivot stuck on a post of ${s} at ${hz}`); }
  ok(`posts of 2, 4, 8 u at 20, 32, 64 ticks, ${n} ways: none is run over, always a way back`, !bad.length, bad.slice(0, 4).join('; ') || undefined);
  let held = 0; for (const [px, py] of [[0, 0], [80, 30], [-90, -40], [120, 10]]) { const w = world([floor(), box(px - 2, py - 2, 0, px + 2, py + 2, 200)]), t = tank(0, 0, 0); run(t, w, 10, FWD); if (t.pos.x < 300) held++; }
  ok('a post that appears inside the hull does not hold it for ever', held === 0, held);
}
{ // the wall takes the speed once: steady fall with the angle, the same at every tick rate (findings 14 and 19)
  const w = world([floor(), box(600, -9000, 0, 640, 9000, 160)]), after = (deg, hz, secs = 0.25) => { const t = tank(600 - 66 * Math.cos(deg * D2R) - 200 * Math.sin(deg * D2R), 0, 90 - deg); t.v = 300; t.cfg.vmaxRoad = 300; let hit = -1, v = 0; run(t, w, 9, FWD, { hz, each: (q, s) => { if (hit < 0 && q.blocked) hit = s; if (hit >= 0 && !v && s >= hit + secs) v = q.v; }, until: () => v }); return [v, t]; };
  const V = [], bad = []; for (let a = 1; a <= 30; a++) { const [v64] = after(a, 64, 0.02), k = [32, 128].map((h) => after(a, h, a > 3 ? 0.02 : 0.02)[0]); V.push(v64); for (const q of k) if (Math.abs(q - v64) / v64 > 0.05) bad.push(`${a} deg ${r1(v64)} / ${r1(q)}`); }
  let up = 0; for (let i = 1; i < V.length; i++) if (V[i] > V[i - 1] + 0.5) up++;
  ok('glancing wall 1..30 deg: speed after the touch falls steadily, within 5 % at 32 / 64 / 128 ticks', !up && !bad.length && V[0] > 285 && V[29] > 230 && V[29] < 270, `1:${r1(V[0])} 5:${r1(V[4])} 10:${r1(V[9])} 20:${r1(V[19])} 30:${r1(V[29])}; ${bad.slice(0, 3).join('; ')}`); feel.push(['speed after a wall touch at 300', [1, 5, 10, 20, 30].map((a) => `${a} deg ${Math.round(V[a - 1])}`).join(', ')]);
  const al = []; for (const a of [5, 20, 45, 60]) for (const st of [0, 0.01]) { const t = tank(600 - 66 * Math.cos(a * D2R) - 230 * Math.sin(a * D2R), 0, 90 - a); t.v = 200; let hit = -1, done = -1; run(t, w, 8, { throttle: 1, steer: st }, { each: (q, s) => { if (hit < 0 && q.blocked) hit = s; if (hit >= 0 && done < 0 && Math.abs(q.yaw - 90) < 0.6) done = s; } }); al.push([a, done - hit, t.v]); }
  ok('the wall lines the hull up at about 25 deg/s', al.every(([a, s, v]) => s > 0 && s < a / 25 + 0.6 && v > 320), al.filter((q, i) => i % 2 === 0).map(([a, s]) => `${a} deg ${r2(s)} s`).join(', '));
  const t = tank(300, 0, 70); t.v = 200; run(t, w, 5, { throttle: 1, steer: -0.5 }); ok('steering into the wall is not overruled', t.yaw < 60, `yaw ${r1(t.yaw)}`);
}
{ // too high to climb, too low for the old sweeps, or between the tracks (finding 18)
  const bad = []; for (const [n, b] of [['60 x 60 x 40 in the middle', box(570, -30, 0, 630, 30, 40)], ['43 high, 100 wide', box(570, -50, 0, 670, 50, 43)], ['80 x 44 high', box(570, -40, 0, 650, 40, 44)], ['30 high in the middle', box(570, -30, 0, 630, 30, 30)], ['40 high outside the track', box(500, 54, 0, 900, 100, 40)], ['28.5 high', box(570, -20, 0, 600, 20, 28.5)]])
    for (const v of [60, 330]) for (const back of [0, 1]) { const w = world([floor(), back ? box(-b.b[0], b.a[1], 0, -b.a[0], b.b[1], b.b[2]) : b]), t = tank(0, 0, 0); t.v = back ? -Math.min(v, 140) : v; run(t, w, back ? 9 : 7, back ? { throttle: -1 } : v === 60 ? hold(60) : FWD); const f = back ? -t.pos.x + 142 : t.pos.x + 144, face = b.a[0]; if (f > face + 1 && !(n.includes('outside') && Math.abs(t.pos.y) > 11)) bad.push(`${n} at ${v}${back ? ' back' : ''}: ${r1(f - face)} u over it`); }
  ok('low blocks 28.5 to 44 high, 6 shapes, both ways, at 60 and 330: refused', !bad.length, bad.slice(0, 4).join('; ') || undefined);
  const w = world([floor(), box(500, 54, 0, 1500, 100, 40)]), t = tank(0, 0, 0); run(t, w, 9, FWD); ok('  a side barrier 40 high met by the corner: the hull passes beside it or stops, never on it', wallsLow(t, w) <= 6, `y ${r1(t.pos.y)}, x ${r1(t.pos.x)}`);
}
function wallsLow(t, w) { let n = 0; const B = T.basis(t), H = t.cfg.hull; for (let k = 0; k <= 60; k++) for (const y of [-H.y, H.y]) { const p = T.toWorld(t.pos, B, { x: H.x0 + (H.x1 - H.x0) * k / 60, y: y - Math.sign(y) * 6, z: 34 }); if (w.blocked(p.x, p.y, p.z)) n = 9; } return n; }
{ // the other feels
  const t = tank(0, 0, 0); T.setProfile(t.cfg, 'street'); run(t, flat, 9, FWD); const v = t.v; run(t, flat, 5, { throttle: 1, steer: 1 }); const vt = t.v, y = t.yaw; run(t, flat, 1, { throttle: 1, steer: 1 }); const w1 = t.yaw - y; t.v = 300; t.w = 0; const x = t.pos.x, z = t.pos.y; run(t, flat, 9, { throttle: 0 }, { until: (q) => q.v === 0 }); const c = Math.hypot(t.pos.x - x, t.pos.y - z); run(t, flat, 9, { throttle: 1, surface: 'open' });
  ok('profile street: 300, a full turn costs 60 %, coasts out, 400 on open road', Math.abs(v - 300) < 1 && Math.abs(vt - 120) < 6 && w1 > 38 && w1 < 45.1 && Math.abs(c - 225) < 25 && Math.abs(t.v - 400) < 2 && !T.setProfile(t.cfg, 'nope'), `${r1(v)}, turning ${r1(vt)} at ${r1(w1)} deg/s = radius ${Math.round(vt / (w1 * D2R))} u, coasts ${Math.round(c)} u, open ${r1(t.v)}`); feel.push(['street: full turn / coast', `${r1(vt)} u/s at ${r1(w1)} deg/s, radius ${Math.round(vt / (w1 * D2R))} u; coasts ${Math.round(c)} u from 300`]);
}

// ======================================================================= fuzz
{
  const N = 1200, R = rng(seed0 * 7919); let nan = 0, deep = 0, deepAt = '', stuck = [], out = 0, sweeps = 0, ticks = 0;
  for (let n = 0; n < N; n++) {
    const S = [floor(-1500, 1500)]; const W = 1100;
    S.push(box(-W - 40, -W, 0, -W, W, 160), box(W, -W, 0, W + 40, W, 160), box(-W, W, 0, W, W + 40, 160), box(-W, -W - 40, 0, W, -W, 160));
    for (let i = 0; i < 9; i++) {
      const x = R() * 1900 - 950, y = R() * 1900 - 950; if (Math.hypot(x, y) < 420) continue;
      const a = 20 + R() * 160, b = 12 + R() * 60, h = [8, 16, 24, 32, 60, 160, 160][Math.floor(R() * 7)], s = box(x - a, y - b, 0, x + a, y + b, h, Math.floor(R() * 4) * (R() < 0.5 ? 45 : 90)); s.R0 = 1; S.push(s);
    }
    const w = world(S), t = tank(0, 0, R() * 360); let thr = 1, st = 0, br = false, dp = 0;
    for (let i = 0; i < 320; i++) {
      if (i % 40 === 0) { thr = R() < 0.75 ? 1 : -1; st = R() < 0.45 ? 0 : R() * 2 - 1; br = R() < 0.05; }
      T.solve(t, { throttle: thr, steer: st, brake: br, slow: R() < 0.02 }, 1 / 64, w); ticks++;
      if (![t.pos.x, t.pos.y, t.pos.z, t.yaw, t.pitch, t.roll, t.v, t.w].every(isFinite)) { nan++; break; }
      if (i % 8 === 7) { const d = wallsIn(t, w); if (d > dp) { dp = d; if (VERB && d > 6) console.log(`     fuzz #${n} tick ${i}: ${d} u in, pos ${r1(t.pos.x)} ${r1(t.pos.y)} ${r1(t.pos.z)} yaw ${r1(t.yaw)} pitch ${r1(t.pitch)} roll ${r1(t.roll)} v ${r1(t.v)} w ${r1(t.w)} ${t.blocked} jam ${r1(t.jam)}`); } }
      if (Math.abs(t.pos.x) > W || Math.abs(t.pos.y) > W) { out++; break; }
    }
    if (dp > deep) { deep = dp; deepAt = '#' + n; }
    sweeps += w.stats.sweep;
    // can it still get away? Try the eight simple commands from here; one must move or turn it
    const save = JSON.stringify(t), was = [t.pos.x, t.pos.y, t.yaw]; let best = 0;
    for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]) {
      const q = T.makeTank('q', t.cfg, null); Object.assign(q, JSON.parse(save)); q.cfg = t.cfg;
      for (let i = 0; i < 128; i++) T.solve(q, { throttle: a, steer: b }, 1 / 64, w);
      best = Math.max(best, Math.hypot(q.pos.x - was[0], q.pos.y - was[1]) + Math.abs(q.yaw - was[2]));
      if (best > 40) break;
    }
    if (best <= 40) stuck.push(`#${n}(${r1(best)})`);
  }
  ok(`${N} random drives: no NaN, none outside`, nan === 0 && out === 0, `NaN ${nan}, outside ${out}`);
  ok('  never more than 6 u into a wall', deep <= 6, `deepest ${deep} u ${deepAt}`);
  ok('  always a way out', !stuck.length, stuck.slice(0, 8).join(' ') || `${r1(sweeps / ticks)} sweeps a tick among obstacles`);
  // dropped into solids at random: must be able to free itself
  let held = 0; for (let n = 0; n < 200; n++) {
    const w = world([floor(), box(0, -3000, 0, 40, 3000, 160)]), t = tank(-144 + R() * 30, 0, R() * 30 - 15); const s = t.pos.x;
    for (let i = 0; i < 256; i++) T.solve(t, { throttle: -1, steer: 0 }, 1 / 64, w); if (t.pos.x > s - 60) { held++; if (VERB) console.log(`     held: start ${r1(s)} yaw ${r1(t.yaw)} now ${r1(t.pos.x)} ${t.blocked} ${t.jam}`); }
  }
  ok('200 starts up to 30 u inside a wall: all back out', held === 0, held);
}

// ======================================================================= S-bend, autopilot
{
  const yard = JSON.parse(fs.readFileSync(fileURLToPath(new URL('../yard.json', import.meta.url)), 'utf8')), pts = yard.tours.sbend, goal = pts[pts.length - 1];       // street 260 wide with two bends, then the pen's wall
  const w = world([floor(), ...yard.solids.filter((k) => /^(sbend|pen)/.test(k.id)).map((k) => box(...k.mins, ...k.maxs))]);
  for (const sp of [120, 330]) {
    const t = tank(-1728, 1856, 0), path = T.makePath(pts); let hit = 0, off = 0, s = 0;
    for (; s < 90 * 64; s++) {
      const i = T.autopilot(t, path, { speed: sp, arrive: 12, loop: 'once' }, 1 / 64); if (i.done) break; T.solve(t, i, 1 / 64, w); if (t.blocked) hit++;
      let d = 1e9; for (let k = 0; k < 4; k++) { const [ax, ay] = pts[k], bx = pts[k + 1][0] - ax, by = pts[k + 1][1] - ay, f = Math.min(1, Math.max(0, ((t.pos.x - ax) * bx + (t.pos.y - ay) * by) / (bx * bx + by * by))); d = Math.min(d, Math.hypot(t.pos.x - ax - bx * f, t.pos.y - ay - by * f)); } off = Math.max(off, d);
    }
    ok(`S-bend driven at ${sp}`, path.done && hit === 0 && off < 8 && !path.short && Math.hypot(t.pos.x - goal[0], t.pos.y - goal[1]) < 24, `${r1(s / 64)} s, ${r1(off)} u off the line, ${hit} touches`);
    if (sp === 330) feel.push(['S-bend (autopilot)', `${r1(s / 64)} s, ${r1(off)} u off the line`]);
  }
  const e = tank(0, 0, 0), short = T.makePath([[0, 0], [400, 0]]), ew = world([floor(), box(450, -900, 0, 490, 900, 160)]); let es = 0; for (; es < 64 * 20 && !short.done; es++) T.solve(e, T.autopilot(e, short, {}, 1 / 64), 1 / 64, ew);
  ok('last point nearer to a wall than the hull is long: gives up there', short.done && short.short > 50 && es < 64 * 8, `${r1(short.short)} u short after ${r1(es / 64)} s`);
  const t = tank(0, 0, 0), path = T.makePath([[0, 0], [600, 0], [600, 600]]); let far = 0; for (let i = 0; i < 64 * 60; i++) { T.solve(t, T.autopilot(t, path, { loop: 'ring' }, 1 / 64), 1 / 64, flat); far = Math.max(far, t.pos.x, t.pos.y); }
  ok('ring path keeps going', !path.done && far < 680 && Math.abs(t.distR) > 3000, `${Math.round(t.distR)} u`);
  const q = tank(0, 0, 0), sh = T.makePath([[0, 0], [600, 0]]); let turns = 0, l = 0; for (let i = 0; i < 64 * 60; i++) { T.solve(q, T.autopilot(q, sh, { loop: 'shuttle' }, 1 / 64), 1 / 64, flat); if (sh.i !== l) { turns++; l = sh.i; } } ok('shuttle path turns round', turns >= 4, turns);
}

// ======================================================================= turret, gun, hits
{
  const aim = { x: 1500, y: 700, z: 120 }, t = tank(0, 0, 0); let worst = 0;
  const err = (q) => { const m = q.out.muzzle, d = [aim.x - m.trunnion.x, aim.y - m.trunnion.y, aim.z - m.trunnion.z], L = Math.hypot(...d); return Math.acos(Math.min(1, (d[0] * m.dir.x + d[1] * m.dir.y + d[2] * m.dir.z) / L)) / D2R; };
  const w = world([floor(), box(300, -900, 0, 396, 900, 24)]);
  run(t, w, 8, (q) => ({ throttle: 0.75, steer: q.pos.x > 450 ? -0.6 : 0, aimPoint: aim }), { each: (q, s) => { if (s > 2) worst = Math.max(worst, err(q)); } });
  ok('turret holds a world point over a kerb and through a turn', worst < 0.3, `worst ${r2(worst)} deg, hull turned ${r1(t.yaw)}`);
  const p = tank(0, 0, 0); let wp = 0; run(p, flat, 6, { throttle: 0, steer: 0.625, aimPoint: aim }, { each: (q, s) => { if (s > 2) wp = Math.max(wp, err(q)); } }); ok('  and in a 25 deg/s pivot', wp < 0.3, r2(wp));
  const s = tank(0, 0, 0), back = { x: -1500, y: -10, z: 90 }; let tm = 0; run(s, flat, 9, { throttle: 0, steer: 0, aimPoint: back }, { each: (q, z) => { if (!tm && Math.abs(Math.abs(q.tyaw) - 179.6) < 0.5) tm = z; } });
  ok('half turn of the turret at 35 deg/s', Math.abs(tm - 180 / 35) < 0.2, r2(tm) + ' s'); feel.push(['turret half turn', r2(tm) + ' s']);
  const g = tank(0, 0, 0); run(g, flat, 3, { aimPoint: { x: 900, y: 0, z: 3000 } }); const up = g.gpitch; run(g, flat, 3, { aimPoint: { x: 900, y: 0, z: -3000 } }); ok('gun limits +18 / -8', up === 18 && g.gpitch === -8);
  const u = T.makeTank('u', T.makeConfig({ fusedGun: false }), { pos: { x: 0, y: 0, z: 0 }, yaw: 0 }), a2 = { x: 1200, y: 300, z: 250 }; run(u, flat, 4, { aimPoint: a2 }); const m = u.out.muzzle, k = (a2.x - m.pos.x) / m.dir.x; ok('separate barrel: bore line meets the aim point', Math.abs(m.pos.y + m.dir.y * k - 300) < 1 && Math.abs(m.pos.z + m.dir.z * k - 250) < 1);
  const h = tank(0, 0, 0); run(h, flat, 1, { steer: 1 }); const ty = h.tyaw; ok('no aim point: turret turns with the hull', ty === 0);
  const rc = tank(0, 0, 0); run(rc, flat, 0.2, null); T.applyRecoil(rc, { x: 1, y: 0, z: 0 }); let mn = 0, mx = 0; run(rc, flat, 2, null, { each: (q) => { mn = Math.min(mn, q.vis.p); mx = Math.max(mx, q.vis.p); } }); ok('recoil lifts the nose, collision pose untouched', mn < -0.8 && mn > -4 && Math.abs(rc.pitch) < 1e-6, `${r2(mn)} then ${r2(mx)} deg`); feel.push(['recoil rock', `${r2(mn)} then ${r2(mx)} deg`]);
}
{
  let bad = [];
  for (const yaw of [0, 37, 200]) for (const ty of [0, 90]) {
    const t = tank(500, -300, yaw); t.tyaw = ty; T.refresh(t); const B = t.out.pose.basis, c = [1, 0, 45];
    for (const [f, d] of [['front', [1, 0, 0]], ['rear', [-1, 0, 0]], ['left', [0, 1, 0]], ['right', [0, -1, 0]], ['top', [0.0, 0.3, 1]], ['belly', [0, 0, -1]]]) {
      const from = f === 'top' ? [100, 0, 400] : [c[0] + d[0] * 600, d[1] * 600, c[2] + d[2] * 600], to = f === 'top' ? [100, 0, -50] : c, h = T.hitTank(t, T.toWorld(t.pos, B, { x: from[0], y: from[1], z: from[2] }), T.toWorld(t.pos, B, { x: to[0], y: to[1], z: to[2] }), 0);
      if (!h || h.face !== f || h.part !== 'hull') bad.push(`hull ${f} ${yaw} ${h && h.face}`);
      const q = t.out.turret, tb = q.basis, h2 = T.hitTank(t, T.toWorld(q.pos, tb, { x: d[0] * 400, y: d[1] * 400, z: 18 + d[2] * (f === 'belly' ? 0 : 400) }), T.toWorld(q.pos, tb, { x: 0, y: 0, z: 18 }), 0);
      if (f !== 'belly' && (!h2 || h2.face !== f || h2.part !== 'turret')) bad.push(`turret ${f} ${yaw} ${h2 && h2.face + h2.part}`);
    }
  }
  ok('hit face right for 6 directions, hull and turret', !bad.length, bad.slice(0, 4).join('; ') || undefined);
  const t = tank(0, 0, 0), a = T.hitTanks([t], { x: 600, y: 0, z: 45 }, { x: 0, y: 0, z: 45 }, 0, 'x'); ok('hitTanks: point, multiplier, ignore', a.id === 't' && Math.abs(a.point.x - 144) < 1e-6 && a.mult === 0.5 && a.normal.x === 1 && T.hitTanks([t], { x: 600, y: 0, z: 45 }, { x: 0, y: 0, z: 45 }, 0, 't') === null);
  ok('misses, grows by radius, starts inside', T.hitTank(t, { x: 600, y: 80, z: 45 }, { x: -600, y: 80, z: 45 }, 0) === null && !!T.hitTank(t, { x: 600, y: 80, z: 45 }, { x: -600, y: 80, z: 45 }, 20) && T.hitTank(t, { x: 140, y: 0, z: 45 }, { x: 0, y: 0, z: 45 }, 0).t === 0 && T.hitTank(t, { x: 140, y: 0, z: 45 }, { x: 0, y: 0, z: 45 }, 0).face === 'front');
}

// ======================================================================= players
const probe = (w, blockedAt) => ({ fits: (id, x, y, z) => !(blockedAt && blockedAt(x, y, z)) && ![[-16, -16], [16, -16], [-16, 16], [16, 16], [0, 0]].some(([a, b]) => w.blocked(x + a, y + b, z + 4) || w.blocked(x + a, y + b, z + 60)), floor: (x, y, z) => w.ground(x, y, z), line: (ax, ay, az, bx, by, bz) => w.sweep(ax, ay, az, bx, by, bz) === 1 });
const isIn = (t, p) => T.inHull(t, p.x, p.y, p.z, -0.05);         // the exact test: a turned hull against his upright box
{
  const R = rng(seed0 * 31 + 5), pr = probe(flat);
  for (const [name, inp, v0] of [['still', { throttle: 0 }, 0], ['60', hold(60), 60], ['150', hold(150), 150], ['330', FWD, 330], ['pivot', { throttle: 0, steer: 1 }, 0]]) {
    let bad = 0, behind = 0, k = {}, far = 0;
    const t = tank(0, 0, 30, { push: { crushFrom: 1e9, lethalAt: 2e9 } }); t.v = v0; if (name === 'pivot') t.w = 40; if (v0) run(t, flat, 0.5, inp);
    for (let n = 0; n < 5000; n++) {
      T.solve(t, typeof inp === 'function' ? inp(t) : inp, 1 / 64, flat); t.contacts = [];
      const H = t.cfg.hull, side = n % 2, ed = R() * 14; // a man near the outline, as one tick of closing leaves him; every tenth anywhere
      let q = n % 10 === 0 ? { x: H.x0 + R() * 286, y: R() * 132 - 66 } : side ? { x: R() < 0.5 ? H.x1 + 24 - ed : H.x0 - 24 + ed, y: R() * 160 - 80 } : { x: H.x0 - 10 + R() * 306, y: (R() < 0.5 ? 1 : -1) * (H.y + 24 - ed) };
      const g = T.toWorld(t.pos, T.basis(t), { x: q.x, y: q.y, z: 0 }), p = { id: 1, x: g.x, y: g.y, z: 0, vx: R() * 500 - 250, vy: R() * 500 - 250, vz: 0, team: R() < 0.5 ? 0 : 1 };
      const A = T.pushPlayers(t, [p], 1 / 64, n, pr); let done = false;
      for (const a of A) { k[a.kind] = (k[a.kind] || 0) + 1; if (a.pos) { const f0 = T.toLocal(t.pos, T.basis(t), p), f1 = T.toLocal(t.pos, T.basis(t), a.pos); if (v0 > 60 && f0.x > 130 && f1.x < H.x0) behind++; far = Math.max(far, Math.hypot(a.pos.x - p.x, a.pos.y - p.y)); p.x = a.pos.x; p.y = a.pos.y; p.z = a.pos.z; } if (a.kind === 'halt' || a.kind === 'hold' || a.kind === 'crush') done = true; }
      if (!done && isIn(t, p)) bad++;
    }
    ok(`5000 players, tank ${name}: nobody left inside`, bad === 0 && behind === 0, `${JSON.stringify(k).replace(/"/g, '')}, furthest push ${r1(far)}`);
  }
}
{ // a man walking about while the tank drives and pivots through him: contact held over many ticks
  const pr = probe(flat); let bad = 0, maxd = 0;
  const cases = [['front', FWD, 330, [250, 20]], ['front corner', FWD, 200, [260, 74]], ['rear', { throttle: -1 }, -140, [-260, -30]], ['pivot left side', { steer: 1 }, 0, [130, 80]], ['pivot right side', { steer: -1 }, 0, [120, -82]], ['pivot tail', { steer: 1 }, 0, [-120, -80]], ['turning', { throttle: 1, steer: 1 }, 200, [240, 60]]];
  for (const [n, inp, v, at] of cases) {
    const t = tank(0, 0, 0, { push: { crushFrom: 1e9, lethalAt: 2e9 } }); t.v = v; const p = { id: 7, x: at[0], y: at[1], z: 0, vx: 0, vy: 0, vz: 0, team: 1 }; let acts = 0, kill = 0;
    for (let i = 0; i < 64 * 4; i++) { p.x += p.vx / 64; p.y += p.vy / 64; p.vx *= 0.9; p.vy *= 0.9; T.solve(t, inp, 1 / 64, flat); for (const a of T.pushPlayers(t, [p], 1 / 64, i / 64, pr)) { if (a.kind === 'push') { acts++; maxd = Math.max(maxd, Math.hypot(a.pos.x - p.x, a.pos.y - p.y)); Object.assign(p, a.pos); p.vx = a.vel.x; p.vy = a.vel.y; } else kill++; } if (isIn(t, p)) bad++; }
    if (!acts || kill) { bad++; console.log(`     ${n}: pushes ${acts}, other ${kill}`); }
  }
  ok('held contact, 7 cases: pushed clear, never inside', bad === 0, `greatest step ${r1(maxd)} u`); feel.push(['player pushed, largest step', r1(maxd) + ' u']);
}
// a run with one or more men: they fall, walk (vx, vy kept up when walk), get what the actions say. Returns what happened
function crowdRun(t, w, inp, secs, men, o = {}) {
  const hz = o.hz || 64, dt = 1 / hz, pr = o.probe || probe(w), M = new Map(), tanks = o.tanks || [t], out = { kinds: {}, inside: 0, close: 1e9, dead: 0, first: {}, step: 0, both: 0 };
  const G = 800, hp = (p) => (p.hp === undefined ? 100 : p.hp);
  for (let i = 0; i < secs * hz; i++) {
    const now = i * dt;
    for (const p of men) {                                             // the engine's part: gravity, friction, his legs
      if (p.dead) continue; const g = w.ground(p.x, p.y, p.z), air = !(p.z <= g + 0.1);
      if (p.walk) { p.vx = p.walk[0]; p.vy = p.walk[1]; } else if (!air) { p.vx *= 0.92; p.vy *= 0.92; }
      const bump = (x, y) => men.some((q) => q !== p && !q.dead && Math.abs(q.z - p.z) < 72 && Math.abs(q.x - x) < 32 && Math.abs(q.y - y) < 32 && Math.hypot(q.x - x, q.y - y) < Math.hypot(q.x - p.x, q.y - p.y));
      if (air) p.vz -= G * dt; const nx = p.x + p.vx * dt, ny = p.y + p.vy * dt; if (pr.fits(p.id, nx, p.y, p.z) && !bump(nx, p.y)) p.x = nx; else p.vx = 0; if (pr.fits(p.id, p.x, ny, p.z) && !bump(p.x, ny)) p.y = ny; else p.vy = 0;
      p.z += p.vz * dt; const g2 = w.ground(p.x, p.y, p.z); if (p.z < g2) { p.z = g2; p.vz = 0; }
    }
    for (const q of tanks) { const k = o.hold && q === t ? (t.v = o.hold, inp) : (q.inp || inp); T.solve(q, typeof k === 'function' ? k(q, now) : k, dt, w); }
    if (tanks.length > 1) T.separateTanks(tanks, w);
    for (const a of T.pushAll(tanks, men.filter((p) => !p.dead), dt, now, pr, M)) {
      out.kinds[a.kind] = (out.kinds[a.kind] || 0) + 1; if (out.first[a.kind] === undefined) out.first[a.kind] = now; if (a.why === 'both') out.both++; if (a.eject) out.eject = now;
      const p = men.find((q) => q.id === a.id); if (!p) continue;
      if (a.pos) { out.step = Math.max(out.step, Math.hypot(a.pos.x - p.x, a.pos.y - p.y)); Object.assign(p, a.pos); } if (a.vel) { p.vx = a.vel.x; p.vy = a.vel.y; p.vz = a.vel.z; }
      if (a.damage) { p.hp = hp(p) - a.damage; if (p.hp <= 0) { p.dead = true; out.dead++; if (out.died === undefined) out.died = now; out.why = a.why; } }
    }
    const L = men.filter((p) => !p.dead); for (const q of tanks) for (const p of L) if (isIn(q, p)) out.inside++;
    for (let a = 0; a < L.length; a++) for (let b = a + 1; b < L.length; b++) if (Math.abs(L[a].z - L[b].z) < 60) out.close = Math.min(out.close, Math.max(Math.abs(L[a].x - L[b].x), Math.abs(L[a].y - L[b].y)));
    if (o.each) o.each(now, men); if (o.until && o.until(men)) break;
  }
  return out;
}
const man = (id, x, y, team, z = 0, o) => Object.assign({ id, x, y, z, vx: 0, vy: 0, vz: 0, team }, o);
{
  const w = world([floor(), box(320, -500, 0, 360, 500, 200)]);
  const go = (team, v) => { const t = tank(0, 0, 0); t.v = v; const p = man(3, 240, 0, team), r = crowdRun(t, w, { throttle: 0.3 }, 4, [p]); return { r, p, t }; };
  const a = go(1, 100), b = go(0, 100), c = go(1, 10);
  ok('against a wall, sides free: enemy and team-mate both glide out, no set-down, no long step', [a, b, c].every((q) => !q.p.dead && !q.r.inside && q.r.eject === undefined && Math.abs(q.p.y) > 80 && q.r.step < 9), [a, b, c].map((q) => `y ${r1(q.p.y)} step ${r1(q.r.step)}`).join('; '));
  // a niche 40 wide: no way out to either side
  const nw = world([floor(), box(320, -500, 0, 360, 500, 200), box(250, 20, 0, 320, 400, 200), box(250, -400, 0, 320, -20, 200)]), nt = (team) => { const t = tank(0, 0, 0); t.v = 100; const p = man(3, 270, 0, team), r = crowdRun(t, nw, { throttle: 0.3 }, 4, [p]); return { r, p, t }; };
  const wide = world([floor(), box(-900, 84, 0, 320, 124, 200), box(-900, -124, 0, 320, -84, 200), box(320, -500, 0, 360, 500, 200)]), dead = (team) => { const t = tank(-200, 0, 0); t.v = 100; const p = man(3, 100, 0, team), r = crowdRun(t, wide, { throttle: 0.3 }, 5, [p]); return { r, p, t }; };
  const e1 = nt(1), e2 = dead(1), f2 = dead(0);
  ok('a niche the hull cannot enter: he is left alone', !e1.p.dead && !e1.r.inside, JSON.stringify(e1.r.kinds));
  ok('dead end 168 wide, both sides blocked, wall behind: enemy run over, team-mate not', e2.p.dead && e2.r.why === 'pin' && !e2.r.inside && !f2.p.dead && !f2.r.inside, `${r2(e2.r.died)} s; friend ${JSON.stringify(f2.r.kinds)}, set down ${f2.r.eject === undefined ? 'no' : 'at ' + r2(f2.r.eject)}`);
  { let far = 0, late = 0, ins = 0, thru = 0, n = 0; const longs = [];                             // standing men before a hull at every speed, offset and heading: how long, how far in one tick, never through a wall
    for (const v of [40, 60, 110, 139, 200, 330]) for (const y of [-70, -30, 0, 1, 40, 76]) for (const yaw of [0, 30, 45, 73]) for (const wall of [0, 1]) {
      const c = Math.cos(yaw * D2R), q = Math.sin(yaw * D2R), R = (x, yy) => [x * c - yy * q, x * q + yy * c], W2 = R(300, y + 46), w3 = world(wall ? [floor(), box(W2[0] - 150, W2[1] - 4, 0, W2[0] + 150, W2[1] + 4, 160, yaw)] : [floor()]);
      const t = tank(0, 0, yaw); t.v = v; const P0 = R(190, y), p = man(1, P0[0], P0[1], 0), r = crowdRun(t, w3, (k) => ({ throttle: k.v < v ? 1 : 0, steer: 0 }), 2.2, [p], { hold: v }); n++;
      const L = T.toLocal(t.pos, T.basis(t), p); if (!wall && L.x > -142 && Math.abs(L.y) < 80) late++; if (r.step > 12) longs.push([v, y, yaw, wall, r1(r.step), JSON.stringify(r.kinds)].join('/')); far = Math.max(far, r.step); ins += r.inside;
      if (wall && y + 16 <= 36) { const o = -(P0[0]) * q + P0[1] * c, z = -p.x * q + p.y * c; if (o < y + 46 && z > y + 46 && p.x * c + p.y * q > 150 && p.x * c + p.y * q < 450) thru++; } }
    ok('glide: 288 passes with and without a wall beside him: out of the way, never in the hull, no step over 12 u', !late && !ins && far <= 12, `not clear ${late}, inside ${ins}, longest step ${r1(far)}, beyond the wall ${thru}; ${longs.length} long: ${longs.slice(0, 12).join(' ')}`); }
  const run2 = (v, team, vx) => { const t = tank(0, 0, 0); t.v = v; T.solve(t, { throttle: v ? 1 : 0 }, 1 / 64, flat); return T.pushPlayers(t, [{ id: 1, x: 160, y: 0, z: 0, vx: vx || 0, vy: 0, vz: 0, team }], 1 / 64, 5, probe(flat)); }, d = (A) => (A.find((q) => q.damage) || {}).damage || 0;
  ok('bands: pushed under 140, 40..100 from 140, dead from 200, nothing for a friend', d(run2(139, 1)) === 40 || d(run2(141, 1)) >= 40 && d(run2(141, 1)) < 46 && d(run2(170, 1)) > 60 && d(run2(170, 1)) < 80 && d(run2(203, 1)) === 1000 && d(run2(130, 1)) === 0 && d(run2(330, 0)) === 0, [130, 141, 170, 203].map((v) => d(run2(v, 1))).join(' '));
  ok('running into a parked tank does not hurt, running into a slow one neither', d(run2(0, 1, -250)) === 0 && d(run2(80, 1, -250)) === 0);
  // held at one speed, a man standing in the way (finding 16)
  const st = (v, vx) => { const t = tank(0, 0, 0); t.v = v; const p = man(1, 260, 5, 1, 0, vx ? { walk: [vx, 0], x: 185 } : null), r = crowdRun(t, flat, FWD, 4, [p], { hold: v }); return [p.dead ? r.died - (260 - 160) / v : 99, r]; };
  const s200 = st(203), s170 = st(170), s130 = st(130), run250 = st(203, 190);
  ok('a man in the way at 200 is dead, at 170 hurt once and out, at 130 only pushed', s200[0] < 1.6 && s170[0] === 99 && s170[1].kinds.hurt === 1 && s130[0] === 99 && !s130[1].kinds.hurt, [s200, s170, s130].map((q) => r2(q[0])).join(' '));
  ok('running ahead of it saves him for a moment only', run250[0] < 3 && run250[0] > 0.3, r2(run250[0]) + ' s');
}
{ // deck: a man who falls on the tank stands on it or slides off, he never ends inside (finding 9)
  const bad = [];
  for (const v of [0, 30, 200, 330]) for (const team of [0, 1]) for (const [x, y] of [[0, 0], [-120, 40], [100, -55], [-60, 62]]) {
    const t = tank(0, 0, 0); t.v = v; const p = man(1, x, y, team, 240, { vx: v }), r = crowdRun(t, flat, v ? FWD : { throttle: 0 }, v > 60 ? 1.0 : 1.5, [p], v ? { hold: v } : {});
    const q = T.toLocal(t.pos, T.basis(t), p), on = Math.abs(q.z - 90) < 1;
    if (r.inside || p.dead || (v <= 30 && Math.abs(y) < 50 && !on) || !(r.kinds.carry || r.kinds.slide)) bad.push(`${v}/${team}/${x},${y}: ${JSON.stringify(r.kinds)} z ${r1(q.z)} in ${r.inside} dead ${!!p.dead}`);
  }
  ok('falling man at 0 / 30 / 200 / 330, both teams, 4 places: on the deck or off it, never inside or crushed', !bad.length, bad.slice(0, 3).join('; ') || '32 falls');
  let under = 0; for (const v of [100, 200, 330]) for (const x of [40, 90, 140, 190, 240]) for (const z of [100, 130, 170]) { const t = tank(0, 0, 0), p = man(1, x, 15, 0, z); under += crowdRun(t, flat, FWD, 1, [p], { hold: v }).inside; }
  ok('tank driving in under a falling team-mate, 45 ways: never inside', under === 0, under);
  const t = tank(0, 0, 0); t.v = 40; const p = man(1, -80, 20, 0, 90), off = p.x; crowdRun(t, flat, { throttle: 0.1, steer: 0.4 }, 2, [p]);
  const q = T.toLocal(t.pos, T.basis(t), p); ok('slow: the deck carries him', Math.abs(q.x - off) < 1.5 && Math.abs(q.y - 20) < 1.5 && Math.abs(q.z - 90) < 1, `drifts ${r2(Math.hypot(q.x - off, q.y - 20))} u`);
  const f = tank(0, 0, 0); f.v = 200; const s = man(1, 0, 20, 0, 90, { vx: 200 }), r = crowdRun(f, flat, FWD, 3, [s], { hold: 200 }); ok('fast: he slides off and is not inside', r.kinds.slide > 5 && !r.inside && s.z < 1, JSON.stringify(r.kinds).replace(/"/g, ''));
  const jm = tank(0, 0, 0), j = man(1, 0, 0, 0, 90, { walk: [120, 0] }); crowdRun(jm, flat, { throttle: 0 }, 1, [j]); ok('he can walk about on a parked deck', j.x > 80 && j.x < 180, r1(j.x));
}
{ // a team-mate who does not move, in a street 260 wide (finding 10)
  const st = world([floor(), box(-900, 130, 0, 2000, 170, 160), box(-900, -170, 0, 2000, -130, 160)]), res = [];
  for (const [y, y0] of [[112, 0], [112, 60], [-112, -60], [60, 40]]) { const t = tank(0, y0, 0); t.v = 150; let past = 99; const p = man(1, 330, y, 0); const r = crowdRun(t, st, FWD, 6, [p], { each: (now) => { if (past === 99 && t.pos.x - 144 > p.x + 16) past = now; } }); res.push([past, r.inside, p.dead]); }
  ok('street 260, team-mate standing at the wall or in the way: past him within 4 s', res.every((q) => q[0] < 4 && !q[1] && !q[2]), res.map((q) => r2(q[0])).join(' ') + ' s');
  const cn = world([floor(), box(400, -900, 0, 440, 900, 160), box(-900, 90, 0, 400, 130, 160)]), t = tank(100, 10, 0), p = man(1, 380, 60, 0), r = crowdRun(t, cn, { throttle: 0.6 }, 6, [p]); ok('pinned in a corner: gets out along the free wall', !p.dead && !r.inside && p.x > -200 && p.x < 400 && p.y < -80 && r.step < 16, `step ${r1(r.step)}, at ${Math.round(p.x)} ${Math.round(p.y)}`);
}
{ // a crawl past a man 2 u from a side wall, the hull 3..20 deg off the wall: he is moved along the wall, not crushed (finding 11)
  const bad = []; for (const deg of [3, 6, 10, 20]) for (const team of [0, 1]) for (const rot of [0, 33]) {
    const w = world([floor(), Object.assign(box(-2000, 100, 0, 2000, 140, 160), rot ? { a: [-2000, 100, 0], b: [2000, 140, 160] } : {})]), t = tank(0, -20, deg); if (rot) { /* the same scene turned: neither the hull nor the wall is on a world axis */
      const c = Math.cos(rot * D2R), s = Math.sin(rot * D2R), W2 = world([floor(), box(-120 * s - 2000, 120 * c - 20, 0, -120 * s + 2000, 120 * c + 20, 160, rot)]), t2 = tank(20 * s, -20 * c, deg + rot), px = 200, py = 100 - 16 * (Math.abs(c) + Math.abs(s)) - 2, p = man(1, px * c - py * s, px * s + py * c, team);
      const r = crowdRun(t2, W2, { throttle: 0.18, steer: 0 }, 2.5, [p]); if (p.dead || r.inside || r.kinds.halt > 60) bad.push(`${deg}/${team}/turned ${JSON.stringify(r.kinds)} ${p.dead ? 'dead' : ''}`); continue; }
    const p = man(1, 200, 82, team), r = crowdRun(t, w, { throttle: 0.18, steer: 0 }, 2.5, [p]); if (p.dead || r.inside || r.kinds.halt > 60) bad.push(`${deg}/${team} ${JSON.stringify(r.kinds)} ${p.dead ? 'dead' : ''}`);
  }
  ok('crawl at 60 past a man at a side wall, 3 / 6 / 10 / 20 deg, straight and turned 33: nobody crushed', !bad.length, bad.slice(0, 4).join('; ') || '16 passes');
}
{ // crowds: chains, nobody inside a hull or inside another man (findings 13 and 17)
  const R = rng(seed0 * 97 + 3); let close = 1e9, inside = 0, halts = 0, eject = 0;
  for (let n = 0; n < 12; n++) { const t = tank(0, 0, n * 30), w = world([floor(), box(-600, -600, 0, 600, -560, 160), box(-600, 560, 0, 600, 600, 160), box(-600, -560, 0, -560, 560, 160), box(560, -560, 0, 600, 560, 160)]), men = [];
    for (let k = 0; men.length < 14 && k < 400; k++) { const x = R() * 1000 - 500, y = R() * 1000 - 500; if (Math.hypot(x, y) < 200 || men.some((p) => Math.abs(p.x - x) < 34 && Math.abs(p.y - y) < 34)) continue; men.push(man(k, x, y, 0)); }
    const r = crowdRun(t, w, (q, s) => ({ throttle: Math.floor(s / 2.2) % 2 ? -0.6 : 0.6, steer: Math.floor(s) % 3 - 1 }), 7, men); close = Math.min(close, r.close); inside += r.inside; halts += r.kinds.halt || 0; if (r.eject) eject++; }
  ok('14 team-mates in a yard 1120 wide, 12 runs: nobody in the hull, no two men closer than 27', inside === 0 && close > 27, `inside ${inside}, closest ${r1(close)}, ${halts} ticks halted, set down in ${eject} runs`);
  let ins = 0, cl = 1e9, both = 0; for (let n = 0; n < 24; n++) { const a = T.makeTank('a', T.makeConfig(), { pos: { x: -260 - R() * 60, y: R() * 80 - 40, z: 0 }, yaw: R() * 20 - 10 }), b = T.makeTank('b', T.makeConfig(), { pos: { x: 260 + R() * 60, y: R() * 80 - 40, z: 0 }, yaw: 180 + R() * 60 - 30 }); a.team = b.team = 0;
    const men = [man(1, 0, 0, 0), man(2, 6, 36, 0), man(3, -8, -40, 0), man(4, 30, 74, 0)]; const r = crowdRun(a, flat, { throttle: 0.7, steer: 0 }, 3, men, { tanks: [a, b] }); ins += r.inside; cl = Math.min(cl, r.close); both += r.both; }
  ok('two tanks meet over four men, 24 ways: nobody inside either', ins === 0 && cl > 27, `inside ${ins}, closest ${r1(cl)}, last check used ${both} times`);
}
{
  const t = tank(0, 0, 0); t.v = 170; let hurts = 0; for (let i = 0; i < 64; i++) { t.v = 170; T.solve(t, FWD, 1 / 64, flat); hurts += T.pushPlayers(t, [{ id: 1, x: t.pos.x + 160, y: 0, z: 0, vx: 0, vy: 0, vz: 0, team: 1 }], 1 / 64, i / 64, probe(flat)).filter((a) => a.kind === 'hurt').length; } ok('hurt once per 0.8 s', hurts === 2, hurts);
  const q = tank(0, 0, 0); q.pushOn = false; q.v = 100; T.solve(q, FWD, 1 / 64, flat); const no = T.pushPlayers(q, [{ id: 1, x: 150, y: 0, z: 0, team: 0 }], 1 / 64, 0, probe(flat)); ok('push off: contact reported, nothing moved', no.length === 0 && q.contacts.length === 1);
  const cl = world([box(-9000, -9000, -400, 60, 9000, 0)]), e = tank(-100, 0, 0); e.v = 0; T.solve(e, null, 1 / 64, cl); const dr = T.pushPlayers(e, [{ id: 1, x: 40, y: 0, z: 0, vx: 0, vy: 0, vz: 0, team: 0 }], 1 / 64, 0, probe(cl)); ok('not pushed over a drop of 400', dr.every((a) => !a.pos || a.pos.x < 60), dr.map((a) => a.kind).join());
}
// ======================================================================= tanks, exits
{
  const mk = (id, x, y, yaw) => T.makeTank(id, T.makeConfig(), { pos: { x, y, z: 0 }, yaw }); const over = (a, b) => T.separateTanks([a, b], null).length > 0;
  let bad = 0, rel = 0; const cases = [[0, 700, 0, 180, 1, 1], [0, 700, 0, 90, 1, 0], [0, 600, 60, 200, 1, 1], [0, 330, 0, 0, 1, 0.4]];
  for (const [x, x2, y2, yaw, ta, tb] of cases) { const a = mk('a', x, 0, 0), b = mk('b', x2, y2, yaw); for (let i = 0; i < 64 * 5; i++) { T.solve(a, { throttle: ta }, 1 / 64, flat); T.solve(b, { throttle: tb }, 1 / 64, flat); for (const s of T.separateTanks([a, b], flat)) rel = Math.max(rel, s.rel); } const f = JSON.parse(JSON.stringify([a.pos, b.pos])); if (over(a, b)) { a.pos = f[0]; b.pos = f[1]; const s = T.separateTanks([a, b], null)[0]; if (s && Math.hypot(s.push.x, s.push.y) > 0.5) bad++; } if (a.pos.x > b.pos.x && Math.abs(a.pos.y - b.pos.y) < 100) bad++; }
  ok('tanks never overlap or pass through, 4 meetings', bad === 0, `greatest closing speed ${r1(rel)}`);
  const w = world([floor(), box(500, -900, 0, 540, 900, 200)]), a = mk('a', 0, 0, 0), b = mk('b', 355, 0, 0); for (let i = 0; i < 256; i++) { T.solve(a, FWD, 1 / 64, w); T.solve(b, null, 1 / 64, w); T.separateTanks([a, b], w); } ok('a tank with a wall behind it is not pushed in', b.pos.x + 144 < 501 && a.pos.x + 144 <= b.pos.x - 142 + 1, `b nose ${r1(b.pos.x + 144)}`);
  const c = mk('a', 0, 0, 0), d = mk('b', 320, 0, 90); for (let i = 0; i < 256; i++) { T.solve(c, FWD, 1 / 64, flat); T.solve(d, null, 1 / 64, flat); T.separateTanks([c, d], flat); } ok('a parked tank is shoved aside slowly', d.pos.x > 325 && d.pos.x < 900 && c.v < 200, `moved ${r1(d.pos.x - 320)} u in 4 s`); feel.push(['shoves a parked tank', `${r1(d.pos.x - 320)} u in 4 s`]);
}
{
  const f = (w, t) => { const pr = probe(w), e = T.findExit(t, (x, y, z) => pr.fits(0, x, y, z) && !isIn(t, { x, y, z }), w); return e && e.name; };
  const t = tank(0, 0, 0); ok('exit: open ground left', f(flat, t) === 'left');
  ok('exit: wall on the left, goes right', f(world([floor(), box(-300, 80, 0, 300, 120, 160)]), t) === 'right');
  const al = world([floor(), box(-900, 95, 0, 900, 140, 160), box(-900, -140, 0, 900, -95, 160)]); ok('exit: alley 190, goes rear', f(al, t) === 'rear', f(al, t));
  ok('exit: closed in, goes over the deck', f(world([...al.solids, box(-200, -95, 0, -150, 95, 160), box(150, -95, 0, 200, 95, 160)]), t) === 'deck'); ok('exit: nothing fits, stays in', T.findExit(t, () => false, flat) === null);
  const st = tank(0, 0, 45); ok('exit spots clear of the hull at 45 deg', T.exitSpots(st).every((s) => !isIn(st, s.pos)));
}

// ======================================================================= grid and trace worlds
{
  const n = 200, c = 16, x0 = -1600, h = [], cl = [], w = world([floor(), wedge(200, -160, 0, 440, 160, 128, '+x'), box(-40, 300, 0, 40, 700, 160), box(700, -900, 0, 796, 900, 24)]);
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { h.push(Math.round(w.ground(x0 + (i + 0.5) * c, x0 + (j + 0.5) * c, 100)), 1); cl.push(0, 1); }
  const g = T.makeGridWorld({ version: 1, cell: c, x0, y0: x0, nx: n, ny: n, h, c: cl }); let worst = 0; for (let x = 210; x < 420; x += 3) worst = Math.max(worst, Math.abs(g.ground(x, 5, x * 0.5) - w.ground(x, 5, x * 0.5)));
  ok('grid: slope within 1 u, walls, outside', worst < 1 && g.blocked(0, 500, 80) && !g.blocked(0, 200, 80) && Number.isNaN(g.ground(9999, 0, 0)) && g.blocked(9999, 0, 0) && g.sweep(-300, 500, 80, 300, 500, 80) < 0.5 && g.sweep(-300, 100, 80, 150, 100, 80) === 1, `slope error ${r2(worst)}`);
  let miss = 0; const io = { trace: (ax, ay, az, bx, by, bz, r) => { const s = w.blocked(ax, ay, az), f = w.sweep(ax, ay, az, bx, by, bz, r); return { hit: f < 1, fraction: f, z: az + (bz - az) * f, solidStart: s, isWorld: true }; } }, tw = T.makeTraceWorld(io);
  for (let i = 0; i < 400; i++) { const x = -900 + i * 4.7, z = w.ground(x, 0, 60), q = tw.ground(x, 0, z); if (Math.abs(q - z) > 4) miss++; }
  ok('trace world: heights within a cell of the truth', miss <= 12, `${miss} of 400 differ by over 4 (kerb edges)`); const tr = tw.stats.traces; for (let i = 0; i < 400; i++) tw.ground(-900 + i * 4.7, 0, 0); ok('  cached', tw.stats.traces - tr < 90, tw.stats.traces - tr);
  ok('  low ceiling and solid', tw.ground(0, 500, 0) >= 129 && (() => { const lw = world([floor(), box(-100, -100, 135, 100, 100, 300)]), q = T.makeTraceWorld({ trace: (ax, ay, az, bx, by, bz) => { const f = lw.sweep(ax, ay, az, bx, by, bz); return { hit: f < 1, fraction: f, z: az + (bz - az) * f, solidStart: lw.blocked(ax, ay, az), isWorld: true }; } }); return q.ground(0, 0, 20) === 0; })());
  const end = [w, g, T.makeTraceWorld(io)].map((k) => { const t = tank(-300, 0, 0); k.stats.traces = 0; const m = run(t, k, 7, FWD, { until: (q) => q.pos.x > 250 }); const dz = m.dz; run(t, k, 12, FWD, {}); return [t.pos.x, dz, k.stats.traces / (19 * 64)]; });
  ok('the same drive in all three worlds', Math.max(...end.map((e) => Math.abs(e[0] - end[0][0]))) < 60 && end.every((e) => e[1] < 3), end.map((e) => `${Math.round(e[0])}/${r2(e[1])}`).join('  '));
  const tt = tank(-1400, -1200, 0), k = T.makeTraceWorld(io); run(tt, k, 6, FWD); feel.push(['traces a tick, open ground', `${r1(k.stats.traces / 384)} (${r1((k.stats.traces - k.stats.sweep) / 384)} ground + ${r1(k.stats.sweep / 384)} wall sweeps)`]);
}
{ // time, in Node only
  const t = tank(-8000, 0, 0); t.cfg.wallZ = [44, 84]; const w = { ...flat, clearance: () => 999 }; run(t, w, 3, FWD); const a = process.hrtime.bigint(); for (let i = 0; i < 20000; i++) { T.solve(t, i % 400 < 200 ? { throttle: 1, steer: 0.3 } : { throttle: -1, steer: 0.3 }, 1 / 64, w); } const us = Number(process.hrtime.bigint() - a) / 2e7;
  ok('solve under 20 us (Node, open ground)', us < 20, r2(us) + ' us'); feel.push(['solve time, Node', r2(us) + ' us']);
}

console.log('\nFEEL NUMBERS (simulated, defaults)'); for (const [a, b] of feel) console.log('  ' + String(a).padEnd(34) + b);
console.log(`\n${passes} passed, ${fails} failed, ${r1((Date.now() - t0) / 1000)} s, seed ${seed0}`);
process.exit(fails ? 1 : 0);
