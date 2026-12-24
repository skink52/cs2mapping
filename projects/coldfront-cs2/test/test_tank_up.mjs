// What a server's shop may change on a tank (src/34_tank_up.js, docs/SERVER_TANK.md): paint, upgrades, refusals, limits, seats, respawn, a plugin that goes away, lines nobody can read.
//   node test/test_tank_up.mjs [<scenario>...] [echo]
// The plugin is test/mock_plugin.mjs: the real one does not speak "upgrades" yet. AI-generated (Claude) for skink52. "Simulated", never "works in game".
import fs from "node:fs";
import path from "node:path";
import { makeSim, KEY, ROOT } from "./engine.mjs";
import { synth } from "./layout_synth.mjs";
const argv = process.argv.slice(2), echo = argv.includes("echo"), want = argv.filter((a) => a !== "echo"), T = 2, CT = 3;
let checks = 0, cur = ""; const failed = [];
const ok = (c, name, more) => { checks++; if (!c) { const t = cur + ": " + name + (more !== undefined ? " (" + JSON.stringify(more) + ")" : ""); failed.push(t); console.log("  FAIL " + t); } return !!c; };
const r2 = (x) => Math.round(x * 100) / 100, near = (a, b, d) => Math.abs(a - b) <= d;
const PARTS = JSON.parse(fs.readFileSync(path.join(ROOT, "models", "tanks", "parts.json"), "utf8")), PAINTS = { w: PARTS.cf_tank_w.paints, e: PARTS.cf_tank_e.paints }, look = (s, id) => PAINTS[s].find((q) => q.id === id);
const SRC = fs.readFileSync(path.join(ROOT, "src", "33_tank.js"), "utf8") + "\nglobalThis.__tu = { TC, tkAll, taApply, tkPose, tkDisable, tkRepair, tkHurtBy, tkReloadFrac, grHeight, grClear, v3, up: (v, k) => tankUp(v, k), factors: (l) => tuFactors(l), srvLost: () => srvLost() };";
const ALL = { armour: 3, gun: 3, turret: 3, engine: 3, tracks: 3, repair: 3 }, FULL = "skins-shop-credits-upgrades";
// slots: even = East (t), odd = West (ct)
async function stand(n, o = {}) {
  const y = synth(), L = JSON.parse(JSON.stringify(y.L)); L.models = L.models || {}; if (!o.bare) for (const s of ["w", "e"]) L.models["tank_" + s] = { ...(L.models["tank_" + s] || {}), paints: PAINTS[s] };
  const s = await makeSim({ still: true, seed: 3, echo, layout: L, boxes: y.boxes, ground: y.ground, plugin: { features: FULL, ...(o.plugin || {}) }, ...(o.sim || {}), fake: { "33_tank.js": SRC }, config: (C) => { C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.ROUND = 9999; C.AFK.TIME = 9999; C.TANK.RULE.FIRST = 1; C.SMALL.TANK = {}; C.SMALL.GUN = {}; C.SAFE.INTRUDER = 9999; C.TANK.PAD.SAFE_S = 0; C.TANK.HOG.BASE = C.TANK.HOG.IDLE = 9999; if (o.config) o.config(C); } });
  const k = s.k = globalThis.__tu; s.start(); s.fill(n, o.humans === undefined ? n : o.humans); s.run(9); s.bare = () => { for (const p of s.D.players.values()) p.safe.until = -1; }; s.bare(); s.run(0.1);
  s.pw = (i) => s.ctls[i].pawn; s.P = (i) => s.D.P(i); s.tank = (id) => k.tkAll.find((v) => v.id === id); s.st = (q) => s.D.stats[q] || 0; s.pl = s.plugin;
  s.tp = (v, x, yy, yaw) => { v.pose.pos = k.v3(x, yy, k.grHeight(x, yy)); k.taApply.reset(v, { x, y: yy, z: v.pose.pos.z, yaw }); k.tkPose(v, 1); v.boxAt = -1; };
  s.sit = (i, v, seat) => { const r = s.D.vehEnter(s.P(i), s.pw(i), v, seat); s.run(0.3); return r; }; s.out = (i) => { s.D.vehLeave(s.P(i), s.pw(i), "deploy"); s.run(0.2); };
  s.away = () => { for (const c of s.ctls) if (c && c.pawn.hp > 0 && !s.P(c.slot).seat) s.put(c.slot, (c.slot % 2 ? -1 : 1) * 2700, -500 + (c.slot >> 1) * 40); s.run(0.1); }; s.away();
  // the skin each part was sent last
  s.skin = (id, part) => { const e = s.world.get("cf_tank_" + id + "_" + part), l = e && e.last; return l && l.input === "Skin" ? l.value : undefined; }; s.body = (id) => ["hull", "turret", "barrel", "roof_mg"].map((q) => s.skin(id, q)).join();
  s.wears = (id, paint, dmg) => { const q = look(id[0], paint), n = dmg ? q.skins.dmg : q.skins.clean; return s.body(id) === [n, n, n, n].join(); };
  s.belts = (id, paint) => { const q = look(id[0], paint).tracks; return ["track_l", "track_r"].every((t) => { const n = s.skin(id, t); return n === q.blur || (n >= q.base && n < q.base + 8); }); };
  s.again = (v) => { s.D.vehKill(v, -1, ""); v.timers.spawnAt = 0; for (let i = 0; i < 8 && v.state !== "ready"; i++) { s.D.CONFIG.TANK.RULE.WRECK = 0.1; v.timers.spawnAt = 0; s.run(1); } s.away(); return v.state === "ready"; };
  s.no = () => s.pl.refused.map((r) => r.join(" ")).join("; ");
  return s;
}
const end = (s, bad = 0) => { const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 5)); ok(!s.D.stats.errors, "no script errors", s.logs.filter((t) => /error/.test(t)).slice(0, 3)); if (s.pl) ok(s.pl.stats.bad === bad, "every line is one the plugin knows", [s.pl.stats.bad, s.pl.stats.ops]); };
const ONE = ["reload", "turret", "speed", "acc", "stop", "repair", "hit_g40", "hit_g105near", "hit_rack_front", "hit_class_front", "hit_shell_front", "hit_mine", "nonsense"];
const plain = (s, v) => ONE.every((k) => s.k.up(v, k) === 1);

