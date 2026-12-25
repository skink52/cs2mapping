// the barbed wire and the ropes (src/47_wire.js) against the wire the map really has: node test/wire.mjs [layout.json]
// A stub world: men walk straight at each run from both sides at 250 u/s, the script's own velocity limits apply. AI-generated (Claude) for skink52.
import fs from 'node:fs'; import vm from 'node:vm'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..'), lay = JSON.parse(fs.readFileSync(process.argv[2] || path.join(root, 'out/layout.json'), 'utf8'));
if (!lay.wire || !lay.wire.runs.length) { console.log('wire: this layout has no wire'); process.exit(process.argv[2] ? 1 : 0); }
const util = fs.readFileSync(path.join(root, 'src/10_util.js'), 'utf8'), pick = (re) => { const m = re.exec(util); if (!m) throw new Error('10_util.js: ' + re); return m[0]; };
const S = { CONFIG: {}, LAYOUT: lay, roster: [], TNOW: 0, tickNo: 0, stats: {}, Math, Map, Set, Number, Array, console, hits: [], fires: [], CSDamageTypes: { SLASH: 4 } };
S.v3 = (x, y, z) => ({ x, y, z }); S.toast = () => {}; S.fire = (n, i, v) => S.fires.push([S.TNOW, n, i, v]); S.hurt = (pw, d) => { pw.hp -= d; };
vm.createContext(S);
vm.runInContext(pick(/^const CELLS.*$/m) + '\n' + pick(/^function clampN.*$/m) + '\n' + fs.readFileSync(path.join(root, 'src/09_cfg_wire.js'), 'utf8') + fs.readFileSync(path.join(root, 'src/47_wire.js'), 'utf8') + '\nthis.go = () => { tickWire(); tickRopes(); }; this.inWire = inWire; this.cells = () => { wireBuild(); return wireCells.size; };', S);
let bad = 0; const ok = (c, t) => { console.log((c ? 'ok    ' : 'FAIL  ') + t); if (!c) bad++; };
const man = (x, y, z, vx, vy) => { const pw = { hp: 100, p: { x, y, z }, v: { x: vx, y: vy, z: 0 }, GetAbsVelocity() { return this.v; }, GetGroundEntity() { return {}; }, Teleport(o) { if (o.velocity) this.v = o.velocity; } }; return { alive: true, pawn: pw, pos: pw.p, p: { deployed: true, mount: -1 } }; };
const run = (r, vx, vy, secs) => { for (let t = 0; t < secs * 64; t++) { S.tickNo++; S.TNOW += 1 / 64; S.roster = [r]; r.pawn.v = { x: vx, y: vy, z: 0 }; S.go(); r.pos.x += r.pawn.v.x / 64; r.pos.y += r.pawn.v.y / 64; if (r.pawn.hp <= 0) return t / 64; } return secs; };
console.log('cells with wire: ' + S.cells());
let n = 0, lo = 1e9, hi = 0, missed = 0, tmax = 0;
for (const L of lay.wire.runs) for (let i = 4; i + 4 < L.length; i += 7) for (const s of [1, -1]) {
  const [x, y, z] = L[i], dx = L[i + 1][0] - L[i - 1][0], dy = L[i + 1][1] - L[i - 1][1], l = Math.hypot(dx, dy), nx = -dy / l * s, ny = dx / l * s;
  const r = man(x - nx * 80, y - ny * 80, z, 0, 0); let inT = 0; for (let t = 0; t < 256; t++) { S.tickNo++; S.TNOW += 1 / 64; S.roster = [r]; r.pawn.v = { x: nx * 250, y: ny * 250, z: 0 }; S.go(); if (r.p.wireIn) inT++; r.pos.x += r.pawn.v.x / 64; r.pos.y += r.pawn.v.y / 64; }
  const c = 100 - r.pawn.hp; n++; if (!inT) missed++; lo = Math.min(lo, c); hi = Math.max(hi, c); tmax = Math.max(tmax, inT / 64);
}
ok(!missed && lo >= 6, n + ' straight crossings: every one is cut, ' + lo + ' to ' + hi + ' health, ' + tmax.toFixed(2) + ' s in the wire at most');
ok(hi <= 40, 'a crossing never kills a healthy man');
{ const [x, y, z] = lay.wire.runs[0][6], r = man(x, y, z, 0, 0), t = run(r, 0, 0, 20); ok(t > 3 && t < 8, 'standing in it kills after ' + t.toFixed(1) + ' s'); }
{ const [x, y, z] = lay.wire.runs[0][6], r = man(x, y, z + 90, 0, 0); S.roster = [r]; S.go(); ok(!r.p.wireIn, 'over the top it does nothing'); r.pos.z = z; r.p.heli = {}; S.go(); ok(!r.p.wireIn, 'aboard a helicopter it does nothing'); }
for (const k of ['ct', 't']) { const c = lay[k].centre, r = man(c[0], c[1], lay[k].z, 250, 0); run(r, 250, 0, 0.5); ok(r.pawn.hp === 100, 'the middle of base ' + k + ' is free of it'); }
for (const q of lay.wire.ropes || []) { const a = q.yaw * Math.PI / 180, r = man(q.x - Math.cos(a) * 100, q.y - Math.sin(a) * 100, q.z0 - 74, 0, 0); S.fires.length = 0; run(r, Math.cos(a) * 200, Math.sin(a) * 200, 1); const f = S.fires.map((e) => e[3]).join(); run(r, 0, 0, 1.5); S.fires.length = 0; run(r, -Math.cos(a) * 200, -Math.sin(a) * 200, 1); console.log('   rope inputs: ' + f + ' | ' + S.fires.map((e) => e[3]).join()); ok(f === 'push_a' && S.fires.map((e) => e[3]).join() === 'push_b', q.n + ' swings with the man, both ways'); }
const men = Array.from({ length: 64 }, (_, i) => man(lay.wire.runs[0][i % lay.wire.runs[0].length][0] + (i % 2 ? 900 : 0), lay.wire.runs[0][i % lay.wire.runs[0].length][1], lay.wire.runs[0][i % lay.wire.runs[0].length][2], 0, 0)); S.roster = men; const t0 = performance.now(); for (let i = 0; i < 6400; i++) { S.tickNo++; S.go(); } console.log('64 men, half of them in the wire: ' + ((performance.now() - t0) / 6400).toFixed(4) + ' ms a tick (this PC, node)');
process.exit(bad ? 1 : 0);
