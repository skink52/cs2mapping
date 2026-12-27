// The shop's uniforms from end to end, offline: the lines of the server's catalogue (its "Items"), against what the generated map loads (cf_cache props) and the real script.
//   node test/test_shop_looks.mjs <catalog.json or a list of items> <gen>/mg_coldfront_entities.json
// Every uniform is worn once by a man of its side and of each of its classes. AI-generated (Claude) for skink52. "Simulated", never "works in game".
import fs from "node:fs";
import { makeSim } from "./engine.mjs";
const [cat, gen] = process.argv.slice(2); if (!gen) { console.log("usage: node test/test_shop_looks.mjs <catalog lines> <entities.json>"); process.exit(2); }
let checks = 0; const failed = [], ok = (c, name, more) => { checks++; if (!c) { failed.push(name); console.log("  FAIL " + name + (more !== undefined ? " " + JSON.stringify(more) : "")); } return !!c; };
const raw = JSON.parse(fs.readFileSync(cat, "utf8")), items = (Array.isArray(raw) ? raw : raw.Items).filter((i) => i.Kind === "skin" && i.Maps.includes("coldfront")), KEYS = ["rifleman", "sniper", "support", "crew"];
const props = JSON.parse(fs.readFileSync(gen, "utf8")).filter((e) => /^cf_cache_\d+$/.test(e.name || "")).sort((a, b) => a.name.slice(9) - b.name.slice(9)), cache = props.map((e) => e.model);
ok(items.length > 0 && new Set(items.map((i) => i.Id)).size === items.length, "items, each id once", items.length); ok(props.every((e, i) => e.name === "cf_cache_" + (i + 1)), "the cache props count on without a gap");
for (const i of items) {
  ok(/^[a-z][a-z0-9]{1,15}$/.test(i.Id) && i.Source === "map" && (i.Side === "ct" || i.Side === "t") && i.Id[2] === (i.Side === "ct" ? "w" : "e"), i.Id + ": id, side and source"); ok(i.Keys.length > 0 && i.Keys.every((k) => KEYS.includes(k)), i.Id + ": its classes", i.Keys);
  ok(cache.includes(i.Value), i.Id + ": the map loads its model", i.Value);
}
const onMap = cache.filter((m) => /\/cf[we][a-z0-9]+\.vmdl$/.test(m)); ok(onMap.every((m) => items.some((i) => i.Value === m)), "no uniform in the map that nobody can buy", onMap.filter((m) => !items.some((i) => i.Value === m)));
const pack = items.map((i) => [i.Id, "skin", i.Side, i.Keys.length === 4 ? "all" : i.Keys.join("-"), i.Value.slice(7, -5), "map"].join("."));
// one man wears one look for one class: even slots East, odd ones West
const jobs = items.flatMap((i) => i.Keys.filter((k) => k !== "crew").map((k) => [i, k]));
const rounds = []; for (const j of jobs) { const side = j[0].Side, r = rounds.find((q) => q.filter((x) => x[0].Side === side).length < 10) || (rounds.push([]), rounds[rounds.length - 1]); r.push(j); }
for (const r of rounds) {
  const wear = {}, who = [], n = { t: 2, ct: 1 }; for (const [i, k] of r) { const slot = n[i.Side]; n[i.Side] += 2; wear[slot] = { [i.Side]: { [k]: i.Id } }; who.push([slot, i, k]); }
  const s = await makeSim({ still: true, seed: 3, cache, plugin: { pack, wear }, config: (C) => { C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.END = 2; C.PHASE.ROUND = 9999; C.AFK.TIME = 9999; C.SAFE.INTRUDER = 9999; } });
  s.start(); s.fill(24, 24); s.run(1); for (const [slot, , k] of who) s.chat(slot, "!class " + k); s.run(14);
  ok([...(s.plugin.items.get("skin") || [])].length === items.length, "the script took every line", [...(s.plugin.items.get("skin") || [])].length);
  for (const [slot, i, k] of who) { const P = s.D.P(slot); if (P.cls !== k) { for (const p of s.D.players.values()) p.safe.until = -1; s.chat(slot, "!class " + k); s.run(1); } ok(P.cls === k && s.ctls[slot].pawn.model === i.Value, i.Id + " worn as " + k, [P.cls, s.ctls[slot].pawn.model]); }
  ok(!s.plugin.refused.length && !s.plugin.stats.bad && !s.plugin.stats.skinOnDead, "nothing refused, no bad line, never on a dead man", [s.plugin.refused, s.plugin.stats.bad]);
  const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 4));
}
console.log(failed.length ? failed.length + " of " + checks + " FAILED" : "all " + checks + " checks passed: " + items.length + " uniforms, " + jobs.length + " looks worn, " + cache.length + " cache props"); process.exit(failed.length ? 1 : 0);
