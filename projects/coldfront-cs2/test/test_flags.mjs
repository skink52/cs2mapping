// test_flags.mjs: the flags on their masts (src/60_conquest.js poleCloth, tickCloths, drawPole; CONFIG.FLAGS.CLOTH). AI-generated (Claude) for skink52. "Simulated", never "works in game".
//   node test/test_flags.mjs [secs=240]      1 the follower alone, against the 16 Hz flag count   2 whole battles: a map with the cloths, one from before them, a new round
import fs from "node:fs";
import path from "node:path";
import { makeSim, ROOT } from "./engine.mjs"; import { makeCrews } from "./crews.mjs";
const opt = Object.fromEntries(process.argv.slice(2).map((a) => a.split("="))), SECS = +(opt.secs || 240), T = 2, CT = 3; let bad = 0, checks = 0;
const ok = (c, m, more) => { checks++; if (!c) bad++; console.log((c ? "  ok   " : "  FAIL ") + m + (c || more === undefined ? "" : "  " + JSON.stringify(more))); return !!c; };

// 1 -------- the functions as they stand in the source, nothing else round them
const read = (f) => fs.readFileSync(path.join(ROOT, f), "utf8").replace(/\r/g, ""), src = read("src/60_conquest.js"), cut = (n) => { const i = src.indexOf("function " + n + "("), j = src.indexOf("\n", i); return src[j - 1] === "}" ? src.slice(i, j) : src.slice(i, src.indexOf("\n}\n", i) + 2); };
const CL = new Function("return " + /CLOTH: (\{.*\}),/.exec(read("src/02_cfg_game.js"))[1])();
const parts = (flags, log) => new Function("CONFIG", "flags", "log", `const T = 2, CT = 3, clampN = (x, a, b) => Math.max(a, Math.min(b, x)), v3 = (x, y, z) => ({ x, y, z }), logErr = (w, e) => { throw e; }, fire = () => { throw new Error("pole"); }, fireEnt = (e, i, v) => log.push(i + v);
  ${["poleTarget", "clothSkin", "clothPut", "tickCloths", "drawPole"].map(cut).join("\n")}\nreturn { drawPole, tickCloths };`)({ FLAGS: { CLOTH: CL } }, flags, log);
function climb(men, hz, size, leaveAt) {      // a flag of the East taken by the West; leaveAt: at this share the men go away and the bar runs back
  const log = [], z = [], f = { id: "a", owner: T, prog: 0, capTeam: 0, skin: -1, foot: { x: 5, y: 6, z: 100 }, size, h: 0, v: 0, sentH: 0, still: true, goal: null }; let calls = 0, flip = 0, top = 0, gone = false, t = 0;
  f.cloth = { Teleport: (o) => { f.at = o.position; }, Move: (o) => { calls++; f.at = o.position; } }; const X = parts([f], log); X.drawPole(f, true, 0); const secs = 48 / Math.min(4, men); let next = 0;
  for (; t < secs + 14; t += 1 / hz) {
    if (t >= next) { next += 4 / hz; const d = 4 / hz; if (t > 1 && f.owner === T) { if (!gone) { f.capTeam = CT; f.prog += d / secs; if (leaveAt && f.prog >= leaveAt) gone = true; if (f.prog >= 1) { f.owner = CT; f.prog = 0; f.capTeam = 0; flip = t; } } else { f.prog = Math.max(0, f.prog - 0.05 * 3 * d); if (!f.prog) f.capTeam = 0; } } X.drawPole(f, false, d); }
    X.tickCloths(1 / hz); z.push((f.at.z - 100) / size - (CL.TOP - CL.TRAVEL)); if (flip && !top && f.still) top = t;
  }
  const v = z.slice(1).map((q, i) => (q - z[i]) * hz), a = v.slice(1).map((q, i) => (q - v[i]) * hz), after = z.slice(-hz);
  return { log: log.join(" "), calls, flip, top, vmax: Math.max(...v.map(Math.abs)), amax: Math.max(...a.map(Math.abs)), low: Math.min(...z), high: Math.max(...z), end: z[z.length - 1], rest: after.every((q) => q === after[0]) && f.still, xy: f.at.x === 5 && f.at.y === 6 };
}
console.log("the follower alone");
for (const [men, hz, size] of [[1, 64, 1], [4, 64, 1], [4, 64, 0.55], [2, 30, 0.876], [4, 128, 1]]) {
  const r = climb(men, hz, size), n = men + " men, " + hz + " ticks, size " + size; console.log("       " + n + ": at the top " + (r.top - r.flip).toFixed(1) + " s after the capture, fastest " + r.vmax.toFixed(0) + " u/s, " + r.calls + " Moves");
  ok(r.log === "Skin1 Skin2", n + ": one change of colours", r.log); ok(r.low <= CL.FOOT + 1 && r.low >= -0.01, "  all the way down before the new colours", r.low); ok(Math.abs(r.end - CL.TRAVEL) < 0.1 && r.high <= CL.TRAVEL + 0.01 && r.rest, "  at the top, at rest, never over it", [r.end, r.high]);
  ok(r.vmax <= CL.MAX * 1.01 && r.amax < 300 + 0.12 * hz * hz, "  no jerk", [r.vmax, r.amax]); ok(r.top - r.flip < 4 && r.xy, "  up within 4 s of the capture", r.top - r.flip);
}
{ const r = climb(2, 64, 1, 0.4); ok(r.log === "Skin1" && Math.abs(r.end - CL.TRAVEL) < 0.1 && r.low > 20, "given up at 40 %: the same colours go up again", r); }
{ const r = climb(2, 64, 1, 0.7); ok(r.log === "Skin1 Skin2 Skin1" && Math.abs(r.end - CL.TRAVEL) < 0.1, "given up at 70 %: the new colours come down, the old go up", r.log); }

