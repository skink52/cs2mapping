// Holes, trenches, craters, cliffs: the tank as a stiff body (src/31_tank_core.js step, body, fall), stuck and overturned tanks (src/33_tank.js tkStrand, tkOver), the
// ground at drops (src/11_grid.js), the rim of the play area. docs/SCRIPT_TANK.md "Holes and drops".
//   node test/test_tank_fall.mjs [<scenario>...] [grids=<grids.json>] [echo]        node --jitless test/test_tank_fall.mjs cost
// AI-generated (Claude) for skink52. "Simulated", never "works in game".
import fs from "node:fs";
import path from "node:path";
import { performance } from "node:perf_hooks";
import { makeSim, KEY, ROOT } from "./engine.mjs";
import { bake, layout } from "./layout_synth.mjs";
import { loadCore } from "./test_tank_world.mjs";
const argv = process.argv.slice(2), echo = argv.includes("echo"), want = argv.filter((a) => a !== "echo" && !a.includes("=")), D2R = Math.PI / 180, DT = 1 / 64;
const GR = (argv.find((a) => a.startsWith("grids=")) || "").slice(6);
let checks = 0, cur = ""; const failed = [], say = (t) => console.log("    " + t), r1 = (x) => Math.round(x * 10) / 10;
const ok = (c, name, more) => { checks++; if (!c) { const t = cur + ": " + name + (more !== undefined ? " (" + JSON.stringify(more) + ")" : ""); failed.push(t); console.log("  FAIL " + t); } return !!c; };

// ---------------------------------------------------------------- the ground: flat, with trenches 96, 144 and 192 u wide and 72 deep, a pit of 256 x 320 x 96 with a wall beside it, a crater, a terrace 128 u high with a ramp, a basin of 700 x 700 x 120: room to drive about in, no way out
const B = [-3000, -2000, 3000, 2000], TR = [[0, 96], [900, 144], [1800, 192]], PIT = [-900, -644, -1800, -1480], CRATER = [-1800, -1500, 160, 60], TOP = [-800, 800, 1100, 1700, 128], BASIN = [-2600, -1900, 1000, 1700, -120], WALL = { at: [-772, -1420], size: [300, 40], yaw: 0, z0: -200, z1: 200, tag: "wall" };
const ground = (x, y) => {
  if (y > -1900 && y < -1300) for (const [a, w] of TR) if (x > a && x < a + w) return -72;
  if (x > PIT[0] && x < PIT[1] && y > PIT[2] && y < PIT[3]) return -96;
  if (x > BASIN[0] && x < BASIN[1] && y > BASIN[2] && y < BASIN[3]) return BASIN[4];
  const q = Math.hypot(x - CRATER[0], y - CRATER[1]) / CRATER[2]; if (q < 1) return -CRATER[3] * (1 - q * q);
  if (y > TOP[2] && y < TOP[3]) { if (x >= TOP[0] && x < TOP[1]) return TOP[4]; if (x < TOP[0] && x > TOP[0] - 430) return TOP[4] * (x - TOP[0] + 430) / 430; }
  return 0;
};
const edge = (x0, y0, x1, y1) => ({ at: [(x0 + x1) / 2, (y0 + y1) / 2], size: [x1 - x0, y1 - y0], yaw: 0, z0: -400, z1: 900, tag: "edge" }), boxes = [WALL, edge(-3400, -2400, -3000, 2400), edge(3000, -2400, 3400, 2400), edge(-3400, -2400, 3400, -2000), edge(-3400, 2000, 3400, 2400)];
let memo = null;
function world() { if (!memo) { const L = layout(); L.grid = bake({ bounds: B, height: ground, blocked: (x, y) => Math.abs(x - WALL.at[0]) < WALL.size[0] / 2 && Math.abs(y - WALL.at[1]) < WALL.size[1] / 2, surf: () => 1, fine: true }); memo = L; } return memo; }
/** @type {any} */ let core = null; const C0 = () => core || (core = loadCore(world()));
const G = (K, L) => ({ env: { clear: K.grClear, surf: K.grSurf, boxes: [] }, L });
// drive the bare core: at { x, y, yaw }, inp(S, t) or keys; returns what happened
function go(K, at, inp, secs, o = {}) {
  const P = o.P || K.TC.SPEC(K.CONFIG.TANK), S = o.S || K.TC.make(P, { z: K.grHeight(at.x, at.y), ...at }), env = o.env || { clear: K.grClear, surf: K.grSurf, boxes: [] }, m = { S, lo: 1e9, hi: -1e9, tilt: 0, jump: 0, rig: 0, imp: 0, clear: 1e9, pen: 0, vmax: 0, trail: [] };
  for (let k = 0; k < secs * 64; k++) {
    const x = S.x, y = S.y, z = S.z; K.TC.step(S, typeof inp === "function" ? inp(S, k * DT) : inp, DT, env, K.grHeight, K.grFlat, K.grRough);
    m.lo = Math.min(m.lo, S.z); m.hi = Math.max(m.hi, S.z); m.tilt = Math.max(m.tilt, K.TC.tilt(S)); m.jump = Math.max(m.jump, Math.hypot(S.x - x, S.y - y, S.z - z)); if (S.rig) m.rig++; m.imp = Math.max(m.imp, S.impact); m.clear = Math.min(m.clear, env.clear(S.x, S.y)); m.vmax = Math.max(m.vmax, Math.abs(S.v));
    if (o.each && o.each(S, k) === false) break;
  }
  return m;
}
const F = { fwd: 1, turn: 0 }, SLOW = { fwd: 1, turn: 0, slow: true }, N = { fwd: 0, turn: 0 };

// ---------------------------------------------------------------- the game round it
const SRC = fs.readFileSync(path.join(ROOT, "src", "33_tank.js"), "utf8") + "\nglobalThis.__tk = { TC, tkAll, taApply, tkPose, tkStr, tkFault, tkBarred, vehKill, vehDamage, vehFoe, vehHit, blast, hitscan, tkHurtBy, laHitVeh, mineBoom, get mines() { return mines; }, grClear, grHeight, grFlat, grRough, grCut: typeof grCut === 'function' ? grCut : null, grSafe, v3, vadd, tkRoadNet };";
async function stand(n, o = {}) {
  const s = await makeSim({ still: true, seed: 3, echo, layout: world(), boxes, ground, ...o, fake: { "33_tank.js": SRC }, config: (C) => { C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.ROUND = 9999; C.AFK.TIME = 9999; C.TANK.RULE.FIRST = 1; C.TANK.RULE.RESPAWN = 5; C.TANK.RULE.WRECK = 3; C.SMALL.TANK = {}; C.SMALL.GUN = {}; C.SAFE.INTRUDER = 9999; C.TANK.PAD.SAFE_S = 0; C.TANK.HOG.BASE = C.TANK.HOG.IDLE = 9999; if (o.config) o.config(C); } });
  const k = s.k = globalThis.__tk; s.start(); s.fill(n, o.humans === undefined ? n : o.humans); s.run(7); for (const p of s.D.players.values()) p.safe.until = -1; s.run(0.1);
  s.pw = (i) => s.ctls[i].pawn; s.P = (i) => s.D.P(i); s.tank = (id) => k.tkAll.find((v) => v.id === id); s.st = (q) => s.D.stats[q] || 0;
  s.tp = (v, x, y, yaw) => { v.pose.pos = k.v3(x, y, k.grHeight(x, y)); k.taApply.reset(v, { x, y, z: v.pose.pos.z, yaw }); k.tkPose(v, 1); v.boxAt = -1; v.data.str = k.tkStr(); v.open = false; };
  s.sit = (i, v, seat) => s.D.vehEnter(s.P(i), s.pw(i), v, seat); s.tap = (i) => { s.key(i, KEY.USE, 0.06); s.run(0.4); };
  s.away = () => { for (const c of s.ctls) if (c && c.pawn.hp > 0 && !s.P(c.slot).seat) s.put(c.slot, (c.slot % 2 ? -1 : 1) * 2700, -500 + (c.slot >> 1) * 40); s.run(0.1); };
  // nose first into the pit, slowly, and left there with the keys down
  s.sink = (i, v) => { s.tp(v, -1200, -1640, 0); s.sit(i, v, 0); s.key(i, KEY.FORWARD | KEY.WALK, 6); s.run(6); };
  return s;
}
const end = (s) => { const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 5)); ok(!s.D.stats.errors, "no script errors", s.logs.filter((t) => /error/.test(t)).slice(0, 3)); };

