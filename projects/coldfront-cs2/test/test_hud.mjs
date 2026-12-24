// The HUD on its own: names against the layout, how full the layout copies get at 64 players, the queue's limits, sights, lock ring, threat arcs, time.
//   node [--jitless] test/test_hud.mjs [secs=60]           run tools/cf_hud.py first (it writes out/hud.json). "Simulated", never "works in game".
// AI-generated (Claude) for skink52.
import fs from "node:fs";
import path from "node:path";
import { makeSim, ROOT, pct } from "./engine.mjs";
const argv = process.argv.slice(2), opt = (k, d) => { const a = argv.find((x) => x.startsWith(k + "=")); return a ? +a.slice(k.length + 1) : d; };
let checks = 0; const failed = []; const ok = (c, name, more) => { checks++; if (!c) { const t = name + (more !== undefined ? " (" + JSON.stringify(more) + ")" : ""); failed.push(t); console.log("FAIL " + t); } };
const HUD = JSON.parse(fs.readFileSync(path.join(ROOT, "out", "hud.json"), "utf8")), T = 2, CT = 3;
const NAMES = ["drawSight", "edgeArc", "edgeArcAt", "drawVehicle", "drawGunner", "drawHold", "drawPrompt", "toast", "announce", "feed", "hqReset", "hqGuard", "hqFlush", "tickHud", "sightProject", "hqShown"];
const amb = fs.readFileSync(path.join(ROOT, "src", "80_ambient.js"), "utf8") + "\nglobalThis.__hudT = { " + NAMES.join(", ") + " };\n";
async function sim(o = {}) { const s = await makeSim({ seed: 4, still: true, ...o, fake: { "80_ambient.js": amb, ...(o.fake || {}) }, config: (C) => { C.PHASE.PREP_FIRST = 2; C.PHASE.ROUND = 9999; C.AFK.TIME = 9999; if (o.config) o.config(C); } }); s.H = { ...globalThis.__hudT }; return s; }
// every id, class and text that was sent is in the layout, with the panel it belongs to
const allowed = {}; for (const [i, c] of Object.entries(HUD.classes)) allowed[i] = new Set(c.one.concat(...c.swap));
function names(s, what) {
  const bad = new Set(); for (const m of s.hud.values()) for (const [k, v] of m) { if (k.endsWith("$")) { const i = k.slice(0, -1); if (i !== "cf_card" && !(i in HUD.texts)) bad.add("text " + i); } else { const [i, c] = k.split("#"); if (i !== "cf_card" && !(allowed[i] && allowed[i].has(c))) bad.add(k); } }
  ok(!bad.size, what + ": every name is in the layout", [...bad].slice(0, 8));
  const two = []; for (const [slot, m] of s.hud) for (const [i, c] of Object.entries(HUD.classes)) for (const g of c.swap) { const on = g.filter((x) => m.get(i + "#" + x)); if (on.length > 1) two.push(slot + " " + i + " " + on.join("+")); }
  ok(!two.length, what + ": one class of a group", two.slice(0, 5));
}
// what the stand-in's screens weigh, counted apart from the script. on = classes that are on (what IRONFRAME's box counted); ever = also those that went off again
function packed(s) {
  const out = []; for (let c = 0; c < 8; c++) { const tab = new Set(); let on = 0, ever = 0; for (const [slot, m] of s.hud) if (slot % 8 === c) for (const [k, v] of m) { if (k.endsWith("$")) { tab.add("#" + k.slice(0, -1)); on += v ? v.length + 6 : 0; ever += v ? v.length + 6 : 0; } else { const [i, x] = k.split("#"); tab.add("#" + i); tab.add("." + x); if (v) on += 4; ever += 4; } } let t = 0; for (const x of tab) t += x.length + 1; out.push({ on: on + t, ever: ever + t }); }
  return { on: Math.max(...out.map((o) => o.on)), ever: Math.max(...out.map((o) => o.ever)) };
}
const cam = (yaw = 0, focal = 720) => ({ pos: { x: 0, y: 0, z: 0 }, ang: { pitch: 0, yaw, roll: 0 }, focal });
const screen = (s, slot, id, re) => { for (const [k, v] of s.hud.get(slot) || []) if (v && k.startsWith(id + "#") && re.test(k.split("#")[1])) return k.split("#")[1]; return ""; };

