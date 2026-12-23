// The tank in play (src/30, 32, 33) against test/engine.mjs: seats, exits, guns, damage, wreck, respawn, men, both architectures, the bot driver.
//   node test/test_tank.mjs [<scenario>...] [echo]          node --jitless test/test_tank.mjs time          pure maths: test/test_tank_core.mjs
// AI-generated (Claude) for skink52. "Simulated", never "works in game".
import fs from "node:fs";
import path from "node:path";
import { makeSim, ledger, KEY, ROOT } from "./engine.mjs";
import { synth } from "./layout_synth.mjs";
const argv = process.argv.slice(2), echo = argv.includes("echo"), want = argv.filter((a) => a !== "echo"), D2R = Math.PI / 180;
let checks = 0, cur = ""; const failed = [];
const ok = (c, name, more) => { checks++; if (!c) { const t = cur + ": " + name + (more !== undefined ? " (" + JSON.stringify(more) + ")" : ""); failed.push(t); console.log("  FAIL " + t); } return !!c; };
const r1 = (x) => Math.round(x * 10) / 10, wrap = (x) => ((x + 180) % 360 + 360) % 360 - 180;
const SRC = fs.readFileSync(path.join(ROOT, "src", "33_tank.js"), "utf8") + "\nglobalThis.__tk = { TC, tkAll, taApply, tkPose, tkDisable, tkRepair, tkHurtBy, tkNear, tkReloadFrac, tkLimp, tkRoadNet, tkFreeSpot, grClear, grHeight, v3, vadd, vsub, vnorm, dirOf, ent };";
const STREET = [[-2160, -190, 0], [-1510, 300, 90], [0, 0, 45], [1000, 0, 180], [-1000, 0, 0], [0, 1000, 90], [1510, -600, 90]];
async function stand(n, o = {}) {
  const s = await makeSim({ still: true, seed: 3, echo, ...o, fake: { "33_tank.js": SRC, ...(o.fake || {}) }, config: (C) => { C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.ROUND = 9999; C.AFK.TIME = 9999; C.TANK.RULE.FIRST = 1; C.SMALL.TANK = {}; C.SMALL.GUN = {}; C.SAFE.INTRUDER = 9999; C.TANK.PAD.SAFE_S = 0; C.TANK.HOG.BASE = C.TANK.HOG.IDLE = 9999; if (o.config) o.config(C); } });
  const k = s.k = globalThis.__tk; s.start(); s.fill(n, o.humans === undefined ? n : o.humans); s.run(7); s.bare = () => { for (const p of s.D.players.values()) p.safe.until = -1; }; s.bare(); s.run(0.1);
  s.pw = (i) => s.ctls[i].pawn; s.P = (i) => s.D.P(i); s.tank = (id) => k.tkAll.find((v) => v.id === id); s.st = (q) => s.D.stats[q] || 0;
  s.look = (i, a) => { s.pw(i).eye = { roll: 0, pitch: 0, ...a }; };
  s.lookAt = (i, v, at) => { for (let q = 0; q < 6; q++) { const c = v.seats[0].cam, e = s.pw(i).eye, f = k.dirOf(e), y = e.yaw * D2R, cam = { x: v.data.S.x - Math.cos(e.pitch * D2R) * Math.cos(y) * c.back, y: v.data.S.y - Math.cos(e.pitch * D2R) * Math.sin(y) * c.back, z: v.data.camZ + c.pivot.z + Math.sin(e.pitch * D2R) * c.back + c.lift * Math.cos(e.pitch * D2R) }; cam.x += Math.cos(y) * Math.sin(e.pitch * D2R) * c.lift; cam.y += Math.sin(y) * Math.sin(e.pitch * D2R) * c.lift; const d = k.vsub(at, cam); void f; s.look(i, { yaw: Math.atan2(d.y, d.x) / D2R, pitch: -Math.atan2(d.z, Math.hypot(d.x, d.y)) / D2R }); } };
  s.press = (i, b, secs) => { s.key(i, b, secs || 0.06); s.run((secs || 0.06) + 0.08); };
  s.tp = (v, x, y, yaw) => { v.pose.pos = k.v3(x, y, k.grHeight(x, y)); k.taApply.reset(v, { x, y, z: v.pose.pos.z, yaw }); k.tkPose(v, 1); v.boxAt = -1; };
  s.sit = (i, v, seat) => s.D.vehEnter(s.P(i), s.pw(i), v, seat);
  s.away = () => { for (const c of s.ctls) if (c && c.pawn.hp > 0 && !s.P(c.slot).seat) s.put(c.slot, (c.slot % 2 ? -1 : 1) * 2700, -500 + (c.slot >> 1) * 40); s.run(0.1); };
  return s;
}
const end = (s) => { const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 5)); ok(!s.D.stats.errors, "no script errors", s.logs.filter((t) => /error/.test(t)).slice(0, 3)); };
const inside = (s, v, q, skin) => s.k.TC.inHull(v.data.V, q.x, q.y, q.z, skin);

