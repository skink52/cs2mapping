// How full do the HUD's layout copies get in a long game? 64 people for 45 minutes with crews at the tanks, tubes, anti-air guns and in the gunship (test/crews.mjs), men who leave and others on their slots.
//   node test/sim_hud_size.mjs [mins=45 | secs=2700] [players=64] [copies=32] [map=<layout.json>] [seed=7] [churn=20: a man leaves every n s]
// Counted by the stand-in as mg_monsoon read it from server.dll (26 Dec 2026): a class entry stays until the map changes. The bytes an entry takes (5) are a guess between 4 and 6; the server
// crashes near 16 KB a copy (IRONFRAME's box, 24 Nov 2026). AI-generated (Claude) for skink52. "Simulated", never "works in game".
import path from "node:path";
import { makeSim, KEY } from "./engine.mjs";
import { makeCrews } from "./crews.mjs";
import { mapOf } from "./mapfile.mjs";
const opt = Object.fromEntries(process.argv.slice(2).filter((a) => a.includes("=")).map((a) => [a.slice(0, a.indexOf("=")), a.slice(a.indexOf("=") + 1)]));
const MINS = opt.secs ? +opt.secs / 60 : +(opt.mins || 45), N = +(opt.players || 64), CH = +(opt.churn || 20), cr = makeCrews();
const s = await makeSim({ ...(opt.map ? mapOf(path.resolve(opt.map), false) : {}), seed: +(opt.seed || 7), onTick: cr.tick, fight: 0.55, hudCopies: +(opt.copies || 32), config: (C) => { C.AFK.TIME = 1e9; } });
cr.bind(s); s.start(); s.fill(N, N); const D = s.D; let left = 0;
const weigh = () => { const o = []; for (const [n, L] of s.hudKept) { let b = L.cls.size * 5; for (const x of L.names) b += x.length + 1; for (const v of L.txt.values()) b += v + 6; o.push([b, L.cls.size, n]); } return o.sort((a, b) => b[0] - a[0]); };
// two men on every motorbike, new ones when it is empty: their card and their sight
const bikes = (t) => { for (const v of D.vehs) if (v.kind === "bike" && (v.state === "ready" || v.state === "live")) for (let k = 0; k < 2; k++) { const c = s.ctls[v.seats[k].slot]; if (c) { s.key(c.slot, k ? KEY.ATTACK : KEY.FORWARD | [0, KEY.LEFT, KEY.RIGHT][t % 3], 0.7); if (t % 40 === 0) D.vehLeave(D.P(c.slot), c.pawn, "yield"); continue; } const q = s.ctls.find((x) => x && !x.gone && x.team === v.team && x.pawn.hp > 0 && D.P(x.slot).deployed && !D.P(x.slot).seat && x.slot % 8 === t % 8); if (q) D.vehEnter(D.P(q.slot), q.pawn, v, k); } };
for (let t = 1; t <= MINS * 60; t++) {
  bikes(t);
  s.run(1); if (CH && t % CH === 0) { const i = (left * 23) % N; left++; if (s.ctls[i] && !s.ctls[i].gone) { const team = s.ctls[i].team; s.leave(i); s.run(0.5); s.join(i, false, team); } }
  if (t % 300 === 0 || t === MINS * 60) { const w = weigh(); console.log(String(t / 60).padStart(4) + " min: fullest copy " + w[0][0] + " B, " + w[0][1] + " class entries; middle " + w[w.length >> 1][0] + " B; the script counts " + Math.max(...D.hqBytes) + " (limit " + D.CONFIG.HUD.BYTES + "), refused " + D.hqStat.dropped + "; rounds " + D.stats.results.length); }
}
const by = {}; for (const L of s.hudKept.values()) for (const k of L.cls) { const [, q] = k.split(" "), id = q.split("#")[0]; by[id] = (by[id] || 0) + 1; }
console.log("entries by panel: " + Object.entries(by).sort((a, b) => b[1] - a[1]).slice(0, 14).map(([k, v]) => k + " " + v).join(", "));
const f = s.done(), w = weigh()[0][0], own = Math.max(...D.hqBytes); if (f.length) console.log("engine: " + f.slice(0, 5).join("\n"));
const ok = w <= D.CONFIG.HUD.BYTES && own >= w * 0.98 && !f.length; console.log(ok ? "ok: under the limit, and the script's count is not too low (simulated)" : "FAIL"); process.exit(ok ? 0 : 1);