// 2 -------- whole battles on the stand-in engine
const SIZE = { a: 0.876, b: 0.876, c: 0.55, d: 1, e: 0.55 };
/** want: "cloth" the loose cloths move, "skin" the mast alone changes its colours. scale: what GetModelScale says ("no" = the engine has no such call) */
async function battle(name, { cloths = true, scale = "yes", want = "cloth", twice, n = 64 }) {
  const seen = { moves: 0, most: 0, tele: 0, skins: 0, poles: 0, restTicks: 0, ticks: 0, vmax: 0, colours: 0, wrong: [] }, S = {}; let s;
  const watch = () => {
    if (!s) return; seen.ticks++; let now = 0;
    for (const f of s.D.flags) {
      const e = s.world.get("cf_flagcloth_" + f.id), pole = s.world.get("cf_pole_" + f.id), q = S[f.id] || (S[f.id] = { m: 0, k: 0, o: f.owner }); if (pole && pole.last && pole.last.input !== "Skin") seen.wrong.push("input " + pole.last.input);
      if (f.owner !== q.o) { q.o = f.owner; seen.colours++; } if (!e) continue;
      const h = (e.pos.z - pole.pos.z) / SIZE[f.id]; if (h < CL.TOP - CL.TRAVEL - 0.1 || h > CL.TOP + 0.1) seen.wrong.push(f.id + " at " + h.toFixed(1)); if (Math.hypot(e.pos.x - pole.pos.x, e.pos.y - pole.pos.y) > 0.01) seen.wrong.push(f.id + " beside its mast");
      if (q.e === e && q.h !== undefined) { if (h !== q.h) now++; seen.vmax = Math.max(seen.vmax, Math.abs(h - q.h) * 64); } q.h = h; q.e = e;
      if (e.last && e.last !== q.last) { if (e.last.input !== "Skin") seen.wrong.push("the cloth got " + e.last.input); else { seen.skins++; if (h > CL.TOP - CL.TRAVEL + CL.FOOT + 3 && q.last && q.round === s.D.game.round) seen.wrong.push(f.id + " changed colours at " + h.toFixed(0)); } q.last = e.last; q.round = s.D.game.round; }
      // hanging still for 3 s: the right colours at the right height
      const g = f.owner && !f.prog ? { v: f.owner === T ? 1 : 2, h: CL.TOP } : !f.owner && !f.prog ? { v: 0, h: CL.TOP - CL.TRAVEL } : null; const key = g ? g.v + "/" + f.owner : ""; if (key !== q.key) { q.key = key; q.since = s.tick; }
      if (g && s.tick - q.since > 64 * 7 && (Math.abs(h - g.h) > 0.2 || !e.last || e.last.value !== g.v)) seen.wrong.push(f.id + " rests at " + h.toFixed(1) + " in " + (e.last && e.last.value) + ", wanted " + JSON.stringify(g));
    }
    seen.moves += now; seen.most = Math.max(seen.most, now); if (!now) seen.restTicks++;
  };
  const cr = makeCrews({ skill: 1 }); s = await makeSim({ seed: 11, fight: 2, onTick: (...a) => { cr.tick(...a); watch(); }, config: (C) => { C.PHASE.PREP_FIRST = 2; C.PHASE.PREP = 2; if (twice) { C.PHASE.ROUND = SECS / 2; C.PHASE.END = 4; } } });
  const own = s.makeWorld; s.makeWorld = () => {
    own(); if (!cloths) return;
    for (const f of s.L.flags) { const pole = s.world.get("cf_pole_" + f.id), e = new pole.constructor("cf_flagcloth_" + f.id, "prop_dynamic", { ...pole.pos, z: pole.pos.z + (CL.TOP - CL.TRAVEL) * SIZE[f.id] }); if (scale !== "no") e.GetModelScale = () => (scale === "yes" ? SIZE[f.id] : 1); s.world.set(e.name, e); }
  };
  s.makeWorld(); cr.bind(s); s.start(); s.fill(n, n); const fl = () => s.D.flags; s.run(SECS);
  const has = fl().filter((f) => f.cloth).length, W = [...new Set(seen.wrong)]; console.log("       " + name + ": " + JSON.stringify({ captures: s.D.stats.captures, moves: seen.moves, most: seen.most, vmax: +seen.vmax.toFixed(0), still: Math.round(100 * seen.restTicks / seen.ticks) + " %", rounds: s.D.game.rounds }));
  ok(!s.fails.length, name + ": no fault of the engine", s.fails.slice(0, 5)); ok(!W.length, "  every cloth where and how it should be", W.slice(0, 5)); ok(s.D.stats.captures > 0, "  flags were taken");
  { const L = s.logs.map(String).filter((l) => /flag cloth[^s]|error/i.test(l) && !/errors 0/.test(l)); ok(!L.length, "  no error in the log", L.slice(0, 3)); }; ok(s.logs.some((l) => String(l).includes("flag cloths: " + (want === "cloth" ? 5 : 0) + " of 5")), "  the log says how many cloths");
  if (want === "cloth") { ok(has === 5 && fl().every((f) => Math.abs(f.size - SIZE[f.id]) < 0.01), "  five cloths, their sizes read", fl().map((f) => f.size)); ok(seen.moves > 100 && seen.restTicks > seen.ticks * 0.05 && seen.vmax <= CL.MAX * 1.05, "  Move only while one travels", [seen.moves, seen.restTicks, seen.ticks, seen.vmax]); if (twice) ok(s.D.game.rounds >= 1, "  a second round came"); }
  else ok(!has && !seen.moves && fl().every((f) => { const q = s.world.get("cf_pole_" + f.id).last; return q && q.value === (f.skin === T ? 1 : f.skin === CT ? 2 : 0); }), "  no cloth: only the mast's colours change");
  s.done();
}
await battle("64 players, a map with the cloths", {});
await battle("a new round starts", { twice: true });
await battle("GetModelScale says 1", { scale: "one", n: 32 });
await battle("no GetModelScale", { scale: "no", n: 32 });
await battle("a map from before the cloths", { cloths: false, want: "skin", n: 32 });
console.log(bad ? bad + " of " + checks + " FAILED" : "all " + checks + " pass"); process.exitCode = bad ? 1 : 0;