const T = {
  // the fine ground: right at the drops, no step where it meets the coarse one
  ground() {
    const K = C0(); let worst = 0, at = null, step = 0; for (let x = -2900; x < 2900; x += 13) for (let y = -1950; y < 1950; y += 17) { let lo = 1e9, hi = -1e9; for (const [a, b] of [[0, 0], [16, 0], [-16, 0], [0, 16], [0, -16], [12, 12], [-12, 12], [12, -12], [-12, -12]]) { const g = ground(x + a, y + b); lo = Math.min(lo, g); hi = Math.max(hi, g); } const h = K.grHeight(x, y), e = Math.max(lo - h, h - hi, 0); if (e > worst) { worst = e; at = [x, y]; } }
    for (let x = -2880; x <= 2880; x += 64) for (let y = -1900; y < 1900; y += 7) step = Math.max(step, Math.abs(K.grHeight(x - 0.01, y) - K.grHeight(x + 0.01, y)), Math.abs(K.grHeight(y, x / 2 - 0.01) - K.grHeight(y, x / 2 + 0.01)));
    ok(worst < 12, "within 16 u of a true edge everywhere", [r1(worst), at]); ok(step < 1, "no step between two cells", r1(step)); ok(K.grRough(50, -1600) && !K.grRough(-2200, 500), "rough at the trench, not on the plain"); ok(K.grClear(50, -1600) > 100 && K.grSafe(50, -1600) < 77, "the trench is no wall; the bot keeps off it", [K.grClear(50, -1600), K.grSafe(50, -1600)]);
  },
  // across a trench: 96 u is bridged at any speed, 144 u with speed (slowly it depends on where its edges lie), 192 u slowly keeps the nose
  trench() {
    const K = C0(), rows = []; for (const [i, [a, w]] of TR.entries()) for (const [n, k] of [["fast", F], ["slow", SLOW]]) for (const dy of [0, 9]) { const m = go(K, { x: a - 420, y: -1600 + dy, yaw: 0 }, k, 9, { each: (S) => S.x < a + w + 230 }), over = m.S.x > a + w + 200; rows.push([w, n, over ? "over" : "in", r1(m.lo), r1(m.tilt), r1(m.S.y + 1600 - dy)].join(" ")); if (w === 96) ok(over && m.lo > -14 && m.tilt < 14 && Math.abs(m.S.y + 1600 - dy) < 25, "96 u, " + n + ": bridged", rows[rows.length - 1]); if (w === 144 && n === "fast") ok(over, "144 u, fast: over", rows[rows.length - 1]); if (w === 192 && n === "slow") ok(m.lo < -20, "192 u, slow: the nose goes down", rows[rows.length - 1]); ok(m.jump < 12, "no jump", r1(m.jump)); }
    say("width, speed, end, lowest, tilt, sideways: " + rows.join(" | ")); const s = go(K, { x: 48, y: -1050, yaw: -90 }, F, 5); ok(s.tilt < 60 && s.lo > -75, "along the trench, one belt over each edge", [r1(s.lo), r1(s.tilt)]);
  },
  crater() { const K = C0(); for (const [n, k] of [["fast", F], ["slow", SLOW]]) { const m = go(K, { x: -2350, y: -1500, yaw: 0 }, k, 11); ok(m.lo < -15 && m.S.x > -1450 && Math.abs(m.S.y + 1500) < 60, n + ": in and out", [r1(m.lo), r1(m.tilt), r1(m.S.x)]); ok(m.S.x < -1450 || !m.S.rig || m.S.x > 0, "back on its tracks behind it"); } const m = go(K, { x: -2350, y: -1500, yaw: 0 }, (S) => (S.x > -1800 ? N : SLOW), 12); ok(m.S.settled && Math.abs(m.S.x + 1800) < 60 && !m.S.moved, "let go in it: it comes to rest", [r1(m.S.x), m.S.settled]); const b = go(K, {}, { fwd: -1, turn: 0 }, 7, { S: m.S }); ok(b.S.x < -2100, "and backs out", r1(b.S.x)); },
  // off the terrace, 128 u: nose first it lands on its tracks or not, but never hangs in the air; sideways it goes over
  cliff() {
    const K = C0(), P = { x: 500, y: 1400 }; const a = go(K, { ...P, x: 300, yaw: 0 }, F, 6), b = go(K, { ...P, yaw: 0 }, SLOW, 9); for (const [n, m] of [["fast", a], ["slow", b]]) { ok(m.S.x > 900 && m.S.z < 60 && m.tilt < 65, n + ": over the edge and down", [r1(m.S.x), r1(m.S.z), r1(m.tilt)]); ok(m.imp > 100, "a thud", r1(m.imp)); }
    let drop = 0; go(K, { ...P, x: 300, yaw: 0 }, F, 6, { each: (S) => { drop = Math.max(drop, S.R ? S.R.hit : 0); } }); ok(drop < K.CONFIG.TANK.FALL.HURT[0], "a drop of 128 u costs nothing", r1(drop)); say("landing at " + r1(drop) + " u/s, damage from " + K.CONFIG.TANK.FALL.HURT[0]);
    const c = go(K, { x: 0, y: 1190, yaw: -9 }, F, 6); ok(c.tilt > 60 && c.S.y < 1100, "a belt over the edge: it goes over sideways", [r1(c.tilt), r1(c.S.y)]); const up = go(K, { x: 950, y: 1400, yaw: 180 }, F, 6); ok(up.S.x > 800 && up.S.z < 60, "and not up a face of 128 u", [r1(up.S.x), r1(up.S.z), r1(up.tilt)]); const r = go(K, { x: -1500, y: 1400, yaw: 0 }, F, 5); ok(r.S.z > 120, "up the ramp", r1(r.S.z));
  },
  // the walls and the rim hold, whatever happens at a drop beside them: hulls driven at them from many places and ways
  rim() {
    const K = C0(); let far = -1e9, n = 0, deep = 1e9; const lim = 73 + 60; let q = 7; const rnd = () => (q = (q * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < 260; i++) { const m = go(K, { x: -2800 + rnd() * 5600, y: -1850 + rnd() * 3700, yaw: rnd() * 360 }, { fwd: rnd() < 0.8 ? 1 : -1, turn: rnd() < 0.5 ? 0 : (rnd() - 0.5) * 0.4 }, 14, { each: (S) => { far = Math.max(far, Math.abs(S.x) - 3000, Math.abs(S.y) - 2000); } }); n++; deep = Math.min(deep, m.clear); }
    ok(far < -65, "no hull's middle comes nearer to the rim than its half width", r1(far)); say(n + " drives, nearest to the rim " + r1(-far) + " u, field at the middle never under " + r1(deep));
    const w = go(K, { x: -772, y: -1200, yaw: -90 }, F, 5); ok(w.S.y > -1420 + 20 + 140, "the wall beside the pit holds", r1(w.S.y));
  },
  // a hull that turns, slides or falls into a wall stays out of it, all nine circles of it, and is not caught there
  walls() {
    // banks of 40 to 50 deg and steps, with house walls and posts right beside them
    const L0 = layout(); L0.grid = bake({ bounds: [-1500, -1500, 1500, 1500], height: (x, y) => -70 * Math.max(0, Math.sin(x / 95)) - (Math.sin(y / 140) > 0.75 ? 50 : 0), blocked: (x, y) => { const a = ((x % 520) + 520) % 520, b = ((y % 470) + 470) % 470; return (a < 60 && b < 250) || (a > 240 && a < 420 && b < 30); }, surf: () => 1, fine: true }); const K = loadCore(L0), P = K.TC.SPEC(K.CONFIG.TANK), pen = (S) => { let p = -1e9; for (let i = 0; i < P.n; i++) p = Math.max(p, P.cr[i] - P.D.SKIN - K.grClear(S.x + P.cx[i] * S.c - P.cy[i] * S.s, S.y + P.cx[i] * S.s + P.cy[i] * S.c)); return p; }; let q = 23; const rnd = () => (q = (q * 16807) % 2147483647) / 2147483647; let n = 0, bad = 0, worst = -1e9, eg = null;
    for (let t = 0; t < 9000 && n < 260; t++) { const x = -1100 + rnd() * 2200, y = -1100 + rnd() * 2200, yaw = rnd() * 360, S0 = K.TC.make(P, { x, y, z: K.grHeight(x, y), yaw }); if (pen(S0) > -1) continue; n++; let i = F, top = -1e9; go(K, { x, y, yaw }, () => i, 14, { each: (S, k) => { if (k % 60 === 0) i = { fwd: rnd() < 0.6 ? 1 : -1, turn: rnd() < 0.35 ? 0 : rnd() < 0.5 ? 1 : -1 }; top = Math.max(top, pen(S)); return K.TC.tilt(S) < 100; } }); if (top > worst) { worst = top; eg = [r1(x), r1(y), r1(yaw)]; } if (top > 6) bad++; }
    ok(n > 200 && !bad, "never more than 6 u in", [n, bad, r1(worst), eg]);
  },
  // overturned: dies once, after its seconds, the crew with it, credited to whom it was shot by a moment ago
  async over() {
    const s = await stand(8, { config: (C) => { C.TANK.HOG.FAULT = 30; } }), v = s.tank("w1"), L = s.D.CONFIG.TANK.FALL; s.away(); const roof = (a, h) => { s.tp(v, 1800, 700, 0); const S = v.data.S; S.rig = false; s.k.TC.put(S, { x: 1800, y: 700, z: h, yaw: 0, roll: a }); s.k.tkPose(v, 1); s.k.TC.step(S, F, DT, v.data.env, () => -1e6, undefined, () => true); };
    s.sit(1, v, 0); s.sit(3, v, 1); roof(180, 125); const t0 = s.time, k0 = s.st("tankKills"); s.run(6, () => v.state === "wreck"); ok(v.state === "wreck" && s.time - t0 > L.ROOF_S - 0.05 && s.time - t0 < L.ROOF_S + 2.5, "roof down: gone after its seconds", r1(s.time - t0)); s.run(0.5); ok(s.pw(1).hp <= 0 && s.pw(3).hp <= 0, "the crew too"); ok(s.st("tankKills") === k0 + 1 && s.st("tankOver") === 1, "once");
    const w = s.world.get("cf_tank_w1_wreck"); ok(Math.abs(Math.abs(w.ang.roll) - 180) < 12 && Math.abs(w.pos.z - v.data.S.z) < 1, "the wreck lies on its roof", [r1(w.ang.roll), r1(w.pos.z)]); ok(s.P(1).tkBar > s.time + 5 && s.P(1).tkFaults === 1, "the driver waits, somebody else goes first", r1(s.P(1).tkBar - s.time));
    s.run(8, () => v.state === "ready"); ok(v.state === "ready" && v.data.S.pitch === 0 && !v.data.S.rig, "a new one comes as ever", v.state); s.run(8); s.away();
    // on its side, shot a moment before: the enemy has it
    s.sit(5, v, 0); const v0 = s.st("tankKills"); roof(90, 100); s.k.tkHurtBy(v, "rack", "front", 0); const ev = []; const old = s.st("tankFaults"); s.run(8, () => v.state === "wreck"); ok(v.state === "wreck" && s.st("tankKills") === v0 + 1 && s.st("tankFaults") === old, "on its side: gone, and no fault of the driver's, he was shot", [v.state, s.st("tankFaults") - old]); ok((v.dmgBy.get(0) || 0) > 0 && v.last.slot === 0, "credited to the man who hit it"); end(s);
  },
  // stuck in the pit: told, out of it, given up, destroyed by his own side for nothing or by the enemy for the usual, or by itself
  async stuck() {
    const s = await stand(8), v = s.tank("w1"), L = s.D.CONFIG.TANK.FALL; s.away(); s.sink(1, v); ok(v.data.S.rig && v.data.S.z < -20, "nose down in the pit", [r1(v.data.S.z), r1(v.data.S.pitch)]); ok(v.hp === v.hpMax, "whole"); const x = v.data.S.x; s.key(1, KEY.FORWARD, 4); s.run(4); s.key(1, KEY.BACK, 9); const tb = s.time; s.run(9, () => v.data.str.stuck); s.key(1, 0, 0); s.run(0.1);
    ok(v.data.str.stuck && Math.abs(v.data.S.x - x) < L.MOVE && 4 + s.time - tb < L.TRY + 5, "stuck after " + L.TRY + " s of trying and the 4.5 s of the trial", [r1(4 + s.time - tb), v.data.str]); ok(/TANK STUCK/.test(s.text(1, "cf_toast_text")), "told so", s.text(1, "cf_toast_text")); ok(s.k.tkHurtBy(v, "rack", "side", 3) === 0, "crewed: his own side does nothing to it");
    s.tap(1); const m = s.pw(1); ok(!s.P(1).seat && s.freeAt(m.pos.x, m.pos.y, m.pos.z + 1, 15) && Math.abs(m.pos.z - ground(m.pos.x, m.pos.y)) < 60, "E: out", [r1(m.pos.x), r1(m.pos.y), r1(m.pos.z)]); s.away(); s.run(L.OPEN + 6, () => v.open); ok(v.open === true, "given up"); ok(/DESTROY IT/.test(s.text(3, "cf_toast_text")), "his side is told", s.text(3, "cf_toast_text")); ok(s.P(1).tkFaults === 1 && s.k.tkBarred(s.P(1)), "the driver is barred from the next one");
    const st = s.P(3).streak, st0 = s.st("tankFetched"); ok(s.k.tkHurtBy(v, "rack", "side", 3) === s.D.CONFIG.TANK.DMG.rack.side, "their rocket does what an enemy's does"); const h = v.hp; s.k.blast({ pos: s.k.vadd(v.pose.pos, v.pose.B.u, 60), r0: 60, r1: 100, dmg: 1, edge: 1, by: 3, team: v.team, src: "g40", vehicle: { tank: "g40" } }); ok(v.hp === h - 60, "a grenade too", h - v.hp); const mn = { id: 999, k: 1, pos: s.k.vadd(v.pose.pos, v.pose.B.f, -170), team: v.team, by: 3, until: s.time + 99, hp: 1, due: 0 }; s.k.mines.push(mn); s.k.mineBoom(mn, null); ok(v.hp === h - 60 - s.D.CONFIG.TANK.DMG.mine, "a mine set off beside it", h - v.hp);
    s.k.tkHurtBy(v, "shell", "rear", 3); ok(v.state === "wreck" && s.P(3).streak === st, "destroyed by his own side: no reward, no streak"); s.run(8, () => v.state === "ready"); s.run(4); ok(v.state === "ready" && !v.open, "the next one comes");
    // the enemy's reward stays
    s.sink(3, v); s.key(3, KEY.FORWARD, 3); s.run(3); s.tap(3); s.away(); s.run(5); const a0 = s.P(0).streak; s.k.tkHurtBy(v, "shell", "rear", 0); s.k.tkHurtBy(v, "shell", "rear", 0); ok(v.state === "wreck" && s.P(0).streak > a0, "the enemy is paid as ever"); s.run(8, () => v.state === "ready"); s.run(4);
    // nobody does it: it goes up by itself, and it was not carried home
    s.sink(5, v); s.tap(5); s.away(); const p0 = { ...v.pose.pos }, t0 = s.time; s.run(L.BOOM + 15, () => v.state === "wreck"); ok(v.state === "wreck" && Math.abs(s.time - t0 - L.BOOM) < 9 && Math.hypot(v.pose.pos.x - p0.x, v.pose.pos.y - p0.y) < 30, "left alone: gone after " + L.BOOM + " s, where it lay", r1(s.time - t0)); ok(s.st("tankFetched") === st0 && s.st("tankFreed") === 0, "never set anywhere else"); s.run(9, () => v.state === "ready"); ok(v.state === "ready", "and a new one after that"); end(s);
  },
  // a hole wider than the tank: it drives about on its floor for ever. Its driver is told, it is never carried home, and once he is out his side may destroy it, a friend beside it or not
  async basin() {
    const s = await stand(8), v = s.tank("w1"), S = v.data.S, L = s.D.CONFIG.TANK.FALL, f0 = s.st("tankFetched"), drop = (i) => { s.away(); s.tp(v, -1650, 1350, 180); s.sit(i, v, 0); s.key(i, KEY.FORWARD, 2.5); s.run(4); }; drop(1); ok(S.z < -100, "down in it", [r1(S.x), r1(S.z)]); let hi = -1e9, x0 = 1e9, x1 = -1e9, told = 0; const t0 = s.time;
    for (let t = 0; t < 20; t++) { s.key(1, (t % 5 === 4 ? KEY.BACK : KEY.FORWARD) | (t % 3 ? 0 : KEY.LEFT), 1); s.run(1, () => { hi = Math.max(hi, S.z); x0 = Math.min(x0, S.x); x1 = Math.max(x1, S.x); if (!told && v.data.str.stuck) told = s.time - t0; return false; }); } ok(hi < -20 && x1 - x0 > 100, "it drives about, never out", [r1(hi), r1(x1 - x0)]); ok(told > 0 && told < 9 && /TANK STUCK/.test(s.text(1, "cf_toast_text")), "its driver is told within seconds", [r1(told), s.text(1, "cf_toast_text")]);
    s.tap(1); s.away(); s.put(3, S.x + 230, S.y, -120); s.run(L.OPEN + 1); ok(v.open && s.k.tkHurtBy(v, "rack", "side", 5) > 0, "empty: his own side can destroy it, with a friend beside it"); ok(!s.sit(3, v, 0) && !s.sit(3, v, 1), "nobody gets in again"); const p = [S.x, S.y]; s.run(L.BOOM + 4, () => v.state === "wreck"); ok(v.state === "wreck" && s.st("tankFetched") === f0 && Math.hypot(S.x - p[0], S.y - p[1]) < 5, "else it goes up where it is", [v.state, s.st("tankFetched") - f0]);
    const K = C0(); K.grHomeSeed(2000, 600); for (let i = 0; i < 1e5 && !K.grHomeRun(100); i++); ok([[-2250, 1350], [-2000, 1600]].every(([x, y]) => K.grCut(x, y)) && [[2000, 600], [-1800, -1500], [0, 1400], [0, -1600], [2800, -1900]].every(([x, y]) => !K.grCut(x, y)), "cut off: the basin and nothing else that a tank gets to"); K.grGotOut([[-2250, 1350]]); while (!K.grHomeRun(100)); ok(!K.grCut(-2000, 1600), "where one came out all the same it is good ground from then on"); end(s);
  },
  // hull down at a trench: he turns on the spot and looks about, and is not told that he is stuck, nor put out, nor barred; and no tank that could drive off is given up when its driver gets out
  async hulldown() {
    const s = await stand(8), v = s.tank("w1"), S = v.data.S; s.away(); for (const [x, yaw] of [[-70, 0], [0, 20], [20, 40], [48, 90]]) { s.tp(v, x - 200 * Math.cos(yaw * D2R), -1600 - 200 * Math.sin(yaw * D2R), yaw); s.sit(1, v, 0); s.key(1, KEY.FORWARD | KEY.WALK, 1.9); s.run(2.9); let bad = 0; for (let t = 0; t < 40; t++) { s.key(1, t % 2 ? KEY.LEFT : KEY.RIGHT, 0.5); s.run(1); if (v.data.str.stuck || !s.P(1).seat) bad++; } ok(!bad, "at " + yaw + " deg: left alone", [bad, r1(S.x), S.rig]); s.D.vehLeave(s.P(1), s.pw(1), "deploy"); s.away(); }
    // drives that end near a drop, the driver out: what is opened to his own side cannot drive off by W or S
    const rnd = ((q) => () => (q = (q * 16807) % 2147483647) / 2147483647)(41), e = v.data.env; let n = 0, open = 0, bad = 0; const eg = []; for (let t = 0; t < 60; t++) {
      const O = [[-1050, -1640], [48, -1700], [972, -1600], [1896, -1500], [-1800, -1500], [700, 1400]][t % 6], a = rnd() * 6.283; if (v.state !== "ready" && v.state !== "live") { s.run(9, () => v.state === "ready"); } s.tp(v, O[0] - Math.cos(a) * 60, O[1] - Math.sin(a) * 60, a / D2R); v.hp = v.hpMax; if (!s.sit(1, v, 0)) { s.run(6); if (!s.sit(1, v, 0)) continue; } s.key(1, rnd() < 0.7 ? KEY.FORWARD : KEY.BACK, 1 + rnd() * 2); s.run(4); if (v.state !== "live") continue; s.D.vehLeave(s.P(1), s.pw(1), "deploy"); s.away(); s.run(9); s.P(1).tkBar = 0; n++; if (!v.open) continue; open++;
      let far = 0; for (const w of [1, -1]) { const G = s.k.TC.make(S.spec, S); for (const k of ["x", "y", "z", "yaw", "pitch", "roll", "rig"]) G[k] = S[k]; G.R = S.R ? { ...S.R, l: S.R.l.slice() } : null; s.k.TC.rebase(G); for (let k = 0; k < 7 * 64; k++) s.k.TC.step(G, { fwd: w, turn: 0 }, DT, e, s.k.grHeight, s.k.grFlat, s.k.grRough); if (!s.k.grCut || !s.k.grCut(G.x, G.y)) far = Math.max(far, Math.hypot(G.x - S.x, G.y - S.y)); } if (far > 220) { bad++; eg.push([r1(S.x), r1(S.y), r1(S.yaw), r1(far)]); } }
    ok(n > 40 && !bad, "of " + n + " left near a drop " + open + " are given up, none of them could drive off", eg.slice(0, 4)); end(s);
  },
  // whose fault: who drove it off its tracks, or the one of his side who pushed it; an enemy's push is that enemy's kill
  async blame() {
    const s = await stand(8), v = s.tank("w1"), w = s.tank("w2") || s.D.vehs && s.D.vehs.find((q) => q.id === "w2"), e = s.tank("e1"), S = v.data.S, L = s.D.CONFIG.TANK.FALL; s.away();
    for (const [who, B] of [[3, w], [0, e]]) { if (!B) continue; if (B.state !== "ready" && B.state !== "live") s.D.vehRespawn(B, true); s.tp(v, -1090, -1640, 0); s.sit(1, v, 0); s.run(1); s.tap(1); s.away(); s.run(20); s.tp(B, -1420, -1640, 0); s.sit(who, B, 0); s.key(who, KEY.FORWARD, 12); s.run(12, () => S.rig && S.x > -900); s.key(who, KEY.BACK, 3); s.run(16, () => v.open); ok(v.open && S.rig, "pushed into the pit, given up", [v.open, r1(S.x)]); ok(!s.P(1).tkFaults, "not the fault of the man who left it on flat ground", s.P(1).tkFaults); if (who === 3) ok(s.P(3).tkFaults === 1, "the pusher of his own side waits for the next one", s.P(3).tkFaults); s.D.vehLeave(s.P(who), s.pw(who), "deploy"); s.away(); s.k.vehKill(v, -1, ""); s.run(14, () => v.state === "ready"); s.run(1); }
    s.tp(v, 0, 1190, 0); s.sit(1, v, 0); s.P(1).tkFaults = 0; if (e.state !== "ready" && e.state !== "live") s.D.vehRespawn(e, true); s.tp(e, 0, 1530, -90); s.sit(0, e, 0); const a0 = s.P(0).streak; s.run(0.5); s.key(0, KEY.FORWARD, 10); s.run(10, () => v.state === "wreck"); ok(v.state === "wreck" && !s.P(1).tkFaults && s.P(0).streak > a0, "shoved over the cliff by the enemy: his kill, no fault", [v.state, s.P(1).tkFaults || 0, s.P(0).streak - a0]); end(s);
  },
  // empty and on its side: it dies after its seconds as with a crew. A wreck starts to fall at the heading it was put down with
  async lies() {
    const s = await stand(4), v = s.tank("w1"), S = v.data.S; s.away(); for (const [r, h] of [[95, 76], [-90, 74]]) { s.tp(v, 1800, 700, 0); s.k.TC.put(S, { x: 1800, y: 700, z: h, yaw: 0, roll: r }); S.moved = true; s.k.TC.step(S, F, DT, v.data.env, () => -1e6, undefined, () => true); S.v = 0; S.R.sv = 0; S.w = 0; const t = s.time; s.run(12, () => v.state === "wreck"); ok(v.state === "wreck" && s.time - t < 7, "at " + r + " deg", [v.state, r1(s.time - t)]); s.run(10, () => v.state === "ready"); s.run(1); }
    for (const yaw of [178, -178]) { s.D.vehRespawn(v, true); s.run(0.1); s.tp(v, -400, 1400, yaw); s.k.TC.put(S, { x: -400, y: 1400, z: 260, yaw }); s.k.TC.step(S, F, DT, v.data.env, () => -1e6, undefined, () => true); S.v = 0; s.run(0.05); s.k.vehKill(v, 0, "rocket"); const w = s.world.get("cf_tank_w1_wreck"), a = w.ang.yaw; let turn = 0; s.run(0.2, () => { turn = Math.max(turn, Math.abs(w.ang.yaw - a)); return false; }); ok(turn < 30, "its first poses at " + yaw + " deg", r1(turn)); s.run(2); } end(s);
  },
  // the seat bar: 130 s, 260 s, 390 s, no more than that, forgotten after its time; nothing for the last man of a side, nothing with an enemy's hit
  async bar() {
    const s = await stand(6, { config: (C) => { C.TANK.RULE.RESPAWN = 100; } }), v = s.tank("w1"), p = s.P(1), H = s.D.CONFIG.TANK.HOG, w = []; for (let i = 0; i < 4; i++) { p.tkBar = 0; ok(s.k.tkFault(v, 1), "counted"); w.push(Math.round(p.tkBar - s.time)); } ok(w.join() === [100 + H.FAULT, 2 * (100 + H.FAULT), H.FAULT_MAX, H.FAULT_MAX].join(), "longer each time", w); ok(s.k.tkBarred(p), "barred");
    p.tkBar = 0; p.tkFaultAt = s.time - H.FORGET - 1; s.k.tkFault(v, 1); ok(p.tkFaults === 1, "forgotten"); p.tkBar = 0; v.last = { slot: 0, at: s.time, src: "at" }; ok(!s.k.tkFault(v, 1) && p.tkBar === 0, "an enemy had a part in it: nothing"); v.last = { slot: -1, at: -1e9, src: "" };
    s.k.tkFault(v, 1); for (const i of [3, 5]) s.P(i).afk = true; ok(!s.k.tkBarred(p), "nobody else there: not barred"); end(s);
  },
  // not stuck: on the plain, on the ramp, in a crater it can leave, half way over the trench with a crew
  async free() {
    const s = await stand(4), v = s.tank("w1"); s.away(); for (const [x, y, yaw, n] of [[2000, 600, 0, "on the plain"], [-1000, 1400, 0, "on the ramp"], [48, -1600, 0, "across the narrow trench"], [-1800, -1500, 0, "in the crater"]]) { s.tp(v, x, y, yaw); s.sit(1, v, 0); s.run(2); s.tap(1); s.away(); s.run(12); ok(!v.open && !v.data.str.stuck && s.k.tkHurtBy(v, "rack", "side", 3) === 0, n + ": his own side cannot hurt it", [v.data.str.stuck, r1(s.k.TC.tilt(v.data.S))]); }
    s.sink(1, v); s.run(9); s.tap(1); s.away(); s.run(10, () => v.open); ok(v.open, "in the pit it can"); ok(!s.sit(3, v, 0) && !s.sit(3, v, 1) && v.open && s.k.tkHurtBy(v, "rack", "side", 1) > 0, "once given up nobody gets in: it cannot be kept from its end"); end(s);
  },
  // ways out of a hull that is stuck or leans: always one, never in a wall
  async exits() {
    const s = await stand(4), v = s.tank("w1"); let n = 0, out = 0, bad = 0; const where = []; s.away(); for (const [x, y, yaw] of [[-772, -1640, 0], [-772, -1640, 90], [-772, -1640, 45], [-840, -1640, 10], [-1000, -1640, 0], [-700, -1700, 200], [1896, -1600, 0], [1896, -1600, 90], [48, -1600, 90], [-1800, -1500, 30], [800, 1400, 0], [0, 1110, 5], [-1000, 1110, 0], [972, -1600, 90]]) {
      s.tp(v, x, y, yaw); s.sit(1, v, 0); s.sit(3, v, 1); s.run(3); if (v.state !== "live") { s.run(9); s.away(); continue; } for (const i of [1, 3]) { n++; s.tap(i); s.run(0.4); const w = s.pw(i).pos, off = s.P(i).seat; if (!off) out++; if (off || !s.freeAt(w.x, w.y, w.z + 1, 14) || w.z < ground(w.x, w.y) - 6) { bad++; where.push([x, y, yaw, i, off ? "in" : "out", r1(w.x), r1(w.y), r1(w.z)]); } } for (const i of [1, 3]) if (s.P(i).seat) s.D.vehLeave(s.P(i), s.pw(i), "deploy"); s.away(); }
    ok(out === n && !bad, "out of every one, on free ground", where); say(out + " of " + n + " exits"); end(s);
  },
  // a hull that comes down on men: the enemy dies, the friend is set beside it, nobody is left in it, and the tank is not held up
  async under() {
    const s = await stand(8), v = s.tank("w1"); s.away(); const put = () => { s.put(3, -780, -1650, -96); s.put(0, -760, -1620, -96); s.put(2, 860, 1400, 0); s.put(5, 880, 1385, 0); }; put(); s.tp(v, -1200, -1640, 0); s.sit(1, v, 0); let hp = 100; s.key(1, KEY.FORWARD | KEY.WALK, 6); s.run(6, () => { hp = Math.min(hp, s.pw(0).hp); return false; }); const S = v.data.S; ok(S.z < -20, "it went down", r1(S.z)); ok(hp <= 0, "the enemy under it is dead", hp); ok(s.pw(3).hp > 0 && !s.k.TC.within(S, s.pw(3).pos.x, s.pw(3).pos.y, s.pw(3).pos.z, 0), "the friend lives, beside it", [s.pw(3).hp, r1(s.pw(3).pos.x), r1(s.pw(3).pos.y), r1(s.pw(3).pos.z)]);
    s.tp(v, 550, 1400, 0); s.put(2, 900, 1400, 0); s.put(5, 905, 1360, 0); s.key(1, KEY.FORWARD, 3); s.run(3); ok(S.x > 850 && S.z < 40, "off the terrace onto two men", [r1(S.x), r1(S.z)]); ok(s.pw(2).hp <= 0, "the enemy", s.pw(2).hp); ok(s.pw(5).hp > 0 && !s.k.TC.within(S, s.pw(5).pos.x, s.pw(5).pos.y, s.pw(5).pos.z, 0), "the friend", [s.pw(5).hp, r1(s.pw(5).pos.x), r1(s.pw(5).pos.z)]); end(s);
  },
  // men on the floor of a trench it bridges stay there, unhurt; a wreck that comes down on men leaves none inside it
  async below() {
    const s = await stand(8), v = s.tank("w1"), S = v.data.S; s.away(); for (const slow of [0, KEY.WALK]) for (const dx of [24, 48, 72]) { s.tp(v, -420, -1600, 0); if (!s.P(1).seat) s.sit(1, v, 0); if (s.pw(0).hp <= 0) s.run(12); s.put(0, dx, -1600, -72); s.P(0).safe.until = -1; s.key(1, KEY.FORWARD | slow, 10); s.run(10, () => S.x > 330); ok(S.x > 330 && s.pw(0).hp === 100 && s.pw(0).pos.z < -60, "a man in the trench, " + dx + (slow ? " slow" : " fast"), [r1(S.x), s.pw(0).hp, r1(s.pw(0).pos.z)]); s.put(0, 2700, -500); }
    s.D.vehLeave(s.P(1), s.pw(1), "deploy"); s.away(); s.tp(v, 450, 1400, 0); s.sit(1, v, 0); s.put(2, 930, 1400, 0); s.put(3, 960, 1360, 0); s.put(4, 1000, 1430, 0); s.P(2).safe.until = s.P(4).safe.until = -1; s.key(1, KEY.FORWARD, 5); s.run(5, () => S.x > 790 && S.z < 126); s.k.vehKill(v, 0, "rocket"); s.run(4); const In = [2, 3, 4].filter((i) => { const p = s.pw(i).pos; return s.pw(i).hp > 0 && s.k.TC.within(S, p.x, p.y, p.z, 0); }); ok(S.z < 40 && !In.length, "the wreck is down, nobody stands in it", [r1(S.z), In]); ok(s.pw(3).hp > 0, "the friend lives", s.pw(3).hp); end(s);
  },
  // shot while it falls: the wreck comes down and lies on the ground
  async sinks() { const s = await stand(4), v = s.tank("w1"); s.away(); s.tp(v, 400, 1400, 0); s.sit(1, v, 0); s.key(1, KEY.FORWARD, 4); s.run(4, () => v.data.S.x > 830 && v.data.S.z < 125); const z = v.data.S.z; s.k.vehKill(v, 0, "rocket"); s.run(2.5); const w = s.world.get("cf_tank_w1_wreck"); ok(z > 20 && w.pos.z < 30 && Math.abs(w.pos.z - v.pose.pos.z) < 3, "from " + r1(z) + " to the ground", r1(w.pos.z)); ok(v.box0 && Math.hypot(v.box0.x - v.pose.pos.x, v.box0.y - v.pose.pos.y) < 90, "its box with it"); end(s); },
  // anybody drives anywhere for four minutes, with men about: no error, no number gone wild, nobody below the ground, every lost tank comes back
  async wild() {
    const s = await stand(16, { config: (C) => { C.TANK.HOG.FAULT = C.TANK.HOG.FAULT_MAX = -1000; C.TANK.HOG.LOST = 999; } }), T = s.k.tkAll.filter((v) => v.id.endsWith("1")); let q = 5, nan = 0, low = 0, rig = 0, n = 0, dt = 0; const rnd = () => (q = (q * 16807) % 2147483647) / 2147483647, k0 = s.st("tankKills");
    for (let t = 0; t < 240; t++) {
      for (const [j, v] of T.entries()) {
        const i = v.team === s.P(1).team ? 1 : 0; if (v.state === "ready" || (v.state === "live" && v.seats[0].slot < 0)) { if (s.pw(i).hp > 0 && !s.P(i).seat) { if (t % 9 === 0) { const X = [[-1200, -1640, 0], [500, 1400, -20], [1600, -1500, 5], [-2200, -1500, 0], [300, -1600, 180], [-300, 1250, -40]][Math.floor(rnd() * 6)]; if (!v.data.S.rig) { for (let o = 2; o < 16; o++) if (!s.P(o).seat && Math.hypot(s.pw(o).pos.x - X[0], s.pw(o).pos.y - X[1]) < 400) s.put(o, (o & 1 ? -1 : 1) * 2700, -500 + (o >> 1) * 40); s.tp(v, X[0], X[1] + j * 160, X[2]); } } s.sit(i, v, 0); } }
        if (t % 2 === 0) s.key(i, (rnd() < 0.75 ? KEY.FORWARD : KEY.BACK) | (rnd() < 0.3 ? KEY.LEFT : rnd() < 0.4 ? KEY.RIGHT : 0) | (rnd() < 0.2 ? KEY.WALK : 0), 2);
      }
      if (t % 5 === 0) for (let i = 2; i < 16; i++) if (s.pw(i).hp > 0 && s.P(i).deployed && !s.P(i).seat) { const v = T[i % 2], x = v.pose.pos.x + (rnd() - 0.5) * 500, y = v.pose.pos.y + (rnd() - 0.5) * 500; if (Math.abs(x) < 2900 && Math.abs(y) < 1900 && s.freeAt(x, y, ground(x, y) + 1, 14) && !T.some((t) => Math.hypot(t.pose.pos.x - x, t.pose.pos.y - y) < 190) && !s.ctls.some((c, o) => o !== i && c && Math.abs(c.pawn.pos.x - x) < 50 && Math.abs(c.pawn.pos.y - y) < 50)) s.put(i, x, y, ground(x, y)); }
      s.run(1); for (const v of T) { const S = v.data.S; n++; if (![S.x, S.y, S.z, S.pitch, S.roll, S.yaw, S.v].every(Number.isFinite)) nan++; if (S.rig) rig++; if (v.state === "live" && S.z < Math.min(ground(S.x, S.y), 0) - 60 && s.k.TC.tilt(S) < 60) low++; }
    }
    ok(!nan && !low, "numbers in bounds", [nan, low]); say("off its tracks " + Math.round(100 * rig / n) + " % of the time, " + (s.st("tankKills") - k0) + " tanks lost, turned over " + s.st("tankOver") + ", stuck " + s.st("tankStuck") + ", went up alone " + s.st("tankBoom") + ", men run over " + s.st("runOver")); ok(rig > 20, "it did fall about", rig); end(s);
  },
  // the same keys, the same way, to the last bit; and nothing depends on another tank being asked in between
  same() { const K = C0(), f = (S, t) => ({ fwd: t % 5 < 4 ? 1 : -1, turn: Math.sin(t * 1.3) > 0.4 ? 0.6 : 0 }), run = (mix) => { const a = [], o = K.TC.make(K.TC.SPEC(K.CONFIG.TANK), { x: 1700, y: -1600, z: 0, yaw: 0 }), e = { clear: K.grClear, surf: K.grSurf, boxes: [] }; go(K, { x: -1200, y: -1600, yaw: 3 }, f, 30, { each: (S, k) => { if (mix) K.TC.step(o, F, DT, e, K.grHeight, K.grFlat, K.grRough); if (k % 16 === 0) a.push(S.x, S.y, S.z, S.yaw, S.pitch, S.roll, S.v); } }); return a.join(); }; const a = run(false); ok(a === run(false), "twice the same"); ok(a === run(true), "also with another tank between"); },
  // even ground: solve() and fit() and nothing else, the same bits as those two alone
  flat() {
    const K = C0(), P = K.TC.SPEC(K.CONFIG.TANK), env = { clear: K.grClear, surf: K.grSurf, boxes: [] }, a = K.TC.make(P, { x: -2300, y: 500, z: 0, yaw: 0 }), b = K.TC.make(P, { x: -2300, y: 500, z: 0, yaw: 0 }); let same = true, rig = 0; const w = [];
    for (let k = 0; k < 64 * 60; k++) { const t = k * DT, i = { fwd: t % 9 < 6 ? 1 : t % 9 < 7 ? 0 : -1, turn: Math.sin(t * 0.7) > 0.3 ? 1 : Math.sin(t * 0.4) < -0.8 ? -1 : 0, slow: t % 20 > 17 }; K.TC.step(a, i, DT, env, K.grHeight, K.grFlat, K.grRough); K.TC.solve(b, i, DT, env); if (!b.settled) K.TC.fit(b, DT, K.grHeight, K.grFlat); if (a.rig) rig++; if (a.x !== b.x || a.y !== b.y || a.z !== b.z || a.yaw !== b.yaw || a.v !== b.v || a.pitch !== b.pitch) same = false; if (k % 640 === 0) w.push(r1(a.x)); if (K.grRough(a.x, a.y)) break; }
    ok(same && !rig, "the same to the last bit", w); const L = JSON.parse(fs.readFileSync(path.join(ROOT, "test", "data_tank_flat.json"), "utf8")); let d = 0; const K0 = loadCore(), S = K0.TC.make(K0.TC.SPEC(K0.CONFIG.TANK), L.at), e = { clear: K0.grClear, surf: K0.grSurf, boxes: [] };
    for (let k = 0, n = 0; k < L.secs * 64; k++) { const t = k * DT; K0.TC.step(S, { fwd: t % 9 < 6 ? 1 : t % 9 < 7 ? 0 : -1, turn: Math.sin(t * 0.7) > 0.3 ? 1 : Math.sin(t * 0.4) < -0.8 ? -1 : 0, slow: t % 20 > 17 }, DT, e, K0.grHeight, K0.grFlat, K0.grRough); if (k % 32 === 0) { const q = L.way[n++]; d = Math.max(d, Math.abs(S.x - q[0]), Math.abs(S.y - q[1]), Math.abs(S.z - q[2]), Math.abs(S.v - q[4])); } }
    ok(d < 0.002, "and as on 24 Dec before there were holes (test/data_tank_flat.json), in the streets of the small map", d);
  },
  // one tick of one tank, plain and as a stiff body. Under --jitless: what CS2 has
  cost() {
    const K = C0(), jit = !process.execArgv.includes("--jitless"), P = K.TC.SPEC(K.CONFIG.TANK), env = { clear: K.grClear, surf: K.grSurf, boxes: [] }, time = (at, inp, warm) => { const S = K.TC.make(P, { z: K.grHeight(at.x, at.y), ...at }); for (let k = 0; k < warm * 64; k++) K.TC.step(S, inp, DT, env, K.grHeight, K.grFlat, K.grRough); let best = 1e9; for (let r = 0; r < 40; r++) { const t = performance.now(); for (let k = 0; k < 50; k++) K.TC.step(S, inp, DT, env, K.grHeight, K.grFlat, K.grRough); best = Math.min(best, (performance.now() - t) / 50); } return [best, S.rig, S.settled]; };
    const a = time({ x: -2300, y: 500, yaw: 0 }, { fwd: 0.2, turn: 1 }, 1), b = time({ x: -1200, y: -1640, yaw: 0 }, SLOW, 8), c = time({ x: -772, y: -1640, yaw: 0 }, N, 8); say((jit ? "with JIT" : "jitless") + ": plain " + a[0].toFixed(4) + " ms, in the pit with the keys down " + b[0].toFixed(4) + " ms, at rest in it " + c[0].toFixed(4) + " ms"); ok(b[1] && c[1] && c[2], "the two in the pit are stiff bodies, the last one at rest", [b, c]); ok(b[0] < (jit ? 0.2 : 0.8), "ms", b[0]);
  },
  // the real map's grids (grids=..., its layout.json beside it: without that only the walls are looked at): the rim, the enemy's base, the drops
  real() {
    if (!GR) { say("no grids= given: left out"); return; } const g = JSON.parse(fs.readFileSync(GR, "utf8")), lf = path.join(path.dirname(GR), "layout.json"), L = { ...world(), ...(fs.existsSync(lf) ? JSON.parse(fs.readFileSync(lf, "utf8")) : {}), grid: g }, K = loadCore(L), H = g.height; let q = 11; const rnd = () => (q = (q * 16807) % 2147483647) / 2147483647, res = { drives: 0, rig: 0, stuck: 0, over: 0, out: 0, deep: 1e9, jump: 0 }, poly = fs.existsSync(lf) && L.map && L.map.poly, inP = (x, y) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [a, b] = poly[i], [d, e] = poly[j]; if (b > y !== e > y && x < (d - a) * (y - b) / (e - b) + a) c = !c; } return c; };
    const at = []; for (let i = 0; i < 40000 && at.length < 220; i++) { const x = H.x0 + rnd() * (H.nx - 1) * 64, y = H.y0 + rnd() * (H.ny - 1) * 64; if (K.grClear(x, y) > 155 && (at.length % 2 ? K.grRough(x, y) : K.grClear(x, y) < 190)) at.push([x, y]); }
    for (const [x, y] of at) { const m = go(K, { x, y, yaw: rnd() * 360 }, { fwd: 1, turn: rnd() < 0.6 ? 0 : (rnd() - 0.5) * 0.5 }, 12, { each: (S) => { if (poly && !inP(S.x, S.y)) res.out++; if (K.TC.tilt(S) > 100) { res.over++; return false; } } }); res.drives++; if (m.rig) res.rig++; res.deep = Math.min(res.deep, m.clear); res.jump = Math.max(res.jump, m.jump); }
    // the whole rim, every 120 u, three ways each; then the ring round the enemy's base from all sides
    const see = (S) => { if (poly && !inP(S.x, S.y)) res.out++; return K.TC.tilt(S) < 100; }; let rim = 0, near = 1e9, ring = 0, gap = 1e9; if (poly) for (let i = 0; i < poly.length; i++) {
      const [ax, ay] = poly[i], [bx, by] = poly[(i + 1) % poly.length], l = Math.hypot(bx - ax, by - ay), ux = (bx - ax) / l, uy = (by - ay) / l; let nx = -uy, ny = ux; if (!inP(ax + ux * l / 2 + nx * 20, ay + uy * l / 2 + ny * 20)) { nx = -nx; ny = -ny; }
      for (let d = 60; d < l; d += 120) for (const w of [-35, 0, 35]) for (let o = 220; o < 900; o += 60) { const x = ax + ux * d + nx * o, y = ay + uy * d + ny * o; if (!(K.grClear(x, y) > 153)) continue; rim++; go(K, { x, y, yaw: Math.atan2(-ny, -nx) / D2R + w }, { fwd: 1, turn: 0 }, 5, { each: (S) => { const q = (S.x - ax) * nx + (S.y - ay) * ny, t = (S.x - ax) * ux + (S.y - ay) * uy; if (t > 0 && t < l) near = Math.min(near, q); return see(S); } }); break; }
    }
    if (poly && L.bases && L.bases.w && L.bases.w.sanct) { const c = L.bases.w.sanct, b = { id: "home", x: c.pos[0], y: c.pos[1], r: c.r }; for (let a = 0; a < 360; a += 4) for (let o = c.r + 200; o < c.r + 1500; o += 80) { const x = b.x + Math.cos(a * D2R) * o, y = b.y + Math.sin(a * D2R) * o; if (!(K.grClear(x, y) > 153)) continue; ring++; go(K, { x, y, yaw: a + 180 }, F, 6, { env: { clear: K.grClear, surf: K.grSurf, boxes: [b] }, each: (S) => { gap = Math.min(gap, Math.hypot(S.x - b.x, S.y - b.y) - c.r); return see(S); } }); break; } }
    say(rim + " drives at the rim, nearest " + r1(near) + " u; " + ring + " at the ring of the enemy's base, nearest " + r1(gap) + " u"); if (poly) ok(rim > 300 && near > 60, "the rim holds all round", [rim, r1(near)]); if (ring) ok(gap > 60, "the ring holds", r1(gap));
    say("real grids: " + JSON.stringify(res, (k, v) => (typeof v === "number" ? r1(v) : v))); ok(!res.out, "no hull's middle leaves the play area", res.out); ok(res.deep > 40, "nor comes into a wall", r1(res.deep)); ok(res.jump < 14, "no jump", r1(res.jump));
  },
};
for (const [n, f] of Object.entries(T)) { if (want.length ? !want.includes(n) : n === "cost" && !process.execArgv.includes("--jitless") && false) continue; cur = n; const a = checks, b = failed.length, t = performance.now(); try { await f(); } catch (e) { ok(false, "threw", String((e && e.stack) || e).slice(0, 600)); } console.log((failed.length > b ? "FAIL " : "ok   ") + n + ": " + (checks - a) + " checks, " + r1((performance.now() - t) / 1000) + " s"); }
console.log("\n" + (checks - failed.length) + " of " + checks + " checks"); process.exit(failed.length ? 1 : 0);