const S = {
  // no plugin: standard paint, no line about it, the numbers of 05_cfg_tank.js
  async none() {
    const s = await stand(4, { sim: { plugin: null } }), v = s.tank("w1"), D = v.data, C = s.D.CONFIG.TANK; ok(s.wears("w1", "camo") && s.belts("w1", "camo") && s.wears("e1", "camo"), "both in the standard paint", [s.body("w1"), s.body("e1")]);
    s.sit(1, v, 0); ok(plain(s, v) && D.up === null, "every factor is 1"); s.tp(v, -1200, 0, 0); s.key(1, KEY.ATTACK, 0.05); s.run(0.1); ok(s.st("tankShots") === 1 && near(D.load, C.GUN.RELOAD, 1e-9), "reload as in the config", D.load); ok(s.k.tkHurtBy(v, "rack", "front", 0) === 200 && s.k.tkHurtBy(v, "g40", "top", 0) === 60, "damage as in the config");
    ok(!s.cmds.some((c) => /cf_evt \S+ (ups|up|items|refused) /.test(c)), "not a word to a server that is not there", s.cmds.filter((c) => /cf_evt/.test(c)).slice(0, 4)); const b = await stand(2, { bare: true, sim: { plugin: null } }); ok(b.body("w1") === ",,,", "a model without paints: no skin is sent, as before", b.body("w1")); end(s); end(b);
  },
  // an old plugin never hears a new word
  async old() {
    for (const [f, items] of [["skins-shop-credits", 1], ["economy-skins-shop-credits", 1], ["skins-credits", 0], [null, 0]]) { const s = await stand(4, { plugin: { features: f, ups: { 1: ALL }, paint: { 1: { ct: "cfwcity" } } } }), v = s.tank("w1"), o = s.pl.stats.ops; ok(!o.ups && !o.up && (s.pl.items.has("vehicle") ? 1 : 0) === items, "features " + f + ": no new word", o); s.pl.send("u1.1.tank.gun-3"); s.run(0.2); s.sit(1, v, 0); ok(plain(s, v), "and a u1 without the feature changes nothing"); ok(s.wears("w1", items ? "city" : "camo"), "paint needs the shop only", s.body("w1")); end(s); }
  },
  async paint() {
    const s = await stand(8, { plugin: { paint: { 1: { ct: "cfwcity" }, 3: { ct: "cfwplain" }, 0: { t: "cfeparade" } } } }), v = s.tank("w1"), e = s.tank("e1"); ok([...s.pl.items.get("vehicle")].sort().join() === "cfecamo,cfeparade,cfeplain,cfwcamo,cfwcity,cfwplain".split(",").filter((x) => !/camo/.test(x)).join(), "the map lists its paints, not the standard one and not the winter one", [...s.pl.items.get("vehicle")]);
    s.sit(1, v, 0); ok(s.wears("w1", "city") && s.belts("w1", "city"), "he gets in at the pad: his paint on every part", s.body("w1")); s.sit(0, e, 0); ok(s.wears("e1", "parade") && s.belts("e1", "parade") && s.skin("e1", "track_l") >= 18, "East: its own, with the belts of that paint", [s.body("e1"), s.skin("e1", "track_l")]);
    s.key(0, KEY.FORWARD, 2); s.run(2); ok(s.skin("e1", "track_l") === 26, "at speed the blurred belt of that paint", s.skin("e1", "track_l")); s.run(3); ok(s.skin("e1", "track_l") >= 18 && s.skin("e1", "track_l") < 26, "standing: one of its eight", s.skin("e1", "track_l"));
    // damage and repair
    v.hp = 501; s.run(0.3); ok(s.wears("w1", "city"), "501 of 1,000: clean"); v.hp = 499; s.run(0.3); ok(s.wears("w1", "city", true), "under half: the damaged look of the same paint", s.body("w1")); v.hp = 700; s.run(0.3); ok(s.wears("w1", "city", true), "a little repaired: still"); v.hp = 760; s.run(0.3); ok(s.wears("w1", "city"), "three quarters: clean again"); v.hp = 1000;
    // the first man decides
    s.out(1); s.sit(3, v, 0); ok(s.wears("w1", "city"), "the next driver, still at the pad: the first one's paint stays"); s.out(3); s.tp(v, 0, 0, 0); s.run(0.3); s.sit(1, v, 0); s.pl.send("w1.1.ct.vehicle.tank-cfwplain"); s.run(0.3); ok(s.wears("w1", "city"), "out in the battle: no change, not for him either"); s.tp(v, v.home0.at[0], v.home0.at[1], 0); s.run(0.3); s.pl.send("w1.1.ct.vehicle.tank-cfwplain"); s.run(0.3); ok(s.wears("w1", "city"), "nor back home, before it is lost");
    s.out(1); ok(s.again(v) && s.wears("w1", "camo") && s.belts("w1", "camo"), "a new tank: standard", s.body("w1")); s.sit(5, v, 0); ok(s.wears("w1", "camo"), "a driver without a paint"); s.out(5); s.sit(3, v, 0); ok(s.wears("w1", "camo"), "was the first: it stays standard"); s.out(3); s.again(v); v.hp = 900; s.sit(3, v, 0); ok(s.wears("w1", "camo"), "a damaged one is not painted"); v.hp = 1000; s.out(3); s.again(v); s.sit(1, v, 1); ok(s.wears("w1", "camo"), "nor by the man at the roof gun"); s.sit(3, v, 0); ok(s.wears("w1", "plain"), "by the driver", s.body("w1"));
    s.pl.send("w1.3.ct.vehicle.tank-cfwcity"); s.run(0.3); ok(s.wears("w1", "city"), "he picks another one at the pad: at once"); s.pl.send("w1.3.ct.vehicle.0"); s.run(0.3); ok(s.wears("w1", "camo"), "none: standard"); end(s);
  },
  // an answer that comes late, a bot, no wreck in a paint that is not there, a man who changes sides
  async late() {
    const s = await stand(6, { humans: 4, plugin: { noWear: true } }), v = s.tank("w1"); s.sit(5, v, 0); ok(s.P(5).bot && v.data.paintBy === -1, "a bot does not take the choice"); s.out(5); s.sit(1, v, 0); ok(s.wears("w1", "camo"), "no answer yet: standard"); s.pl.send("w1.1.ct.vehicle.tank-cfwcity"); s.run(0.3); ok(s.wears("w1", "city"), "it comes while he waits on the pad");
    s.pl.send("w1.1.t.vehicle.tank-cfeparade"); s.run(0.2); ok(s.P(1).paint === "city" && !s.pl.refused.length, "for the side he is not on: dropped"); s.D.vehKill(v, -1, ""); s.run(0.3); ok(v.state === "wreck", "lost"); end(s);
  },
  async refused() {
    const s = await stand(8, { plugin: { paint: { 1: { ct: "cfwgold" }, 3: { ct: "cfeparade" }, 5: { ct: "cfwwinter" }, 7: { ct: "cfwplain" } } } }), v = s.tank("w1"); ok(s.no().split("; ").sort().join("; ") === "1 vehicle tank cfwgold 1; 3 vehicle tank cfeparade 2; 5 vehicle tank cfwwinter 1", "unknown, the other side's, kept back: refused, each with its code", s.no());
    for (const i of [1, 3, 5]) { s.sit(i, v, 0); ok(s.wears("w1", "camo"), "and he drives the standard one"); s.out(i); s.again(v); } const n = s.pl.refused.length; for (let i = 0; i < 3; i++) { s.pl.sendWear(1); s.run(0.2); } ok(s.pl.refused.length === n, "said once, not each time", s.no()); s.sit(7, v, 0); ok(s.wears("w1", "plain"), "one that is there: worn"); end(s);
  },
  // each effect, measured on the tank and not in the table
  async effects() {
    const s = await stand(6, { plugin: { ups: { 1: ALL } } }), v = s.tank("w1"), D = v.data, C = s.D.CONFIG.TANK, k = s.k; ok(JSON.stringify(s.pl.tree) === JSON.stringify(ALL), "the map says what there is and how high", s.pl.tree); const run = (i) => {
      const o = {}; s.sit(i, v, 0); s.tp(v, -2160, -190, 0); s.key(i, KEY.FORWARD, 0.5); s.run(0.5); o.acc = D.S.v; s.key(i, KEY.FORWARD, 3); s.run(3); o.speed = D.S.v; s.run(4); s.tp(v, -1200, 0, 0); s.pw(i).eye = { pitch: 0, yaw: 90, roll: 0 }; D.S.tyaw = 0; s.run(0.05); const a = D.S.tyaw; s.run(1); o.turret = D.S.tyaw - a; s.run(3);
      D.reload = 0; const n = s.st("tankShots"); s.key(i, KEY.ATTACK, 12); let t0 = 0, t1 = 0; for (let j = 0; j < 12 * 64 && !t1; j++) { s.run(1 / 64); const m = s.st("tankShots") - n; if (m === 1 && !t0) t0 = s.time; if (m === 2) t1 = s.time; } o.reload = t1 - t0; s.key(i, 0, 0); s.run(0.1);
      v.hp = 500; k.tkRepair(v, 100); o.repair = v.hp - 500; v.hp = 1000; k.tkDisable(v, 3, "mine"); o.stop = D.stopTill - s.time; o.crawl = D.limpTill - D.stopTill; D.stopTill = D.limpTill = 0; for (const [w, f] of [["g40", "top"], ["g105near", "top"], ["g105", "top"], ["rack", "front"], ["rack", "side"], ["rack", "rear"], ["class", "front"], ["class", "side"], ["shell", "front"], ["shell", "side"], ["shell", "rear"], ["mine", ""]]) { v.hp = 5000; o[w + "_" + f] = k.tkHurtBy(v, w, f, 0); } v.hp = 1000; s.out(i); s.run(0.3); return o; };
    const a = run(3), b = run(1), q = (x) => b[x] / a[x]; console.log("    without -> with all at 3: " + Object.keys(a).filter((x) => a[x] !== b[x]).map((x) => x + " " + r2(a[x]) + " -> " + r2(b[x])).join(", "));
    ok(near(q("acc"), 1.2, 0.02), "pulls away 20 % faster", q("acc")); ok(near(q("speed"), 1.06, 0.005), "top speed 6 %", q("speed")); ok(near(q("turret"), 1.15, 0.01), "turret 15 %", q("turret")); ok(near(b.reload, 4.6, 0.04) && near(a.reload, 5, 0.04), "reload 5 -> 4.6 s", [a.reload, b.reload]); ok(near(q("repair"), 1.25, 0.001), "repair 25 %"); ok(near(q("stop"), 0.7, 0.02) && near(b.crawl, 5.6, 0.02), "after a mine 2.1 s and 5.6 s", [b.stop, b.crawl]);
    ok(b.mine_ === 400 && b.shell_rear === 1000 && ["rack_side", "rack_rear", "class_side", "shell_front", "shell_side", "shell_rear", "mine_", "g105_top"].every((x) => a[x] === b[x]), "flank, rear, shells, mines, a direct 105: the same damage"); ok(near(b.rack_front, 190, 0.01) && near(b.class_front, 237.5, 0.01) && near(b.g40_top, 55.2, 0.01), "frontal rockets and the light guns a little less"); void C; end(s);
  },
  // a server sends more than there is, and a table that somebody spoilt
  async clamp() {
    const s = await stand(6, { plugin: { ups: { 1: { gun: 99, engine: 999, radar: 2, armour: 1 }, 3: { gun: 3 } } } }), v = s.tank("w1"), k = s.k, U = s.D.CONFIG.TANK.UP; s.sit(1, v, 0); ok(k.up(v, "reload") === U.TREE.gun.reload[2] && k.up(v, "speed") === U.TREE.engine.speed[2] && k.up(v, "hit_rack_front") === 1 && k.up(v, "hit_g40") === 0.92, "level 99 is level 3, the others as sent", v.data.up);
    ok(s.no() === "1 up gun 99 5; 1 up engine 999 5; 1 up radar 2 1", "each told once", s.no()); s.pl.sendUps(1); s.run(0.3); ok(s.pl.refused.length === 3, "and not again");
    U.TREE.gun.reload = [0.1, 0.1, 0.1]; U.TREE.engine.speed = [9, 9, 9]; U.TREE.turret.turret = [NaN, 0.1, -4]; U.TREE.armour.hit_shell_front = [0.01, 0.01, 0.01]; U.TREE.armour.magic = [5, 5, 5]; for (let g = 1; g <= 3; g++) { const f = k.factors({ gun: g, engine: g, turret: g, armour: g, tracks: g, repair: g }); ok(Object.entries(f).every(([x, y]) => { const B = U.LIMIT[x.startsWith("hit_") ? "hit" : x]; return B && y >= B[0] && y <= B[1]; }) && f.reload === 0.9 && f.speed === 1.08 && f.hit_shell_front === 0.92 && f.magic === undefined, "a spoilt table, level " + g + ": all inside LIMIT", f); }
    ok(k.factors({}) === null && k.factors(null) === null && k.factors({ gun: 0 }) === null && k.factors({ constructor: 2, toString: 1, __proto__: 3 }) === null, "nothing, level 0, words of the language: no factors"); U.ON = false; ok(k.factors({ gun: 3 }) === null, "UP.ON false: none"); end(s);
  },
  // whose levels count, and that a change of seats gives and takes no health
  async seats() {
    const s = await stand(6, { plugin: { ups: { 1: ALL } } }), v = s.tank("w1"), k = s.k, D = v.data; s.tp(v, 0, 0, 0); s.sit(1, v, 1); ok(plain(s, v), "at the roof gun: none"); s.sit(3, v, 0); ok(plain(s, v), "with another man at the wheel: none"); s.out(3);
    const hp = []; for (const h of [1000, 640, 12, 0.4]) { v.hp = h; for (let i = 0; i < 6; i++) { s.D.vehSwap(s.P(1), s.pw(1), v, i & 1 ? 1 : 0); s.run(0.15); hp.push(v.hp === h && v.hpMax === 1000 && v.state === "live" && (s.k.up(v, "reload") < 1) === (s.P(1).seat.i === 0)); } } ok(hp.every(Boolean), "24 changes of seat: health and its top untouched, the factors with the driver only", hp.indexOf(false));
    s.out(1); ok(plain(s, v) && !s.P(1).seat, "out: none"); v.hp = 1000; s.sit(1, v, 0); D.reload = 0; s.key(1, KEY.ATTACK, 0.05); s.run(0.1); const left = D.reload; s.out(1); s.sit(3, v, 0); ok(D.reload === left && k.tkReloadFrac(v) > 0 && k.tkReloadFrac(v) < 0.4, "a round being loaded takes as long as it began", k.tkReloadFrac(v)); s.out(3); s.sit(1, v, 0);
    s.pl.send("u1.1.tank.gun-1"); s.run(0.2); ok(k.up(v, "reload") === 0.97 && k.up(v, "speed") === 1, "new levels while he drives: at once, and what is not named is gone"); s.D.vehKill(v, -1, ""); s.run(0.3); ok(D.up === null, "lost: none"); end(s);
  },
  async respawn() {
    const s = await stand(6, { plugin: { ups: { 1: ALL }, paint: { 1: { ct: "cfwcity" } } } }), v = s.tank("w1"); s.sit(1, v, 0); ok(!plain(s, v) && s.wears("w1", "city"), "both on"); s.tp(v, 0, 0, 0); s.again(v); ok(plain(s, v) && v.hp === 1000 && s.wears("w1", "camo"), "the next one is a plain one"); s.bare(); if (s.pw(1).hp > 0) { s.sit(1, v, 0); ok(!plain(s, v) && s.wears("w1", "city"), "until he gets in again"); }
    // left alone in the field and fetched home damaged
    const t = await stand(4, { plugin: { paint: { 1: { ct: "cfwcity" }, 3: { ct: "cfwplain" } } }, config: (C) => { C.TANK.RULE.IDLE = 2; } }), w = t.tank("w1"); t.sit(1, w, 0); t.tp(w, 0, 0, 0); w.hp = 300; t.run(0.3); ok(t.wears("w1", "city", true), "shot up"); t.out(1); t.away(); t.run(5); ok(t.st("tankFetched") === 1 && t.wears("w1", "camo", true) && w.hp === 300, "fetched: standard paint, still damaged", [t.st("tankFetched"), t.body("w1"), w.hp]); end(s); end(t);
  },
  async pairs() {
    const s = await stand(12, { plugin: { ups: { 1: { gun: 3 }, 3: { engine: 2 }, 0: { gun: 1 } }, paint: { 1: { ct: "cfwcity" }, 3: { ct: "cfwplain" }, 0: { t: "cfeparade" }, 2: { t: "cfeplain" } } }, config: (C) => { C.TANK.RULE.SECOND = 2; } }); s.run(3); s.away(); const L = ["w1", "w2", "e1", "e2"].map(s.tank); if (!ok(L.every((v) => v && v.state === "ready"), "two a side", L.map((v) => v && v.state))) return;
    [1, 3, 0, 2].forEach((m, i) => s.sit(m, L[i], 0)); ok(s.wears("w1", "city") && s.wears("w2", "plain") && s.wears("e1", "parade") && s.wears("e2", "plain"), "each its own paint", ["w1", "w2", "e1", "e2"].map(s.body)); const g = L.map((v) => [s.k.up(v, "reload"), s.k.up(v, "speed")].join()); ok(g.join(" ") === "0.92,1 1,1.04 0.97,1 1,1", "each its own driver's levels", g);
    s.out(1); s.out(3); s.sit(1, L[1], 0); s.sit(3, L[0], 0); ok(s.k.up(L[1], "reload") === 0.92 && s.k.up(L[0], "speed") === 1.04 && s.k.up(L[0], "reload") === 1 && s.wears("w1", "city") && s.wears("w2", "plain"), "they change tanks: the levels go with the man, the paint stays"); end(s);
  },
  // the plugin stops in the middle of a round, and comes back
  async gone() {
    const s = await stand(6, { plugin: { ups: { 1: ALL }, paint: { 1: { ct: "cfwcity" } } } }), v = s.tank("w1"), D = s.D; s.sit(1, v, 0); s.tp(v, 0, 0, 0); v.hp = 640; s.run(0.2); ok(!plain(s, v), "levels on"); s.pl.mute = true; s.run(16); ok(!D.srv.on && !D.srv.ups && plain(s, v) && v.hp === 640 && s.P(1).seat, "no answer to a ping: factors of 1, same health, he drives on", [D.srv.on, v.hp]); ok(s.wears("w1", "city"), "the paint stays on this one"); s.out(1); s.again(v); s.sit(3, v, 0); s.out(3); ok(s.wears("w1", "camo"), "the next is standard");
    s.pl.mute = false; s.pl.sendOn(); s.run(3); ok(D.srv.ups && s.P(1).upGot && s.P(1).paint === "city", "back: asked again and known", [D.srv.ups, s.P(1).upGot, s.P(1).paint]); s.again(v); s.run(4); if (s.pw(1).hp > 0 && s.P(1).deployed) { s.sit(1, v, 0); ok(!plain(s, v) && s.wears("w1", "city"), "and in use again"); }
    s.pl.features = "skins-shop-credits"; s.pl.sendOn(); s.run(1); ok(!D.srv.ups && plain(s, v), "an `on` that no longer names it: they end"); end(s);
  },
  // asked again when nothing comes, in no hurry
  async silent() {
    const s = await stand(4, { plugin: { noUps: true } }); s.run(30); const n = s.pl.upAsked.filter((x) => x === 1).length; ok(n === 4, "asked four times in the first 39 s", n); s.run(40); ok(s.pl.upAsked.filter((x) => x === 1).length <= 5 && s.D.srv.on, "then once a minute, and the plugin is not lost", s.pl.upAsked.length); s.sit(1, s.tank("w1"), 0); ok(plain(s, s.tank("w1")), "no answer, no levels"); s.pl.ups = { 1: { gun: 2 } }; s.pl.sendUps(1); s.run(0.2); ok(s.k.up(s.tank("w1"), "reload") === 0.95, "when it comes at last it counts"); end(s);
  },
  async malformed() {
    const s = await stand(6, { humans: 5, plugin: { ups: { 1: { gun: 2 } }, paint: { 1: { ct: "cfwcity" } } } }), v = s.tank("w1"); s.sit(1, v, 0); const was = JSON.stringify(v.data.up), n = s.pl.refused.length;
    for (const m of ["u1", "u1.", "u1.1", "u1.1.tank", "u1.1.tank.", "u1.1.tank.gun", "u1.1.tank.gun3", "u1.1.tank.gun--3", "u1.1.tank.gun-", "u1.1.tank.-3", "u1.1.tank.GUN-3", "u1.1.tank.gun-3x", "u1.1.tank.gun-1e3", "u1.1.tank.gun-9999", "u1.x.tank.gun-3", "u1..tank.gun-3", "u1.-1.tank.gun-3", "u1.64.tank.gun-3", "u1.99.tank.gun-3", "u1.1.heli.gun-3", "u1.1.TANK.gun-3", "u2.1.tank.gun-3", "w1.1.ct.vehicle", "w1.1.ct", "w1.1", "w1", "w1.1.x.vehicle.tank-cfwplain", "w1.1.ct.boat.tank-cfwplain", "w1..ct.vehicle.tank-cfwplain", "w1.63.ct.vehicle.tank-cfwplain", "ups.1.tank", "x".repeat(200)]) { s.pl.send(m); s.run(0.05); if (!ok(JSON.stringify(v.data.up) === was && s.P(1).paint === "city" && s.wears("w1", "city"), "nothing changes by " + m.slice(0, 40), [v.data.up, s.P(1).paint])) break; }
    ok(s.pl.refused.length === n, "and nothing is refused", s.no()); s.pl.send("u1.5.tank.gun-3"); s.run(0.1); ok(s.P(5).bot && !s.P(5).up, "a bot has none"); s.pl.send("u1.1.tank.gun3.gun-3"); s.run(0.1); ok(s.k.up(v, "reload") === 0.92, "one good word among bad ones is read"); s.pl.send("u1.1.tank.gun-0"); s.run(0.1); ok(plain(s, v), "level 0 = none"); s.pl.send("u1.1.tank.gun-1.gun-2"); s.run(0.1); ok(s.k.up(v, "reload") === 0.95, "a word twice: the last one"); s.pl.send("u1.1.tank.0"); s.run(0.1); ok(plain(s, v), "0 = nothing at all");
    for (const m of ["cfwcity", "tank", "tank-", "-cfwcity", "tank-cfwcity-x", "tank_cfwcity", ""]) { s.pl.send("w1.1.ct.vehicle." + m); s.run(0.05); } ok(s.P(1).paint === "city" && s.pl.refused.length === n, "a paint line with nothing readable in it: he keeps what he has, nothing refused", [s.P(1).paint, s.no()]); s.pl.send("w1.1.ct.vehicle.heli-cfwplain"); s.run(0.05); ok(s.P(1).paint === "", "one that can be read and names no tank: the standard one");
    s.pw(0).hp > 0; s.P(0).paint = "city"; s.pl.send("w1..t.vehicle.0"); s.pl.send("w1.0x0.t.vehicle.0"); s.pl.send("w1. .t.vehicle.0"); s.run(0.1); ok(s.P(0).paint === "city", "an empty or odd slot is nobody, not slot 0", s.P(0).paint); end(s);
  },
  // the answer for a man who has left, when somebody else has his slot by now
  async slot() {
    const s = await stand(6, { plugin: { noUps: true, ups: { 1: ALL } } }), a = s.pl.upNo[1]; ok(+a > 0 && a !== s.pl.upNo[3], "each man is asked for with a number of his own", s.pl.upNo); s.leave(1); s.run(0.5); s.join(1, false, 3, "newman"); s.run(6); const b = s.pl.upNo[1]; ok(+b > 0 && b !== a, "the next man on the slot has another", [a, b]); s.pl.send("u1.1.tank." + a + ".armour-3.gun-3"); s.run(0.2); ok(!s.P(1).up && !s.P(1).upGot, "the late answer counts for nobody", s.P(1).up); s.pl.send("u1.1.tank." + b + ".gun-2"); s.run(0.2); ok(s.P(1).up && s.P(1).up.gun === 2, "his own does", s.P(1).up); s.pl.send("u1.1.tank." + b + ".0"); s.run(0.2); ok(s.P(1).upGot && !Object.keys(s.P(1).up).length, "and nothing is nothing"); end(s);
  },
  async sides() {
    const s = await stand(6, { plugin: { ups: { 1: { gun: 3 } }, paint: { 1: { ct: "cfwcity", t: "cfeparade" } } } }); ok(s.P(1).paint === "city", "West"); if (s.swap) { s.swap(1, T); } else { s.ctls[1].team = T; s.hooks.OnPlayerChangeTeam ? s.hooks.OnPlayerChangeTeam({ player: s.ctls[1], team: T }) : 0; } s.run(8); if (s.P(1).team === T) ok(s.P(1).paint === "parade" && s.P(1).up && s.P(1).up.gun === 3, "East: that side's paint, the same levels", [s.P(1).paint, s.P(1).up]); else console.log("    (no change of sides in this engine)"); s.done(); void CT;
  },
  async reload() {
    const s = await stand(6, { plugin: { ups: { 1: ALL }, paint: { 1: { ct: "cfwcity" } } } }), v = s.tank("w1"); s.sit(1, v, 0); s.tp(v, 0, 0, 40); v.hp = 640; s.run(0.3); await s.reload(); s.run(4); const w = globalThis.__tu.tkAll.find((q) => q.id === "w1"); ok(w && w.hp === 640 && w.hpMax === 1000 && w.data.up === null && s.wears("w1", "city"), "a script reload: same damage, same paint, levels only with a driver", w && [w.hp, w.data.paint, w.data.up, s.body("w1")]); end(s);
  },
  // the table of docs/SERVER_TANK.md: how many hits, how long, without and with everything at 3
  async numbers() {
    const s = await stand(6, { plugin: { ups: { 1: ALL } } }), v = s.tank("w1"), k = s.k, D = s.D.CONFIG; s.tp(v, 0, 0, 0); const hits = (w, f, up) => { v.data.up = up; let n = 0; v.hp = 1000; do { const h = v.hp; v.hp = 5000; const d = k.tkHurtBy(v, w, f, 0); v.hp = h - d; n++; } while (v.hp > 1e-9 && n < 99); v.hp = 1000; return n; };
    const W = [["shell", "front", 5], ["shell", "side", 5], ["shell", "rear", 5], ["rack", "front", 0], ["rack", "side", 0], ["rack", "rear", 0], ["rack", "top", 0], ["class", "front", 0], ["class", "side", 0], ["class", "rear", 0], ["mine", "", 0], ["g40", "top", 0], ["g105near", "top", 20], ["g105", "top", 20]], R = [];
    for (const [w, f, gap] of W) R.push([w, f, hits(w, f, null), hits(w, f, k.factors(ALL)), gap]); v.data.up = null;
    const g = D.GUNSHIP.GUNS.g40, t40 = (n) => (Math.ceil(n / g.CLIP) - 1) * (g.RELOAD + (g.CLIP - 1) * g.GAP) + ((n - 1) % g.CLIP) * g.GAP; for (const [w, f, a, b, gap] of R) console.log("    " + (w + " " + f).padEnd(14) + a + " -> " + b + (w === "g40" ? "   " + r2(t40(a)) + " -> " + r2(t40(b)) + " s" : gap ? "   " + (a - 1) * gap + " -> " + (b - 1) * gap + " s" : ""));
    ok(R.every(([w, f, a, b]) => (b === a) || (b === a + 1 && a >= 4) || (w === "g40" && b - a <= 2)), "one hit more at most, and only where it took four or more", R); ok(R.filter((q) => q[2] !== q[3]).map((q) => q[0] + "_" + q[1]).join() === "rack_front,class_front,g40_top,g105near_top", "which those are"); for (let l = 1; l <= 3; l++) ok(Object.keys(k.factors({ armour: l })).every((x) => /g40|g105near|(rack|class)_front/.test(x)), "armour " + l + " touches nothing else");
    // duels on paper: first shots at any time within one reload, plates 60 % front, 35 % side, 5 % rear, 70 % hits
    let q = 7; const rnd = () => { q = (q + 0x6D2B79F5) >>> 0; let t = q; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }, F = D.TANK.DMG.shell;
    const duel = (hit, mix) => { let a = 0; const N = 60000, ra = 5 * k.factors(ALL).reload; for (let i = 0; i < N; i++) { let ha = 1000, hb = 1000, ta = rnd() * 5, tb = rnd() * 5; for (;;) { const A = ta <= tb; if (rnd() < hit) { const u = rnd(), d = u < mix[0] ? F.front : u < mix[1] ? F.side : F.rear; if (A) hb -= d; else ha -= d; } if (hb <= 0) { a++; break; } if (ha <= 0) break; if (A) ta += ra; else tb += 5; } } return a / N; }, d1 = duel(0.7, [0.6, 0.95]), d2 = duel(1, [1, 1]); console.log("    duel, all at 3 against none: " + r2(d1 * 100) + " % won (mixed plates, 7 of 10 hit), " + r2(d2 * 100) + " % (front to front, nobody misses); frontal kill 10 -> " + r2(2 * 5 * k.factors(ALL).reload) + " s"); ok(d1 > 0.5 && d1 < 0.57 && d2 < 0.67, "a modest edge", [d1, d2]); end(s);
  },
  // two real tanks front to front, both hold the trigger: the script's own guns, shells and plates
  async duel() {
    const go = async (lead) => { const s = await stand(6, { plugin: { ups: { 1: ALL } } }), a = s.tank("w1"), b = s.tank("e1"); s.sit(1, a, 0); s.sit(0, b, 0); s.tp(a, -900, 0, 0); s.tp(b, 900, 0, 180); s.pw(1).eye = { pitch: 3, yaw: 0, roll: 0 }; s.pw(0).eye = { pitch: 3, yaw: 180, roll: 0 }; s.run(3); s.bare(); a.data.reload = b.data.reload = s.time; const t = s.time; s.key(0, KEY.ATTACK, 30); if (lead) s.run(lead); s.key(1, KEY.ATTACK, 30); s.run(30, () => a.state === "wreck" || b.state === "wreck"); const r = [a.state === "wreck" ? "plain" : b.state === "wreck" ? "upgraded" : "nobody", r2(s.time - t), Math.round(a.hp), Math.round(b.hp)]; end(s); return r; };
    const x = await go(0), y = await go(1.2); console.log("    both at once: " + x.join(" ") + "; the plain one 1.2 s earlier: " + y.join(" ")); ok(x[0] === "upgraded" && near(x[1], 9.6, 0.7), "fires together: the upgraded one, by under a second", x); ok(y[0] === "plain", "1.2 s ahead: the plain one", y);
  },
};
const t0 = Date.now(); for (const [k, f] of Object.entries(S)) { if (want.length && !want.includes(k)) continue; cur = k; const t = Date.now(), c = checks, b = failed.length; try { await f(); } catch (e) { ok(false, "threw", String(e && e.stack || e).slice(0, 600)); } console.log((failed.length > b ? "FAIL " : "ok   ") + k + ": " + (checks - c) + " checks, " + r2((Date.now() - t) / 1000) + " s"); }
console.log("\n" + (checks - failed.length) + " of " + checks + " checks, " + r2((Date.now() - t0) / 1000) + " s"); if (!checks) console.log("NOTHING RAN: no check is called " + want.join(" ")); process.exit(failed.length || !checks ? 1 : 0);
