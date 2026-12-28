// The hooks between the script and a server, held against the frozen list test/hooks_frozen.json (docs/SERVER_HOOKS.md): nothing may be renamed, changed or missing; a build may add.
//   node test/test_hooks.mjs [catalog lines]      with the catalogue's Coldfront items (a list, or a file with "Items") these are compared too
// First the source, then the script on the mock engine with the stand-in plugin: every line it sends must fit the grammar. AI-generated (Claude) for skink52. "Simulated", never "works in game".
import fs from "node:fs";
import path from "node:path";
import { makeSim, ROOT } from "./engine.mjs";
import { synth } from "./layout_synth.mjs";
const F = JSON.parse(fs.readFileSync(path.join(ROOT, "test", "hooks_frozen.json"), "utf8")), T = 2, CT = 3;
let checks = 0; const failed = [], added = [], ok = (c, name, more) => { checks++; if (!c) { failed.push(name); console.log("  FAIL " + name + (more !== undefined ? " " + JSON.stringify(more) : "")); } return !!c; };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b), extra = (what, have, want) => { for (const x of have) if (!want.includes(x)) added.push(what + " " + x); };
// all of `want` is there; more is allowed and named
const holds = (what, have, want) => { ok(want.every((x) => have.includes(x)), what + ": all there", want.filter((x) => !have.includes(x))); extra(what, have, want); };
const src = Object.fromEntries(fs.readdirSync(path.join(ROOT, "src")).filter((f) => f.endsWith(".js")).map((f) => [f, fs.readFileSync(path.join(ROOT, "src", f), "utf8").replace(/^\s*\/\/.*$/gm, "")]));
const all = Object.values(src).join("\n"), find = (re) => [...new Set([...all.matchAll(re)].map((m) => m[1]))];

