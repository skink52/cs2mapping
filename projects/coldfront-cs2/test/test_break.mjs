// test_break.mjs: wall sections that shells, rockets and tanks open, and props that blasts and machines break (src/48_break.js), on the synthetic street grid.
//   node test/test_break.mjs [echo]       AI-generated (Claude) for skink52. "Simulated", never "works in game".
import fs from "node:fs"; import path from "node:path";
import { makeSim, KEY, ROOT } from "./engine.mjs"; import { synth } from "./layout_synth.mjs";
const echo = process.argv.includes("echo"); let checks = 0, bad = 0;
const ok = (c, m, more) => { checks++; if (!c) bad++; console.log((c ? "  ok   " : "  FAIL ") + m + (c || more === undefined ? "" : "  " + JSON.stringify(more))); return !!c; };
const TAIL = "\nglobalThis.__b = { brkWalls, brkProps, brkClear, brkDist, brkTouch, grClear, grHeight, blast, TC, tkAll, tkPose, bkAll, v3, vehEnter: typeof vehEnter === 'function' ? vehEnter : null, glTrace, BR };";
async function stand(breach, props = [], o = {}) {
  const src = synth(), layout = JSON.parse(JSON.stringify(src.L)); layout.breach = breach;
  const s = await makeSim({ still: true, seed: 5, echo, stackOk: true, layout, boxes: src.boxes, ground: src.ground, plugin: null, fake: { "90_main.js": fs.readFileSync(path.join(ROOT, "src", "90_main.js"), "utf8") + TAIL },
    config: (C) => { C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.END = 2; C.PHASE.ROUND = 9999; C.AFK.TIME = 9999; C.LAUNCHER.BOT.ON = false; C.TANK.RULE.FIRST = C.SMALL.TANK.FIRST = 1; C.SAFE.INTRUDER = 9999; C.TANK.RULE.IDLE = 9999; if (o.config) o.config(C); } });
  const make = s.makeWorld;
  const put = (name, x, y, z) => {
    const any = [...s.world.values()].find((e) => e.cls === "prop_dynamic"), e = new any.constructor(name, "prop_dynamic", { x, y, z }); e.breaks = 0;
    e.FireInput = (q) => { if (!e.valid) throw new Error("dead"); if (q.input !== "Break") throw new Error("input " + q.input); e.breaks++; s.at((q.delay || 0) + 0.001, () => { e.valid = false; s.world.delete(name); }); }; s.world.set(name, e); return e;
  };
  s.makeWorld = (...a) => { const r = make(...a); breach.forEach((q, i) => { const n = String(i + 1).padStart(2, "0"); put("cf_brw_" + n, q[0], q[1], q[2]); put("cf_brh_" + n, q[0], q[1], q[2] - 70); }); props.forEach((q, i) => put("cf_brk_" + String(i + 1).padStart(3, "0"), ...q)); return r; };
  s.start(); s.fill(4, 4); s.run(7); s.k = globalThis.__b; for (const p of s.D.players.values()) p.safe.until = -1; s.wall = (i) => s.world.get("cf_brw_" + String(i).padStart(2, "0")); s.heap = (i) => s.world.get("cf_brh_" + String(i).padStart(2, "0")); return s;
}
const end = (s, m) => { const f = s.done(); ok(!f.length && !s.D.stats.errors, m + ": no engine failures, no script errors", [f.slice(0, 4), s.logs.filter((t) => /rror/.test(t)).slice(0, 2)]); };
// a free place on the synthetic streets with room for a tank all along x
const free = (k) => { for (let y = -1600; y <= 1600; y += 20) for (let x = -1400; x <= 1400; x += 50) { let c = 1; for (let d = -500; d <= 500 && c; d += 40) if (k.grClear(x + d, y) < 110) c = 0; if (c) return [x, y]; } return null; };

