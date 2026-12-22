// apply.test.mjs: src/apply_a.js and src/apply_e.js on fake entities (CONTRACT.md 3).   node test/apply.test.mjs
// AI-generated (Claude) for skink52. Simulated only: which calls are made and when, not what CS2 does with them.
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const src = ['tank_core', 'apply_a', 'apply_e'].map((n) => fs.readFileSync(fileURLToPath(new URL('../src/' + n + '.js', import.meta.url)), 'utf8')).join('\n');
const { TankCore, ApplyA, ApplyE } = new Function(src + '\n;return { TankCore, ApplyA, ApplyE };')();
let fails = 0; const ok = (c, name, more) => { console.log((c ? 'ok    ' : 'FAIL  ') + name + (c || more === undefined ? '' : '  ' + JSON.stringify(more))); if (!c) fails++; };
const DT = 1 / 64, GO = { throttle: 1, steer: 0, brake: false, slow: false, aimPoint: null }, REST = { ...GO, throttle: 0 };
const world = { name: 'flat', ground: () => 0, blocked: () => false, sweep: () => 1 };

class Ent {
    constructor(name) { this.name = name; this.calls = []; this.p = { x: 0, y: 0, z: 0 }; this.a = { pitch: 0, yaw: 0, roll: 0 }; this.v = { x: 0, y: 0, z: 0 }; this.ok = true; }
    IsValid() { return this.ok; }
    GetAbsOrigin() { return { ...this.p }; } GetAbsAngles() { return { ...this.a }; } GetAbsVelocity() { return { ...this.v }; }
    w(k, o) { if (!this.ok) throw new Error('gone'); this.calls.push({ k, o }); if (o.position) this.p = { ...o.position }; if (o.angles) this.a = { ...o.angles }; if (o.velocity) this.v = { ...o.velocity }; }
    Move(o) { this.w('Move', o); } Teleport(o) { this.w('Teleport', o); }
    SetParent(p) { this.parent = p; } FireInput(o) { this.calls.push({ k: o.input, o: {} }); }
}
function rig(arch, id, parts, def) {
    const E = {}, log = []; for (const k of parts) E[k] = new Ent('tk_' + id + '_' + k);
    const api = { log: (s) => log.push(s), Entities: { FindByName: (n) => Object.values(E).filter((e) => e.name === n) } };
    const t = TankCore.makeTank(id, TankCore.makeConfig(), { pos: { x: 0, y: 0, z: 0 }, yaw: 0 }), ap = arch === 'A' ? ApplyA : ApplyE; t.ap = ap;
    const bound = ap.bind(t, Object.assign({ form: arch === 'A' ? 'excl' : 'phys', arch, turret: 'world', home: [0, 0, 0, 0] }, def), api); return { t, E, log, ap, bound };
}
const clear = (R) => Object.values(R.E).forEach((e) => { e.calls = []; });
const count = (R, k) => Object.fromEntries(Object.entries(R.E).map(([n, e]) => [n, e.calls.filter((c) => c.k === k).length]));
const ALL = ['hull', 'vis', 'turret', 'cam'];

