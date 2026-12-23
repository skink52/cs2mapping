// town_trial.test.mjs: the tank trial of the real map (tools/make_trial.mjs) in the mock engine, on the synthetic layout. Simulated: says nothing about CS2.
//   node lab/test/town_trial.test.mjs [--root <project folder>]        AI-generated (Claude)
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { ROOT, LAB } from "../tools/build_real.mjs";
import { trial } from "../tools/make_trial.mjs";
const url = (f) => pathToFileURL(f).href, src = fs.readFileSync(path.join(ROOT, "test", "engine.mjs"), "utf8").replace(/from "(\.[^"]+)"/g, (_, f) => 'from "' + url(path.join(ROOT, "test", f)) + '"').replace("fileURLToPath(import.meta.url)", "fileURLToPath(" + JSON.stringify(url(path.join(ROOT, "test", "engine.mjs"))) + ")")
  .replace("Console: strict({", "Console: strict({ RegisterCheatCommand: (n, f) => { sim.words = sim.words || {}; sim.words[n] = f; }, ").replace("Instance: strict({", "Instance: strict({ DebugScreenText: (c) => { sim.screen = sim.screen || new Set(); sim.screen.add(c.text); }, ");
const dir = path.join(LAB, "out", "trial"), eng = path.join(dir, "_engine_" + process.pid + ".mjs"); fs.mkdirSync(dir, { recursive: true }); fs.writeFileSync(eng, src); const { makeSim, KEY: K } = await import(url(eng)); fs.unlinkSync(eng);
let n = 0, bad = 0; const ok = (c, t) => { n++; if (!c) { bad++; console.log("FAIL " + t); } };
const s = await makeSim({ still: true, seed: 5, fake: { "90_main.js": trial(fs.readFileSync(path.join(ROOT, "src", "90_main.js"), "utf8").replace(/\r\n/g, "\n")) + "\nglobalThis.__tn = { tkAll, trNumbers, trS, trD, TR_ROCK };" } });
s.start(); s.run(3); s.join(0, false, 3, "tester"); const t0 = s.time; let sat = 0; const me = () => s.D.P(0), G = globalThis.__tn; for (let i = 0; i < 300 && !sat; i++) { s.run(0.1); if (me().seat) sat = s.time - t0; }
const v = G.tkAll.find((q) => q.id === "w1"), S = () => v.data.S; ok(sat > 0 && me().seat && me().seat.v === v && me().seat.i === 0, "seated by itself, after " + sat.toFixed(1) + " s"); ok(s.logs.some((l) => /TRIAL \{/.test(l)) && s.logs.some((l) => /trial seated at/.test(l)), "the lines the launcher waits for");
const x = [S().x, S().y], say = (t) => { s.chat(0, t); s.run(0.2); }; s.key(0, K.FORWARD, 3); s.run(3); ok(Math.hypot(S().x - x[0], S().y - x[1]) > 250, "W drives"); say("!speed less"); ok(Math.abs(G.trD.STREET - 260.87) < 0.1, "!speed less " + G.trD.STREET); say("!home"); ok(Math.hypot(S().x - x[0], S().y - x[1]) < 3 && !!me().seat, "!home");
say("!street"); ok(s.logs.some((l) => /NO SUCH WORD/.test(l)), "!street is a word of the yard only"); say("!cam far"); ok(v.seats[0].cam.back === (v.data.open ? 560 : 460), "!cam far"); say("!rock"); s.key(0, K.FORWARD, 1.5); s.run(3); ok(G.TR_ROCK.on, "!rock"); s.key(0, K.ATTACK, 0.1); s.run(1); say("!reset"); ok(G.trNumbers().STREET === 300 && !G.trNumbers().ROCK, "!reset");
s.key(0, K.USE, 0.06); s.run(0.6); ok(!me().seat, "E gets out"); s.run(4); ok(!me().seat, "and stays out"); say("!tank"); ok(!!me().seat, "!tank gets in");
s.team(0, 2); s.run(10); ok(me().team === 2 && me().seat && me().seat.v.id === "e1", "the other side gets its own tank"); s.run(60); ok(s.D.game.phase === "battle" && !!me().seat, "a minute later still there"); ok(!s.D.stats.errors, "script errors " + (s.D.stats.errors || 0));
const f = s.done(); for (const l of f.slice(0, 10)) console.log("  engine: " + l); ok(!f.length, "engine failures " + f.length); console.log((bad ? "FAILED " + bad + " of " : "passed ") + n + " checks, the town trial, script of " + ROOT + " (simulated)"); process.exit(bad ? 1 : 0);
