// Tests of the weapons part (42_blast, 43_proj, 45_launcher, 46_missile, 47_engineer, 50_mounted) against test/engine.mjs with a fake tank and a
// fake gunship built from the plan's signatures. "Simulated", never "works in game".
//   node test/test_weapons.mjs [<scenario>...] [echo]            node --jitless test/test_weapons.mjs time
// AI-generated (Claude) for skink52.
import fs from "node:fs";
import path from "node:path";
import { makeSim, ledger, KEY, ROOT } from "./engine.mjs";
import { STUBS } from "../tools/build_script.mjs";
const argv = process.argv.slice(2), echo = argv.includes("echo"), want = argv.filter((a) => a !== "echo"), T = 2, CT = 3;
let checks = 0, cur = ""; const failed = [];
const ok = (c, name, more) => { checks++; if (!c) { const t = cur + ": " + name + (more !== undefined ? " (" + JSON.stringify(more) + ")" : ""); failed.push(t); console.log("  FAIL " + t); } return !!c; };
const near = (a, b, e) => Math.abs(a - b) <= e;

const TANK = STUBS["33_tank.js"].replace(/function tk(Repair|Disable|HurtBy)\([^)]*\) \{[^}]*\}/g, "") + `
function tkOwnGunDrop() { return false; }
function tkRepair(v, amount) { if (!vehAlive(v) || v.hp >= v.hpMax) return false; v.hp = Math.min(v.hpMax, v.hp + amount); return true; }
function tkDisable(v, secs, why) { v.disabled = TNOW + secs; bump("fkDisable"); }
function tkHurtBy(v, weapon, face, by) { const D = CONFIG.TANK.DMG[weapon], n = typeof D === "number" ? D : D[face]; if (!(n > 0)) throw new Error("no damage for " + weapon + " " + face); stats.lastHurt = weapon + ":" + face; return vehDamage(v, n, by, weapon); }
vehKind({ kind: "tank", count: 1, reach: 260, pay: { event: "tank", assist: "tankassist" },
  make(team, n) { const a = LAYOUT.tanks.find((t) => t.id === sideOf(team) + n), v = vehNew("tank", a.id, team, 1000, [{ key: "driver", exposed: false, cam: null, body: (q) => ({ pos: q.pose.pos, ang: q.pose.ang }) }]);
    v.home0 = a; v.ent.hull = ent("cf_tank_" + a.id + "_hull"); hitIgnore.push({ ent: v.ent.hull, v }); v.state = "none"; tkAll.push(v);
    prAdd({ id: "t" + a.id, kind: "tank", pos: arr3(a.at), r: 170, prio: 80, solid: 170, z: 120, can: (p) => vehAlive(v) && v.team === p.team ? "TANK" : "", use: (p, w) => { vehEnter(p, w, v, 0); } }); return v; },
  canEnter: () => "", home(v) { return { pos: arr3(v.home0.at), ang: { pitch: 0, yaw: v.home0.yaw, roll: 0 } }; },
  boxes: (v) => v.state === "wreck" ? [] : [{ key: "hull", o: vadd(v.pose.pos, v3(0, 0, 1), 31), B: v.pose.B, h: [150, 73, 31] }, { key: "turret", o: vadd(v.pose.pos, v3(0, 0, 1), 83), B: v.pose.B, h: [75, 60, 21] }],
  exits: (v) => [[0, 100], [0, -100], [-185, 0], [185, 0]].map(([x, y]) => vadd(vadd(v.pose.pos, v.pose.B.f, x), v.pose.B.l, y)) });
function fkPut(v, pos, yaw, vel) { v.state = "ready"; v.pose = { pos, ang: { pitch: 0, yaw, roll: 0 }, B: angleBasis({ pitch: 0, yaw, roll: 0 }) }; v.boxAt = -1; v.vel = vel || v3(0, 0, 0); prMove("t" + v.id, pos); }
mod({ name: "tank", order: 6, drive(dt) { for (const v of tkAll) { if (v.state === "none") vehRespawn(v); v.pose.pos = vadd(v.pose.pos, v.vel, dt); } }, apply() { for (const v of tkAll) if (vehAlive(v) && vehCrew(v)) vehBody(v); }, reset() { tkAll.length = 0; } });
`;
const AIR = `/** @type {any} */
let gsNow = null, fkFlare = null, fkOff = 0;
function gsPose(t) { const O = LAYOUT.orbit, w = 2 * Math.PI / O.lap, a = t * w + fkOff, ang = { pitch: 0, yaw: wrap180(a * R2D + 90), roll: -14 }; return { pos: v3(Math.cos(a) * O.r, Math.sin(a) * O.r, O.h), vel: v3(-Math.sin(a) * O.r * w, Math.cos(a) * O.r * w, 0), ang, B: angleBasis(ang) }; }
function gsSortie(p) { return "NO"; }
const GS_GUNS = ["g25", "g40", "g105"];
function gsWhy(p) { return "NO"; }
function gsNever(t) { return false; }
function gsCancel(p) { return false; }
function gsHit(p0, p1, t0, t1) {
  if (!gsNow) return null;
  const q = (P, p) => { const l = toLocal(P.pos, P.B, p); return v3(l[0], l[1], l[2]); }, a = q(gsPose(t0), p0), b = q(gsPose(t1), p1), I = { o: v3(0, 0, 0), B: { f: v3(1, 0, 0), l: v3(0, 1, 0), u: v3(0, 0, 1) } }; let best = null;
  for (const [key, h] of [["body", [340, 48, 48]], ["wing", [60, 478, 14]]]) { const r = vehSegBox(a, b, { ...I, h }, 0); if (r && (!best || r.t < best.t)) best = { t: r.t, key }; }
  return best;
}
function gsDamage(amount, by, src) { if (!gsNow) return; gsNow.hp -= amount; stats["gs_" + src] = (stats["gs_" + src] || 0) + 1; if (gsNow.hp <= 0) gsNow = null; }
function gsFlares() { return fkFlare && TNOW < fkFlare.until ? fkFlare : null; }
function gsPhase() { return { state: gsNow ? "orbit" : "none", left: 0, team: gsNow ? gsNow.team : 0 }; }
function fkAir(team, hp, off) { gsNow = team ? { team, hp, by: -1 } : null; fkOff = off || 0; fkFlare = null; }
function fkDrop() { const g = gsPose(TNOW); fkFlare = { active: true, until: TNOW + 3, pos: vadd(g.pos, v3(0, 0, -1), 260) }; }
mod({ name: "gunship", order: 7, reset() { gsNow = null; } });`;
const OPEN = "\nglobalThis.__w = { get laRacks() { return laRacks; }, get laPicks() { return laPicks; }, get laDue() { return laDue; }, get mines() { return mines; }, get laMains() { return laMains; }, laClass, laGive, laDrop, laFireFor, laBot, laMainOf, msLock, msThreat, blast, enMine, enStock, enTake, stkAdd, stkTake, fkPut, fkAir, fkDrop, gsPose, gsHit, dirOf, angOf: (d) => angOf(vnorm(d)), vsub, vadd, vnorm, vlen, v3, aaLead, get now() { return TNOW; }, get air() { return gsNow; } };\n";
const SRC = fs.readFileSync(path.join(ROOT, "src", "47_engineer.js"), "utf8");
async function stand(n, o = {}) {
  const s = await makeSim({ still: true, seed: o.seed || 3, echo, ...o, fake: o.real ? { "33_tank.js": TANK, "47_engineer.js": SRC + OPEN.replace("fkAir, fkDrop,", "gsCall, gsDropFlares, get GS() { return GS; }, gsMissileOk,") } : { "33_tank.js": TANK, "40_gunship.js": AIR, "47_engineer.js": SRC + OPEN }, config: (C) => { C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.END = 2; C.PHASE.ROUND = 9999; C.AFK.TIME = 9999; C.LAUNCHER.BOT.ON = !!o.bots; if (o.config) o.config(C); } });
  s.w = globalThis.__w; s.start(); s.fill(n, o.humans); s.run(7); s.bare = () => { for (const p of s.D.players.values()) p.safe.until = -1; }; s.bare(); s.run(0.1);
  s.pw = (i) => s.ctls[i].pawn; s.P = (i) => s.D.P(i); s.has = (i) => s.pw(i).weapons.map((q) => q.n.slice(7)); s.tank = (id) => s.D.vehs.find((v) => v.id === id);
  s.give = (i, kind, cls, n2) => s.w.laGive(s.P(i), s.pw(i), kind, cls || "rack", n2 || 1); s.look = (i, a) => { s.pw(i).eye = { roll: 0, ...a }; };
  s.press = (i, k) => { s.key(i, k, 0.06); s.run(0.12); };
  // MOUSE1 as CS2 does it: the key, and the shot event when the gun has a round
  s.shot = (i) => { const w = s.pw(i).active; if (w && w.clip > 0) { w.clip--; s.hooks.OnGunFire({ weapon: w }); } s.key(i, KEY.ATTACK, 0.06); s.run(0.12); };
  // G as CS2 does it: the gun leaves his inventory, then the event
  s.drop = (i, n2) => { const P = s.pw(i), w = P.weapons.find((q) => q.n === n2) || P.active; if (!w) return null; P.weapons = P.weapons.filter((q) => q !== w); if (P.active === w) P.active = P.weapons[0] || null; let gone = false; s.hooks.OnWeaponDrop({ weapon: { GetClassName: () => w.n, Remove: () => { gone = true; }, IsValid: () => !gone }, dropper: P }); return { w, gone: () => gone }; };
  s.die = (i, by) => { const A = by === undefined || s.pw(by).hp <= 0 ? undefined : s.pw(by); return s.pw(i).TakeDamage({ damage: 999, damageTypes: 2, attacker: A, inflictor: A, weapon: A && A.weapons[0] }); };
  s.back = (i) => { s.run(30, () => s.P(i).deployed && s.pw(i).hp > 0); s.run(1.5); s.bare(); };
  s.main = (i) => s.pw(i).weapons.filter((q) => s.w.laMains.includes(q.n)); s.tubeOf = (i) => s.pw(i).weapons.filter((q) => s.w.laClass[q.n]);
  s.rk = (id) => s.w.laRacks.find((q) => q.id === id); s.st = (k) => s.D.stats[k] || 0;
  return s;
}
const end = (s) => { const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 5)); };

