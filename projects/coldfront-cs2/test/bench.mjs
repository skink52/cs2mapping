// Script time and engine calls a tick at 64 humans, against the ledger of docs/SCRIPT_PLAN.md section 14. CS2 runs scripts without a JIT, so
// this starts itself again with `node --jitless`.
//   node test/bench.mjs [secs=60] [humans=64] [nofake] [jit]     the base: men on foot and two anti-air guns, a stand-in gunship
//   node test/bench.mjs all [secs=60]                            all in: 4 crewed tanks, the real gunship with a gunner, tubes, anti-air guns (test/crews.mjs)
// 64 men who play (walk, fight, capture, die, buy, use what they pass), 2 of them on the anti-air guns, against the tests' fake gunship.
// "script ms" = think() without the stand-in's trace maths; the stand-in's own cost of the other calls is still in it. The PC is shared: read the
// median, and "quiet" (the best 5 s window's median) when something else was running. A round change is reported on its own.
// AI-generated (Claude) for skink52. "Simulated".
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
const argv = process.argv.slice(2), opt = (k, d) => { const a = argv.find((x) => x.startsWith(k + "=")); return a ? +a.slice(k.length + 1) : d; };
if (!process.execArgv.includes("--jitless") && !argv.includes("jit")) { const r = spawnSync(process.execPath, ["--jitless", fileURLToPath(import.meta.url), ...argv], { stdio: "inherit" }); process.exit(r.status || 0); }
const { makeSim, ledger, pct, KEY } = await import("./engine.mjs");
const { makeCrews } = await import("./crews.mjs");
const ALL = argv.includes("all"), secs = opt("secs", 60), N = opt("humans", 64), air = !ALL && !argv.includes("nofake"), cr = makeCrews({ off: !ALL }), GATE = ALL ? 2.3 : 1.4;
const G = `const GS_GUNS = ["g25", "g40", "g105"];
/** @type {any} */
let gsNow = { team: 2, hp: 1e9 };
function gsPose(t) { const O = LAYOUT.orbit, a = t * 2 * Math.PI / O.lap, ang = { pitch: 0, yaw: wrap180(a * R2D + 90), roll: 0 }; return { pos: v3(Math.cos(a) * O.r, Math.sin(a) * O.r, O.h), vel: v3(0, 0, 0), ang, B: angleBasis(ang) }; }
function gsSortie(p) { return "NO"; }
function gsWhy(p) { return "NO"; }
function gsNever(t) { return true; }
function gsCancel(p) { return false; }
function gsHit(p0, p1, t0, t1) { return null; }
function gsDamage(a, b, c) {}
function gsFlares() { return null; }
function gsPhase() { return { state: "orbit", left: 0, team: 2 }; }`;
const s = await makeSim({ seed: 2, keepCounts: true, onTick: cr.tick, fake: air ? { "40_gunship.js": G } : undefined, config: (C) => { C.PHASE.PREP_FIRST = 3; C.PHASE.ROUND = 9999; C.PERF.LINE = 9999; if (ALL) { C.TICKETS.BASE = 90000; C.TANK.RULE.SECOND = 2; C.TANK.RULE.FIRST = 0; C.TANK.RULE.RESPAWN = 5; C.GUNSHIP.RULES.FIRST = 0; C.STREAK.SEAT_FROM = 0; C.GUNSHIP.HP.BASE = 1e6; C.GUNSHIP.TIME.STATION = 9999; } } });
cr.bind(s);
s.start(); s.fill(N, N); s.run(12); const D = s.D;
if (ALL) { s.run(12); const p = D.P(0); D.stkGrant(p, "gunship"); D.stkTake(p, s.ctls[0].pawn, "gunship"); const at = s.L.bases.e.at; for (let k = 0; k < 26; k++) { if (!p.seat) s.put(0, at[0], at[1] - 200 + k * 9); s.run(1); } if (!p.seat) console.log("no gunner in the gunship"); }
let tanks = 0, up = 0;
const guns = () => { D.mounts.forEach((m, i) => { const slot = i * 2 + 1; if (m.slot < 0) { const p = D.P(slot), w = s.ctls[slot].pawn; if (p.deployed && !p.seat && w.hp > 0) D.mountTake(p, w, m); } if (m.slot >= 0) { const o = s.L.orbit, a = (s.time + 0.9) * 2 * Math.PI / o.lap, dx = Math.cos(a) * o.r - m.pivot.x, dy = Math.sin(a) * o.r - m.pivot.y, w = s.ctls[m.slot].pawn; w.eye = { pitch: -Math.atan2(o.h - m.pivot.z, Math.hypot(dx, dy)) * 57.3, yaw: Math.atan2(dy, dx) * 57.3, roll: 0 }; s.ctls[m.slot].noCheck = true; s.ctls[m.slot].seatDrive = (c, p, t) => { if ((t * 64 | 0) % 448 < 240) p.keys |= KEY.ATTACK; }; } }); };
s.zero(); s.countLog = []; const c0 = { ...D.stats }, win = []; let foot = 0, seat = 0, dead = 0, n = 0; for (const k of Object.keys(D.modMs)) D.modMs[k] = 0;
for (let k = 0; k < secs; k++) { const a = s.thinkMs.length; if (air) guns(); s.run(1); if (ALL) { tanks += D.tkAll.filter((v) => v.state === "live").length; if (D.gsNow) up++; } if (k % 5 === 4) win.push(pct(s.thinkMs.slice(-320), 0.5)); for (const r of D.roster) { n++; if (!r.alive || !r.p.deployed) dead++; else if (r.p.seat) seat++; else foot++; } }
const L = ledger(s), order = s.perTick.map((x, i) => [x[0], i]).sort((a, b) => b[0] - a[0]).slice(0, 3).map(([v, i]) => v + " (" + Object.entries(s.countLog[i]).sort((a, b) => b[1] - a[1]).slice(0, 6).map(([k, q]) => k + " " + q).join(" ") + ")");
const mods = Object.entries(D.modMs).sort((a, b) => b[1] - a[1]).map(([k, v]) => k + " " + (v / L.ticks).toFixed(3)).join("  ");
s.zero(); s.countLog = []; s.newRound(); s.run(0.6); const R = ledger(s), rTop = s.countLog[0];
console.log("bench: " + N + " humans, " + secs + " s, " + (process.execArgv.includes("--jitless") ? "jitless" : "with JIT") + ", men foot/seat/dead " + [foot, seat, dead].map((x) => (x / secs).toFixed(0)).join("/") + ", captures " + (D.stats.captures - c0.captures) + ", deaths " + (D.stats.deaths - c0.deaths));
if (ALL) console.log("all in: crewed tanks " + (tanks / secs).toFixed(1) + ", gunship up " + up + " of " + secs + " s, missiles " + (D.stats.missiles - (c0.missiles || 0)) + ", rockets " + (D.stats.rockets - (c0.rockets || 0)) + ", shells " + (D.stats.tankShots - (c0.tankShots || 0)) + ", anti-air rounds " + (D.stats.aaRounds - (c0.aaRounds || 0)));
console.log("script ms: median " + L.ms + "  p95 " + L.p95 + "  max " + L.max + "  quiet " + Math.min(...win).toFixed(3) + "   (gate: " + (ALL ? "all in" : "base") + " median " + GATE + ")");
console.log("calls: average " + L.calls + "  worst " + L.callsMax + "   (gate 400 / 800)   traces " + L.traces + " / " + L.tracesMax + " (40)   HUD " + L.hud + " / " + L.hudMax + " (64)");
console.log("by kind: " + Object.entries(L.by).sort((a, b) => b[1] - a[1]).map(([k, v]) => k + " " + v).join("  ")); console.log("busiest ticks: " + order.join("; ")); console.log("modules (ms, mean, stand-in's traces included): " + mods);
console.log("round change: worst tick " + R.callsMax + " calls, " + R.max + " ms (" + Object.entries(rTop).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([k, v]) => k + " " + v).join(" ") + ")");
const f = s.done(); if (f.length) console.log("FAILURES " + f.join(" | ").slice(0, 900));
const bad = [L.ms > GATE && Math.min(...win) > GATE && "ms", L.calls > 400 && "calls", L.callsMax > 800 && "worst tick", R.callsMax > 800 && "round change", L.tracesMax > 40 && "traces", L.hudMax > 64 && "HUD", f.length && "failures"].filter(Boolean); console.log(bad.length ? "OVER THE GATE: " + bad.join(", ") : "inside every gate (simulated)"); process.exit(bad.length ? 1 : 0);
