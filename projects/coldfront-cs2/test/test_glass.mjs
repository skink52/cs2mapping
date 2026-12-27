// test_glass.mjs: window panes in the way of rockets, shells, rounds, blasts and of what looks (src/44_glass.js) on the synthetic street grid.
//   node test/test_glass.mjs [echo]        node --jitless test/test_glass.mjs cost       AI-generated (Claude) for skink52. "Simulated", never "works in game".
import fs from "node:fs";
import path from "node:path";
import { makeSim, ledger, ROOT } from "./engine.mjs";
const argv = process.argv.slice(2), echo = argv.includes("echo"); let checks = 0, bad = 0;
const ok = (c, m, more) => { checks++; if (!c) bad++; console.log((c ? "  ok   " : "  FAIL ") + m + (c || more === undefined ? "" : "  " + JSON.stringify(more))); return !!c; };
const src = fs.readFileSync(path.join(ROOT, "src", "44_glass.js"), "utf8") + "\nglobalThis.__tg = { glTrace, glBlast, glPanes, glOf, blast, pjFire, hitscan, aiPickTarget, roster, tkAll, PJ, v3, laBackblast, traces: () => traceBy };";
const quick = (C) => {
  C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.END = 2; C.PHASE.ROUND = 9999; C.AFK.TIME = 9999; C.TANK.RULE.FIRST = 1; C.TANK.RULE.SECOND = 2; C.TANK.RULE.IDLE = 9999; C.SMALL.TANK = {}; C.SMALL.GUN = {}; C.SAFE.INTRUDER = 9999; C.TANK.PAD.SAFE_S = 0; C.LAUNCHER.BOT.ON = false; C.DIRECTOR.LEASH_IDLE = 9999;
};
// panes = [[x, y, height of the middle over the ground]], all looking along x. CS2 makes them anew every round; a broken one leaves the world a tick later
async function stand(n, panes, o = {}) {
  const s = await makeSim({ still: true, seed: 3, echo, plugin: null, fake: { "44_glass.js": src }, config: quick, ...o }), make = s.makeWorld;
  s.panes = panes; s.gone = new Set();
  s.glaze = () => s.panes.forEach(([x, y, h], i) => {
    const name = "cf_pane_" + String(i + 1).padStart(2, "0"), any = s.world.get("cf_boom") || [...s.world.values()].find((e) => e.cls === "prop_dynamic"), e = new any.constructor(name, "prop_dynamic", { x, y, z: s.ground(x, y, 0) + h });
    e.solid = [0.5, 22, -22, 22]; e.breaks = 0; e.FireInput = (q) => { if (!e.valid) throw new Error("dead"); if (q.input !== "Break") throw new Error("input " + q.input); e.breaks++; e.delay = q.delay || 0; s.at(e.delay + 0.001, () => { e.valid = false; s.gone.add(name); s.world.delete(name); }); };
    s.world.set(name, e); s.solids.push(e);
  });
  s.makeWorld = (...a) => { const r = make(...a); s.gone.clear(); s.glaze(); return r; };
  s.start(); s.fill(n, n); s.run(7); s.k = globalThis.__tg; for (const p of s.D.players.values()) p.safe.until = -1;
  s.pw = (i) => s.ctls[i].pawn; s.pane = (i) => s.world.get("cf_pane_" + String(i).padStart(2, "0")); s.whole = () => s.panes.length - s.gone.size; s.z = (x, y, h) => s.ground(x, y, 0) + h;
  for (const c of s.ctls) if (c && !c.gone) s.put(c.slot, (c.slot % 2 ? -1 : 1) * 2700, -500 + (c.slot >> 1) * 40); s.run(0.2); return s;
}
const end = (s, m) => { const f = s.done(); ok(!f.length && !s.D.stats.errors, m + ": no engine failures, no script errors", [f.slice(0, 4), s.logs.filter((t) => /rror/.test(t)).slice(0, 2)]); };
const P = (s, x, y, h) => s.k.v3(x, y, s.z(x, y, h)), shut = (s, slot, x, y) => { s.put(slot, x, y); s.run(0.1); };