const S = {
  // which plate, how much, for every direction. A flat shot that clips the roof is no roof hit
  async faces() {
    const s = await stand(4), D = s.D, W = s.w, v = s.tank("w1"), dmg = D.CONFIG.TANK.DMG, C = W.v3(0, 0, 12), n = { front: 0, side: 0, rear: 0 }; let wrong = 0;
    for (let i = 0; i < 4; i++) s.put(i, -600, -250 + i * 40);
    const fire = (from, to, cls) => { v.hp = 1000; v.state = "ready"; D.stats.lastHurt = ""; const p = D.pjFire({ kind: "rocket", pos: from, dir: W.vnorm(W.vsub(to, from)), by: 0, team: T, tag: cls }); s.run(1.2, () => !D.PJ.list.includes(p)); return [D.stats.lastHurt, 1000 - v.hp]; };
    for (const cls of ["rack", "class"]) for (const yaw of [0, 37, 90, -145]) for (let a = 0; a < 360; a += 15) {
      W.fkPut(v, C, yaw); const r = (yaw + a) * Math.PI / 180, q = fire(W.v3(Math.cos(r) * 340, Math.sin(r) * 340, 60), W.v3(0, 0, 45), cls);
      const x = Math.abs(Math.cos(a * Math.PI / 180)) / 150, y = Math.abs(Math.sin(a * Math.PI / 180)) / 73, f = x > y ? (Math.cos(a * Math.PI / 180) > 0 ? "front" : "rear") : "side";      // the plate a straight line meets first
      n[f]++; if (q[0] !== cls + ":" + f || !near(q[1], dmg[cls][f], 0.01)) { if (!wrong++) console.log("   ", cls, yaw, a, f, q, dmg[cls][f]); }
    }
    ok(!wrong && n.front && n.side && n.rear, "192 level shots meet the right plate with the table's damage", { wrong, n });
    W.fkPut(v, C, 0); let q = fire(W.v3(110, 0, 500), W.v3(110, 0, 70), "rack"); ok(q[0] === "rack:top" && near(q[1], dmg.rack.top, 0.01), "straight from above", q);
    q = fire(W.v3(420, 0, 180), W.v3(120, 0, 74), "rack"); ok(q[0] === "rack:front", "20 deg down on the bow deck is a front hit", q);
    q = fire(W.v3(-420, 0, 180), W.v3(-120, 0, 74), "rack"); ok(q[0] === "rack:rear", "and on the engine deck a rear hit", q);
    q = fire(W.v3(-100, 420, 180), W.v3(-100, 60, 74), "rack"); ok(q[0] === "rack:side", "and from the side a side hit", q);
    const need = Object.fromEntries(["front", "side", "rear"].map((f) => [f, Math.ceil(1000 / dmg.rack[f])])); ok(need.front === 5 && need.side === 3 && need.rear === 2, "rockets to kill: 5, 3, 2", need);
    v.hp = 1000; D.pjFire({ kind: "rocket", pos: W.v3(400, 0, 50), dir: W.v3(-1, 0, 0), by: 1, team: CT, tag: "rack" }); s.run(0.5); ok(v.hp === 1000, "a friend's rocket does nothing", v.hp); end(s);
  },
  // nothing is skipped at full speed: men, a tank that drives across; props go home; the cap holds
  async flight() {
    const s = await stand(6), D = s.D, W = s.w, v = s.tank("w1"); W.fkPut(v, W.v3(-2000, 900, 0), 0); let hit = 0; for (const i of [0, 2, 3, 4, 5]) s.put(i, -600, -250 + i * 40);
    for (let k = 0; k < 40; k++) { const y = -150 + (k % 9) * 30; s.put(1, -200, y); s.pw(1).hp = 1000; s.run(0.04); const p = D.pjFire({ kind: "rocket", pos: W.v3(100 + k * 7.3, y + (k % 3 - 1) * 10, 60), dir: W.v3(-1, 0, 0), by: 0, team: T }); s.run(1, () => !D.PJ.list.includes(p)); if (s.pw(1).hp <= 1000 - D.CONFIG.LAUNCHER.AT.DIRECT) hit++; }
    s.pw(1).hp = 100; ok(hit === 40, "40 of 40 rockets at a man hit him", hit);
    let hits = 0; for (let k = 0; k < 20; k++) { v.hp = 1000; W.fkPut(v, W.v3(-300, -300, 12), 90, W.v3(0, 400, 0)); const from = W.v3(500, -100, 60), t = 727 / 2200, p = D.pjFire({ kind: "rocket", pos: from, dir: W.vnorm(W.vsub(W.v3(-227, -300 + 400 * t, 55), from)), by: 0, team: T }); s.run(1, () => !D.PJ.list.includes(p)); if (v.hp < 1000) hits++; }
    v.vel = W.v3(0, 0, 0); ok(hits === 20 && s.st("rk_side") === 20, "20 of 20 at a tank crossing at 400 u/s, all in the side", [hits, s.st("rk_side")]);
    s.run(0.5); const parked = [...s.world.values()].filter((e) => /^cf_rocket_\d+$/.test(e.name) && e.pos.z < -3000).length; ok(parked === D.CONFIG.POOL.ROCKET, "every rocket prop is back in its park", parked);
    for (let k = 0; k < 15; k++) D.pjFire({ kind: "rocket", pos: W.v3(0, -600 + k * 30, 800), dir: W.v3(0, 0, 1), by: 0, team: T }); ok(D.PJ.list.length === D.PJ.cap.rocket, "never more than the cap", D.PJ.list.length); s.run(2.4); ok(D.PJ.list.length === 0, "and they end by themselves"); end(s);
  },
  async blast() {
    const s = await stand(24), D = s.D, W = s.w, at = W.v3(100, 0, 12), hp = (i) => s.pw(i).hp; for (let i = 0; i < 24; i++) s.put(i, -700 + i * 20, -200); s.run(0.1);
    const B = (o) => W.blast({ pos: at, r0: 40, r1: 200, dmg: 90, edge: 10, by: 0, team: T, src: "rocket", ...o });
    s.put(1, 130, 0); s.put(3, 220, 0); s.put(5, 320, 0); s.put(2, 100, 30); s.put(0, 100, -30); s.run(0.1); const h = B(); s.run(0.1);
    ok(near(hp(1), 10, 1), "full damage inside r0", hp(1)); ok(near(hp(3), 50, 1.5), "half way out, half way down", hp(3)); ok(hp(5) === 100, "nothing outside r1"); ok(hp(2) === 100 && hp(0) === 100, "never the own side, never himself"); ok(h.length === 2, "says whom it hit", h);
    s.pw(1).hp = 100; s.put(1, 400, 380); s.put(3, 700, 0); s.run(0.1); B({ pos: W.v3(400, 280, 12), r0: 120, r1: 200, dmg: 90, edge: 90 }); s.run(0.1); ok(near(hp(1), 100 - 90 * 0.4, 1.5), "behind a wall 40 %", hp(1));
    s.pw(1).hp = 100; D.P(1).safe.until = 1e9; s.put(1, 130, 0); s.run(0.1); B(); s.run(0.1); ok(hp(1) === 100, "a man under deploy cover is safe", hp(1)); D.P(1).safe.until = -1;
    const L = s.L.bases.w.sanct.pos; s.put(1, L[0], L[1]); s.run(0.1); B({ pos: W.v3(L[0] + 20, L[1], 0) }); s.run(0.1); ok(hp(1) === 100, "and so is one in his sanctuary");
    for (let i = 1; i < 24; i += 2) { s.pw(i).hp = 100; s.put(i, 100 + Math.cos(i) * 120, Math.sin(i) * 120); } for (let i = 0; i < 24; i += 2) s.put(i, -600, -300 + i * 20); s.run(0.1); s.zero(); for (let k = 0; k < 3; k++) B({ dmg: 20, edge: 20 }); s.run(0.2);
    const men = s.men().filter((c) => c.team === CT).map((c) => c.pawn.hp); ok(men.length === 12 && men.every((x) => near(x, 40, 1)), "three blasts on 12 men: each man each time", men); const tr = s.perTick.slice(1).map((x) => x[1]); ok(Math.max(...tr) <= 14, "at most 12 lines of sight a tick", tr);      // the blasts are set off between two ticks: the first count holds both
    const v = s.tank("w1"), G = { pos: W.v3(-100, 0, 40), r0: 60, r1: 100, dmg: 1, edge: 1, src: "shell", vehicle: { tank: "g105near", r: 80 } }; W.fkPut(v, W.v3(-300, 0, 12), 0); v.hp = 1000; W.blast({ ...G, by: 0, team: T }); ok(near(v.hp, 800, 0.1) && D.stats.lastHurt === "g105near:front", "a tank near a blast, by the plate that faces it", [v.hp, D.stats.lastHurt]);
    W.blast({ ...G, by: 1, team: CT }); ok(near(v.hp, 800, 0.1), "not by its own side"); end(s);
  },
  // the whole life of a tube from the rack, under every trigger setting
  async rack() {
    for (const trig of ["both", "gunfire", "poll"]) {
      const s = await stand(6, { config: (C) => { C.LAB.LAUNCHER.TRIGGER = trig; } }), R = s.rk("rw1"), A = s.pw(1), g = s.main(1)[0], cls = g.n; g.clip = 17; g.reserve = 44;
      s.put(1, -2280, 330); s.look(1, { pitch: 0, yaw: 180 }); s.run(0.3); ok(s.P(1).ptText === "ROCKET", trig + ": prompt", s.P(1).ptText); s.press(1, KEY.USE);
      ok(s.has(1).includes("ump45") && !s.main(1).length && A.active.n === "weapon_ump45" && R.tubes === 2 && s.has(1).includes("knife"), trig + ": the tube takes the rifle's place", [s.has(1), R.tubes]);
      ok(A.active.reserve === 0 && A.active.clip === (trig === "poll" ? 0 : 1), trig + ": one round, no reserve", [A.active.clip, A.active.reserve]);
      s.press(1, KEY.USE); ok(R.tubes === 2, trig + ": no second tube"); s.run(0.5); s.look(1, { pitch: -3, yaw: 0 }); s.shot(1); s.run(0.4);
      ok(s.st("rockets") === 1, trig + ": one shot, one rocket", s.st("rockets")); ok(s.has(1).includes("ump45"), trig + ": still in his hands"); s.run(0.7);
      const b = s.main(1); ok(b.length === 1 && b[0].n === cls && b[0].clip === 17 && b[0].reserve === 44 && !s.tubeOf(1).length && A.active === b[0], trig + ": his rifle is back with its rounds", [s.has(1), b[0] && b[0].clip, b[0] && b[0].reserve]);
      s.shot(1); ok(s.st("rockets") === 1, trig + ": the rifle fires no rocket"); s.run(13.5); ok(R.tubes === 3, trig + ": the rack is full after 15 s", R.tubes); end(s);
    }
    const s = await stand(6), D = s.D; s.put(0, -2280, 330); s.put(1, 0, 300); s.run(0.3); ok(s.P(0).ptText === "", "none for the enemy", s.P(0).ptText);
    const F = s.rk("rw3"), f = D.flags.find((q) => q.id === "a"); s.put(3, -1370, 1300); s.run(0.3); ok(s.P(3).ptText === "", "none at a flag nobody owns", s.P(3).ptText); f.owner = CT; s.run(0.3); ok(s.P(3).ptText === "ROCKET", "one for the owner", s.P(3).ptText);
    F.tubes = 0; F.nextAt = 1e9; s.run(0.3); ok(s.P(3).ptText === "EMPTY", "empty is said", s.P(3).ptText); s.press(3, KEY.USE); ok(!s.P(3).held, "and gives nothing");
    s.put(5, 0, 300); s.give(5, "at"); const nova = s.pw(5).active, h0 = s.pw(0).hp; s.put(0, 200, 300); s.run(0.1); s.pw(0).TakeDamage({ damage: 80, damageTypes: 2, attacker: s.pw(5), inflictor: s.pw(5), weapon: nova }); ok(s.pw(0).hp === h0, "the stock gun's pellets do nothing", s.pw(0).hp); end(s);
  },
  async trigger() {
    const s = await stand(8), D = s.D, W = s.w; for (let i = 0; i < 8; i++) s.put(i, -600 + i * 40, -250);
    s.put(1, 400, 285); s.look(1, { pitch: 40, yaw: 90 }); s.give(1, "at"); s.run(0.7); const w = s.tubeOf(1)[0]; s.shot(1); ok(s.st("rockets") === 0 && s.st("no_nose") === 1, "a wall at the nose: no rocket", [s.st("rockets"), s.st("no_nose")]); ok(w.clip === 1 && s.P(1).held.rounds === 1, "and the round is still there", w.clip);
    s.put(1, 0, 200); s.look(1, { pitch: -5, yaw: 0 }); s.run(0.3); s.shot(1); ok(s.st("rockets") === 1, "moved away it fires", s.st("rockets")); s.run(1.5); ok(s.main(1).length === 1, "rifle back");
    // CS2 may put the empty gun away by itself
    s.give(1, "aa"); s.run(0.7); s.key(1, KEY.ATTACK, 0.06); s.run(0.06); s.pw(1).active = s.pw(1).weapons.find((q) => q.n === "weapon_knife"); s.run(0.3); ok(s.st("tubeUp") === 1 && s.pw(1).active.n === "weapon_xm1014", "put away by CS2 at the trigger: taken up again", s.pw(1).active.n);
    s.pw(1).active = s.pw(1).weapons.find((q) => q.n === "weapon_knife"); s.run(0.2); s.shot(1); s.run(0.3); ok(s.st("tubeUp") === 1 && s.pw(1).active.n === "weapon_knife" && s.st("missiles") === 0, "a knife he took himself stays in his hand and fires nothing"); W.laDrop(s.P(1), s.pw(1), "key"); s.run(0.4);
    s.put(3, 0, 0); s.put(0, -80, 0); s.look(3, { pitch: -3, yaw: 0 }); s.give(3, "at"); s.run(0.7); s.shot(3); ok(s.pw(0).hp === 100, "back-blast is off for the first playtest", s.pw(0).hp); s.run(1.5);
    D.CONFIG.LAUNCHER.BACKBLAST.ON = true; s.put(5, -80, 20); s.give(3, "at"); s.run(0.7); s.shot(3); ok(near(s.pw(0).hp, 60, 1) && s.pw(5).hp === 100, "on: 40 behind the tube, team mates spared", [s.pw(0).hp, s.pw(5).hp]); s.run(1.5);
    s.put(3, -400, 270); s.put(0, 600, 0); s.pw(3).hp = 100; s.give(3, "at"); s.run(0.7); s.look(3, { pitch: -40, yaw: -90 }); s.shot(3); ok(near(s.pw(3).hp, 75, 1), "a wall behind him costs him 25", s.pw(3).hp); end(s);
  },
  // tubes and rifles: nothing doubled, nothing lost
  async exploits() {
    const s = await stand(12), D = s.D, W = s.w, C = D.CONFIG; for (let i = 0; i < 12; i++) s.put(i, -500 + i * 80, -150);
    const one = (i, what) => ok(s.main(i).length === 1 && s.tubeOf(i).length === 0, what, s.has(i));
    s.main(1)[0].clip = 9; s.give(1, "at"); s.run(0.3); const d = s.drop(1, "weapon_ump45"); s.run(0.4); ok(d.gone(), "G on a tube: the stock gun is removed"); one(1, "his rifle is back"); ok(s.main(1)[0].clip === 9, "with its rounds"); ok(W.laPicks.length === 1 && s.world.get("cf_pickup_1").pos.z > -100, "the tube lies there");
    s.put(0, -410, -130); s.look(0, { pitch: 20, yaw: 180 }); s.run(0.3); ok(s.P(0).ptText === "ROCKET", "the enemy may take it", s.P(0).ptText); s.press(0, KEY.USE); ok(s.has(0).includes("ump45") && W.laPicks.length === 0 && s.world.get("cf_pickup_1").pos.z < -3000, "it keeps its make and is gone from the ground", s.has(0));
    s.drop(0, "weapon_ump45"); s.run(19); ok(W.laPicks.length === 1, "it lies 19 s"); s.run(1.5); ok(W.laPicks.length === 0, "and is gone after 20"); one(0, "his rifle too");
    s.give(3, "at"); s.run(0.2); s.pw(3).GiveNamedItem("weapon_ak47", true); s.drop(3, "weapon_ump45"); s.run(0.6); ok(s.main(3).length === 1 && s.main(3)[0].n === "weapon_ak47", "a rifle from the ground while the tube is up: the stored one is not given as well", s.has(3));
    s.give(5, "at"); s.run(0.6); s.look(5, { pitch: -40, yaw: 0 }); s.shot(5); s.run(1.5, () => s.main(5).length > 0); s.run(0.05); const r5 = s.main(5)[0]; ok(!!r5, "back after the shot"); if (r5) s.drop(5, r5.n); s.run(2.5); ok(s.main(5).length === 0, "thrown away right after it came back: no second one", s.has(5));
    for (const k of W.laPicks.slice()) k.until = 0; s.give(7, "aa"); s.run(0.3); s.pw(7).DestroyWeapons(); s.run(1.5); ok(!s.P(7).held && s.main(7).length === 1, "stripped by a plugin: the rifle is back", s.has(7)); ok(W.laPicks.length === 0, "and no free tube", W.laPicks.length);
    D.P(9).cls = "support"; W.enTake(s.P(9), s.pw(9)); ok(s.P(9).held && s.P(9).held.rounds === 2 && W.enStock(s.P(9)).rockets === 0, "SUPPORT takes both rockets"); s.run(0.6); s.look(9, { pitch: -40, yaw: 0 }); s.shot(9); s.run(0.2); ok(s.P(9).held.rounds === 1, "one left"); ok(s.tubeOf(9)[0].clip === 0, "and 5 s to load"); s.shot(9); ok(s.P(9).held.rounds === 1, "no second shot while loading");
    s.drop(9, s.P(9).held.weapon); s.run(0.4); ok(W.enStock(s.P(9)).rockets === 1 && W.laPicks.length === 0, "put away: one in his stock, none on the ground", [W.enStock(s.P(9)).rockets, W.laPicks.length]); W.enTake(s.P(9), s.pw(9)); s.run(0.6); s.shot(9); s.run(1.5); one(9, "all fired: his gun"); ok(!W.enTake(s.P(9), s.pw(9)), "no third rocket");
    { const p = s.P(9), n = W.enStock(p).rockets; if (p.held) s.drop(9, p.held.weapon); s.run(0.4); const m = W.enStock(p).rockets; W.stkAdd(p, 5); W.stkTake(p, s.pw(9), "rockets"); ok(W.enStock(p).rockets === Math.min(4, m + 2), "five in a row: two rockets more", [n, m, W.enStock(p).rockets, p.stk.due]); }
    s.give(11, "at"); s.run(0.3); const n = W.laPicks.length; s.die(11, 0); ok(!s.P(11).held && W.laPicks.length === n + 1 && s.pw(11).weapons.every((q) => !W.laMains.includes(q.n)), "death: the tube lies there, the dead man gets no gun"); s.back(11); one(11, "next life: one gun"); ok(!W.laDue.length, "nothing is owed");
    s.give(2, "at"); s.run(0.6); s.look(2, { pitch: -40, yaw: 0 }); s.shot(2); s.run(0.3); s.die(2, 1); s.back(2); one(2, "dead just after the shot: one gun in the next life");
    const v = s.tank("w1"); W.fkPut(v, W.v3(0, 100, 12), 0); s.main(1)[0].clip = 7; s.give(1, "at"); s.run(0.3); D.vehEnter(s.P(1), s.pw(1), v, 0); ok(!s.P(1).held && s.pw(1).weapons.length === 0 && s.P(1).stowed.filter((k) => k.clip === 7).length === 1, "into a tank: the rifle lies with the rest", s.P(1).stowed); s.run(0.5); D.vehLeave(s.P(1), s.pw(1), "key"); s.run(0.6); one(1, "out again: one gun"); ok(s.main(1)[0] && s.main(1)[0].clip === 7, "with its rounds"); ok(W.laPicks.length > 0, "the tube is where he got in");
    s.put(1, 0, 300); s.give(1, "at"); s.run(0.6); s.look(1, { pitch: -40, yaw: 0 }); s.shot(1); D.vehEnter(s.P(1), s.pw(1), v, 0); s.run(1.5); D.vehLeave(s.P(1), s.pw(1), "key"); s.run(0.6); one(1, "shot, seat, out: one gun"); ok(s.main(1)[0] && s.main(1)[0].clip === 7, "with its rounds");
    s.give(3, "at"); s.run(0.3); D.mountTake(s.P(3), s.pw(3), D.mounts[0]); s.run(0.5); s.press(3, KEY.USE); s.run(0.5); one(3, "the gun mount: one gun");
    for (const i of [1, 4]) s.give(i, "at"); s.run(0.3); s.rk("rw1").tubes = 0; s.newRound(); s.run(14); ok(![...D.players.values()].some((p) => p.held), "nobody holds one after a round change"); ok(s.rk("rw1").tubes === 3 && W.laPicks.length === 0 && !W.laDue.length, "racks full, ground clear"); one(1, "one gun"); one(4, "one gun here too");
    s.give(6, "aa"); s.run(0.3); s.team(6, CT); s.run(1.2); s.back(6); one(6, "changed side with a tube: one gun"); ok(s.main(6)[0] && s.main(6)[0].n === C.KITS.rifle.weapon[CT], "of the new side", s.has(6));
    s.give(8, "at"); s.run(0.2); s.leave(8); s.run(1); s.join(8, false, T); s.back(8); one(8, "left and came back"); ok(!s.P(8).held, "without a tube"); end(s);
  },
  // some hundred random things with the same rules checked after each
  async fuzz() {
    for (let seed = 1; seed <= 3; seed++) {
      const s = await stand(16, { seed, config: (C) => { C.WAVE.PER = 0; C.WAVE.BASE = 3; C.LAUNCHER.PICKUP.LIFE = 1e6; C.LAUNCHER.RACK.REFILL = 1e9; C.LAUNCHER.RELOAD = 0.5; } }), D = s.D, W = s.w, v = s.tank("w1"), seen = {}, lostAt = new Array(16).fill(1e9); let bad = "", gone = 0, given = 0, cls = 0; W.fkPut(v, W.v3(0, 0, 12), 0);
      const home = (i) => { if (!s.inLobby(i) && s.pw(i).mt === 2) s.put(i, -480 + (i % 8) * 130, i < 8 ? -170 : 170); }; for (let i = 0; i < 16; i++) { home(i); if (i < 4) D.P(i).cls = "support"; }
      const supply = () => W.laRacks.reduce((a, q) => a + q.tubes, 0) + W.laPicks.filter((k) => k.cls === "rack").length + [...D.players.values()].filter((p) => p.held && p.held.cls === "rack" && p.held.rounds > 0).length + s.st("rockets") + s.st("missiles") - cls, total = supply();
      const ops = {
        take(i) { const L = W.laRacks.filter((q) => q.tubes > 0 && q.kind === "at"), q = L[(Math.random() * L.length) | 0]; if (q && s.give(i, "at")) { q.tubes--; q.nextAt = 1e18; given++; } },
        cls(i) { if (i < 4) W.enTake(s.P(i), s.pw(i)); }, drop(i) { if (s.P(i).held && s.P(i).held.seen) s.drop(i, s.P(i).held.weapon); },
        fire(i) { const h = s.P(i).held; if (!h) return; const c = h.cls, n = s.st("rockets"); s.look(i, { pitch: -60, yaw: 90 * (i % 4) }); s.shot(i); if (c === "class") cls += s.st("rockets") - n; },
        seat(i) { D.vehEnter(s.P(i), s.pw(i), v, 0); }, out(i) { if (s.P(i).seat && s.P(i).seat.v) D.vehLeave(s.P(i), s.pw(i), "key"); }, gun(i) { D.mountTake(s.P(i), s.pw(i), D.mounts[i & 1]); }, off(i) { if (s.P(i).seat && s.P(i).seat.mount) s.press(i, KEY.USE); },
        strip(i) { const h = s.P(i).held; if (h && h.seen) { if (h.cls === "rack" && h.rounds > 0) gone++; s.pw(i).DestroyWeapons(); s.run(1.1); } }, die(i) { s.die(i, (i + 1) % 16); },
        pick(i) { const k = W.laPicks[0]; if (k && !s.P(i).seat && !s.P(i).held) { s.put(i, k.pos.x + 10, k.pos.y + 10); s.run(0.02); s.press(i, KEY.USE); } },
      };
      const names = Object.keys(ops).concat("take", "take", "fire", "fire", "drop", "pick", "pick"); let lastPicks = 0;
      for (let k = 0; k < 350 && !bad; k++) {
        const i = (Math.random() * 16) | 0, op = names[(Math.random() * names.length) | 0]; if (!s.P(i).deployed || s.pw(i).hp <= 0) { s.run(0.1); continue; } if (!s.P(i).seat) home(i);
        lastPicks = Math.max(lastPicks, W.laPicks.length); seen[op] = (seen[op] || 0) + 1; ops[op](i); s.run(Math.random() < 0.3 ? 1.2 : 0.05 + Math.random() * 0.2);
        for (let j = 0; j < 16; j++) { const p = s.P(j), m = s.main(j).length, t = s.tubeOf(j).length; if (m > 1 || t > 1) bad = op + " " + i + ": two of a kind, slot " + j + " " + s.has(j); if (t && !p.held && s.pw(j).hp > 0) bad = op + " " + i + ": a tube nobody knows of, slot " + j; const naked = s.pw(j).hp > 0 && p.deployed && !p.seat && !p.held && !m; if (!naked) lostAt[j] = s.time; else if (s.time - lostAt[j] > 2.5) bad = op + ": slot " + j + " lost his gun " + s.has(j); }
      }
      s.run(3); const now = supply() + gone; ok(!bad, "seed " + seed + ": one gun, one tube, nobody without", bad); ok(now <= total, "seed " + seed + ": no tube out of nothing", { total, now, gone }); ok(Object.keys(seen).length === Object.keys(ops).length && given > 5, "all of it was tried", seen); ok(lastPicks <= D.CONFIG.POOL.PICKUP, "never more on the ground than there are props", lastPicks); end(s);
    }
  },
  async lock() {
    const s = await stand(6), D = s.D, W = s.w, C = D.CONFIG.MISSILE, L = () => W.msLock(s.P(1)); s.put(1, 0, -250); const toast = () => s.text(1, "cf_toast_text");
    const aim = (off) => { const q = s.pw(1).pos, a = W.angOf(W.vsub(W.gsPose(W.now).pos, W.v3(q.x, q.y, q.z + 62))); s.look(1, { pitch: a.pitch, yaw: a.yaw + (off || 0) * (a.pitch < -40 ? 1.5 : 1) }); }, hold = (secs, off) => { for (let t = 0; t < secs; t += 1 / 64) { aim(off); s.run(1 / 64); } }, clip = () => (s.tubeOf(1)[0] || {}).clip;
    s.give(1, "aa"); hold(0.8); ok(L().state === "off" && clip() === 0, "no aircraft: no lock, no round"); s.shot(1); ok(s.st("missiles") === 0 && toast() === "NO AIRCRAFT", "and it says so", toast());
    W.fkAir(CT, 600); hold(2.2); ok(L().state === "off", "never on his own side's"); W.fkAir(T, 600); hold(1); ok(L().state === "seek" && L().frac > 0.4 && L().frac < 0.8 && clip() === 0, "on its way after 1 s", L()); s.shot(1); ok(s.st("missiles") === 0 && s.P(1).held.rounds === 1 && toast() === "NO LOCK", "fired too early: kept", toast());
    hold(1.2); ok(L().state === "lock" && clip() === 1, "locked after 1.5 s, and loaded", [L().state, clip()]); ok(W.msThreat() === 1, "the gunner can know"); hold(0.3, 14); ok(L().state === "lock", "0.3 s off the target is forgiven"); hold(0.5, 14); ok(L().state === "off" && clip() === 0, "0.8 s is not", [L().state, clip()]);
    hold(2); aim(); s.shot(1); ok(s.st("missiles") === 1 && W.msThreat() === 2, "a locked missile flies", s.st("missiles")); s.run(5, () => s.st("missileHits") > 0); ok(s.st("missileHits") === 1 && W.air && W.air.hp === 600 - C.DAMAGE, "hits for 200", W.air && W.air.hp); s.run(1); ok(s.main(1).length === 1, "rifle back");
    W.fkAir(T, 600); s.put(1, -640, 555); s.give(1, "aa"); let blocked = 0, open = 0, shut = 0; for (let k = 0; k < 60; k++) { hold(1); const p = s.pw(1).pos, tr = s.sweep({ start: { x: p.x, y: p.y, z: p.z + 62 }, end: W.gsPose(W.now).pos, ignorePlayers: true }, 0, 0); if (tr.didHit) { shut++; if (L().state === "lock") blocked++; } else open++; } ok(shut > 5 && open > 5 && blocked <= 2, "no lock through houses", { blocked, shut, open }); end(s);
  },
  // over the whole circle, from many places: hits without flares, none with
  async missiles() {
    const s = await stand(4), D = s.D, W = s.w, from = [[0, -250], [500, 100], [-500, 100], [0, 600], [-1500, 1110], [1500, -1500]]; let hit = 0, n = 0, longest = 0;
    const go = (x, y, k) => { W.fkAir(T, 1e9, k * Math.PI / 6 - s.time * 2 * Math.PI / 60); const eye = W.v3(x, y, 480); return D.pjFire({ kind: "missile", pos: eye, dir: W.vnorm(W.vsub(W.gsPose(W.now).pos, eye)), by: 1, team: CT }); };
    for (const [x, y] of from) for (let k = 0; k < 12; k++) { const h0 = s.st("missileHits"), t0 = s.time, p = go(x, y, k); s.run(8, () => !D.PJ.list.includes(p)); n++; if (s.st("missileHits") > h0) { hit++; longest = Math.max(longest, s.time - t0); } }
    ok(hit === n, "without flares " + hit + " of " + n + " hit"); console.log("    missiles: " + hit + "/" + n + ", longest flight " + longest.toFixed(2) + " s");
    let beaten = 0, m = 0, late = 0; for (const at of [0.3, 0.8, 1.2, 1.5]) for (let k = 0; k < 12; k++) { const h0 = s.st("missileHits"), p = go(0, -250, k); s.run(at); if (!D.PJ.list.includes(p)) continue; const t = s.time; W.fkDrop(); s.run(8, () => !D.PJ.list.includes(p)); m++; if (s.st("missileHits") === h0) beaten++; if (s.time - t > 1.1) late++; }
    ok(beaten === m && m >= 36, "every missile in the air is beaten by a release: " + beaten + " of " + m); ok(!late, "and bursts within 1 s", late); W.fkAir(0); const p = D.pjFire({ kind: "missile", pos: W.v3(0, 0, 200), dir: W.v3(0, 0, 1), by: 1, team: CT }); s.run(7); ok(!D.PJ.list.includes(p), "without a target it ends"); end(s);
  },
  async mines() {
    const s = await stand(8), D = s.D, W = s.w, v = s.tank("w1"), e = s.tank("e1"), away = (q, y) => W.fkPut(q, W.v3(-1900, y, 0), 0); D.P(0).cls = "support"; away(e, 900); away(v, -900); for (let i = 1; i < 8; i++) s.put(i, -600 + i * 20, -250);
    s.put(0, 100, 100); s.look(0, { pitch: 10, yaw: 0 }); s.run(0.5); ok(s.P(0).ptText === "", "looking ahead: no prompt", s.P(0).ptText); s.look(0, { pitch: 65, yaw: 0 }); s.run(0.4); ok(s.P(0).ptText === "(HOLD)  MINE", "looking down: prompt", s.P(0).ptText);
    s.key(0, KEY.USE, 1); s.run(1.4); ok(W.mines.length === 0, "1 s is too short"); s.key(0, KEY.USE, 1.8); s.run(1.9); ok(W.mines.length === 1 && W.enStock(s.P(0)).mines === 1, "1.5 s of E lays it", W.mines.length); const m = W.mines[0] || { pos: {} }; ok(near(m.pos.x, 140, 2) && near(m.pos.z, 12, 1) && near(s.world.get("cf_mine_1").pos.x, 140, 2), "in front of him, on the ground", m.pos);
    s.put(0, 120, 100); s.run(0.3); ok(!W.enMine(s.P(0), s.pw(0)), "not beside another"); s.put(0, -200, 100); s.run(0.1); ok(W.enMine(s.P(0), s.pw(0)) && W.mines.length === 2, "the second elsewhere"); s.put(0, 500, -300); ok(!W.enMine(s.P(0), s.pw(0)), "no third"); s.run(0.4); ok(s.P(0).ptText === "", "and no prompt any more", s.P(0).ptText);
    const over = (q, x, sp) => { q.hp = 1000; W.fkPut(q, W.v3(x - 260, 100, 12), 0, W.v3(sp, 0, 0)); s.run(520 / sp); q.vel = W.v3(0, 0, 0); };
    over(e, 140, 300); ok(W.mines.length === 2 && e.hp === 1000, "a friend's tank drives over it", [W.mines.length, e.hp]); away(e, 900); W.fkPut(v, W.v3(140, 100, 12), 0); s.run(0.5); ok(W.mines.length === 2, "an enemy tank that stands on it: nothing");
    W.fkPut(v, W.v3(600, 100, 12), 180, W.v3(-400, 0, 0)); v.hp = 1000; s.run(0.9); v.vel = W.v3(0, 0, 0); ok(W.mines.length === 1 && near(v.hp, 600, 0.1) && s.st("fkDisable") === 1, "an enemy at full speed: 400 and stopped", [W.mines.length, v.hp, s.st("fkDisable")]); ok(v.dmgBy.get(0) === 400, "credited"); away(v, -900);
    const q = W.mines[0], gun = () => s.pw(1).weapons.find((g) => /famas|m4/.test(g.n)); s.hooks.OnBulletImpact({ weapon: gun(), position: { x: q.pos.x + 60, y: q.pos.y, z: q.pos.z }, hitEntity: s.worldEnt }); ok(W.mines.length === 1, "a bullet 60 u beside it: nothing"); s.put(1, q.pos.x + 40, q.pos.y); s.put(2, q.pos.x - 40, q.pos.y); s.run(0.1); s.hooks.OnBulletImpact({ weapon: gun(), position: { ...q.pos }, hitEntity: s.worldEnt }); s.run(0.1); ok(W.mines.length === 0 && s.pw(1).hp < 30 && s.pw(2).hp === 100, "a hit sets it off: enemies beside it, not friends", [s.pw(1).hp, s.pw(2).hp]);
    ok(s.world.get("cf_mine_1").pos.z < -3000 && s.world.get("cf_mine_2").pos.z < -3000, "both props are parked");
    W.enStock(s.P(0)).mines = 2; s.put(0, 200, 0); s.look(0, { pitch: 65, yaw: 0 }); s.run(0.1); W.enMine(s.P(0), s.pw(0)); s.die(0); s.run(28); ok(W.mines.length === 1, "28 s after his death it is still there"); s.run(3); ok(W.mines.length === 0, "after 30 s it is not");
    s.back(0); D.P(0).cls = "support"; const b = s.L.bases.e.sanct.pos; s.look(0, { pitch: 65, yaw: 0 }); s.put(0, b[0], b[1]); s.run(0.2); ok(!W.enMine(s.P(0), s.pw(0)), "none in a base"); s.put(0, 1960, -170); s.run(0.1); ok(!W.enMine(s.P(0), s.pw(0)), "none at a tank's start"); s.put(0, 300, 0); s.run(0.1); ok(W.enMine(s.P(0), s.pw(0)), "new life, new mines", W.enStock(s.P(0)));
    s.put(0, 200, 200); s.run(0.1); W.enMine(s.P(0), s.pw(0)); ok(W.mines.length === 2, "two again", W.mines.length); W.blast({ pos: W.v3(340, 0, 12), r0: 60, r1: 100, dmg: 1, edge: 1, by: 1, team: CT, src: "shell" }); s.run(0.3); ok(W.mines.length === 1, "a shell on it clears it", W.mines.length); s.newRound(); s.run(8); ok(W.mines.length === 0, "a new round has none"); end(s);
  },
  async repair() {
    const s = await stand(8), D = s.D, W = s.w, v = s.tank("w1"), hold = (i, t) => s.key(i, KEY.USE, t); W.fkPut(v, W.v3(0, 100, 12), 0); for (let i = 0; i < 8; i++) s.put(i, -600 + i * 20, -250);
    s.put(1, -190, 100); s.look(1, { pitch: 10, yaw: 0 }); s.run(0.4); ok(s.P(1).ptText !== "(HOLD)  REPAIR", "nothing to repair", s.P(1).ptText);
    D.vehDamage(v, 600, 0, "rack"); v.hitAt = -99; s.run(0.3); ok(s.P(1).ptText === "(HOLD)  REPAIR", "prompt at the rear", s.P(1).ptText); s.put(3, 168, 100); s.look(3, { pitch: 10, yaw: 180 }); s.run(0.3); ok(s.P(3).ptText === "TANK", "at the bow he gets in", s.P(3).ptText); s.put(0, -190, 60); s.look(0, { pitch: 10, yaw: 0 }); s.run(0.3); ok(s.P(0).ptText === "", "not for the enemy", s.P(0).ptText);
    let h = v.hp; hold(1, 4); s.run(4.1); ok(near(v.hp - h, 180, 12), "4 s: 18 %, for the first 0.35 s may still be the short press that gets in", v.hp - h); s.put(5, -170, 160); s.look(5, { pitch: 10, yaw: -40 }); h = v.hp; hold(1, 4); s.run(0.3); hold(5, 3); s.run(3.8); ok(near(v.hp - h, 180, 14), "a second man adds nothing", v.hp - h); ok(s.st("repairs") === 1, "one event for each full quarter", s.st("repairs"));
    D.vehDamage(v, 100, 0, "rack"); h = v.hp; hold(1, 3); s.run(3.1); ok(v.hp === h && s.text(1, "cf_hold_text") === "UNDER FIRE", "nothing in the 10 s after a hit", [v.hp - h, s.text(1, "cf_hold_text")]); s.run(7.2); hold(1, 9); s.run(9.1); ok(v.hp >= 995 && !s.P(1).hold.kind, "full is the end", v.hp); const n = s.st("repairs");
    ok(s.st("repaired") <= 701, "never more counted than enemies took", s.st("repaired")); v.hp = 300; s.run(6); hold(1, 14); s.run(14.2); ok(s.st("repairs") === n && s.st("repaired") <= 701, "damage no enemy did pays nothing", [n, s.st("repairs"), s.st("repaired")]); ok(v.hp > 950, "but it is repaired", v.hp);
    v.hp = 500; W.fkPut(v, W.v3(-300, 100, 12), 0, W.v3(60, 0, 0)); s.run(0.2); s.put(1, v.pose.pos.x - 190, 100); s.run(0.3); ok(s.P(1).ptText !== "(HOLD)  REPAIR", "not while it drives", s.P(1).ptText); v.vel = W.v3(0, 0, 0); end(s);
  },
  async aagun() {
    const s = await stand(6), D = s.D, W = s.w, A = D.CONFIG.AA, m = D.mounts[0]; for (let i = 0; i < 6; i++) s.put(i, -600 + i * 30, -250); s.run(0.1); W.fkAir(T, 1e9); D.mountTake(s.P(1), s.pw(1), m); s.run(0.2);
    const aim = () => { const L = W.aaLead(m.pivot); if (L) s.look(1, W.angOf(W.vsub(L.at, m.pivot))); }, behind = () => { const g = W.gsPose(W.now); s.look(1, W.angOf(W.vsub(W.vadd(g.pos, W.vnorm(g.vel), -250), m.pivot))); }, track = (secs, fn) => { for (let t = 0; t < secs; t += 1 / 64) { fn(); s.run(1 / 64); } }, fire = (secs, fn) => { for (let t = 0; t < secs; t += 1 / 64) { fn(); s.key(1, KEY.ATTACK, 0.03); s.run(1 / 64); } };
    track(3, aim); const r0 = s.st("aaRounds"), h0 = s.st("gs_aa"); fire(3.5, aim); s.run(1.6); const n = s.st("aaRounds") - r0, h = s.st("gs_aa") - h0; ok(near(n, 35, 2), "10 rounds a second", n); ok(h / n > 0.6, "on the pip most rounds hit", [h, n]); ok(s.st("gs_aa") * A.HIT_AIR === 1e9 - W.air.hp, "6 a hit", 1e9 - W.air.hp);
    s.run(3); track(1, aim); fire(4.3, aim); ok(m.st.locked, "hot after 4 s", m.st.heat); const r1 = s.st("aaRounds"); fire(1, aim); ok(s.st("aaRounds") === r1, "and silent"); s.run(3); ok(!m.st.locked, "cold again");
    track(2, behind); const h2 = s.st("gs_aa"), r2 = s.st("aaRounds"); fire(3, behind); s.run(1.6); const q = (s.st("gs_aa") - h2) / (s.st("aaRounds") - r2); console.log("    AA gun: on the pip " + h + "/" + n + ", aimed 250 u behind its middle " + (q * 100).toFixed(0) + " %"); ok(q < h / n, "aimed at its tail without lead fewer hit", q);
    for (const [p, end0] of [[40, A.DOWN], [-89, -A.UP]]) { track(2, () => s.look(1, { pitch: p, yaw: 30 })); ok(near(m.pitch, end0, 0.3), "elevation ends at " + -end0 + " deg", m.pitch); }
    const f = s.pw(1).cam.follow; ok(s.pw(1).cam.mode === 3 && !f.clipCameraOffset && f.cameraOffset.x === -A.CAM_BACK && f.cameraOffset.z === A.CAM_UP && near(f.followOffset.z, m.pivot.z - m.pos.z, 1e-6), "camera in the view's frame", f);
    m.pivot = W.v3(-660, 555, 60); let bl = 0, tot = 0; for (let k = 0; k < 4; k++) { W.fkAir(T, 1e9, Math.PI - s.time * 2 * Math.PI / 60 - 0.5); track(1.5, aim); s.run(2); aim(); const a = s.st("gs_aa"), b = s.st("aaRounds"), L = W.aaLead(m.pivot), tr = s.sweep({ start: W.vadd(m.pivot, W.dirOf(W.angOf(W.vsub(L.at, m.pivot))), 95), end: L.at, ignorePlayers: true }, 0, 0); fire(1, aim); s.run(1.5); if (tr.didHit) { bl += s.st("gs_aa") - a; tot += s.st("aaRounds") - b; } } ok(tot > 20 && bl <= tot * 0.15, "a house stops the rounds", { bl, tot });
    m.pivot = W.v3(0, 560, 12); W.fkAir(0); s.put(0, 0, 200); s.pw(0).hp = 100; s.pw(0).pos.z = 30; s.ctls[0].pawn.mt = 0; track(2, () => s.look(1, { pitch: -8, yaw: -90 })); const g0 = s.pw(0).hp, b0 = s.st("aaRounds"); s.zero(); fire(0.31, () => s.look(1, { pitch: -8, yaw: -90 })); const lost = g0 - s.pw(0).hp; ok(lost > 0 && lost % (A.HIT_MAN * A.TRACE_EVERY) === 0, "a man on high ground: 12 a round, three at a time", [lost, s.st("aaRounds") - b0]); end(s);
  },
  // the same tubes and guns against the gunship part's own file, when it is there: lock, hit, flares, its limit of missiles, the AA gun
  async real() {
    if (!fs.existsSync(path.join(ROOT, "src", "40_gunship.js"))) { console.log("    no src/40_gunship.js yet: skipped"); return; }
    const s = await stand(6, { real: true, config: (C) => { C.GUNSHIP.AI.FLARE = 0; } }), D = s.D, W = s.w, G = D.CONFIG.GUNSHIP, L = () => W.msLock(s.P(1)), big = () => { for (const c of s.ctls) c.pawn.hp = 100; }; for (let i = 0; i < 6; i++) s.put(i, -200 + i * 80, -250);
    const step = (secs, fn, until) => { for (let t = 0; t < secs; t += 1 / 64) { big(); fn(); s.run(1 / 64); if (until && until()) return true; } return false; }, at = (o, p) => W.angOf(W.vsub(p, o)), aim = () => { const q = s.pw(1).pos; s.look(1, at(W.v3(q.x, q.y, q.z + 62), W.gsPose(W.now).pos)); };
    ok(W.gsCall(T, s.P(0)) === "", "called"); W.GS.want = -1; s.give(1, "aa"); step(5, aim); ok(L().state === "off", "no lock while it is only called"); ok(step(40, aim, () => L().state === "lock"), "a lock once it can be hurt", W.GS && W.GS.st);
    let hits = 0; for (let k = 0; k < G.MISSILE.MAX_SORTIE; k++) { const hp = W.GS.v.hp = W.GS.v.hpMax = 1e5; if (!s.P(1).held) s.give(1, "aa"); if (!step(4, aim, () => L().state === "lock")) break; aim(); s.shot(1); const flare = k % 3 === 2; if (flare) { s.run(0.4); W.GS.flares = 1; W.GS.flAt = -99; W.gsDropFlares(W.GS); } step(4, aim, () => !D.PJ.list.some((q) => q.kind === "missile")); const lost = hp - W.GS.v.hp; if (flare ? lost < 200 : lost >= 200) hits++; else ok(false, "missile " + k + (flare ? " with" : " without") + " flares", lost); step(1, aim); }
    ok(hits === G.MISSILE.MAX_SORTIE, "four hit for 200, two are drawn off by flares", hits); if (!s.P(1).held) s.give(1, "aa"); step(3, aim); ok(L().state !== "off", "those two do not count", L().state); W.GS.msHits = G.MISSILE.MAX_SORTIE; step(3, aim); ok(L().state === "off", "after its limit of missiles there is no lock any more", L().state); W.laDrop(s.P(1), s.pw(1), "key"); step(0.5, aim);
    const m = D.mounts[0]; D.mountTake(s.P(1), s.pw(1), m); const lead = () => { const q = W.aaLead(m.pivot); if (q) s.look(1, at(m.pivot, q.at)); }; step(3, lead); const r0 = s.st("aaRounds"), h0 = s.st("aaHits"), hp = W.GS.v.hp = 1e5; step(3, () => { lead(); s.key(1, KEY.ATTACK, 0.03); }); step(1.5, lead); const n = s.st("aaRounds") - r0, h = s.st("aaHits") - h0; console.log("    real gunship: AA gun on the pip " + h + "/" + n); ok(h / n > 0.6 && hp - W.GS.v.hp >= h * D.CONFIG.AA.HIT_AIR - 0.1, "the AA gun hits it for 6", [h, n, hp - W.GS.v.hp]); end(s);
  },
  // bots keep their rifles; the script fires for them, not all at once
  async bots() {
    const s = await stand(20, { humans: 4, bots: true }), D = s.D, W = s.w, v = s.tank("w1"); const hold = () => { for (let i = 0; i < 20; i++) if (!s.inLobby(i) && s.pw(i).mt === 2) s.put(i, i % 2 ? -650 : 550, -250 + i * 25); }; hold(); W.fkPut(v, W.v3(-300, 0, 12), 0); v.seats[0].slot = 1; s.P(1).seat = { v, i: 0 }; v.hp = v.hpMax = 1e6; for (let k = 0; k < 70; k++) { hold(); s.run(1); }
    const n = s.st("botRockets"); ok(n >= 3 && n <= 5, "a crewed tank in view draws a rocket every 18 s or so", n); ok(!s.men().some((c) => c.bot && c.pawn.weapons.some((w) => W.laClass[w.n])), "no bot has a tube"); ok(v.hp < 1e6, "some hit", 1e6 - v.hp); v.seats[0].slot = -1; s.P(1).seat = null; s.run(10); ok(s.st("botRockets") === n, "an empty tank draws none", s.st("botRockets") - n);
    W.fkAir(CT, 1e9); for (let k = 0; k < 45; k++) { hold(); s.run(1); } const k = s.st("missiles"); ok(k >= 1 && k <= 4, "and a missile every 20 s at an enemy gunship", k); end(s);
  },
  // the two other settings of the lab switch
  async lab() {
    let s = await stand(4, { config: (C) => { C.LAB.LAUNCHER.HANDS = "fixed"; } }), R = s.rk("rw1"); s.put(1, -2280, 330); s.look(1, { pitch: -3, yaw: 0 }); s.run(0.3); s.main(1)[0].clip = 11; s.press(1, KEY.USE); ok(s.P(1).held && s.pw(1).weapons.length === 0 && s.pw(1).mt === 0, "fixed: he stands at the rack, weapons away", s.has(1)); s.run(0.5); s.press(1, KEY.ATTACK); ok(s.st("rockets") === 1 && R.tubes === 2, "fixed: the rack's tube fires", [s.st("rockets"), R.tubes]); s.press(1, KEY.ATTACK); ok(s.st("rockets") === 1, "fixed: not twice at once"); s.run(1.6); s.press(1, KEY.USE); s.run(0.3); ok(!s.P(1).held && s.main(1).length === 1 && s.main(1)[0].clip === 11 && s.pw(1).mt === 2, "fixed: E gives everything back", s.has(1));
    s.press(1, KEY.USE); ok(!!s.P(1).held, "fixed: again"); s.run(0.5); s.die(1); s.back(1); ok(s.main(1).length === 1 && s.pw(1).mt === 2, "fixed: dead at the rack, then a normal life", [s.has(1), s.pw(1).mt]); end(s);
    s = await stand(4, { config: (C) => { C.LAB.LAUNCHER.SLOT = "add"; } }); s.put(1, 0, -200); s.look(1, { pitch: -20, yaw: 0 }); s.give(1, "at"); ok(s.main(1).length === 1 && s.tubeOf(1).length === 1, "add: tube and rifle", s.has(1)); s.run(0.6); s.shot(1); s.run(1.5); ok(s.main(1).length === 1 && !s.tubeOf(1).length, "add: the rifle stays, once", s.has(1)); end(s);
  },
  // the part's own share at 64 humans: everything it has, at once. Run with --jitless
  async time() {
    const s = await stand(64), D = s.D, W = s.w; for (let i = 0; i < 64; i++) s.put(i, -620 + (i % 16) * 80, -250 + ((i / 16) | 0) * 70); for (let i = 0; i < 6; i++) D.P(i).cls = "support"; s.run(1); const MODS = ["blast", "proj", "launcher", "missile", "engineer", "mounted"];
    const run = (secs, fn) => { for (const k of Object.keys(D.modMs)) D.modMs[k] = 0; s.zero(); const n = Math.round(secs * 64); for (let t = 0; t < n; t++) { fn(t); s.run(1 / 64); for (const c of s.ctls) if (c.pawn.hp > 0) c.pawn.hp = 100; } return { L: ledger(s), own: MODS.map((k) => k + " " + ((D.modMs[k] || 0) / n).toFixed(3)).join("  ") }; };
    let r = run(10, () => {}); const idle = r.L; console.log("    idle: median " + r.L.ms + " ms, calls " + r.L.calls + "/" + r.L.callsMax + "  | " + r.own);
    W.fkAir(T, 1e9); for (const i of [7, 9, 11, 13]) s.give(i, "aa"); for (const m of [0, 1]) D.mountTake(s.P(15 + m * 2), s.pw(15 + m * 2), D.mounts[m]); let k = 0;
    r = run(20, (t) => {
      for (const i of [7, 9, 11, 13, 15, 17]) { const p = s.pw(i).pos; s.look(i, W.angOf(W.vsub(W.gsPose(W.now).pos, W.v3(p.x, p.y, p.z + 62)))); } for (const i of [15, 17]) if ((t >> 7) & 1) s.key(i, KEY.ATTACK, 0.05);
      if (t % 16 === 0) D.pjFire({ kind: "rocket", pos: W.v3((k++ % 8) * 90 - 300, 550, 200), dir: W.vnorm(W.v3(0.1, -1, -0.32)), by: k % 64, team: k % 2 ? CT : T });
      if (t % 100 === 0 && D.PJ.list.filter((q) => q.kind === "missile").length < 2) D.pjFire({ kind: "missile", pos: W.v3(0, 0, 200), dir: W.v3(0, 0, 1), by: 7, team: CT });
    });
    console.log("    busy (4 tubes locking, 2 AA guns, 4 rockets a second, missiles): median " + r.L.ms + " ms, p95 " + r.L.p95 + ", calls " + r.L.calls + "/" + r.L.callsMax + ", traces " + r.L.traces + "/" + r.L.tracesMax + ", HUD " + r.L.hud + "/" + r.L.hudMax + "  | " + r.own); console.log("    more than idle: " + (r.L.ms - idle.ms).toFixed(3) + " ms, " + (r.L.calls - idle.calls) + " calls");
    ok(r.L.tracesMax <= 40, "traces within 40", r.L.tracesMax); ok(r.L.callsMax <= 800, "calls within 800", r.L.callsMax); ok(r.L.hudMax <= 64, "HUD within 64", r.L.hudMax); end(s);
  },
};
const list = want.length ? want : Object.keys(S).filter((k) => k !== "time");
for (const k of list) { if (!S[k]) { console.log("no scenario " + k); process.exit(2); } cur = k; const t = performance.now(), n = checks; try { await S[k](); } catch (e) { ok(false, "threw " + (e && e.stack)); } console.log(k + ": " + (checks - n) + " checks, " + ((performance.now() - t) / 1000).toFixed(1) + " s"); }
console.log(failed.length ? failed.length + " of " + checks + " FAILED" : "all " + checks + " green"); process.exit(failed.length || !checks ? 1 : 0);