{ // A
    const R = rig('A', 'D1', ALL); ok(R.bound, 'A binds'); R.ap.reset(R.t, { pos: { x: 0, y: 0, z: 0 }, yaw: 170 }); clear(R);
    let big = 0, last = null; const n = 256; for (let i = 0; i < n; i++) { R.ap.drive(R.t, { ...GO, steer: 1 }, DT, world); R.ap.apply(R.t, DT); const y = R.E.hull.calls[R.E.hull.calls.length - 1].o.angles.yaw; if (last !== null) big = Math.max(big, Math.abs(y - last)); last = y; }
    const m = count(R, 'Move'), tp = count(R, 'Teleport'); ok(ALL.every((k) => m[k] === n), 'A: one Move per part and tick', m); ok(ALL.every((k) => tp[k] === 0), 'A: no Teleport while driving', tp);
    ok(last > 180 && big < 5, 'A: yaw goes on past 180 without a jump', { last, big });
    for (let i = 0; i < 64 * 8; i++) { R.ap.drive(R.t, REST, DT, world); R.ap.apply(R.t, DT); } ok(R.t.asleep, 'A: falls asleep at rest'); clear(R);
    for (let i = 0; i < 64; i++) { R.ap.drive(R.t, REST, DT, world); R.ap.apply(R.t, DT); } ok(Object.values(R.E).every((e) => !e.calls.length), 'A: asleep, no writes');
    R.ap.drive(R.t, GO, DT, world); R.ap.apply(R.t, DT); ok(R.E.hull.calls.length === 1 && !R.t.asleep, 'A: wakes on input');
    ok(R.ap.setForm(R.t, 'nocol') && R.E.hull.calls.some((c) => c.k === 'DisableCollision'), 'A: nocol switches collision off'); ok(!R.ap.setForm(R.t, 'solid'), 'A: an excluding hull cannot become plain solid'); R.ap.setForm(R.t, 'excl'); ok(R.E.hull.calls.some((c) => c.k === 'EnableCollision'), 'A: and on again');
}
{ // A, turret as a child
    const R = rig('A', 'D2', ALL, { turret: 'parent' }); ok(R.E.turret.parent === R.E.hull, 'A: turret parented'); const step = () => { R.ap.drive(R.t, GO, DT, world); R.ap.apply(R.t, DT); return R.E.turret.calls[R.E.turret.calls.length - 1].o.position; };
    for (let i = 0; i < 128; i++) step(); ok(step().x > 50, 'A: world frame by default'); R.t.moveFrame = 'local'; const ring = R.t.cfg.ring; ok(Math.abs(step().x - ring[0]) < 1e-6, 'A: local frame sends the ring offset'); R.ap.release(R.t); ok(R.E.turret.parent === undefined, 'A: release frees the turret');
}
{ // E
    const R = rig('E', 'X1', ['hull', 'turret', 'cam']); ok(R.bound, 'E binds'); R.ap.reset(R.t, { pos: { x: 0, y: 0, z: 0 }, yaw: 0 }); ok(R.E.hull.calls.some((c) => c.k === 'Teleport' && c.o.position), 'E: reset places it'); R.E.hull.p.z = 0; clear(R);
    const body = () => { const h = R.E.hull; h.p.x += h.v.x * DT; h.p.y += h.v.y * DT; h.p.z = Math.max(0, h.p.z + (h.v.z - 800 * DT) * DT); };
    for (let i = 0; i < 192; i++) { R.ap.drive(R.t, GO, DT, world); R.ap.apply(R.t, DT); body(); }
    const W = R.E.hull.calls; ok(W.length === 192 && W.every((c) => c.k === 'Teleport' && !c.o.position && c.o.velocity), 'E: a velocity every tick, never a position', { n: W.length }); ok(R.E.hull.p.x > 150, 'E: it drives', R.E.hull.p.x); ok(W.every((c) => Object.values(c.o.velocity).every(Number.isFinite)), 'E: finite velocities');
    R.t.eWrite = 'move'; clear(R); R.ap.drive(R.t, GO, DT, world); R.ap.apply(R.t, DT); ok(R.E.hull.calls.length === 1 && R.E.hull.calls[0].k === 'Move', 'E: eWrite move'); R.t.eWrite = 'teleport';
    R.E.hull.p.z = 200; clear(R); for (let i = 0; i < 32; i++) { R.ap.drive(R.t, GO, DT, world); R.ap.apply(R.t, DT); } ok(!R.E.hull.calls.length && R.t.air, 'E: nothing written in the air', R.E.hull.calls.length);
    R.E.hull.p.z = 0; R.E.hull.a.roll = 180; clear(R); for (let i = 0; i < 140; i++) { R.ap.drive(R.t, REST, DT, world); R.ap.apply(R.t, DT); R.E.hull.a.roll = R.log.length ? 0 : 180; } ok(R.log.filter((l) => /righted/.test(l)).length === 1, 'E: righted once after 2 s on its roof', R.log);
    clear(R); R.ap.park(R.t, true); R.ap.drive(R.t, GO, DT, world); R.ap.apply(R.t, DT); ok(R.E.hull.calls.length === 1 && R.E.hull.calls[0].k === 'DisableMotion', 'E: parked, motion off and no writes', R.E.hull.calls);
    const three = ApplyE.plane([{ x: 0, y: 0, z: 1 }, { x: 10, y: 0, z: 2 }, { x: 0, y: 10, z: 3 }]); ok(Math.abs(three.m - 0.1) < 1e-9 && Math.abs(three.n - 0.2) < 1e-9 && Math.abs(three.c - 1) < 1e-9, 'E: plane through three wheels'); ok(ApplyE.plane([{ x: 0, y: 0, z: 0 }, { x: 1, y: 0, z: 0 }]) === null, 'E: no plane through two');
}
for (const arch of ['A', 'E']) { // missing and removed entities
    const safe = (name, f) => { try { f(); ok(true, name); } catch (e) { ok(false, name, String(e)); } }, run = (R) => { for (let i = 0; i < 8; i++) { R.ap.drive(R.t, GO, DT, world); R.ap.apply(R.t, DT); } };
    ok(rig(arch, 'Z', ['vis', 'turret']).bound === false, arch + ': no hull, not bound'); safe(arch + ': hull alone', () => { const R = rig(arch, 'Z', ['hull']); R.ap.reset(R.t, { pos: { x: 0, y: 0, z: 0 }, yaw: 0 }); run(R); });
    safe(arch + ': turret removed while driving', () => { const R = rig(arch, 'Z', ALL); run(R); R.E.turret.ok = false; run(R); }); safe(arch + ': hull removed while driving', () => { const R = rig(arch, 'Z', ALL); run(R); R.E.hull.ok = false; run(R); R.ap.release(R.t); });
}
console.log(fails ? fails + ' FAILED' : 'all ok (simulated)'); process.exitCode = fails ? 1 : 0;