if (!argv.includes("cost")) {
  const s = await stand(6, [[0, 0, 60], [40, 0, 60], [0, 500, 60], [90, 500, 60], [0, -500, 60]]), k = s.k, D = s.D; console.log("looking");
  ok(k.glPanes.length === 5, "all panes found, by number", k.glPanes.length);
  const A = P(s, -200, 0, 60), B = P(s, 200, 0, 60), t0 = k.glTrace("gun", { start: A, end: B, ignorePlayers: true }); ok(!t0.didHit && t0.fraction === 1 && s.whole() === 5, "two panes in a row: seen through, none broken", t0);
  shut(s, 1, 150, 0); const t1 = k.glTrace("gun", { start: A, end: B }); ok(t1.didHit && t1.hitEntity === s.pw(1) && Math.abs(t1.fraction - 334 / 400) < 0.004 && Math.abs(t1.end.x - 134) < 1, "a man behind two panes: the right share of the whole way", [t1.fraction, t1.end]);
  const sl = k.glTrace("gun", { start: P(s, -60, -130, 60), end: P(s, 60, 130, 60), ignorePlayers: true }); ok(!sl.didHit, "a slanting look", sl);
  const inside = k.glTrace("gun", { start: P(s, 0, 0, 60), end: B, ignorePlayers: true }); ok(!inside.didHit, "an eye inside a pane", inside);
  ok(k.glTrace("gun", { start: A, end: P(s, 1, 0, 60), ignorePlayers: true }).didHit === false, "a look that ends on the pane");
  const top = s.z(0, 0, 60); const pk = k.aiPickTarget(k.v3(-300, 0, top), 0, 60, 60, 60, 2, 2000); ok(pk && pk.slot === 1, "a gunner without a man finds the man behind the glass", pk && pk.slot); shut(s, 1, -2700, -500);

  console.log("flying through"); const fly = (o) => k.pjFire({ kind: "rocket", by: 0, team: 2, ...o });
  shut(s, 1, 420, 500); const hp = () => s.pw(1).hp, h0 = hp(); fly({ pos: P(s, -300, 500, 45), dir: k.v3(1, 0, 0) }); s.run(1.2);
  ok(s.gone.has("cf_pane_03") && s.gone.has("cf_pane_04"), "a rocket breaks both panes on its way", [...s.gone]); ok(hp() < h0, "and hits the man behind them", [h0, hp()]);
  ok(!s.gone.has("cf_pane_01") && s.pane(1).breaks === 0, "the panes 500 u aside stay");
  const before = k.PJ.list.length; k.hitscan({ pos: A, dir: k.v3(1, 0, 0), range: 400, by: 0, team: 2, dmg: 10, src: "coax", veh: 0 }); ok(s.pane(1).breaks === 1 && s.pane(2).breaks === 1, "a scripted round goes through and breaks them", [s.pane(1).breaks, s.pane(2).breaks, before]);
  k.hitscan({ pos: A, dir: k.v3(1, 0, 0), range: 400, by: 0, team: 2, dmg: 10, src: "coax", veh: 0 }); ok(s.pane(1).breaks === 1, "the next round of the same tick does not break them again"); s.run(0.1); ok(!s.pane(1), "gone a tick later");

  console.log("blast"); const c0 = s.pw(3).hp; shut(s, 3, 70, -500); k.blast({ pos: P(s, -60, -500, 45), r0: 60, r1: 200, dmg: 60, edge: 40, by: 0, team: 2, src: "rocket", cover: 0.1 });
  s.run(0.3); ok(s.gone.has("cf_pane_05"), "a blast breaks what is inside its radius"); ok(c0 - s.pw(3).hp > 30, "a pane is no cover", [c0, s.pw(3).hp]);

  console.log("the next round"); s.newRound(); s.run(4); ok(k.glPanes.length === 5 && k.glPanes.every((g) => !g.gone && g.ent.valid), "all back, new handles", k.glPanes.map((g) => g.gone)); end(s, "one map");
  const q = await stand(4, Array.from({ length: 99 }, (_, i) => [Math.floor(i / 11) * 4 - 20, (i % 11) * 46 - 230, 60])), n0 = q.k.glPanes.length; q.k.glBlast(P(q, 0, 0, 60), 400); const w = [...q.world.values()].filter((e) => e.breaks), last = Math.max(...w.map((e) => e.delay)); ok(n0 === 99 && w.length === 99, "99 panes in one blast", [n0, w.length]); ok(new Set(w.map((e) => e.delay.toFixed(4))).size > 90 && last > 1.3 && last < 1.8, "spread over " + last.toFixed(2) + " s"); q.run(3); ok(q.whole() === 0, "all gone", q.whole()); end(q, "99 panes");
  const e = await stand(4, []); ok(e.k.glPanes.length === 0, "a map without panes"); const te = e.k.glTrace("gun", { start: P(e, -200, 0, 60), end: P(e, 200, 0, 60) }); ok(te && !te.didHit, "a trace is a trace"); e.k.blast({ pos: P(e, 0, 0, 40), r0: 60, r1: 200, dmg: 60, by: 0, team: 2, src: "rocket" }); e.run(1); end(e, "no panes");
} else {
  const s = await stand(64, Array.from({ length: 81 }, (_, i) => [i * 40 - 1600, 300, 60])), k = s.k, run = (secs) => { s.zero(); s.run(secs); return ledger(s); }, a = run(8); let n = 0;
  const A = P(s, -300, 300, 60), B = P(s, -270, 300, 60), t = performance.now(); for (let i = 0; i < 2000; i++) { n += k.glTrace("gun", { start: A, end: B, ignorePlayers: true }).didHit ? 1 : 0; } const one = (performance.now() - t) / 2000;
  const u = performance.now(); for (let i = 0; i < 2000; i++) k.glBlast(P(s, 0, -3000, 60), 200); console.log("  64 men, 81 panes, nothing breaks: median tick " + a.ms + " ms, calls " + a.calls + "/" + a.callsMax + "; one look through a pane " + one.toFixed(4) + " ms, one blast without a pane near " + ((performance.now() - u) / 2000).toFixed(4) + " ms"); ok(n === 0, "looked through");
}
console.log(bad ? bad + " of " + checks + " failed" : "all " + checks + " green (simulated)"); process.exit(bad ? 1 : 0);