// ---------------------------------------------------------------- 1. sights, ring, arcs, cards: what a call puts on screen
{
  const s = await sim(); s.start(); s.fill(4, 4); s.run(8); const p = s.D.P(0), H = s.H; for (const c of s.men()) if (s.inLobby(c.slot)) console.log("note: slot " + c.slot + " still in the briefing room"); s.run(0.3);
  const every = (fn, n = 20) => { for (let i = 0; i < n; i++) { fn(i); s.run(1 / 32); } };
  every(() => H.drawSight(p, { cam: cam(), xhair: "show", pips: { gun: { x: 720, y: -120, z: 60 }, lead: { x: 100, y: 900, z: 0 } } }), 6);
  ok(screen(s, 0, "cf_p_gun", /^x\d/) === "x67" && screen(s, 0, "cf_p_gun_y", /^y\d/) === "y26", "a mark 120 px right, 60 px up", [screen(s, 0, "cf_p_gun", /^x/), screen(s, 0, "cf_p_gun_y", /^y/)]);
  ok(s.shows(0, "cf_xh") && s.shows(0, "cf_xh", "x_show"), "crosshair"); ok(!s.shows(0, "cf_p_lock"), "a mark nobody gave is off"); ok(s.shows(0, "cf_p_lead") && screen(s, 0, "cf_p_lead_y", /^d/) === "d4", "a lead far left is an arrow at the left rim", screen(s, 0, "cf_p_lead_y", /^d/));
  every(() => H.drawSight(p, { cam: cam(), xhair: "limit", heat: 0.5, pips: { gun: { x: -300, y: 5, z: 0 } } }), 4); ok(s.shows(0, "cf_p_gun") && screen(s, 0, "cf_p_gun_y", /^d/) === "d4", "a bore behind him points left", screen(s, 0, "cf_p_gun_y", /^d/)); ok(!s.shows(0, "cf_p_lead"), "an unasked mark goes off");
  s.run(1); ok(!s.shows(0, "cf_xh") && !s.shows(0, "cf_p_gun"), "a sight nobody draws goes off by itself");
  { // the red crosshair: its place to 1 px, over the whole of the 12 px grid; load = its other picture, not as an arrow; the middle is left to the player's own crosshair
    const of = (re, id) => +screen(s, 0, id, re).slice(1), at = () => { const f = of(/^f\d/, "cf_p_gun_f"); return [(of(/^x\d/, "cf_p_gun") - 57) * 12 + (f % 6 - 3) * 2, (of(/^y\d/, "cf_p_gun_y") - 31) * 12 + (Math.floor(f / 6) - 3) * 2]; }, off = [];
    for (let i = -26; i <= 26; i++) { const x = i * 3.7, y = 40 - i * 2.3; every(() => H.drawSight(p, { cam: cam(), xhair: "off", mark: i & 1 ? "load" : "ready", pips: { gun: { x: 720, y: -x, z: -y } } }), 2); const a = at(); off.push(Math.abs(a[0] - x), Math.abs(a[1] - y)); if (s.shows(0, "cf_p_gun_f", "load") !== !!(i & 1)) off.push(99); }
    ok(Math.max(...off) <= 1.01, "the gun's mark sits within 1 px of its place", Math.max(...off)); ok(!s.shows(0, "cf_xh"), "nothing of ours in the middle"); every(() => H.drawSight(p, { cam: cam(), xhair: "plain", mark: "load", pips: { gun: { x: -720, y: 900, z: 0 } } }), 3); ok(s.shows(0, "cf_xh", "x_plain") && screen(s, 0, "cf_p_gun_y", /^d/) && !s.shows(0, "cf_p_gun_f", "load"), "plain mark; an arrow at the rim is never the loading picture"); H.drawSight(p, null); s.run(0.1);
  }
  every((i) => H.drawSight(p, { cam: cam(), xhair: "tube", lock: { state: "seek", frac: i / 20, pip: { x: 1000, y: 0, z: 100 } }, pips: {} }), 12); ok(s.shows(0, "cf_ring", "l_seek") && /^q[56]$/.test(screen(s, 0, "cf_ring", /^q/)) && s.shows(0, "cf_p_lock"), "the ring closes", screen(s, 0, "cf_ring", /^q/));
  every(() => H.drawSight(p, { cam: cam(), xhair: "tube", lock: { state: "lock", frac: 1, pip: { x: 1000, y: 0, z: 100 } }, pips: {} }), 3); ok(s.shows(0, "cf_ring", "l_lock") && !s.shows(0, "cf_ring", "l_seek") && !screen(s, 0, "cf_ring", /^q/) && s.shows(0, "cf_p_lock_y", "l_lock"), "locked");
  H.drawSight(p, null); s.run(0.05); ok(!s.shows(0, "cf_ring") && !s.shows(0, "cf_p_lock"), "sight off");
  H.edgeArc(p, 90, "shell", 1); H.edgeArc(p, -45, "tank", 1); H.edgeArc(p, 80, "shell", 1); s.run(0.03);
  ok(s.shows(0, "cf_arc_1", "a7") && s.shows(0, "cf_arc_1", "a_shell") && s.shows(0, "cf_arc_2", "a15") && !s.shows(0, "cf_arc_3"), "arcs: left, right ahead; the same shell moves its arc", [screen(s, 0, "cf_arc_1", /^a\d/), screen(s, 0, "cf_arc_2", /^a\d/)]);
  s.run(1.3); ok(!s.shows(0, "cf_arc_1") && !s.shows(0, "cf_arc_2"), "arcs end");
  const w = s.ctls[0].pawn; w.eye = { pitch: 0, yaw: 0, roll: 0 }; H.edgeArcAt(p, { x: w.pos.x + 1000, y: w.pos.y, z: 0 }, "missile", 3); s.run(0.1); const a0 = screen(s, 0, "cf_arc_1", /^a\d/); w.eye = { pitch: 0, yaw: 90, roll: 0 }; s.run(0.3); const a1 = screen(s, 0, "cf_arc_1", /^a\d/); ok(a0 === "a12" && a1 === "a18", "an arc turns with him: ahead, then to his right", [a0, a1]);
  p.seat = { v: {}, i: 0 }; try { H.drawVehicle(p, { hp: 0.3, reload: 1, turret: 90, seats: [0, "Wolfgang1987xyz"], limp: true, ammo: 12 }); H.drawGunner(p, { gun: 2, left: 8, flares: 1, hp: 0.4, bars: [1, 0.5, 0], warn: true }); s.D.hqFlush(); s.D.hqStat.tick = 0; s.D.hqFlush();
    ok(s.shows(0, "cf_veh", "low") && s.shows(0, "cf_veh", "ready") && screen(s, 0, "cf_veh_turret", /^r/) === "r12" && s.text(0, "cf_veh_mate") === "Wolfgang1987" && s.shows(0, "cf_veh_seats", "s0f"), "tank card", screen(s, 0, "cf_veh_turret", /^r/)); ok(s.shows(0, "cf_gun", "g2") && s.shows(0, "cf_gun", "warn") && s.shows(0, "cf_gun", "f1") && s.text(0, "cf_gun_left") === "0:08", "gunner's card"); } finally { p.seat = null; }
  names(s, "cards"); s.run(2.5); ok(!s.shows(0, "cf_veh") && !s.shows(0, "cf_gun"), "the guard takes off a card without a seat"); const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 5));
}
// ---------------------------------------------------------------- 2. 64 people, each through everything there is, with the longest texts, sights sweeping the whole grid
{
  const s = await sim(); s.start(); s.fill(64, 64); const H = s.H, D = s.D; let worst = 0, old = 0; const secs = opt("secs", 60), ms = []; let on = 0, ever = 0, est = 0;
  for (let t = 0; t < secs * 32; t++) {
    const a = performance.now();
    for (const p of D.players.values()) {
      const k = p.slot, q = (t >> 6) + k, m = q % 8, ph = t / 40 + k;
      if (m < 3) H.drawSight(p, { cam: cam(), xhair: m ? (q & 8 ? "plain" : "show") : "hot", mark: q & 1 ? "load" : "", heat: (q % 10) / 10, lock: m === 2 ? { state: q & 8 ? "lock" : "seek", frac: (t % 64) / 64, pip: { x: 1000, y: 900 * Math.sin(ph), z: 500 * Math.cos(ph * 1.3) } } : undefined, pips: { gun: { x: 1000, y: 900 * Math.sin(ph * 1.7), z: 400 * Math.cos(ph) }, lead: { x: 1000, y: 1500 * Math.sin(ph * 0.7), z: 90 } } });
      if ((t + k * 9) % 128 === 0) { H.edgeArc(p, (t * 7) % 360, ["shell", "tank", "missile"][q % 3]); H.toast(p, "+ FRAG + SMOKE AS INFANTRY"); H.announce(p, "E TAKEN BY WEST", "EAST 12 : 10 WEST", ["good", "bad", "warn"][q % 3], 2); }
    }
    if (t % 40 === 0) H.feed("EAST: 100 TICKETS LEFT", t % 80 ? "e" : "w"); if (t % 7 === 0) for (const f of D.flags) f.prog = (t % 70) / 70;
    ms.push(performance.now() - a); s.run(1 / 32); if (t % 32 === 0) { const w = packed(s); on = Math.max(on, w.on); ever = Math.max(ever, w.ever); est = Math.max(est, ...D.hqBytes); }
  }
  for (const x of s.perTick) worst = Math.max(worst, x[2]); old = D.hqStat.oldest; const B = D.CONFIG.HUD.BYTES;
  console.log("64 people, everything at once: fullest copy " + on + " B classes that are on, " + ever + " B with those off again; the script's own count " + est + " (limit " + B + "); HUD calls a tick at most " + worst + ", oldest write " + old + " ticks, refused " + D.hqStat.dropped + ", fresh starts " + (D.stats.hudFresh || 0));
  ok(worst <= 64, "64 writes a tick", worst); ok(ever <= B && est <= B, "no copy past the limit", { on, ever, est }); ok(est >= ever * 0.98, "the script's count is not below the stand-in's", { est, ever }); names(s, "storm"); const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 5));
}
// ---------------------------------------------------------------- 3. a normal match: everybody deploys at once, a flag falls, a warning is due, a man joins late, a lost screen
{
  const s = await sim({ still: false, seed: 6 }); s.start(); s.fill(64, 64); s.run(12); const H = s.H, D = s.D; s.zero(); s.perTick.length = 0; D.hqStat.oldest = 0; let ever = 0;
  for (let k = 0; k < opt("secs", 60); k++) { s.run(1); ever = Math.max(ever, packed(s).ever); }
  const h = s.perTick.map((x) => x[2]), avg = h.reduce((a, b) => a + b, 0) / h.length, mm = D.modMs.hud / h.length;
  console.log("64 people in a match: fullest copy " + ever + " B, HUD calls " + avg.toFixed(1) + " a tick, worst " + Math.max(...h) + ", oldest write " + D.hqStat.oldest + " ticks, HUD module " + mm.toFixed(3) + " ms a tick" + (process.execArgv.includes("--jitless") ? " (jitless)" : ""));
  ok(Math.max(...h) <= 64, "64 writes a tick", Math.max(...h)); ok(D.hqStat.oldest <= 32, "nothing waits longer than half a second", D.hqStat.oldest); names(s, "match");
  // counted: who stood in the field when it was given and still does. A man who died or deployed in these ticks has no arc, and needs none
  const inField = () => [...D.players.values()].filter((p) => p.hudp.up && p.deployed && s.ctls[p.slot].pawn.hp > 0), had = new Map(inField().map((p) => [p, s.ctls[p.slot].pawn.pos])); for (const p of D.players.values()) H.edgeArc(p, 30, "missile", 2);
  s.run(4 / 64); const late = inField().filter((p) => had.has(p) && Math.hypot(had.get(p).x - s.ctls[p.slot].pawn.pos.x, had.get(p).y - s.ctls[p.slot].pawn.pos.y) < 100 && [1, 2, 3].every((i) => !screen(s, p.slot, "cf_arc_" + i, /^show$/))); ok(!late.length && had.size > 30, "a warning to 64 people at once is out within 4 ticks", [late.length, had.size]);
  s.hud.set(5, new Map()); D.hqStat.tick = 0; H.hqReset(D.P(5)); s.run(1.5); ok(s.shows(5, "cf_root", "on") && s.text(5, "cf_clock"), "a screen that is started afresh is whole again");
  s.run(2); let diff = 0; for (const p of D.players.values()) if (p.hudp.up) for (const m of [p.hudp.txt, p.hudp.cls, p.hudp.swp]) for (const r of m.values()) if (!r.q && r.want !== undefined && r.want !== r.sent) diff++; ok(!diff, "every screen shows what is wanted", diff);
  const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 5));
}
console.log(failed.length ? failed.length + " of " + checks + " checks FAILED" : "all " + checks + " HUD checks green (simulated)"); process.exit(failed.length ? 1 : 0);
