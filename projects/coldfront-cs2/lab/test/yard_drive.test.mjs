// yard_drive.test.mjs: every tour of yard.json, driven by the core's autopilot in the exact mock world AND in the baked grid (CONTRACT.md 2.7).
// AI-generated (Claude) for skink52. Simulated: it proves the solver and the yard agree, nothing about CS2.
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
import { loadYard, makeYardWorld } from './mock_world.mjs';
const at = (p) => fileURLToPath(new URL(p, import.meta.url));
const T = new Function(fs.readFileSync(at('../src/tank_core.js'), 'utf8') + '\n;return TankCore;')();
const yard = loadYard(), grid = at('../out/grid.json'); let fails = 0;
const ok = (c, name, more) => { console.log((c ? 'ok    ' : 'FAIL  ') + name + '  ' + more); if (!c) fails++; };
const worlds = [['mock', makeYardWorld(yard)]];
if (fs.existsSync(grid)) worlds.push(['grid', T.makeGridWorld(JSON.parse(fs.readFileSync(grid, 'utf8')))]); else console.log('SKIP out/grid.json');
const ends = {};
for (const [wn, w] of worlds) {
  let us = 0, n = 0;
  for (const [name, pts] of Object.entries(yard.tours)) for (const speed of [150, 330]) {
    const t = T.makeTank('t', T.makeConfig(), { pos: { x: pts[0][0], y: pts[0][1], z: w.ground(pts[0][0], pts[0][1], 0) }, yaw: Math.atan2(pts[1][1] - pts[0][1], pts[1][0] - pts[0][0]) * 180 / Math.PI });
    const path = T.makePath(pts), goal = pts[pts.length - 1]; let s = 0, walls = 0, nan = false;
    // the tours lead over kerbs, ramps, trench and dock, never into anything: a wall touch or a refusal means yard and solver disagree
    for (; s < 64 * 120; s++) {
      const i = T.autopilot(t, path, { speed, arrive: name === 'sbend' ? 12 : 40, loop: 'once' }, 1 / 64); if (i.done) break;
      const t0 = performance.now(); T.solve(t, i, 1 / 64, w); us += performance.now() - t0; n++; if (t.blocked) walls++; if (!Number.isFinite(t.pos.x + t.pos.y + t.pos.z + t.yaw)) nan = true;
    }
    for (let i = 0; i < 64; i++) T.solve(t, { throttle: 0, steer: 0, brake: true, slow: false, aimPoint: null }, 1 / 64, w);          // the autopilot is done `arrive` u early; roll out
    const d = Math.hypot(t.pos.x - goal[0], t.pos.y - goal[1]), k = name + speed;
    ok(path.done && !path.short && !nan && !walls && d < 24, `${wn} ${name} at ${speed}`, `${(s / 64).toFixed(1)} s, ${d.toFixed(1)} u from the last point, ${walls} ticks blocked`);
    if (ends[k]) ok(Math.hypot(t.pos.x - ends[k].x, t.pos.y - ends[k].y) < 24 && Math.abs(t.pos.z - ends[k].z) < 4, `${name} at ${speed}: grid and mock end together`, `${Math.hypot(t.pos.x - ends[k].x, t.pos.y - ends[k].y).toFixed(1)} u apart`); else ends[k] = { ...t.pos };
  }
  console.log(`      ${wn}: solve ${(us / n * 1000).toFixed(1)} us a tick in Node, ${n} ticks (CS2 runs scripts several times slower)`);
}
// walls that no grid line follows, and the straight ones: the hull slides along them, in the grid as in the exact world (a staircase of cells would stop it)
if (worlds.length > 1) {
  const go = (w, x, y, yaw, v) => { const t = T.makeTank('t', T.makeConfig(), { pos: { x, y, z: 0 }, yaw }); t.v = v; let low = 1e9, hit = -1, thuds = 0, log = []; for (let i = 0; i < 64 * 2.3; i++) { T.solve(t, { throttle: 1, steer: 0 }, 1 / 64, w); if (t.blocked && hit < 0) hit = i; if (t.impact) thuds++; if (hit >= 0) low = Math.min(low, t.v); if (i % 32 === 0) log.push(t.v); } return { t, low, hit, thuds, log }; };
  for (const [n, x, y, yaw, want] of [['turn15', ...yard.points.turn15.slice(0, 2), 0, 15], ['turn30', ...yard.points.turn30.slice(0, 2), 0, 30], ['turn45', ...yard.points.turn45.slice(0, 2), 0, 45], ['turn30 from behind', 640, 3452, 200, 10], ['wall pad at 80', 2640, -1330, 80, 10], ['alley side at 5', -3500, 1850, 5, 5]]) {
    const [a, b] = worlds.map(([, w]) => go(w, x, y, yaw, 200)), v0 = 200, d = Math.hypot(a.t.pos.x - b.t.pos.x, a.t.pos.y - b.t.pos.y), dv = Math.max(...a.log.map((q, i) => Math.abs(q - b.log[i])));
    ok(a.hit > 0 && b.hit > 0 && d < 20 && dv < 20 && a.low > v0 * Math.cos(want * Math.PI / 180) * 0.8 && b.thuds <= 2, `slide ${n}: grid as the exact wall`, `lowest speed ${a.low.toFixed(0)} / ${b.low.toFixed(0)}, ends ${d.toFixed(1)} u apart, speeds within ${dv.toFixed(0)}, thuds ${a.thuds} / ${b.thuds}`);
  }
}
console.log(fails ? fails + ' FAILED' : 'yard_drive: all ok (simulated)'); process.exitCode = fails ? 1 : 0;