{ const s = await stand([]), k = s.k, at = free(k); console.log("a street without sections"); ok(!!at, "a straight street found", at); ok(k.brkWalls.length === 0 && k.grClear(at[0], at[1]) > 100, "no section: the ground is as it was"); k.blast({ pos: k.v3(at[0], at[1], 40), r0: 60, r1: 200, dmg: 60, by: 0, team: 2, src: "rocket" }); end(s, "nothing there");
  const [x, y] = at, z = k.grHeight(x, y), B = [[x, y, z, 90, 200, 18, 124], [x, y + 3000, z, 90, 132, 18, 124]], w = await stand(B, [[x - 330, y, z], [x - 330, y + 800, z], [x + 240, y, z]]), q = w.k; console.log("sections");
  ok(q.brkWalls.length === 2 && q.brkWalls.every((g) => g.up), "both found and whole"); ok(q.brkProps.length === 3, "three props found", q.brkProps.length);
  ok(Math.abs(q.grClear(x - 60, y) - 51) < 4 && q.grClear(x, y) <= -8, "the ground of the machines has the section in it", [q.grClear(x - 60, y), q.grClear(x, y)]);
  q.blast({ pos: q.v3(x - 12, y, z + 50), r0: 30, r1: 200, dmg: 60, by: 0, team: 2, src: "g40" }); ok(q.brkWalls[0].up, "one small shell does not open it", q.brkWalls[0].hp);
  q.blast({ pos: q.v3(x - 12, y, z + 50), r0: 30, r1: 200, dmg: 60, by: 0, team: 2, src: "hegrenade" }); ok(q.brkWalls[0].up && q.brkWalls[0].hp === 66, "what is not on the list does nothing", q.brkWalls[0].hp);
  q.blast({ pos: q.v3(x - 12, y, z + 700), r0: 60, r1: 200, dmg: 60, by: 0, team: 2, src: "rocket" }); ok(q.brkWalls[0].up, "a rocket high over it leaves it");
  const v = q.tkAll[0], id = [...w.D.players.values()].find((p) => p.team === v.team);
  if (!ok(!!v && !!id, "a tank and a man of its side")) process.exit(1);
  v.state = "ready"; Object.assign(v.data.S, q.TC.make ? {} : {}); 
  const drive = (vx, from) => { const S = v.data.S; v.state = "live"; v.seats[0].slot = id.slot; S.x = from; S.y = y; S.z = z; S.yaw = 0; S.v = vx; };
  drive(20, x - 190); w.D.mods.find((m) => m.name === "break").tick(); ok(q.brkWalls[0].up, "a tank that creeps up to it does not open it");
  drive(200, x - 400); w.D.mods.find((m) => m.name === "break").tick(); ok(q.brkWalls[0].up && v.data.S.v === 200, "nor one that is still far");
  drive(200, x - 190); w.D.mods.find((m) => m.name === "break").tick(); ok(!q.brkWalls[0].up && Math.abs(v.data.S.v - 110) < 1, "at speed it goes through and is slower after", v.data.S.v); ok(w.wall(1).breaks === 1, "the section was told to break, once", w.wall(1).breaks);
  ok(q.grClear(x, y) > 100, "the way is free", q.grClear(x, y)); ok(Math.abs(w.heap(1).GetAbsOrigin().z - z) < 0.1, "the rubble lies there", w.heap(1).GetAbsOrigin().z - z); ok(q.brkWalls[1].up, "the other section stands");
  const p2 = q.brkProps.find((g) => Math.abs(g.pos.x - (x - 330)) < 1 && Math.abs(g.pos.y - y) < 1); drive(200, x - 300); for (let i = 0; i < 6 && !p2.gone; i++) { w.D.mods.find((m) => m.name === "break").tick(); w.run(1 / 64); drive(200, x - 300); } ok(p2.gone, "a box under the tank breaks"); ok(!q.brkProps.find((g) => Math.abs(g.pos.y - y - 800) < 1).gone, "one 800 u aside does not");
  v.seats[0].slot = -1; v.state = "none";
  q.blast({ pos: q.v3(x + 200, y, z + 20), r0: 60, r1: 200, dmg: 60, by: 0, team: 2, src: "rocket" }); ok(q.brkProps.find((g) => Math.abs(g.pos.x - x - 240) < 1).gone, "a rocket breaks the box beside it");
  console.log("the next round"); w.newRound(); w.run(4); ok(q.brkWalls.length === 2 && q.brkWalls.every((g) => g.up && g.hp === 100) && q.grClear(x, y) < 0, "whole again", q.brkWalls.map((g) => g.up)); ok(w.heap(1).GetAbsOrigin().z < z - 60, "the rubble is under the ground again");
  q.blast({ pos: q.v3(x + 14, y + 20, z + 60), r0: 60, r1: 200, dmg: 60, by: 0, team: 2, src: "rocket" }); ok(!q.brkWalls[0].up, "one rocket on it opens it"); const tick = () => w.D.mods.find((m) => m.name === "break").tick();
  console.log("each means"); for (const [src, shots] of [["tankshell", 1], ["rocket", 1], ["mine", 1], ["g105", 1], ["crash", 1], ["g40", 3], ["g25", 0], ["coax", 0]]) {
    w.run(0.1); w.newRound(); w.run(4); let n = 0; while (n < 6 && q.brkWalls[0].up) { n++; q.blast({ pos: q.v3(x + 12, y + 30, z + 60), r0: 40, r1: 180, dmg: 60, by: 0, team: 2, src }); } ok(shots ? !q.brkWalls[0].up && n === shots : q.brkWalls[0].up && q.brkWalls[0].hp === 100, src + (shots ? " opens it with " + shots : " never opens it"), [n, q.brkWalls[0].hp]);
  }
  for (const team of [2, 3]) { w.run(0.1); w.newRound(); w.run(4); q.blast({ pos: q.v3(x + 12, y, z + 60), r0: 40, r1: 180, dmg: 60, by: 0, team, src: "rocket" }); ok(!q.brkWalls[0].up, "side " + team + " opens it alike"); }
  w.run(0.1); w.put(1, x, y); w.run(0.2); const c = w.ctls[1].pawn.pos; ok(Math.hypot(c.x - x, c.y - y) < 40, "a man stands in the gap", [c.x - x, c.y - y]); w.newRound(); w.run(4); const e = w.ctls[1].pawn.pos; ok(q.brkWalls[0].up && Math.hypot(e.x - x, e.y - y) > 60, "at the round start the section is back and he is at his spawn", [e.x - x, e.y - y]);
  q.blast({ pos: q.v3(x + 12, y, z + 60), r0: 40, r1: 180, dmg: 60, by: 0, team: 2, src: "rocket" }); w.run(0.2); w.D.mods.find((m) => m.name === "glass").load(); w.D.mods.find((m) => m.name === "break").load(); ok(!q.brkWalls[0].up && q.grClear(x, y) > 100 && q.brkWalls[1].up, "after a script reload the open one is known as open", [q.brkWalls.map((g) => g.up), q.grClear(x, y), !!w.wall(1)]); ok(Math.abs(w.heap(1).GetAbsOrigin().z - z) < 0.1 && Math.abs(q.brkWalls[0].home.z - (z - 70)) < 0.1, "and its rubble is where it was"); tick(); end(w, "sections");
  const m = await stand([], Array.from({ length: 30 }, (_, i) => [x + (i % 6) * 14, y + Math.floor(i / 6) * 14, z])); m.k.blast({ pos: m.k.v3(x, y, z + 20), r0: 60, r1: 300, dmg: 60, by: 0, team: 2, src: "rocket" }); ok(m.k.brkProps.filter((g) => g.gone).length === 8, "one blast in a heap of 30 boxes breaks eight", m.k.brkProps.filter((g) => g.gone).length); end(m, "boxes"); }
{ const s0 = await stand([]), at = free(s0.k), [x, y] = at, z = s0.k.grHeight(x, y); end(s0, "place"); console.log("what bullets broke before, and people who come back");
  const m = await stand([], Array.from({ length: 14 }, (_, i) => [x + i * 8, y, z])); for (const g of m.k.brkProps.slice(0, 8)) { g.ent.valid = false; m.world.delete(g.name); }
  m.k.blast({ pos: m.k.v3(x, y, z + 20), r0: 60, r1: 300, dmg: 60, by: 0, team: 2, src: "rocket" }); ok(m.k.brkProps.every((g) => g.gone), "eight broken by bullets do not use up the blast: the other six break at once", m.k.brkProps.filter((g) => !g.gone).length); end(m, "dead boxes");
  for (const answers of [true, false]) {
    const w = await stand([[x, y, z, 90, 200, 18, 124]], []); w.run(60); w.D.game.start -= 400; w.k.blast({ pos: w.k.v3(x + 12, y, z + 60), r0: 40, r1: 180, dmg: 60, by: 0, team: 2, src: "rocket" }); w.run(1); ok(!w.k.brkWalls[0].up, "open in the old battle");
    for (let i = 0; i < 64; i++) if (w.ctls[i] && !w.ctls[i].gone) w.leave(i); w.run(3); const n = w.cmds.length; w.fill(1, 0); let done = false; for (let i = 0; i < 80; i++) { w.run(0.1); if (answers && !done && w.cmds.slice(n).includes("mp_restartgame 1")) { done = true; w.run(1); w.newRound(); } }
    ok(w.cmds.slice(n).filter((c) => c === "mp_restartgame 1").length === 1, "CS2 is asked once for a new round", w.cmds.slice(n)); ok(w.k.brkWalls[0].up === answers && w.time - w.D.game.start < 30 && w.logs.some((t) => t.includes("CS2 made no new round")) === !answers, answers ? "CS2 answers: the wall is whole" : "no answer: the script starts alone", [w.k.brkWalls[0].up, w.time - w.D.game.start]); end(w, "came back " + answers);
  } }
console.log(bad ? bad + " of " + checks + " failed" : "all " + checks + " green (simulated)"); process.exit(bad ? 1 : 0);
