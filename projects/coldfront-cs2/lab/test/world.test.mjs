// world.test.mjs: the mock yard against itself and against out/grid.json (CONTRACT.md section 6). node test/world.test.mjs
// AI-generated (Claude) for skink52. Simulated only.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadYard, makeYardWorld, trace, columnTop } from './mock_world.mjs';
import { unrle } from '../tools/bake_grid.mjs';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const yard = loadYard(), W = makeYardWorld(yard), P = yard.points;
let bad = 0, seed = 12345;
const rnd = (a = 0, b = 1) => { seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return a + (b - a) * seed / 4294967296; };
const ok = (name, pass, info = '') => { console.log(`${pass ? 'ok  ' : 'FAIL'} ${name}${info ? '  ' + info : ''}`); if (!pass) bad++; };
const V = (x, y, z) => ({ x, y, z });
const HULL = { mins: V(-16, -16, 0), maxs: V(16, 16, 72) };
const solidAt = (x, y, z, o = {}) => trace(yard, { start: V(x, y, z), end: V(x, y, z), playerClip: true, ...o }).startedInSolid;

{   // ground() against a vertical trace
    let worst = 0, n = 0, wrong = 0;
    for (let i = 0; i < 5000; i++) {
        const x = rnd(-4060, 4060), y = rnd(-4060, 4060), zRef = rnd(-60, 100), g = W.ground(x, y, zRef);
        const t = trace(yard, { start: V(x, y, zRef + 128), end: V(x, y, zRef - 128), playerClip: true });
        if (t.startedInSolid) { if (!(g > zRef + 128 - 1e-6)) { if (t.solid.tag !== 'overhead') wrong++; } continue; }
        if (t.didHit && t.solid.tag === 'overhead') continue;
        if (!t.didHit) { if (!Number.isNaN(g)) wrong++; continue; }
        worst = Math.max(worst, Math.abs(g - t.end.z)); n++;
    }
    ok('ground = vertical trace', worst <= 0.05 && !wrong && n > 4000, `${n} points, worst ${worst.toFixed(4)} u, ${wrong} disagree`);
    ok('ground over the pits', W.ground(-3150, 1200, 0) === -72 && W.ground(-2400, 1200, 0) === -96);
    ok('ground in a wall is over the step limit', W.ground(2816, -1000, 0) === 128 && W.ground(2280, -1000, 0) === 256);
    ok('ground outside is NaN', Number.isNaN(W.ground(5000, 0, 0)) && Number.isNaN(W.ground(0, 0, 400)));
}
for (const [id, deg] of [['r10_up', 10], ['r20_up', 20], ['r30_up', 30], ['r40_up', 40], ['r10_dn', -10], ['r20_dn', -20], ['r30_dn', -30]]) {
    const s = yard.solids.find((q) => q.id === id), y = 640, a = s.mins[0] + 8, b = s.maxs[0] - 8;
    const g = Math.atan2(W.ground(b, y, 64) - W.ground(a, y, 64), b - a) * 180 / Math.PI;
    ok(`slope ${id}`, Math.abs(g - deg) <= 0.5, g.toFixed(2) + ' deg');
}
{   // widths by sweeps, both ways from the middle
    const width = (x, y, z, dx, dy) => { let d = 0; for (const s of [1, -1]) d += 600 * W.sweep(x, y, z, x + 600 * dx * s, y + 600 * dy * s, z); return d; };
    const near = (a, b) => Math.abs(a - b) < 0.05;
    const al = width(P.alley_mid[0], P.alley_mid[1], 60, 0, 1), dr = width(-2032, 1856, 60, 0, 1);
    ok('alley and doorway 190', near(al, 190) && near(dr, 190), `${al.toFixed(1)} ${dr.toFixed(1)}`);
    const st = [width(-1200, 1856, 60, 0, 1), width(-768, 2200, 60, 1, 0), width(-200, 2496, 60, 0, 1)];
    ok('street 260 on all three legs', st.every((q) => near(q, 260)), st.map((q) => q.toFixed(1)).join(' '));
    ok('lintel blocks at 140, not at 130', W.blocked(-2032, 1856, 140) && !W.blocked(-2032, 1856, 130));
    ok('pen opening 260', near(width(240, 2176, 60, 0, 1), 260));
}
{   // clip: vehicles and player hulls, not bullets
    const q = { start: V(2100, -1024, 60), end: V(2700, -1024, 60) };
    ok('clip wall passes bullets, stops players and vehicles', !trace(yard, q).didHit && trace(yard, { ...q, playerClip: true }).didHit && W.sweep(2100, -1024, 60, 2700, -1024, 60) < 1 && W.blocked(2280, -1024, 60));
    const h = trace(yard, { start: V(2560, -1024, 1), end: V(2900, -1024, 1), box: HULL });
    ok('player box stops 16 from a wall face', Math.abs(h.end.x - 2784) < 0.01 && h.normal.x === -1, h.end.x.toFixed(2));
    const w = trace(yard, { start: V(2560, -1024, 60), end: V(2900, -1024, 60), radius: 20 });
    ok('sphere 20 stops 20 from it', Math.abs(w.end.x - 2780) < 0.01);
    const yaw = 30 * Math.PI / 180, c = Math.cos(yaw), s = Math.sin(yaw), T = { id: 'T', pos: V(0, -3700, 0), basis: { f: V(c, s, 0), l: V(-s, c, 0), u: V(0, 0, 1) }, x0: -142, x1: 144, y: 66, z0: 0, z1: 90 };
    const r = trace(yard, { start: V(0, -3700, 300), end: V(0, -3700, 0), extra: [T] });
    ok('oriented box: top hit', Math.abs(r.end.z - 90) < 0.01 && r.solid === T);
    const r2 = trace(yard, { start: V(300 * c, -3700 + 300 * s, 40), end: V(0, -3700, 40), extra: [T] });
    ok('oriented box: front face at 144', Math.abs(Math.hypot(r2.end.x, r2.end.y + 3700) - 144) < 0.01);
    let miss = 0;
    for (let i = 0; i < 3000; i++) {      // grown box against dense sampling of the two outlines
        const x = rnd(-220, 220), y = -3700 + rnd(-220, 220), hit = trace(yard, { start: V(x, y, 10), end: V(x, y, 10), box: HULL, extra: [T] }).startedInSolid;
        let real = false;
        for (let a = -16; a <= 16 && !real; a += 1) for (let b = -16; b <= 16; b += 1) {
            if (Math.abs(a) < 16 && Math.abs(b) < 16) continue;
            const dx = x + a, dy = y + b + 3700, lx = dx * c + dy * s, ly = -dx * s + dy * c; if (lx > -142 && lx < 144 && Math.abs(ly) < 66) { real = true; break; }
        }
        const dx = x, dy = y + 3700; if (dx * c + dy * s > -142 && dx * c + dy * s < 144 && Math.abs(-dx * s + dy * c) < 66) real = true;
        if (hit !== real) miss++;
    }
    ok('player box against a turned hull', miss <= 30, `${miss} of 3000 differ (corner sampling)`);
}
{   // named ground points: standing on a free floor
    const out = [];
    for (const [n, p] of Object.entries(P)) {
        if (typeof p[0] !== 'number' || p.length < 4) continue;
        const [x, y, z] = p, t = trace(yard, { start: V(x, y, z + 40), end: V(x, y, z - 40), playerClip: true });
        if (Math.abs(t.end.z - z) > 0.05) out.push(n + ' floor ' + t.end.z.toFixed(1));
        if (solidAt(x, y, z, { box: HULL })) out.push(n + ' inside a solid');
    }
    ok('named points stand on a free floor', !out.length, out.slice(0, 6).join('; ') || `${Object.keys(P).length} points`);
}
{   // clearance is a lower bound: no wall closer, by 16 sweeps at both heights
    let n = 0;
    for (let i = 0; i < 1500; i++) {
        const x = rnd(-4000, 4000), y = rnd(-4000, 4000), d = Math.min(400, W.clearance(x, y)); if (d < 1) continue;
        for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4; for (const z of [44, 84]) if (W.sweep(x, y, z, x + d * Math.cos(a), y + d * Math.sin(a), z) < 1 - 1e-6) n++; }
    }
    ok('mock clearance is a lower bound', !n, `${n} sweeps hit closer`);
}
const gp = path.join(ROOT, 'out', 'grid.json');
if (!fs.existsSync(gp)) console.log('SKIP out/grid.json');
else {
    const raw = fs.readFileSync(gp, 'utf8'), g = JSON.parse(raw), h = unrle(g.h), c = unrle(g.c), n = g.nx * g.ny;
    ok('grid.json shape and size', h.length === n && c.length === n && raw.length < 240 * 1024 && g.version === 2, `${(raw.length / 1024).toFixed(0)} KB`);
    let off = 0; for (let k = 0; k < n; k += 7) { const x = g.x0 + (k % g.nx + .5) * g.cell, y = g.y0 + (Math.floor(k / g.nx) + .5) * g.cell; if (Math.abs(h[k] - columnTop(yard, x, y)) > 0.5001) off++; }
    ok('grid heights = the yard at the cell centres', !off, `${off} off`);
    let near = 0, open = 0;                                  // exact distance to every rise over 34 (26 + half a cell of the 40 deg ramp)
    for (let i = 0; i < 2000; i++) {
        const x = rnd(-4060, 4060), y = rnd(-4060, 4060), k = Math.floor((y - g.y0) / g.cell) * g.nx + Math.floor((x - g.x0) / g.cell), d = Math.min(c[k] * 8, 600);
        if (d <= 0) continue; if (d > 175) open++;
        const g0 = columnTop(yard, x, y);
        for (let q = 0; q < 24; q++) {
            const a = q * Math.PI / 12; let last = g0;
            for (let r = 4; r <= d; r += 4) { const z = columnTop(yard, x + r * Math.cos(a), y + r * Math.sin(a)); if (Math.abs(z - last) > 34) { near++; break; } last = z; }
        }
    }
    ok('grid clearance is a lower bound at 2,000 points', !near, `${near} rays met a wall sooner; ${open} points are clear past 175`);
}
console.log(bad ? `${bad} FAILED` : 'world: all passed (simulated)');
process.exit(bad ? 1 : 0);