// ---- the source
holds("op", [...find(/srvSend\([^,;]+, "([a-z]+)"/g), ...find(/srvList\("([a-z]+)"/g)], [...F.ops.map, ...F.ops.player]);
holds("payload", find(/\bkind === "([a-z]+1?)"/g).filter((k) => /^(on|[a-z]1)$/.test(k)).concat(/kind !== "m1" && kind !== "w1"/.test(all) ? ["w1"] : []), F.payloads);
{ const lit = [...find(/srvEvent\([^,]+, "([a-z]+)"/g), ...find(/pay: \{ event: "([a-z]+)"/g), ...find(/pay: \{[^}]*assist: "([a-z]+)"/g), ...[...src["25_streak.js"].matchAll(/srvKill\([^;]*/g)].flatMap((m) => [...m[0].matchAll(/"([a-z]+)"/g)].map((x) => x[1]))]; ok(F.events.every((e) => lit.includes(e)), "every event is sent somewhere", F.events.filter((e) => !lit.includes(e))); extra("event in the source", new Set(lit), F.events); }
{ const how = /const STAT_HOW = \{([^}]*)\}/.exec(all)[1]; holds("how", [...new Set([...[...how.matchAll(/: "([a-z]+)"/g)].map((m) => m[1]), ...find(/\bsrc: "(mine)"/g), ...[...src["27_server.js"].split("function statGun")[1].split("\n}")[0].matchAll(/(?:return|\?|:) "([a-z]+)"/g)].map((m) => m[1])])], F.how); }
holds("input", [...all.matchAll(/OnScriptInput\((?:"([a-z_]+)"|CONFIG\.SERVER\.(IN_[A-Z]+))/g)].map((m) => m[1] || m[2]), ["IN_ON", "IN_MAIL", ...F.mapInternal]);
holds("cheat command", find(/RegisterCheatCommand\("([a-z_]+)"/g), F.cheats);
{ const body = src["90_main.js"].split('on("OnPlayerChat"')[1].split("\n});")[0], w = [...body.matchAll(/\bc === "([a-z]+)"/g)].map((m) => m[1]); holds("chat word", w, ["class", ...F.chat.other, ...F.chat.listenServerOnly]); }
ok(!/"!help"|c === "help"|c === "bots"/.test(all), "no !help and no !bots");

// ---- the settings, as the built script has them
const items = Object.entries(F.uniforms).map(([id, [side, keys]]) => ({ id, side, keys, model: "models/player/gmod/" + id + "/" + id + ".vmdl" }));
const pack = items.map((i) => i.id + ".skin." + i.side + "." + i.keys + "." + i.model.slice(7, -5) + ".map"), cache = [...items.map((i) => i.model), ...F.gunLooks];
const wear = { 1: { ct: { rifleman: "cfwpilot" } }, 3: { ct: { rifleman: "cfwnbc", crew: "cfwmp" } }, 0: { t: { rifleman: "cfeofficer" } }, 2: { t: { rifleman: "cfwpara" } }, 4: { t: { rifleman: "cfeghillie" } }, 5: { ct: { rifleman: "cfwnobody" } } };
const cfg = (C) => { C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.END = 2; C.PHASE.ROUND = 9999; C.AFK.TIME = 9999; C.SAFE.INTRUDER = 9999; C.TANK.RULE.FIRST = 1; C.SMALL.TANK = {}; C.TANK.PAD.SAFE_S = 0; };
const PARTS = JSON.parse(fs.readFileSync(path.join(ROOT, "models", "tanks", "parts.json"), "utf8")), syn = synth(), LAY = JSON.parse(JSON.stringify(syn.L)); LAY.models = LAY.models || {}; for (const w of ["w", "e"]) LAY.models["tank_" + w] = { ...LAY.models["tank_" + w], paints: PARTS["cf_tank_" + w].paints };      // the tanks' paints as in the real map
// the lines, as the server's console would see them: what the stand-in plugin is handed, or without one the script's own queue
const sim = async (plugin, more) => { const z = await makeSim({ still: true, seed: 3, cache, plugin, config: cfg, layout: LAY, boxes: syn.boxes, ground: syn.ground, ...more }); z.lines = []; if (z.plugin) { const was = z.plugin.line.bind(z.plugin); z.plugin.line = (t) => { const r = was(t); if (r) z.lines.push(t); return r; }; } else { const q = z.D.srv.queue, was = q.push; q.push = function (...a) { z.lines.push(...a); return was.apply(this, a); }; } return z; };
const s = await sim({ features: "skins-shop-credits-upgrades", guns: "1", pack, wear, paint: { 1: { ct: "cfwcity" }, 0: { t: "cfwcity" }, 2: { t: "cfeneon" } }, ups: { 1: { gun: 2, radar: 1, engine: 9 } } }), D = s.D, C = D.CONFIG, S = C.SERVER;
ok(same([S.CMD, C.SCRIPT, S.IN_ON, S.IN_MAIL, S.MAIL, S.PROTOCOL], [F.command, F.script, F.inputOn, F.inputMail, F.mailPrefix, F.protocol]) && C.NAME === F.map, "names and protocol");
ok(D.VERSION.split(".").map(Number).reduce((a, x) => a * 1000 + x, 0) >= F.version.split(".").map(Number).reduce((a, x) => a * 1000 + x, 0), "the version only goes up", D.VERSION);
ok(C.TEAMS[T] === F.sides.t && C.TEAMS[CT] === F.sides.ct, "sides"); holds("event", S.EVENTS, F.events); ok(S.EVENTS.length <= 18, "events fit one line");
for (const [k, v] of Object.entries(F.limits)) ok(S[k] === v, "limit " + k, S[k]);
holds("class", Object.keys(C.CLASSES), Object.keys(F.classes)); for (const [k, v] of Object.entries(F.classes)) ok(C.CLASSES[k].label === v.label && C.CLASSES[k].max === v.max, "class " + k);
holds("class word", Object.keys(C.CLASS_WORDS), F.chat.class.slice(1)); ok(!C.ADMINS.length, "no admins by name");
holds("cvar", C.CVARS, F.cvarsOnce); ok(F.cvarsWatched.every((k) => k in C.ROUNDCFG.ENFORCE), "watched cvars"); extra("watched cvar", Object.keys(C.ROUNDCFG.ENFORCE), F.cvarsWatched);
holds("upgrade", Object.keys(C.TANK.UP.TREE), Object.keys(F.upgrades));

// ---- the script with the stand-in plugin
s.start(); s.fill(12, 10); s.run(20);
const pl = s.plugin, lines = () => s.lines.filter((c) => c.startsWith("echo " + F.command + " ")).map((c) => c.slice(("echo " + F.command + " ").length)), H = F.how.join("|"), K = F.keys.join("|"), E = S.EVENTS.join("|"), ID = "[a-z][a-z0-9]{1,15}", IDS = ID + "(?:-" + ID + "){0,8}";
const GRAMMAR = [["hello", "-1 hello 1 [0-9.]+ 0 0 0 0 0 1"], ["ping", "-1 ping"], ["nomail", "-1 nomail"], ["round", "-1 round \\d+"], ["items skin", "-1 items skin (?:0|" + IDS + "(?: " + IDS + ")?)"], ["items vehicle", "-1 items vehicle " + IDS], ["events", "-1 events " + IDS + "(?: " + IDS + ")?"],
  ["ups", "-1 ups tank(?: [a-z][a-z0-9]*-[1-9]){1,15}"], ["ev kill", "\\d+ ev (?:" + F.killEvents.join("|") + ") 1 (?:" + H + ") (?:" + K + ")"], ["ev", "\\d+ ev (?!kill|gunkill)(?:" + E + ")(?: (?:[1-9]|1\\d|20))?"], ["wear", "\\d+ wear (?:t|ct)"], ["skin", "\\d+ skin models/[A-Za-z0-9_/-]+\\.vmdl"],
  ["refused skin", "\\d+ refused skin (?:" + K + ") " + ID + " [1-4]"], ["refused vehicle", "\\d+ refused vehicle tank " + ID + " [12]"], ["refused up", "\\d+ refused up [a-z][a-z0-9]* \\d+ [15]"], ["up", "\\d+ up tank [1-9]\\d{0,3}"]].map(([n, r]) => [n, new RegExp("^" + r + "$")]), seen = new Set();
const fits = (l) => { const g = GRAMMAR.find(([, r]) => r.test(l)); if (g) seen.add(g[0]); return !!g && +l.split(" ")[0] < 64 && l.length < 380; };
{ const L = lines(), at = (re) => L.findIndex((l) => re.test(l)); ok(L[0] === "-1 hello 1 " + D.VERSION + " 0 0 0 0 0 1", "hello first", L[0]); ok(at(/^-1 events /) > 0 && at(/^-1 items skin 0$/) > 0 && at(/^-1 items vehicle /) > 0 && at(/^-1 round \d+$/) > 0, "after `on`: events, round, items", L.slice(0, 8));
  ok(L.find((l) => l.startsWith("-1 events ")) === "-1 events " + S.EVENTS.slice(0, 9).join("-") + (S.EVENTS.length > 9 ? " " + S.EVENTS.slice(9).join("-") : ""), "the events line"); }
ok(same([...pl.items.get("skin")].sort(), items.map((i) => i.id).sort()), "all " + items.length + " uniforms taken"); { const v = [...(pl.items.get("vehicle") || [])]; holds("paint", v, Object.keys(F.vehicles.tank)); }
for (const [id, [side, skin]] of Object.entries(F.vehicles.tank)) { const q = s.L.models["tank_" + (side === "t" ? "e" : "w")].paints.find((x) => "cf" + (side === "t" ? "e" : "w") + x.id === id); ok(!!q && q.skins.clean === skin, "paint " + id + " is skin:" + skin, q && q.skins); }
{ const m = (i) => s.ctls[i].pawn.model, of = (id) => items.find((i) => i.id === id).model; ok(m(1) === of("cfwpilot") && m(3) === of("cfwnbc") && m(0) === of("cfeofficer"), "worn", [m(1), m(3), m(0)]); ok(![2, 4, 5].some((i) => /cf[we][a-z]+\.vmdl$/.test(m(i))), "wrong side, wrong class, unknown: the class uniform", [m(2), m(4), m(5)]); }
{ const r = pl.refused.map((x) => x.join(" ")).sort(), want = ["0 vehicle tank cfwcity 2", "1 up engine 9 5", "1 up radar 1 1", "2 skin rifleman cfwpara 2", "2 vehicle tank cfeneon 1", "4 skin rifleman cfeghillie 3", "5 skin rifleman cfwnobody 1"]; ok(same(r, want), "refused, each once, with its code", r); }
// guns: what each side is given, and the names on the screen
for (const [w, t] of [["t", T], ["ct", CT]]) { const have = {}; for (const k of Object.values(C.CLASSES).flatMap((c) => [c.kit, c.up]).filter(Boolean)) have[C.KITS[k].weapon[t]] = C.KITS[k].name[t]; have[C.PISTOL[t]] = ""; ok(Object.entries(F.guns[w]).every(([c, n]) => have[c] === n) && Object.keys(have).length === Object.keys(F.guns[w]).length, "guns of " + w, have); }
{ const w = JSON.stringify(C); ok(F.ownTools.every((c) => w.includes('"' + c + '"')), "launchers, torch and seat guns", F.ownTools.filter((c) => !w.includes('"' + c + '"'))); }
// words nobody knows change nothing, and get no answer
{ const n = lines().length, was = JSON.stringify([D.srv.on, [...D.skinItems.keys()]]); for (const x of ["z9.1.2", "s1.1.5.0.2.kill", "b1.1.rifle.0.15", "c1.0", "l1.0", "k1.1.1.0", "w1.99.ct.skin.0", "w1..ct.skin.0", "i1.x"]) pl.send(x); s.run(0.4); ok(JSON.stringify([D.srv.on, [...D.skinItems.keys()]]) === was && lines().slice(n).every((l) => /^-1 ping$/.test(l)), "foreign payloads: nothing", lines().slice(n)); }
// every deed by its own call
{ const a = s.ctls[1], n = pl.evs.length; for (const c of s.men()) if (!s.inLobby(c.slot)) s.put(c.slot, (c.slot - 6) * 70, 1110); s.run(0.05); for (const p of D.players.values()) p.safe.until = -1;
  const kill = (v, src) => { const p = s.ctls[v].pawn; p.hp = 100; D.P(v).deployed = true; D.P(v).safe.until = -1; D.scriptKill(p, a.pawn, src); }; const bot = s.men().find((x) => x.bot && x.team === T); for (const x of ["rocket", "aa", "mine", "tankshell", "roofmg", "run", "g25"]) kill(0, x); if (bot) kill(bot.slot, "rocket"); else ok(false, "no bot of the East"); s.run(1);
  const got = pl.evs.slice(n).filter((e) => e.slot === 1 && /kill/.test(e.name)).map((e) => [e.name, e.how, e.cls].join(" ")); ok(same(got, ["kill launcher rifleman", "kill aagun rifleman", "kill mine support", "kill tankgun crew", "kill tankmg crew", "kill runover crew", "gunkill gunship crew", "killbot launcher rifleman"]), "kill words", got); }
{ const v = D.vehs.find((q) => q.kind === "tank" && q.team === T && q.state === "ready"), n = pl.evs.length; if (ok(!!v, "a tank stands there")) { const dr = s.men().find((x) => x.team === T && !x.bot && x.slot !== 0 && x.pawn.hp > 0).slot; D.P(dr).deployed = true; ok(D.vehEnter(D.P(dr), s.ctls[dr].pawn, v, 0), "a driver"); D.vehDamage(v, 300, 3, "rocket", null); D.vehDamage(v, 9999, 1, "tankshell", null); s.run(1); const e = pl.evs.slice(n).map((x) => x.slot + " " + x.name); ok(e.includes("1 tank") && e.includes("3 tankassist") && e.includes("1 kill"), "tank, tankassist and its driver", e); } }
{ const n = lines().length; for (const x of ["!help", "!shop", "!rtv", "!bots", "!skin"]) s.chat(1, x); s.run(0.3); ok(!s.says.length && !lines().slice(n).some((l) => !/ping/.test(l)), "a word of the server's other plugins: no answer"); }
s.run(12); { const L = lines(), odd = L.filter((l) => !fits(l)); ok(!odd.length, "every line fits the grammar", odd.slice(0, 5)); ok(!pl.stats.bad && !pl.stats.skinOnDead && pl.stats.pings > 0, "no bad line, no model on a dead man", pl.stats); }
{ const x = GRAMMAR.map(([n]) => n).filter((n) => !seen.has(n) && n !== "nomail"); ok(!x.length, "every kind of line was sent", x); const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 4)); }
// the plugin of today (no upgrades) never hears the words of the proposal; no plugin: four hellos and silence
{ const z = await sim({ features: "skins-shop-credits", pack }); z.start(); z.fill(6, 6); z.run(30); ok(!z.lines.some((c) => /cf_evt \S+ (ups|up|refused up)\b/.test(c)) && !z.plugin.stats.bad, "without `upgrades`: no word of them"); ok(!z.done().length, "clean"); }
{ const z = await sim(null); z.start(); z.fill(6, 6); z.run(90); const L = z.lines.filter((c) => /cf_evt/.test(c)); ok(L.length === 1 + F.limits.HELLO_MAX && L.every((l) => / hello /.test(l)), "no plugin: one hello as the script starts, three from the round start on, then silence", L); ok(!z.done().length, "clean"); }

// ---- the catalogue
const file = process.argv[2]; if (file) {
  const raw = JSON.parse(fs.readFileSync(file, "utf8")), I = (Array.isArray(raw) ? raw : raw.Items).filter((i) => (i.Maps || []).includes("coldfront")), u = I.filter((i) => i.Kind === "skin"), v = I.filter((i) => i.Kind === "vehicle");
  if (u.length) { ok(same(u.map((i) => i.Id).sort(), items.map((i) => i.id).sort()), "the catalogue's uniforms"); for (const i of u) { const w = F.uniforms[i.Id]; ok(!!w && i.Side === w[0] && i.Keys.join("-") === w[1] && i.Value === "models/player/gmod/" + i.Id + "/" + i.Id + ".vmdl" && i.Source === "map" && i.Height >= 66 && i.Height <= 80 && i.Name.length <= 40, "catalogue " + i.Id, i); } }
  if (v.length) { ok(same(v.map((i) => i.Id).sort(), Object.keys(F.vehicles.tank).sort()), "the catalogue's paints"); for (const i of v) { const w = F.vehicles.tank[i.Id]; ok(!!w && i.Side === w[0] && i.Value === "skin:" + w[1] && same(i.Keys, ["tank"]), "catalogue " + i.Id, i); } }
  console.log("catalogue: " + u.length + " uniforms, " + v.length + " paints compared");
}
if (added.length) console.log("new since the freeze (allowed; add them to the list): " + added.join(", "));
console.log(failed.length ? failed.length + " of " + checks + " FAILED" : "all " + checks + " checks passed"); process.exit(failed.length ? 1 : 0);