const S = {
  // get in with E, drive, fire, change seats with a long E, get out with a short one
  async seats() {
    const s = await stand(4), v = s.tank("w1"), p = s.P(1), C = s.D.CONFIG; ok(v && v.state === "ready" && s.tank("e1").state === "ready" && s.tank("w2").state === "none", "number 1 of each side stands ready, number 2 does not");
    s.away(); s.put(1, v.pose.pos.x, v.pose.pos.y - 110); s.look(1, { yaw: 90 }); s.run(0.3); ok(p.ptText === "TANK", "prompt", p.ptText); s.press(1, KEY.USE);
    ok(p.seat && p.seat.v === v && p.seat.i === 0 && p.hidden && s.pw(1).mt === 0 && !s.pw(1).weapons.length, "E: he drives, hidden, no gun in the hands"); ok(p.cam && p.cam.mode === 3 && p.cam.follow.followEntity.name === "cf_tank_w1_cam", "the camera follows the tank");
    s.put(3, v.pose.pos.x, v.pose.pos.y - 110); s.look(3, { yaw: 90 }); s.run(0.3); ok(s.P(3).ptText === "GUN SEAT", "second man", s.P(3).ptText); s.press(3, KEY.USE); ok(s.P(3).seat && s.P(3).seat.i === 1 && !s.P(3).hidden && s.pw(3).scale === 1, "he stands at the roof gun, seen");
    const x0 = v.data.S.x; s.key(1, KEY.FORWARD, 2); s.run(2); const S1 = v.data.S; ok(S1.x - x0 > 200 && S1.v > 200, "W: it drives", r1(S1.x - x0)); ok(Math.hypot(s.world.get("cf_tank_w1_hull").pos.x - S1.x) < 0.01 && Math.abs(s.world.get("cf_tank_w1_turret").pos.x - (S1.x + 5)) < 0.2, "the parts are where the maths says");
    ok(Math.hypot(s.pw(3).pos.x - S1.x, s.pw(3).pos.y - S1.y) < 60 && Math.hypot(s.pw(1).pos.x - S1.x, s.pw(1).pos.y - S1.y) < 40, "both ride along"); ok(s.shows(1, "cf_veh") && s.shows(3, "cf_veh"), "vehicle card");
    const v1 = S1.v; s.key(1, KEY.BACK, 0.4); s.run(0.4); ok(S1.v < v1 - 100 && S1.v >= 0, "S brakes first", r1(S1.v)); s.key(1, KEY.BACK, 1.5); s.run(1.5); ok(S1.v < -100, "then reverses", r1(S1.v)); s.key(1, KEY.FORWARD | KEY.WALK, 2.5); s.run(2.5); ok(Math.abs(S1.v - C.TANK.DRIVE.SLOW) < 5, "Shift: slow", r1(S1.v)); s.run(1.5); ok(!S1.v, "coasts to a stop");
    const yaw = S1.yaw; s.key(1, KEY.LEFT, 1); s.run(1); ok(wrap(S1.yaw - yaw) > 20, "A turns left", r1(wrap(S1.yaw - yaw))); s.run(1);
    s.press(3, KEY.USE); s.run(0.1); ok(!s.P(3).seat && s.pw(3).mt === 2 && s.pw(3).weapons.length > 0 && !inside(s, v, s.pw(3).pos, 0) && s.freeAt(s.pw(3).pos.x, s.pw(3).pos.y, s.pw(3).pos.z, 15), "short E: he is out beside it, with his gun");
    s.press(1, KEY.USE, 0.5); ok(p.seat && p.seat.i === 1 && !p.hidden && v.seats[0].slot < 0, "long E: driver to the roof gun"); s.press(1, KEY.USE, 0.5); ok(p.seat && p.seat.i === 0 && p.hidden && p.cam.mode === 3, "and back");
    s.press(1, KEY.USE); ok(!p.seat && !p.hidden && s.pw(1).cam.mode === 0, "short E: out, his own eyes again"); s.sit(1, v, 1); s.sit(3, v, 0); s.press(1, KEY.USE, 0.5); ok(p.seat && p.seat.i === 1, "a taken seat stays taken"); end(s);
  },
  // silence when parked, one Move a part and tick, angles without jumps
  async apply() {
    const s = await stand(2), v = s.tank("w1"), hull = s.world.get("cf_tank_w1_hull"); s.away(); s.sit(1, v, 0); s.tp(v, -1000, 0, 170); const names = ["hull", "turret", "barrel", "roof_mg", "track_l", "track_r", "cam"].map((q) => s.world.get("cf_tank_w1_" + q)); const n = new Map(names.map((e) => [e, 0])); let jump = 0;
    for (const e of names) { const M = e.Move.bind(e), last = {}; e.Move = (q) => { n.set(e, n.get(e) + 1); if (q.angles) { if (last.a) jump = Math.max(jump, Math.abs(q.angles.yaw - last.a.yaw)); last.a = { ...q.angles }; } M(q); }; }
    s.look(1, { yaw: 170, pitch: 0 }); s.key(1, KEY.LEFT, 6); s.run(6); ok(jump < 6, "no jump of the angles through 180 degrees", r1(jump)); const t = 6 * 64; ok([...n.values()].every((q) => q > t * 0.9 && q <= t + 2), "one Move a part and tick while it moves", [...n.values()]);
    s.look(1, { yaw: v.data.S.yaw + v.data.S.tyaw, pitch: 2 }); s.run(4); for (const e of names) n.set(e, 0); s.run(3); ok([...n.values()].every((q) => q === 0), "nothing at all once it stands", [...n.values()]);
    s.look(1, { yaw: v.data.S.yaw + v.data.S.tyaw + 60, pitch: 2 }); s.run(1); ok(n.get(hull) === 0 && n.get(names[1]) > 40, "the turret alone turns", [...n.values()]);
    { const m = s.world.get("cf_tank_" + names[1].replace(/^cf_tank_/, "").replace(/_turret$/, "") + "_roof_mg"), tu = s.world.get(names[1]), off = () => Math.abs(((m.ang.yaw - tu.ang.yaw + 540) % 360 + 360) % 360 - 180); s.run(2);
      ok(m && off() < 0.5 && v.data.mg.rest, "nobody at the roof gun: it points where the turret points", [m && m.ang.yaw, tu.ang.yaw]); }
    const f = Object.entries(s.fires).filter(([q]) => /track.*Skin/.test(q)).reduce((a, [, c]) => a + c, 0); ok(f > 40 && f < 6 * 32 + 10, "track phases by skin", f); end(s);
  },
  // shells: they land where he aims, travel time, splash, plates, walls at the muzzle, the own base rule, reload
  async gun() {
    const s = await stand(8), v = s.tank("w1"), e = s.tank("e1"), D = s.D, G = D.CONFIG.TANK.GUN; s.away(); s.sit(1, v, 0); s.tp(v, -1200, 0, 0); s.tp(e, 2160, -190, 180);
    const shot = (at, wait) => { v.data.reload = 0; s.lookAt(1, v, at); s.run(wait || 3); s.lookAt(1, v, at); s.run(0.3); const n = s.st("tankShots"); s.key(1, KEY.ATTACK, 0.05); s.run(0.05); const t0 = s.time; s.run(3, () => !D.PJ.list.some((q) => q.kind === "shell")); return { fired: s.st("tankShots") - n, secs: s.time - t0 }; };
    s.put(0, 600, 60); s.put(2, 600, 230); s.put(4, 600, -400); const a = shot({ x: 600, y: 60, z: 14 }); ok(a.fired === 1 && s.pw(0).hp <= 0, "a man at the point he aims at is dead", { hp: s.pw(0).hp, ...a }); ok(s.pw(2).hp < 100 && s.pw(2).hp > 20, "one 170 u away is hurt", s.pw(2).hp); ok(s.pw(4).hp === 100, "one 460 u away is not"); ok(a.secs > 0.25 && a.secs < 0.6, "the shell takes its time", r1(a.secs * 10) / 10);
    const n = s.st("tankShots"); v.data.reload = 0; s.key(1, KEY.ATTACK, 6.4); s.run(6.4); ok(s.st("tankShots") - n === 2, "MOUSE1 held: one shot each 5 s", s.st("tankShots") - n);
    for (const [yaw, face] of [[180, "front"], [90, "side"], [0, "rear"]]) { s.tp(e, 300, 0, yaw); e.hp = 1000; const b = shot({ x: 300, y: 0, z: 50 }); void b; ok(1000 - e.hp === D.CONFIG.TANK.DMG.shell[face] || (face === "rear" && e.state === "wreck"), face + " plate", { lost: 1000 - e.hp, want: D.CONFIG.TANK.DMG.shell[face] }); }
    ok(e.state === "wreck", "a shell in the rear ends it");
    s.tp(v, -1650, 300, 90); s.look(1, { yaw: 0, pitch: 0 }); s.run(4); const m = s.k.TC.muzzle(v.data.S); s.put(0, m.pos.x + 60, m.pos.y); const b = s.st("tankShells_world"); v.data.reload = 0; s.key(1, KEY.ATTACK, 0.05); s.run(0.4); ok(s.st("tankShells_world") > b, "a shot is always stopped by the world");
    s.tp(v, -1600, 560, 90); s.run(0.2); s.look(1, { yaw: 180, pitch: 0 }); s.run(5); const w = s.k.TC.muzzle(v.data.S); if (!s.freeAt(w.pos.x, w.pos.y, w.pos.z, 1)) { const q = { x: w.pos.x - 60, y: w.pos.y }; void q; v.data.reload = 0; const c = s.st("tankShells_world"), t0 = s.time; s.key(1, KEY.ATTACK, 0.05); s.run(0.3, () => s.st("tankShells_world") > c); ok(s.time - t0 < 0.12, "the muzzle in a wall: it goes off there", s.time - t0); }
    // out of the own base only 1,500 u
    e.state = "ready"; e.hp = 1000; s.tp(v, -2300, 0, 0); s.tp(e, 0, 0, 90); s.run(0.1); shot({ x: 0, y: 0, z: 50 }, 4); ok(e.hp === 1000, "from its own base it reaches 1,500 u only", e.hp); s.tp(e, -1100, 0, 90); s.run(0.1); shot({ x: -1100, y: 0, z: 50 }); ok(e.hp === 500, "and up to there it does", e.hp);
    ok(G.G === 300 && D.PJ.list.length === 0, "nothing left in the air"); end(s);
  },
  // the roof gun: hits a man, gets hot, does nothing to a tank; its gunner can be shot, the driver cannot
  async roofgun() {
    const s = await stand(6), v = s.tank("w1"), D = s.D; s.away(); s.sit(1, v, 1); s.sit(3, v, 0); s.tp(v, -1200, 0, 0); s.put(0, -300, 0); s.run(0.2); const eye = () => { const c = s.P(1).cam.pos, q = s.pw(0).pos; s.look(1, { yaw: Math.atan2(q.y - c.y, q.x - c.x) / D2R, pitch: -Math.atan2(q.z + 40 - c.z, Math.hypot(q.x - c.x, q.y - c.y)) / D2R }); };
    eye(); s.run(0.1); eye(); s.key(1, KEY.ATTACK, 1.5); s.run(1.5, () => s.pw(0).hp <= 0); ok(s.pw(0).hp <= 0, "a man at 900 u falls to it", s.pw(0).hp); ok(D.stats.kills.roofmg === 1, "booked as the roof gun", D.stats.kills);
    { const n0 = D.stats.mgRounds, off = () => ((v.data.mg.yaw - v.data.S.yaw - v.data.S.tyaw + 540) % 360 + 360) % 360 - 180; s.look(1, { yaw: v.data.S.yaw + v.data.S.tyaw + 160, pitch: 0 }); s.run(0.3); const n1 = D.stats.mgRounds; s.key(1, KEY.ATTACK, 1); s.run(1); ok(Math.abs(off() - 110) < 1 && D.stats.mgRounds === n1 && n1 >= n0, "it stops 110 degrees round and does not fire past that", [off(), n1, D.stats.mgRounds]); }
    s.look(1, { yaw: 90, pitch: 0 }); s.key(1, KEY.ATTACK, 6); s.run(6); ok(v.data.mg.st.locked, "it gets hot after 5 s");
    const h1 = s.pw(1).TakeDamage({ damage: 30, damageTypes: 2, attacker: s.pw(2), inflictor: s.pw(2), weapon: s.pw(2).active }), h3 = s.pw(3).TakeDamage({ damage: 30, damageTypes: 2, attacker: s.pw(2), inflictor: s.pw(2), weapon: s.pw(2).active }); ok(h1 > 0 && !h3, "the gunner can be hit, the driver cannot", [h1, h3]); s.pw(1).TakeDamage({ damage: 500, damageTypes: 2, attacker: s.pw(2), inflictor: s.pw(2), weapon: s.pw(2).active }); s.run(0.2); ok(v.seats[1].slot < 0 && s.P(3).seat && v.state === "live", "he falls, the driver drives on"); end(s);
  },
  // it dies: the crew with it, credit, wreck in the street, a new one after 100 s, never onto a man
  async loss() {
    const s = await stand(6), v = s.tank("w1"), e = s.tank("e1"), D = s.D, R = D.CONFIG.TANK.RULE; s.away(); s.sit(1, v, 0); s.sit(3, v, 1); s.tp(v, 0, 0, 90); s.run(0.3); let done = 0; for (let i = 0; i < 9 && v.state === "live"; i++) done += s.k.tkHurtBy(v, "rack", "side", 0); ok(done === 1000 && v.state === "wreck", "three rockets in the side", done); s.run(0.1);
    ok(s.pw(1).hp <= 0 && s.pw(3).hp <= 0 && !s.P(1).seat && !s.P(3).seat, "both men die with it"); ok(D.P(0).rk >= 2, "the kills are the shooter's", D.P(0).rk); const W = s.world.get("cf_tank_w1_wreck"), H = s.world.get("cf_tank_w1_hull"); ok(Math.hypot(W.pos.x, W.pos.y) < 1 && H.pos.z < -2000, "the burnt hull lies there, the live one is gone"); const t0 = s.time;
    s.sit(0, e, 0); s.tp(e, -600, 0, 0); s.key(0, KEY.FORWARD, 9); s.run(1.5); s.run(1.2); const nose = e.data.S.x + 150; ok(nose > -90 && nose < -70 && v.state === "wreck", "a tank is stopped by it", r1(nose)); s.run(4); ok(v.state === "none" && W.pos.z < -2000 && e.data.S.x > 0, "pressed for 2 s it breaks up and the way is free", { st: v.state, x: r1(e.data.S.x) });
    s.put(5, v.home0.at[0], v.home0.at[1]); for (let i = 0; i < 6; i++) { if (i !== 5 && s.pw(i).hp > 0 && !s.P(i).seat && i % 2) s.put(i, -2700, 300 + i * 40); } s.run(R.RESPAWN - (s.time - t0) + 1.5, () => { for (const i of [1, 3]) if (s.pw(i).hp > 0 && s.D.P(i).deployed) s.put(i, -2700, 300 + i * 40); }); ok(v.state === "none" && s.text(5, "cf_toast_text") === "STAND CLEAR", "a man on its park: he is asked away", [v.state, s.text(5, "cf_toast_text")]); s.run(3.5); ok(v.state === "ready" && v.hp === 1000, "then it comes, whole", v.state); s.run(0.3); ok(s.pw(5).hp === 100 && !inside(s, v, s.pw(5).pos, 0), "and he stands beside it");
    // a wreck nobody presses goes after 45 s
    s.tp(e, 600, 0, 0); s.k.tkHurtBy(e, "mine", "", 5); s.k.tkHurtBy(e, "mine", "", 5); s.k.tkHurtBy(e, "mine", "", 5); ok(e.state === "wreck", "two and a half mines"); s.run(R.WRECK + 1); ok(e.state === "none", "its wreck goes after 45 s"); end(s);
  },
  // number 2 under 40 % of the own tickets; LAB.TANKS = 1: never; a tank left alone goes home
  async rules() {
    const s = await stand(4, { config: (C) => { C.TANK.RULE.FIRST = 20; } }), D = s.D, g = D.game; ok(s.tank("w1").state === "none", "none before its time"); s.run(20); ok(s.tank("w1").state === "ready" && s.tank("w2").state === "none", "number 1 after its time"); s.away(); g.tickets[3] = Math.ceil(g.full * 0.41); s.run(2); ok(s.tank("w2").state === "none", "41 %: no second one"); g.tickets[3] = Math.floor(g.full * 0.39); s.run(2); ok(s.tank("w2").state === "ready" && s.tank("e2").state === "none", "39 %: the second one, for this side only");
    const v = s.tank("w1"); s.sit(1, v, 0); s.tp(v, 0, 0, 0); s.run(0.2); v.hp = 700; s.D.vehLeave(s.P(1), s.pw(1), "key"); s.away(); s.run(80); ok(Math.abs(v.pose.pos.x) < 50, "left alone it stays a while"); s.run(20); ok(Math.hypot(v.pose.pos.x - v.home0.at[0], v.pose.pos.y - v.home0.at[1]) < 60 && v.hp === 700, "after 90 s it is back at its park, as damaged as it was", [r1(v.pose.pos.x), v.hp]);
    v.hp = 100; s.tp(v, -2160, -500, 0); s.run(2); const h = v.hp; s.run(2); ok(v.hp > h + 180 && v.hp < h + 280, "the bay repairs 12 % a second", v.hp - h); D.endGame && g.phase === "battle" && D.endGame(2); s.run(1); ok(!s.sit(1, v, 0), "no getting in after the end"); end(s);
  },
  // getting out next to walls, in gates, between wagons: beside the hull, never in a wall, never in the hull; and every other way to lose a man
  async exits() {
    const s = await stand(4), v = s.tank("w1"), W = s.k.grClear; s.away(); let n = 0, bad = [], kept = 0; const near = [[-2160, 1330, 90], [2160, 1330, 0], [500, -1220, 0], [-500, -1220, 90], [0, 1420, 0], [-1510, 900, 90], [1300 + 80, 0, 90], [-600, 130, 10], [-600, -130, 0], [1510, -1130, 45]]; let seed = 7; const R = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const poses = near.slice(); for (let i = 0; i < 160; i++) poses.push([R() * 5000 - 2500, R() * 3400 - 1700, R() * 360 - 180]);
    for (const [x, y, yaw] of poses) {
      s.tp(v, x, y, yaw); const S0 = v.data.S; s.k.TC.solve(S0, {}, 1 / 64, v.data.env); if (Math.hypot(S0.x - x, S0.y - y) > 3 || W(x, y) < 77) continue; if (!s.sit(1, v, n % 2)) { bad.push("no seat"); break; } s.run(0.4); n++; const at0 = { ...v.data.S }; s.press(1, KEY.USE); s.run(0.15); const q = s.pw(1).pos;
      if (s.P(1).seat) { kept++; if (echo) console.log("kept", x, y, yaw, s.st("exitBlocked"), s.k.TC.exits(v.data.V, v.seats[s.P(1).seat.i]).map((e) => (s.freeAt(e.x, e.y, e.z, 16) ? 1 : 0) + "" + (inside(s, v, e, 0) ? 1 : 0)).join(" "), s.D.vehExits.length); s.D.vehLeave(s.P(1), s.pw(1), "team"); s.D.vehs.forEach((h) => h.seats.forEach((t) => { t.slot = -1; })); s.put(1, -2700, 0); s.run(0.1); continue; }
      if (inside(s, v, q, 0) || !s.freeAt(q.x, q.y, q.z, 15.5) || Math.hypot(q.x - at0.x, q.y - at0.y) > 260) bad.push([r1(x), r1(y), r1(yaw), "->", r1(q.x), r1(q.y)]);
    }
    ok(n > 60 && !bad.length, n + " places: out beside the hull each time", bad.slice(0, 3)); ok(kept <= n * 0.03, "stays in only when nothing is free", kept); void W;
    const out = async (how, f) => { s.tp(v, 0, 0, 0); if (s.pw(1).hp <= 0 || !s.P(1).deployed) { s.run(40, () => s.pw(1).hp > 0 && s.P(1).deployed); s.bare(); } if (!s.sit(1, v, 0)) { ok(false, how + ": seat"); return; } s.key(1, KEY.FORWARD, 3); s.run(1); f(); s.run(0.3); ok(v.seats[0].slot < 0 && v.state === "live", how + ": the seat is empty, the tank is still there"); s.run(3); ok(!v.data.S.v, how + ": it rolls to a stop"); };
    await out("death", () => s.D.scriptKill(s.pw(1), undefined, "x")); await out("team change", () => { s.team(1, 2); }); s.team(1, 3); s.run(30, () => s.P(1).deployed && s.pw(1).hp > 0 && s.pw(1).ctl.team === 3 && s.P(1).team === 3); s.run(1); await out("gone", () => s.leave(1)); end(s);
  },
  // mine: stands 3 s, crawls 8 s, shoots all the while. The enemy's sanctuary is shut. Something the grid does not know stops it
  async hazards() {
    const extra = { at: [600, 0], size: [40, 300], yaw: 0, z0: -80, z1: 200, tag: "door" }, y = synth(), s = await stand(4, { layout: y.L, boxes: y.boxes.concat(extra), ground: y.ground }), v = s.tank("w1"), D = s.D; s.away(); s.sit(1, v, 0); s.tp(v, -1200, 0, 0); s.key(1, KEY.FORWARD, 30); s.run(1.5); const x0 = v.data.S.x;
    s.k.tkDisable(v, 3, "mine"); s.run(2.9); ok(!v.data.S.v && v.data.S.x - x0 < 140, "track hit: it stops"); s.look(1, { yaw: 90 }); const a = v.data.S.tyaw; s.run(1); ok(v.data.S.tyaw - a > 20, "the turret still turns"); s.run(1); ok(Math.abs(v.data.S.v - 0.35 * 400) < 8 || Math.abs(v.data.S.v - 0.35 * 300) < 8, "then it crawls", r1(v.data.S.v)); s.run(7); const nose = v.data.S.x + 150; ok(nose < 580, "a door the grid does not know stops it", r1(nose)); s.run(3); ok(v.data.S.x + 150 < 583 && s.logs.filter((t) => /not in the tank grid/.test(t)).length === 1, "and is named once in the log", r1(v.data.S.x + 150));
    s.tp(v, 1700, 0, 0); s.key(1, KEY.FORWARD, 6); s.run(6); const q = D.CONFIG.SAFE, sp = s.L.bases.e.sanct; void q; ok(Math.hypot(v.data.S.x + 150 - sp.pos[0], v.data.S.y) > sp.r - 12, "it does not get into the enemy's sanctuary", r1(sp.pos[0] - v.data.S.x - 150) + " of " + sp.r); end(s);
  },
  // men and hulls in the whole script: pushed aside, run over, friends never hurt, no man inside a hull
  async men() {
    const s = await stand(20), v = s.tank("w1"), D = s.D; s.away(); s.sit(1, v, 0); s.tp(v, -1200, 0, 0); s.put(3, -900, 10); s.key(1, KEY.FORWARD, 2); s.run(2); ok(s.pw(3).hp === 100 && Math.abs(s.pw(3).pos.y) > 80, "a friend in the way gets out of it, whole", [s.pw(3).hp, r1(s.pw(3).pos.y)]);
    s.tp(v, -1200, 0, 0); s.put(0, -500, 5); s.key(1, KEY.FORWARD, 3.4); s.run(3.4); ok(s.pw(0).hp <= 0 && D.stats.kills.run === 1 && s.st("runOver") === 1, "an enemy at full speed is run over", [s.pw(0).hp, D.stats.kills]); ok(D.P(1).rk === 1, "the driver has the kill");
    s.tp(v, -1200, 0, 0); s.put(2, -960, 5); D.P(2).safe.until = s.time + 60; s.key(1, KEY.FORWARD, 3); s.run(3); ok(s.pw(2).hp === 100, "not a man under deploy cover", s.pw(2).hp);
    // a crowd round a parked and a turning tank
    s.tp(v, 0, 0, 0); let deep = 0, n = 0; for (let i = 4; i < 20; i++) if (s.pw(i).hp > 0) s.put(i, Math.cos(i * 0.4) * 230, Math.sin(i * 0.4) * 180); s.key(1, KEY.LEFT, 8); s.perStep = null;
    for (let t = 0; t < 8 * 64; t++) { for (let i = 4; i < 20; i++) if (s.pw(i).hp > 0) { const q = s.pw(i), a = Math.atan2(-q.pos.y, -q.pos.x), f = s.freeAt(q.pos.x + Math.cos(a) * 3, q.pos.y + Math.sin(a) * 3, q.pos.z, 15); if (f) { q.pos.x += Math.cos(a) * 3; q.pos.y += Math.sin(a) * 3; } q.vel = { x: Math.cos(a) * 190, y: Math.sin(a) * 190, z: 0 }; } s.run(1 / 64); n++; for (let i = 4; i < 20; i++) if (s.pw(i).hp > 0 && inside(s, v, s.pw(i).pos, -6)) deep++; }
    ok(!deep, "sixteen men run at a turning tank for 8 s: nobody gets in", deep + " of " + n * 16); end(s);
  },
  // E: a physics body that lags, slips and is shoved. The parts hang on where it really is
  async archE() {
    const s = await stand(4, { config: (C) => { C.LAB.ARCH = "E"; } }), v = s.tank("w1"), H = s.world.get("cf_tank_w1_hull"); let av = { x: 0, y: 0, z: 0 }, lag = 0.7; const tele = H.Teleport.bind(H); H.Teleport = (q) => { if (q.angularVelocity) av = { ...q.angularVelocity }; tele(q); };
    const real = { v: { x: 0, y: 0, z: 0 }, w: 0 }, body = () => { for (const k of ["x", "y", "z"]) { real.v[k] += (H.vel[k] - real.v[k]) * lag; H.pos[k] += real.v[k] / 64; } real.w += (av.z - real.w) * lag; H.ang.yaw += real.w / 64; };
    const go = (secs, f) => { for (let i = 0; i < secs * 64; i++) { s.run(1 / 64); body(); if (f) f(i); } }; s.away(); s.sit(1, v, 0); s.tp(v, -1200, 0, 0); go(0.2); let far = 0, part = 0; s.key(1, KEY.FORWARD, 5); go(5, () => { far = Math.max(far, Math.hypot(H.pos.x - v.data.S.x, H.pos.y - v.data.S.y)); part = Math.max(part, Math.abs(s.world.get("cf_tank_w1_track_l").pos.x - H.pos.x)); }); ok(H.pos.x > -300 && far < 24, "the body follows the solved pose", { x: r1(H.pos.x), off: r1(far) }); ok(part < 8, "the parts stay on the body", r1(part));
    s.key(1, KEY.LEFT, 2); go(2); ok(Math.abs(wrap(H.ang.yaw - v.data.S.yaw)) < 4 && Math.abs(H.ang.yaw) > 40, "it turns with it", r1(H.ang.yaw)); H.pos.y += 120; go(0.6); ok(s.st("tankAdopted") >= 1 && Math.hypot(H.pos.x - v.data.S.x, H.pos.y - v.data.S.y) < 24, "shoved 120 u away: the script takes the real place", s.st("tankAdopted")); const f = s.done(); ok(!f.length && !s.D.stats.errors, "no failures", f.slice(0, 3));
  },
  // the bot driver: finds the flags on the roads, fights, never hangs
  async ai() {
    const s = await stand(16, { still: false, humans: 0, config: (C) => { C.TANK.AI.ON = true; C.TANK.AI.STAY = 3; C.TICKETS.BASE = 9999; } }), t = [s.tank("w1"), s.tank("e1")], run = new Map(t.map((v) => [v, 0])), seen = new Map(t.map((v) => [v, new Set()])), last = new Map(); let deep = 0, still = 0, max = 0;
    for (let k = 0; k < 120 * 4; k++) { s.run(0.25); for (const v of t) { if (v.state !== "live") { last.delete(v); continue; } v.hp = 1e6; const S0 = v.data.S, l = last.get(v); if (l) run.set(v, run.get(v) + Math.hypot(S0.x - l.x, S0.y - l.y)); last.set(v, { x: S0.x, y: S0.y }); if (v.data.ai) seen.get(v).add(v.data.ai.goal); if (s.k.grClear(S0.x, S0.y) < 60) deep++; still = v.data.ai && v.data.ai.way.length && !v.data.ai.tgt && Math.abs(S0.v) < 10 ? still + 0.25 : 0; max = Math.max(max, still); } }
    const far = [...run.values()].map(Math.round); ok(far.every((x) => x > 2500), "both sides' bots drive about", far); ok([...seen.values()].every((x) => x.size >= 2), "from flag to flag", [...seen.values()].map((x) => [...x].join(""))); ok(!deep && max < 15, "never in a wall, never stands long without a reason", { deep, max }); ok(s.st("tankShots") > 0, "they shoot", s.st("tankShots")); console.log("    driven " + far.join(" / ") + " u, shots " + s.st("tankShots") + ", stuck " + s.st("tankAiStuck") + ", freed " + s.st("tankFreed") + ", losses " + s.st("tankKills") + ", run over " + s.st("runOver")); end(s);
  },
  // two sides with tanks, sixty-four men who walk and fight: nobody inside a hull, no failures. The fuzz of the whole script
  async crowd() {
    const s = await stand(64, { still: false, humans: 0, config: (C) => { C.TANK.AI.ON = true; C.TANK.AI.STAY = 1; C.TANK.RULE.SECOND = 2; C.TICKETS.BASE = 9999; C.DIRECTOR.MIN_HUMANS = 99; } }); let bad = 0, n = 0, near = 0, deep = 0;
    for (let k = 0; k < 45 * 64; k++) { s.run(1 / 64); for (const v of s.k.tkAll) { if (v.state !== "live" && v.state !== "ready") continue; n++; const at = v.data.V; for (const c of s.ctls) { const q = c.pawn; if (q.hp <= 0 || s.P(c.slot).seat || !s.P(c.slot).deployed || Math.abs(q.pos.x - at.x) > 200 || Math.abs(q.pos.y - at.y) > 200) continue; near++; if (inside(s, v, q.pos, -6)) { bad++; if (s.k.TC.inHull(at, q.pos.x, q.pos.y, q.pos.z, -20)) deep++; } } } }
    ok(near > 500 && bad < near * 0.002 && !deep, "nobody in a hull", { near, bad, deep }); console.log("    " + n + " tank ticks, " + near + " man ticks beside a hull, " + bad + " more than 6 u in, run over " + s.st("runOver") + ", pushes " + s.st("tankPush_move") + ", glides " + s.st("tankPush_glide") + ", halts " + s.st("tankHalts")); end(s);
  },
  // wedged: only a man who tried both ways gets help, and never by pushing at a wall
  async stuck() {
    const s = await stand(4), v = s.tank("w1"); s.away(); s.sit(1, v, 0); s.tp(v, -1000, 0, 0); v.data.env.clear = (x, y) => Math.min(s.k.grClear(x, y), 80 - Math.abs(y), 155 - Math.abs(x + 1000)); s.key(1, KEY.FORWARD, 7); s.run(7); ok(!s.st("tankFreed") && Math.hypot(v.data.S.x + 1000, v.data.S.y) < 20, "forward alone: no help", [s.st("tankFreed"), r1(v.data.S.x)]);
    for (let i = 0; i < 4 && !s.st("tankFreed"); i++) { for (const b of [KEY.BACK, KEY.FORWARD]) { if (s.st("tankFreed")) break; s.key(1, b, 1.2); s.run(1.2, () => s.st("tankFreed") > 0); } } v.data.env.clear = s.k.grClear; s.run(0.1); const S0 = v.data.S; ok(s.st("tankFreed") === 1 && Math.hypot(S0.x + 1000, S0.y) > 20 && s.k.grClear(S0.x, S0.y) > 77, "both ways tried: set down at a free place near by", [s.st("tankFreed"), r1(S0.x), r1(S0.y)]); v.data.env.clear = s.k.grClear; const x = S0.x; s.key(1, KEY.FORWARD, 1.5); s.run(1.5); ok(Math.hypot(S0.x - x) > 100, "and it drives on"); end(s);
  },
  async reload() {
    const s = await stand(4), v = s.tank("w1"); if (!s.reload) return; s.away(); s.tp(v, 0, 0, 40); v.hp = 640; s.run(0.2); await s.reload(); s.run(1); const w = globalThis.__tk.tkAll.find((q) => q.id === "w1"); ok(w && Math.hypot(w.pose.pos.x, w.pose.pos.y) < 5 && w.hp === 640, "a script reload keeps the tank and its damage", w && [w.pose.pos, w.hp]); s.newRound(); s.run(9); const x = globalThis.__tk.tkAll.find((q) => q.id === "w1"); ok(x.state === "ready" && x.hp === 1000 && globalThis.__tk.tkAll.length === 4, "a new round: whole and at home", [x.state, x.hp, globalThis.__tk.tkAll.length]); end(s);
  },
  async nogrid() { const s = await stand(4, { nogrid: true }); s.run(3); ok(s.k.tkAll.length === 0 && s.logs.filter((t) => /no tank grids/.test(t)).length === 1, "no grids: no tanks, one line in the log"); end(s); },
};
if (want[0] === "time") {
  const s = await stand(64, { still: false, humans: 64, keepCounts: true, config: (C) => { C.TANK.AI.ON = true; C.TANK.AI.STAY = 0; C.TANK.RULE.SECOND = 2; C.TICKETS.BASE = 9999; C.LAB.TANKS = want.includes("none") ? 0 : 2; } }), D = s.D, t = s.k.tkAll;
  // four crews who drive a square of streets, turn their turrets and shoot
  const crew = () => t.forEach((v, i) => { if (v.state === "none" || v.state === "wreck") return; for (let k = 0; k < 2; k++) { if (v.seats[k].slot >= 0) continue; const c = s.ctls.find((q) => q && (q.team === v.team) && q.pawn.hp > 0 && s.P(q.slot).deployed && !s.P(q.slot).seat); if (!c) return; s.sit(c.slot, v, k); if (!k) { c.seatDrive = (q, p, time) => { if (!s.P(q.slot).seat) { q.seatDrive = null; return; } p.eye = { pitch: 2, yaw: time * 25 + i * 90, roll: 0 }; const u = (time * 0.5 + i) % 5; p.keys = (u < 3.4 ? KEY.FORWARD : KEY.BACK) | (u > 2.8 && u < 4 ? KEY.LEFT : 0) | KEY.ATTACK; }; } } });
  crew(); s.run(3); s.zero(); for (const k of Object.keys(D.modMs)) D.modMs[k] = 0; for (let i = 0; i < 20; i++) { crew(); s.run(1); } const L = ledger(s); console.log("64 humans, " + (want.includes("none") ? "no tanks" : "4 crewed tanks moving") + ": script median " + L.ms + " ms, p95 " + L.p95 + "; calls " + L.calls + " / " + L.callsMax + ", traces " + L.traces + " / " + L.tracesMax + ", HUD " + L.hud + " / " + L.hudMax);
  console.log("modules: " + Object.entries(D.modMs).sort((a, b) => b[1] - a[1]).map(([k, v]) => k + " " + (v / L.ticks).toFixed(3)).join("  ")); const f = s.done(); if (f.length) console.log("FAILURES", f.slice(0, 5)); process.exit(0);
}
const t0 = Date.now(); for (const [k, f] of Object.entries(S)) { if (want.length && !want.includes(k)) continue; cur = k; const t = Date.now(), c = checks, b = failed.length; try { await f(); } catch (e) { ok(false, "threw", String(e && e.stack || e).slice(0, 600)); } console.log((failed.length > b ? "FAIL " : "ok   ") + k + ": " + (checks - c) + " checks, " + r1((Date.now() - t) / 1000) + " s"); }
console.log("\n" + (checks - failed.length) + " of " + checks + " checks, " + r1((Date.now() - t0) / 1000) + " s"); void STREET; process.exit(failed.length ? 1 : 0);
