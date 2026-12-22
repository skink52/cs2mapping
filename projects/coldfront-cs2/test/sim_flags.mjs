// who holds which flag for how long, who takes it, where men die: to find what makes the ground uneven. node test/zz_hold.mjs map=<layout.json> [swap=1] [seeds=4] [fight=2]
import path from "node:path"; import { makeSim } from "./engine.mjs"; import { makeCrews } from "./crews.mjs"; import { mapOf } from "./mapfile.mjs";
const o = Object.fromEntries(process.argv.slice(2).map((a) => a.split("="))), H = {}, C = {}, DEP = {}, tk = {}; let n = 0, diff = 0;
for (let i = 0; i < +(o.seeds || 4); i++) {
  const cr = makeCrews({ skill: 1 }), s = await makeSim({ ...mapOf(path.resolve(o.map), o.swap === "1"), seed: +(o.seed0 || 201) + i * 7, onTick: cr.tick, fight: +(o.fight || 2), norestart: true, config: (c) => { c.TANK.AI.ON = true; } });
  cr.bind(s); s.start(); s.fill(64, 64); const D = s.D, was = {}, dep = new Map(); let t = 0;
  while (!D.game.over && t < 1900) { s.run(1); t++; n++;
    for (const f of D.flags) { const k = f.id + f.owner; H[k] = (H[k] || 0) + 1; if (was[f.id] !== undefined && was[f.id] !== f.owner && f.owner) C[k] = (C[k] || 0) + 1; was[f.id] = f.owner; }
    for (const v of D.tkAll) if (v.state === "live") { const k = v.team + (v.pose.pos.x < v.pose.pos.y ? "n" : "s"); tk[k] = (tk[k] || 0) + 1; }
    for (const p of D.players.values()) { const d = dep.get(p.slot); if (p.deployed && !d) { const k = (p.spawnSel || "?") + p.team; DEP[k] = (DEP[k] || 0) + 1; } dep.set(p.slot, p.deployed); } }
  const r = D.stats.results[0]; diff += r.e - r.w; console.log("seed", i, r.e + ":" + r.w); s.done();
}
const sh = (k) => ((H[k] || 0) / n * 100).toFixed(0).padStart(3);
for (const f of "abcde") console.log(f, "east", sh(f + 2), "% west", sh(f + 3), "% | taken by east", C[f + 2] || 0, "west", C[f + 3] || 0);
console.log("deploys", JSON.stringify(DEP)); console.log("tank seconds", JSON.stringify(tk)); console.log("tickets east-west", diff);
