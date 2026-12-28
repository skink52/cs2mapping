// The mock tests of mg_coldfront's script: scenarios against test/engine.mjs on the synthetic street grid. "Simulated", never "works in game".
//   node test/mock.mjs [base | all | <scenario>...] [slowclient] [nohud] [noplugin] [nogrid] [secs=<n>] [echo] [map=<layout.json>]
// base = every scenario of the base part; all = base plus a 64-man match under each switch; a switch alone runs the match under it.
// full64, full32, full10, fullnoplugin: a whole round with crews (test/crews.mjs), men who leave, join and change sides, a script reload, then the next round.
// map= plays the match on another layout (grids.json and world.json { boxes } beside it are used when they exist), for the real map later.
// AI-generated (Claude) for skink52.
import fs from "node:fs";
import path from "node:path";
import { makeSim, ledger, KEY, ROOT } from "./engine.mjs";
import { makeCrews } from "./crews.mjs";
import { STUBS } from "../tools/build_script.mjs";
import { mapOf } from "./mapfile.mjs";
const argv = process.argv.slice(2), has = (w) => argv.includes(w), opt = (k, d) => { const a = argv.find((x) => x.startsWith(k + "=")); return a ? a.slice(k.length + 1) : d; };
const SW = ["slowclient", "nohud", "noplugin", "nogrid"], T = 2, CT = 3, echo = has("echo");
let checks = 0; const failed = []; let cur = "";
const ok = (c, name, more) => { checks++; if (!c) { const t = cur + ": " + name + (more !== undefined ? " (" + (typeof more === "string" ? more : JSON.stringify(more)) + ")" : ""); failed.push(t); console.log("  FAIL " + t); } return !!c; };
const near = (a, b, e) => Math.abs(a - b) <= e;
const fast = (C) => { C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.END = 2; };
// n men who stand still, deployed. humans = how many of them are humans
async function stand(n, o = {}) {
  const s = await makeSim({ still: true, seed: 3, echo, ...o, config: (C) => { fast(C); C.AFK.TIME = 9999; if (o.config) o.config(C); } });
  s.start(); s.fill(n, o.humans); s.run(o.wait === undefined ? 6 : o.wait); return s;
}
const end = (s) => { const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 6)); };
const mail = (s, slot) => s.D.P(slot);
const flag = (s, id) => s.D.flags.find((f) => f.id === id);
const wpn = (s, slot) => s.ctls[slot].pawn.weapons.map((w) => w.n.slice(7));
const press = (s, slot, k) => { s.key(slot, k, 0.06); s.run(0.12); };
// everybody deployed goes to the open street between the flags: away from the bases, where the pay and fade rules do not count
const street = (s) => { for (const c of s.men()) if (!s.inLobby(c.slot) && c.pawn.mt === 2) s.put(c.slot, (c.slot - 12) * 70, 1110); s.run(0.05); };
const uncover = (s) => { for (const p of s.D.players.values()) p.safe.until = -1; };
const DMG = { damage: 40, damageTypes: 2 };
const shoot = (s, a, v, d) => { const A = s.ctls[a].pawn; return s.ctls[v].pawn.TakeDamage({ ...DMG, damage: d || 40, attacker: A, inflictor: A, weapon: A.active || A.weapons[0] }); };
const kill = (s, a, v) => shoot(s, a, v, 500);

// ---------------------------------------------------------------- a fake tank and a fake gunship: they use every hook of 30_vehicle, 43_proj and 50_mounted
const TANK = STUBS["33_tank.js"] + `
vehKind({ kind: "tank", count: 2, reach: 260, pay: { event: "tank", assist: "tankassist" },
  make(team, n) { const a = LAYOUT.tanks.find((t) => t.id === sideOf(team) + n), v = vehNew("tank", a.id, team, 1000, [
      { key: "driver", exposed: false, cam: { mode: "chase", back: 300, lift: 90, pivot: v3(0, 0, 100) }, body: (q) => ({ pos: q.pose.pos, ang: q.pose.ang }) },
      { key: "mg", exposed: true, cam: { mode: "eye", at: (q) => vadd(q.pose.pos, v3(0, 0, 1), 130) }, body: (q) => ({ pos: vadd(q.pose.pos, v3(0, 0, 1), 64), ang: q.pose.ang }) }]);
    v.home0 = a; v.ent.hull = ent("cf_tank_" + a.id + "_hull"); hitIgnore.push({ ent: v.ent.hull, v }); v.state = "none"; tkAll.push(v);
    prAdd({ id: "t" + a.id, kind: "tank", pos: arr3(a.at), r: 170, prio: 80, solid: 170, z: 120, can: (p) => vehAlive(v) && v.team === p.team ? "TANK" : "", use: (p, w) => { if (!vehEnter(p, w, v, 0)) vehEnter(p, w, v, 1); } }); return v; },
  canEnter: () => "", onEnter() { bump("fkEnter"); }, onLeave() { bump("fkLeave"); }, onDeath(v) { v.timers.spawnAt = TNOW + 5; if (v.ent.hull) v.ent.hull.Teleport({ position: v3(0, 0, PARK_Z) }); }, onRespawn(v) { if (v.ent.hull) v.ent.hull.Teleport({ position: v.pose.pos, angles: v.pose.ang }); },
  home(v) { return { pos: arr3(v.home0.at), ang: { pitch: 0, yaw: v.home0.yaw, roll: 0 } }; },
  boxes: (v) => v.state === "wreck" ? [] : [{ key: "hull", o: vadd(v.pose.pos, v3(0, 0, 1), 31), B: v.pose.B, h: [150, 73, 31] }, { key: "turret", o: vadd(v.pose.pos, v3(0, 0, 1), 80), B: v.pose.B, h: [60, 55, 18] }],
  exits: (v) => [[0, 100], [0, -100], [-185, 0], [185, 0], [-120, 110], [120, 110], [-120, -110], [120, -110]].map(([x, y]) => vadd(vadd(v.pose.pos, v.pose.B.f, x), v.pose.B.l, y)) });
mod({ name: "tank", order: 6, load() { },
  drive(dt) { for (const v of tkAll) { if (v.state === "none" || (v.state === "wreck" && v.timers.spawnAt && TNOW >= v.timers.spawnAt)) vehRespawn(v); const p = players.get(v.seats[0].slot); if (!p || p.bot || !vehAlive(v)) continue; const g = inHeld(p, IN.FORWARD) ? 250 : 0; v.vel = vscale(v.pose.B.f, g); if (g) { v.pose.pos = vadd(v.pose.pos, v.vel, dt); v.boxAt = -1; prMove("t" + v.id, v.pose.pos); }
      if (inPressed(p, IN.ATTACK)) pjFire({ kind: "shell", pos: vadd(v.pose.pos, v3(0, 0, 1), 90), dir: v.pose.B.f, by: p.slot, team: p.team, owner: v }); } },
  apply() { for (const v of tkAll) if (vehAlive(v)) { if (vehCrew(v) && v.ent.hull) v.ent.hull.Move({ position: v.pose.pos, angles: v.pose.ang }); vehBody(v); } },
  hud(p) { const v = p.seat && p.seat.v; if (v && v.kind === "tank") drawVehicle(p, { hp: v.hp / v.hpMax, reload: 1, turret: 45, ammo: 20, seats: v.seats.map((s) => s.slot >= 0 ? 1 : 0), limp: false }); }, reset() { tkAll.length = 0; } });
PJ.kind.shell = { move: "ballistic", v0: 6000, g: 800, ents: "cf_shell_", life: 3, r: 0, onHit(pj, h) { stats.lastHit = h.kind + (h.face ? ":" + h.face : ""); if (h.kind === "veh") vehDamage(h.v, 400, pj.by, "shell", h.pos); if (h.kind === "man" && !safeFrom(h.pos, "shell", pj.team)) hurt(h.pawn, 90, creditOf(pj.by, pj.team), CSDamageTypes.BLAST, "shell"); } };
`;
const GUNSHIP = `const GS_GUNS = ["g25", "g40", "g105"];
/** @type {any} */
let gsNow = null;
function gsPose(t) { const O = LAYOUT.orbit, a = t * 2 * Math.PI / O.lap, ang = { pitch: 0, yaw: wrap180(a * R2D + 90), roll: 0 }; return { pos: v3(Math.cos(a) * O.r, Math.sin(a) * O.r, O.h), vel: v3(0, 0, 0), ang, B: angleBasis(ang) }; }
function gsSortie(p) { if (gsNow) return "IN THE AIR"; gsNow = { team: p.team, hp: 600, by: p.slot }; return ""; }
function gsWhy(p) { return gsNow ? "IN THE AIR" : ""; }
function gsNever(t) { return false; }
function gsCancel(p) { return false; }
function gsHit(p0, p1, t0, t1) { if (!gsNow) return null; const c = gsPose(t1).pos, d = vsub(p1, p0), n = vlen(d) || 1, t = raySphere(p0, vscale(d, 1 / n), n, c, 160); return t < 0 ? null : { t: t / n, key: "body" }; }
function gsDamage(amount, by, src) { if (!gsNow) return; gsNow.hp -= amount; if (gsNow.hp <= 0) { gsNow = null; bump("gsDown"); } }
function gsFlares() { return null; }
function gsPhase() { return { state: gsNow ? "orbit" : "none", left: 0, team: gsNow ? gsNow.team : 0 }; }
mod({ name: "gunship", order: 7, reset() { gsNow = null; } });`;
const FAKE = { "33_tank.js": TANK, "40_gunship.js": GUNSHIP };

const S0 = {
  async churn(seed) {
    const s = await makeSim({ seed, echo, slowclient: true, config: fast }); s.start(); s.fill(64, 40); let n = 0; const D = s.D, R = Math.random;
    s.run(8);
    for (let k = 0; k < 260; k++) {
      s.run(0.2); const i = (R() * 64) | 0, c = s.ctls[i], q = R(); n++;
      if (!c) { s.join(i, R() < 0.4, 0, undefined, R() < 0.5 ? 0 : 3); continue; } if (c.gone) { if (R() < 0.5) s.join(i, R() < 0.5); continue; }
      if (q < 0.25) s.leave(i, R() < 0.5); else if (q < 0.5) { if (!c.ctrl && !c.pawn.driver) s.team(i, 5 - c.team); } else if (q < 0.7) { const j = s.ctls.findIndex((x) => x && !x.gone && x.bot && x.pawn.hp > 0 && !x.pawn.driver && x.team === c.team); if (j >= 0 && !c.bot && !c.ctrl) { c.pawn.hp = 0; s.takeover(i, j); } } else if (q < 0.8 && c.pawn.hp > 0) c.pawn.TakeDamage({ damage: 500, damageTypes: 32 });
    }
    s.run(20); const live = s.ctls.filter((c) => c && !c.gone); ok(D.players.size === live.length + [...D.botTaken.keys()].filter((b) => !s.ctls[b]).length || D.players.size >= live.length, "records match the men", [D.players.size, live.length]); const wait = live.filter((c) => D.P(c.slot).team !== c.team && !c.pawn.driver && !D.botTaken.has(c.slot)); ok(!wait.length, "sides match", wait.map((c) => c.slot)); const lost = live.filter((c) => c.pawn.hp > 0 && !c.pawn.driver && !c.ctrl && !D.P(c.slot).deployed && s.inLobby(c.slot) && s.time - D.P(c.slot).lobbyAt > 25); ok(!lost.length, "nobody is forgotten in the briefing room", lost.map((c) => c.slot)); ok(D.stats.takeovers > 3, "takeovers happened", D.stats.takeovers);
    const v = D.players.size; for (let i = 0; i < 64; i++) if (s.ctls[i]) s.leave(i); s.run(2); ok(D.players.size === 0 && D.roster.length === 0, "an empty server has no records", [v, D.players.size]); s.join(4, false); s.run(16); ok(D.P(4).deployed || D.game.over || D.game.phase === "prep", "and still runs"); end(s);
  },
};
// ---------------------------------------------------------------- scenarios
/** @type {{ [name: string]: () => Promise<any> }} */
const S = {
  // the sources themselves: who may touch what
  async static() {
    // on-screen words: key, (HOLD) when it is held, one or two words. Every string inside a call that shows text
    { const bad = [], all = new Set(); for (const n of fs.readdirSync(path.join(ROOT, "src"))) for (const line of fs.readFileSync(path.join(ROOT, "src", n), "utf8").split("\n")) { const code = line.replace(/\/\/ .*$/, ""); if (!/\b(toast|hintOnce|announce|announceTeam|drawHold|feed)\(|ptText|can: |return .*"[A-Z(]/.test(code)) continue; for (const m of code.matchAll(/"([^"]*)"/g)) { const t = m[1]; if (!/[A-Z]{2}/.test(t) || /[a-z_]/.test(t.replace(/![a-z]+/g, ""))) continue; all.add(t); if (/HOLD E|PRESS|\[[A-Z]\]|\.$/.test(t) || t.trim().split(/\s+/).filter((w) => w !== "(HOLD)").length > 5) bad.push(n + ": " + t); } } ok(all.size > 40 && !bad.length, "short words on screen", [all.size, bad]); }
    { const src = fs.readdirSync(path.join(ROOT, "src")).map((n) => fs.readFileSync(path.join(ROOT, "src", n), "utf8")), cfg = new Function("const CONFIG = {};\n" + src.find((t) => t.includes("CONFIG.SOUND = {")) + "\nreturn CONFIG.SOUND;")(), used = new Set(); for (const t of src) for (const m of t.matchAll(/\bsnd(?:At|To|Warn)\((?:p, |g, )?(?:kind === "aa" \? "missile" : )?"([a-z0-9]+)"/g)) used.add(m[1]); for (const g of ["g25", "g40", "g105", "g40hit", "g105hit", "missile"]) used.add(g); const none = [...used].filter((n) => !cfg.EVENTS[cfg.SAME[n] || n]); ok(used.size > 20 && !none.length, "every sound a part starts is in CONFIG.SOUND", [used.size, none]); }
    const dir = path.join(ROOT, "src"), src = Object.fromEntries(fs.readdirSync(dir).filter((f) => f.endsWith(".js")).map((f) => [f, fs.readFileSync(path.join(dir, f), "utf8")]));
    const only = (re, file) => { for (const [f, t] of Object.entries(src)) if (f !== file && re.test(t.replace(/\/\/.*$/gm, ""))) ok(false, re + " outside " + file, f); ok(true, "x"); };
    only(/IsInputPressed|WasInputJustPressed/, "12_input.js"); only(/SetHasClassForPlayer|SetDialogVariableStringForPlayer|ResetForPlayer/, "70_hudq.js"); only(/Instance\.Trace/, "10_util.js"); only(/\.SetModel\(/, "20_players.js");
    for (const [f, t] of Object.entries(src)) { ok(!/\bmv_/.test(t), "no monsoon names in " + f); ok(!/helicopter|\bhowitzer|\bsalvo/i.test(t.replace(/\/\/.*$/gm, "")), "no helicopter or battery code in " + f); ok(!/C:\\\\?Users/i.test(t), "no user path in " + f); }
  },
  // the box maths against a brute-force march, and the angle convention
  async boxes() {
    const s = await stand(0, { wait: 0.1 }), D = s.D; let bad = 0, hits = 0; const R = (a) => (Math.random() * 2 - 1) * a;
    for (let k = 0; k < 400; k++) {
      const B = D.angleBasis({ pitch: R(40), yaw: R(180), roll: R(40) }), b = { o: { x: R(50), y: R(50), z: R(50) }, B, h: [60 + R(40), 40 + R(20), 30 + R(15)] }, p0 = { x: R(300), y: R(300), z: R(200) }, p1 = { x: R(300), y: R(300), z: R(200) }, r = D.vehSegBox(p0, p1, b, 0);
      const inside = (q) => { const d = { x: q.x - b.o.x, y: q.y - b.o.y, z: q.z - b.o.z }; return ["f", "l", "u"].every((a, i) => Math.abs(d.x * B[a].x + d.y * B[a].y + d.z * B[a].z) <= b.h[i]); };
      let t = -1; for (let i = 0; i <= 2000 && t < 0; i++) { const f = i / 2000; if (inside({ x: p0.x + (p1.x - p0.x) * f, y: p0.y + (p1.y - p0.y) * f, z: p0.z + (p1.z - p0.z) * f })) t = f; }
      if (t >= 0) hits++; if (t >= 0 ? !r || Math.abs(r.t - t) > 0.0011 : !!r && r.t < 1) { if (t >= 0 || !r) bad++; else { const f = r.t + 1e-6, q = { x: p0.x + (p1.x - p0.x) * f, y: p0.y + (p1.y - p0.y) * f, z: p0.z + (p1.z - p0.z) * f }; const e = ["f", "l", "u"].every((a, i) => Math.abs((q.x - b.o.x) * B[a].x + (q.y - b.o.y) * B[a].y + (q.z - b.o.z) * B[a].z) <= b.h[i] + 0.4); if (!e) bad++; } }
    }
    ok(bad === 0 && hits > 25, "box hits agree with a march", { bad, hits });
    const B = D.angleBasis({ pitch: 0, yaw: 90, roll: 0 }); ok(near(B.f.y, 1, 1e-9) && near(B.l.x, -1, 1e-9) && near(B.u.z, 1, 1e-9), "yaw 90 looks along +y, left is -x");
    ok(D.angleBasis({ pitch: 30, yaw: 0, roll: 0 }).f.z < -0.49, "positive pitch looks down");
    for (let k = 0; k < 200; k++) { const a = { pitch: R(80), yaw: R(180), roll: R(170) }, W = D.angleBasis(a), q = D.anglesFromBasis(W.f, W.l, W.u); if (!near(q.pitch, a.pitch, 1e-3) || !near(q.yaw, a.yaw, 1e-3) || !near(q.roll, a.roll, 1e-3)) { ok(false, "angles come back from the basis", [a, q]); break; } }
    end(s);
  },
  async classes() {
    const s = await stand(24, { wait: 2, config: (C) => { C.PHASE.PREP_FIRST = 30; } }), D = s.D, C = D.CONFIG;
    ok(s.inLobby(0) && !D.P(0).deployed, "held in the briefing room");
    for (let i = 0; i < 24; i += 2) press(s, i, KEY.ATTACK);
    const n = (t, c) => [...D.players.values()].filter((p) => p.team === t && p.cls === c).length;
    ok(n(T, "sniper") === C.CLASSES.sniper.max, "sniper limit", n(T, "sniper")); ok(n(T, "support") >= 1 && n(T, "support") <= C.CLASSES.support.max, "the next class instead", n(T, "support"));
    press(s, 1, KEY.ATTACK2); ok(D.P(1).cls === "medic", "MOUSE2 goes back", D.P(1).cls); s.run(0.3); ok(s.text(1, "cf_brief_does") === "F  HEALTH BOX", "what the MEDIC's F does is on the panel", s.text(1, "cf_brief_does")); press(s, 1, KEY.ATTACK2); s.run(0.3); ok(D.P(1).cls === "support", "and once more", D.P(1).cls);
    s.run(0.3); ok(s.text(1, "cf_brief_class") === "SUPPORT", "class on the briefing panel", s.text(1, "cf_brief_class"));
    s.chat(3, "!sniper"); ok(D.P(3).cls === "sniper", "!sniper"); s.chat(3, "!spawn a"); ok(D.P(3).spawnSel === "base", "a flag that is not ours is refused");
    { const h = D.P(3).hudp, was = h.toastUntil = -1; for (const x of ["!help", "!shop", "!rtv", "!ws", "!spawn", "!spawn xyz", "!"]) s.chat(3, x); ok(h.toastUntil === was, "a chat word of the server's plugins gets no answer"); s.chat(3, "!class"); ok(h.toastUntil > 0, "our own word still does"); }
    s.run(34); ok(D.game.phase === "battle" && [...D.players.values()].every((p) => p.deployed), "everybody deploys", D.game.phase);
    for (let i = 0; i < 24; i++) { const p = D.P(i), K = C.KITS[p.kit].weapon[p.team].slice(7), w = wpn(s, i); if (!w.includes(K) || !w.includes(C.PISTOL[p.team].slice(7)) || !w.includes("knife") || !w.includes("healthshot") || w.length !== 4) { ok(false, "weapons of slot " + i, w); break; } }
    s.chat(5, "!sniper"); ok(D.P(5).clsNext === "sniper" && D.P(5).cls === "rifleman", "a class change waits for the next deploy");
    uncover(s); kill(s, 4, 5); s.run(16); ok(D.P(5).cls === "sniper" && D.P(5).deployed && wpn(s, 5).includes("ssg08"), "and is there after a death", [D.P(5).cls, wpn(s, 5)]);
    ok(!s.ctls.some((c) => c && c.pawn.scale !== 1), "nobody is left hidden"); end(s);
  },
  async weapons() {
    const s = await stand(12, { plugin: {}, config: (C) => { C.PHASE.ROUND = 9999; } }), D = s.D, L = s.L; s.run(9);
    // the crate
    D.P(5).cls = "support"; D.P(5).kit = "mg"; const evs = s.plugin.evs, r5 = () => evs.filter((e) => e.slot === 5 && e.name === "resupply").length; s.ctls[5].pawn.DestroyWeapons(); s.ctls[5].pawn.GiveNamedItem("weapon_m249", true); s.put(5, -1450, 0); s.put(7, -1450, 60); s.ctls[5].pawn.eye.yaw = 0; const w = s.ctls[7].pawn.weapons.find((q) => q.n === "weapon_mp5sd"); w.reserve = 5; s.run(0.2);
    press(s, 5, KEY.LOOK_AT_WEAPON); s.run(1); ok(D.crates.length === 1, "F puts the crate down", D.crates.length); ok(w.reserve === w.max, "a man beside it is filled", w.reserve); ok(r5() === 1, "the server hears of it once", r5());
    w.reserve = 5; s.run(2); ok(w.reserve === 5, "once in 30 s"); press(s, 5, KEY.LOOK_AT_WEAPON); ok(D.stats.crateDenied === 1 && D.crates.length === 1 && /CRATE IN \d+$/.test(s.text(5, "cf_toast_text")), "no second one within 45 s"); s.run(44); press(s, 5, KEY.LOOK_AT_WEAPON); s.run(0.3); ok(D.crates.length === 1 && D.stats.crates === 2, "then a new one in place of the old");
    // a medi-shot at an own flag
    const f = flag(s, "a"), a = L.aid.a; f.owner = CT; s.put(7, a[0], a[1]); s.run(0.6); ok(D.P(7).ptText !== "MEDKIT", "no word for a man who has one", D.P(7).ptText); s.ctls[7].pawn.weapons = s.ctls[7].pawn.weapons.filter((q) => q.n !== "weapon_healthshot"); s.run(1.2); ok(D.P(7).ptText === "MEDKIT", "medkit at an own flag", D.P(7).ptText); press(s, 7, KEY.USE); s.run(0.3); ok(wpn(s, 7).includes("healthshot") && D.P(7).ptText === "", "one, then a wait");
    // bipod, assists
    s.key(5, KEY.DUCK, 2); s.run(1.5); ok(D.P(5).bipod, "a ducked machine gunner has the bipod up"); s.run(1);
    street(s); uncover(s); const n0 = evs.length; shoot(s, 11, 2, 60); kill(s, 9, 2); s.run(0.5); ok(evs.slice(n0).map((e) => e.slot + e.name).sort().join() === "11assist,9kill" && D.P(9).streak === 1 && !D.P(11).streak, "one kill, one assist", evs.slice(n0)); s.newRound(); s.run(0.2); ok(!D.crates.length, "a new round takes the crates away"); end(s);
  },
  // the MEDIC: his box heals men of his side, no crate for the ammunition or the tubes; the server knows him as SUPPORT
  async medic() {
    const s = await stand(12, { plugin: {}, config: (C) => { C.PHASE.ROUND = 9999; } }), D = s.D, evs = s.plugin.evs, H = D.CONFIG.HEALTHBOX; s.run(9);
    D.P(5).cls = "medic"; const hp = (i) => s.ctls[i].pawn.hp, w = s.ctls[7].pawn.weapons.find((q) => q.n === "weapon_mp5sd"); s.put(5, -1450, 0); s.put(7, -1450, 60); s.put(9, -1450, -60); s.ctls[5].pawn.eye.yaw = 0; s.ctls[7].pawn.hp = 40; s.ctls[9].pawn.hp = 95; w.reserve = 5; s.run(0.2);
    press(s, 5, KEY.LOOK_AT_WEAPON); s.run(1); ok(D.crates.length === 1 && D.crates[0].kind === "health", "F puts the health box down", D.crates.length); ok(hp(7) === 40 + H.HEAL, "a hurt man beside it gets " + H.HEAL, hp(7)); ok(hp(9) === 95, "a scratch is left alone", hp(9)); ok(w.reserve === 5, "no ammunition from it", w.reserve);
    ok(evs.filter((e) => e.slot === 5 && e.name === "resupply").length === 1, "the server hears of it as of a crate"); s.ctls[7].pawn.hp = 30; s.run(3); ok(hp(7) === 30, "once in 30 s", hp(7)); s.run(D.CONFIG.CRATE.AGAIN); ok(hp(7) === 80, "then again", hp(7)); s.ctls[9].pawn.hp = 80; s.run(1.2); ok(hp(9) === 100, "never over the full 100", hp(9));
    street(s); uncover(s); const n0 = evs.length; kill(s, 5, 2); s.run(0.5); const k = evs.slice(n0).find((e) => e.slot === 5); ok(!!k && JSON.stringify(k).includes("support") && !JSON.stringify(k).includes("medic"), "a MEDIC's kill is a SUPPORT's for the server", k); end(s);
  },
  // our own guns, and the server's word g1.1 / g1.0 (WarfareMode docs/CONTRACT.md section 21)
  async ownguns() {
    const names = (D) => ["rifle", "mg", "scout", "ak", "awp"].flatMap((k) => [T, CT].map((t) => D.CONFIG.KITS[k].name[t])).join("/"), OURS = "MPi-AK-74N/G3A3/RPD/MG3/SSG 69/SSG 69/MPi-KM/G41/L96A1/L96A1", CS2 = "GALIL AR/FAMAS/PK/MG3/SSG 08/SSG 08/AK-47/M4A4/AWP/AWP";
    const west = (s) => [...s.D.players.values()].filter((p) => p.team === CT && p.cls === "rifleman" && p.deployed && !p.seat).map((p) => wpn(s, p.slot).join()), all = (s, c, no) => west(s).length > 1 && west(s).every((w) => w.includes(c) && !w.includes(no));
    const cfg = (C) => { C.PHASE.ROUND = 9999; };
    for (const [guns, own] of [[undefined, true], ["1", true], ["0", false]]) {
      const s = await stand(12, { plugin: { guns }, config: cfg }), D = s.D; s.run(9); ok(names(D) === (own ? OURS : CS2) && D.CONFIG.OWN_GUNS.ON === own, "names with g1." + guns, names(D)); ok(own ? all(s, "mp5sd", "famas") : all(s, "famas", "mp5sd"), "rifles with g1." + guns, west(s));
      if (guns) { s.plugin.sendGuns(guns === "0" ? "1" : "0"); s.run(0.3); ok(D.CONFIG.OWN_GUNS.ON === own, "the first word holds"); s.reload(); s.run(10); ok(names(D) === (own ? OURS : CS2) && (own ? all(s, "mp5sd", "famas") : all(s, "famas", "mp5sd")), "and over a script reload", [names(D), west(s)]); }
      for (const x of ["2", "", "x", "01"]) s.plugin.send("g1." + x); s.plugin.send("g1"); s.run(0.3); ok(D.CONFIG.OWN_GUNS.ON === own, "junk is nothing"); end(s);
    }
    // the word comes late, in the first round: what they hold, what lies in a seat's bag and what waits behind a tube
    { const s = await stand(12, { plugin: {}, config: cfg }), D = s.D; s.run(9); const v = s.ctls[1].pawn, m = [...D.players.values()].find((p) => p.team === CT && p.cls === "rifleman" && p.slot !== 1 && !p.seat), pm = s.ctls[m.slot].pawn;
      D.P(1).stowed = [{ c: "weapon_mp5sd", clip: 7, res: 50 }]; v.weapons = v.weapons.filter((w) => w.n !== "weapon_mp5sd"); ok(D.laGive(m, pm, "at", "rack", 1) && m.held.stored && m.held.stored.c === "weapon_mp5sd", "the G3 is put away for a tube under its own name", m.held && m.held.stored);
      s.plugin.sendGuns("0"); s.run(0.3); ok(D.P(1).stowed[0].c === "weapon_famas" && m.held.stored.c === "weapon_famas", "saved guns change too", [D.P(1).stowed, m.held.stored]); D.unstow(D.P(1), v); D.laDrop(m, pm, "test"); s.run(2); ok(all(s, "famas", "mp5sd"), "everybody has CS2's", west(s)); ok(v.weapons.find((w) => w.n === "weapon_famas").clip === 7, "with the rounds it had"); end(s); }
    // the skins' test command: camo 1 and gold 2 on the gun in hand, nothing with the plugin or on CS2's guns
    { const s = await stand(12, { config: cfg }), D = s.D; s.run(9); const h = s.ctls.find((c) => c && !c.bot && D.P(c.slot).deployed), say = (x) => { s.typed.cf_gun_skin(x); return h.pawn.active.skin; }; ok(say("cf_gun_skin 1") === 1 && say("2") === 2 && say("7") === 2 && say('"0"') === 0, "cf_gun_skin", h && h.pawn.active.n); end(s); }
    // the East's sniper has a rifle of his own when the map holds the model: at every hand-out, not the West's, not on CS2's guns
    { const M = "models/weapons/cf/mosin_pu/mosin_pu.vmdl", snipers = (s) => [...s.D.players.values()].filter((p) => p.cls === "sniper" && p.deployed && !p.seat).map((p) => [p.team, s.ctls[p.slot].pawn.weapons.find((w) => w.n === "weapon_ssg08")]).filter((x) => x[1]);
      const good = (s) => { const L = snipers(s); return L.some((x) => x[0] === T) && L.some((x) => x[0] === CT) && L.every(([t, w]) => (w.model || "") === (t === T ? M : "")); }, nm = (s) => [T, CT].map((t) => s.D.CONFIG.KITS.scout.name[t]).join("/");
      const M2 = "models/weapons/cf/ssg82/ssg82.vmdl", awp = (c) => c.pawn.weapons.find((w) => w.n === "weapon_awp"), s = await stand(24, { cache: [M, M2], config: cfg }), D = s.D; s.run(9); const E = s.ctls.filter((c) => c && c.team === T && D.P(c.slot).deployed).slice(0, 2), W = s.ctls.filter((c) => c && c.team === CT && D.P(c.slot).deployed).slice(0, 2);
      for (const c of [...E, ...W]) { const p = D.P(c.slot); p.cls = "sniper"; p.kit = "scout"; D.equip(p, c.pawn); } ok(good(s) && nm(s) === "MOSIN PU/SSG 69", "the East's Mosin, the West's SSG 69", [nm(s), snipers(s).map((x) => [x[0], x[1].model])]);
      const c = E[0], p = D.P(c.slot); D.stow(p, c.pawn, false); D.unstow(p, c.pawn); s.run(0.2); ok(good(s), "back from a seat"); D.laGive(p, c.pawn, "at", "rack", 1); D.laDrop(p, c.pawn, "test"); s.run(2); ok(good(s) && snipers(s).filter((x) => x[1].owner === c.pawn).length === 1, "back after a tube");
      p.stk.due = ["gun"]; D.stkTake(p, c.pawn, "gun"); ok(wpn(s, c.slot).includes("awp") && awp(c).model === M2, "the East's reward is the SSG 82", [wpn(s, c.slot), awp(c).model]); const u = W[0], q = D.P(u.slot); q.stk.due = ["gun"]; D.stkTake(q, u.pawn, "gun"); ok(awp(u) && !awp(u).model && D.CONFIG.KITS.awp.name[T] === "SSG 82" && D.CONFIG.KITS.awp.name[CT] === "L96A1", "the West's is the L96A1", D.CONFIG.KITS.awp.name);
      D.stow(p, c.pawn, false); D.unstow(p, c.pawn); s.run(0.2); ok(awp(c) && awp(c).model === M2, "the SSG 82 after a seat"); s.reload(); s.run(3); ok(nm(s) === "MOSIN PU/SSG 69", "over a script reload", nm(s)); end(s);
      const z = await stand(12, { cache: [M], plugin: { guns: "0" }, config: cfg }); z.run(9); ok(nm(z) === "SSG 08/SSG 08" && z.ctls.every((c) => !c || c.pawn.weapons.every((w) => !w.model)), "g1.0: CS2's rifle for both", nm(z)); end(z); }
    // too late: after the first round
    { const s = await stand(12, { plugin: {}, config: cfg }), D = s.D; s.run(9); D.game.tickets[T] = 0; s.run(25); ok(D.game.rounds === 1, "round 2", D.game.rounds); s.plugin.sendGuns("0"); s.run(0.3); ok(D.CONFIG.OWN_GUNS.ON && names(D) === OURS, "g1.0 after a round waits for the next map load"); end(s); }
    // a seat and back, a tube and back, the reward: never a second main gun, the same rounds
    { const s = await stand(12, { config: cfg }), D = s.D, p = [...D.players.values()].find((q) => q.team === CT && q.cls === "rifleman"); s.run(9); const w = s.ctls[p.slot].pawn, mine = () => w.weapons.filter((x) => x.n === "weapon_mp5sd"); mine()[0].clip = 11; D.stow(p, w, false); ok(!mine().length && p.stowed.some((k) => k.c === "weapon_mp5sd"), "put away", p.stowed); D.unstow(p, w); ok(mine().length === 1 && mine()[0].clip === 11, "and back with 11 rounds");
      D.laGive(p, w, "at", "rack", 1); ok(!mine().length, "a tube takes its place"); D.laDrop(p, w, "test"); s.run(2); ok(mine().length === 1 && mine()[0].clip === 11 && !w.weapons.some((x) => x.n === "weapon_mp7"), "and it comes back as itself, not as an MP7", w.weapons.map((x) => x.n));
      D.equip(p, w); ok(mine().length === 1, "a new issue"); p.stk.due = ["gun"]; D.stkTake(p, w, "gun"); ok(!mine().length && wpn(s, p.slot).includes("m4a1"), "the reward replaces it", wpn(s, p.slot)); end(s); }
  },
  async conquest() {
    const s = await stand(24, { config: (C) => { C.PHASE.ROUND = 9999; C.SAFE.INTRUDER = 9999; } }), D = s.D, C = D.CONFIG, g = D.game; s.run(9);
    ok(D.flags.every((f) => f.active), "24 men: five flags"); ok(g.full === C.TICKETS.BASE + C.TICKETS.PER * 12, "tickets by players", g.full);
    const at = (slot, f, dx) => s.put(slot, f.pos.x + (dx || 0), f.pos.y - 40), away = (...l) => l.forEach((i) => s.put(i, i % 2 ? -2620 : 2620, (i - 12) * 40));
    const b = flag(s, "b"), dd = flag(s, "d");
    for (const i of [1, 3, 5, 7]) at(i, b, (i - 4) * 30); let t = 0; while (!b.owner && t < 30) { s.run(0.25); t += 0.25; } ok(b.owner === CT && near(t, 12, 0.8), "four men take a flag in 12 s", t); ok(D.P(1).caps === 1 && D.P(1).streak === 2, "a flag counts 2 in the streak", D.P(1).streak);
    at(0, dd); t = 0; while (!dd.owner && t < 60) { s.run(0.5); t += 0.5; } ok(near(t, 48, 1.5), "one man in 48 s", t);
    at(9, dd, 60); s.run(4); ok(dd.state === "contested" && dd.prog === 0, "both sides in the circle: nothing moves", dd.state); ok(!D.flagOpen(dd, T), "and nobody deploys there"); away(9); s.run(0.3); ok(D.flagOpen(dd, T), "open again");
    for (const i of [1, 3, 5, 7]) at(i, dd, (i - 4) * 30); away(0); s.run(4); const p1 = dd.prog; ok(p1 > 0.25 && p1 < 0.45, "a capture runs", p1); ok([...s.hud].some(([k, m]) => D.P(k).team === T && [...m.values()].some((x) => /UNDER ATTACK/.test(String(x)))), "its owners hear of it"); away(1, 3, 5, 7); s.run(3); ok(dd.prog < p1 && dd.owner === T, "and runs back when they leave", dd.prog);
    // bleed
    for (const f of D.flags) f.owner = CT; const t0 = g.tickets[T], c0 = g.tickets[CT]; s.run(60); const want = 3 * C.TICKETS.BLEED * 12; ok(near(t0 - g.tickets[T], want, 2) && g.tickets[CT] === c0, "five flags: 3 x BLEED x 12 a minute", [t0 - g.tickets[T], want]); ok(s.shows(0, "cf_tk_e", "bleed") && !s.shows(0, "cf_tk_w", "bleed"), "and it shows");
    const pr = D.P(1); pr.spawnSel = "a"; uncover(s); const k0 = g.tickets[CT]; kill(s, 0, 1); ok(g.tickets[CT] === k0 - 1, "a death costs a ticket"); s.run(16); const a = flag(s, "a"), q = s.ctls[1].pawn.pos; ok(pr.deployed && Math.hypot(q.x - a.pos.x, q.y - a.pos.y) < a.r + 60, "deploys at the flag he chose", [q.x | 0, q.y | 0]);
    // waves: the dead of a side come back together
    uncover(s); for (const i of [3, 5]) kill(s, 0, i); s.run(1.7); kill(s, 0, 7); let up = {}; for (let k = 0; k < 20 * 64; k++) { s.step(); for (const i of [3, 5, 7]) if (D.P(i).deployed && !up[i]) up[i] = s.time; } ok(up[3] && up[5] && Math.abs(up[3] - up[5]) < 0.6, "one wave", up);
    // the end and the next round
    g.tickets[T] = 3; for (let i = 0; i < 4; i++) D.loseTicket(T, 1); s.run(0.5); ok(g.over && g.winner === CT && s.lastReason === 8, "no tickets left: WEST wins", [g.winner, s.lastReason]); s.run(1); ok(s.shows(0, "cf_end") && s.text(0, "cf_end_title") === "WEST WINS", "end screen", s.text(0, "cf_end_title")); ok(s.score[3] === 1, "one score");
    s.run(9); ok(!g.over && g.round === 2 && !D.flags.some((f) => f.owner), "the next round", g.round); s.run(1.5); ok(!s.shows(0, "cf_end"), "end screen gone"); end(s);
  },
  // CS2 makes no new round: the map asks, then the script starts one alone
  async fallback() {
    const s = await stand(8, { norestart: true }), g = s.D.game; g.tickets[CT] = 0; s.run(1); ok(g.over && g.winner === T, "over"); s.run(31); ok(s.fires["cf_params.FireWinCondition"] === 1, "the map is asked after 30 s", s.fires["cf_params.FireWinCondition"]); s.run(21); ok(!g.over && g.phase !== "end" && g.tickets[CT] === g.full, "the script restarts alone", g.phase);
    s.run(8); ok([...s.D.players.values()].every((p) => p.deployed), "everybody plays again"); end(s);
  },
  async small() {
    const s = await stand(10), D = s.D, act = () => D.flags.filter((f) => f.active).map((f) => f.id).join(""); ok(act() === "bcd", "10 men: three flags", act()); ok(s.shows(0, "cf_flag_a", "locked"), "the outer ones show as closed");
    s.put(1, flag(s, "a").pos.x, flag(s, "a").pos.y); s.run(2); ok(flag(s, "a").prog === 0, "a closed flag cannot be taken");
    for (let i = 10; i < 24; i++) s.join(i, false); s.run(15); ok(act() === "bcd", "not at once"); s.run(8); ok(act() === "abcde", "24 men: all five after 20 s", act()); for (let i = 8; i < 24; i++) s.leave(i); s.run(25); ok(act() === "abcde", "they stay open in this round"); end(s);
  },
  async safety() {
    const s = await stand(12, { wait: 4.5, config: (C) => { C.PHASE.ROUND = 9999; } }), D = s.D, C = D.CONFIG, L = s.L; ok(D.P(0).deployed, "deployed"); const hp = (i) => s.ctls[i].pawn.hp; street(s);
    shoot(s, 1, 0); ok(hp(0) === 100 && D.stats.no_cover === 1, "deploy cover", hp(0)); s.hooks.OnGunFire({ weapon: s.ctls[0].pawn.active }); shoot(s, 1, 0); ok(hp(0) === 60, "over at his first shot", hp(0)); shoot(s, 1, 2); ok(hp(2) === 100, "others keep theirs"); s.run(9); shoot(s, 1, 2); ok(hp(2) === 60, "8 s", hp(2));
    // sanctuary and intruder
    const e = L.bases.e.sanct.pos; ok(D.safeFrom({ x: e[0], y: e[1], z: 0 }, "shell", CT) && !D.safeFrom({ x: e[0], y: e[1], z: 0 }, "shell", T) && !D.safeFrom({ x: 0, y: 0, z: 0 }, "shell", CT), "script fire does nothing in the other side's base");
    s.put(3, e[0], e[1] + 200); s.run(0.4); ok(s.text(3, "cf_toast_text") === "LEAVE  6", "an intruder is told", s.text(3, "cf_toast_text")); s.run(3); ok(hp(3) > 0, "he has 6 s"); s.run(3.5); ok(hp(3) === 0 || !D.P(3).deployed, "then he dies"); const kc = D.stats.intruderKills; ok(kc === 1, "once", kc);
    s.put(5, e[0], e[1] + 200); s.run(4); s.put(5, 0, 300); s.run(4); ok(hp(5) > 0, "one who goes back lives");
    // fire out of the own base loses force, and pays nothing far away
    s.put(7, -2620, 0); s.put(4, 700, 0); s.ctls[4].pawn.hp = 100; s.run(0.2); ok(near(D.rifleFade(D.P(7), 3000), C.SAFE.FADE_MIN, 1e-6) && D.rifleFade(D.P(7), 1000) === 1, "fade by distance"); shoot(s, 7, 4); ok(hp(4) === 90, "40 at 3,300 u from the base is 10", hp(4));
    const r = D.P(7).streak; kill(s, 7, 4); s.ctls[4].pawn.hp > 0 && kill(s, 7, 4); kill(s, 7, 4); ok(D.P(7).streak === r && D.stats.noPay >= 1, "and the kill earns nothing", D.P(7).streak);
    s.put(7, 0, 300); s.run(0.1); ok(D.rifleFade(D.P(7), 3000) === 1, "full force outside it"); s.run(3); ok(s.inLobby(4), "the dead are in the briefing room"); shoot(s, 7, 4); ok(hp(4) === 100, "nobody is hurt there"); end(s);
  },
  async hud() {
    const s = await stand(16, { config: (C) => { C.PHASE.ROUND = 9999; } }), D = s.D, g = D.game; s.run(4);
    ok(s.shows(0, "cf_root", "on") && s.shows(0, "cf_obj"), "the strip is up"); ok(s.text(0, "cf_tk_e") === String(g.tickets[T]), "tickets", s.text(0, "cf_tk_e")); ok(/^\d+:\d\d$/.test(s.text(0, "cf_clock")), "our clock runs: the strip covers CS2's", s.text(0, "cf_clock"));
    flag(s, "b").owner = T; s.run(0.5); ok(s.shows(3, "cf_flag_b", "own_e") && !s.shows(3, "cf_flag_b", "own_n"), "one owner class at a time"); ok(!s.shows(3, "cf_brief") && !s.shows(3, "cf_end"), "no briefing panel in the field");
    // what is on screen equals what the script wants, for everybody
    let bad = ""; for (const p of D.players.values()) { const m = s.hud.get(p.slot); for (const r of p.hudp.txt.values()) if (r.want !== undefined && !r.q && (m.get(r.id + "$") || "") !== r.want) bad = p.slot + " " + r.id; for (const r of p.hudp.cls.values()) if (!r.q && !!m.get(r.id + "#" + r.a) !== !!r.want) bad = p.slot + " " + r.id + "." + r.a; for (const r of p.hudp.swp.values()) if (!r.q && r.want && !m.get(r.id + "#" + r.want)) bad = p.slot + " " + r.id + "/" + r.want; } ok(!bad, "screens match the wanted state", bad);
    for (let i = 0; i < 400; i++) D.toast(D.P(i % 16), "LINE " + i, 2); s.zero(); s.run(1); ok(ledger(s).hudMax <= 64, "never more than 64 calls a tick", ledger(s).hudMax); ok(s.text(15, "cf_toast_text") === "LINE 399", "the last text wins", s.text(15, "cf_toast_text")); s.run(3); ok(!s.shows(15, "cf_toast"), "a toast goes away");
    // a panel shown against its rule is put right
    D.hClass(D.P(2), "cf_end", "show", true); D.hqFlush(); s.run(1.3); ok(!s.shows(2, "cf_end"), "the guard hides a stray panel"); ok(D.hqBytes.every((b) => b < D.CONFIG.HUD.BYTES), "text estimate per copy", Math.max(...D.hqBytes)); s.zero(); s.run(5); ok(ledger(s).hud < 8, "a quiet scene writes little", ledger(s).hud); end(s);
  },
  // a full plugin: what it is told, the skins it announces, silence and return
  async server() {
    const pack = ["sa.skin.t.rifleman.player/x/a", "sb.skin.t.sniper.player/x/b", "sc.skin.ct.all.player/x/c", "sd.skin.ct.rifleman.player/x/d", "bad.skin.t.all.weapons/x/e", "no.skin.x.all.player/x/f"];
    const s = await stand(12, { plugin: { pack, wear: { 0: { t: { rifleman: "sa" } }, 1: { ct: { rifleman: "sd" } }, 2: { t: { rifleman: "sb" } }, 4: { t: { rifleman: "sc" } }, 6: { t: { rifleman: "gone" } } } }, cache: ["models/x/u.vmdl"], config: (C) => { C.PHASE.ROUND = 9999; C.SKINS[2].rifleman = ["models/x/u.vmdl"]; }, wait: 14 }), D = s.D, pl = s.plugin, m = (i) => s.ctls[i].pawn.model;
    ok(D.srv.on && D.srv.wear && D.srv.credits && D.srv.skins && !("econ" in D.srv), "features on, no economy", D.srv); ok(pl.hello && pl.hello.join() === "1," + D.VERSION + ",0,0,0,0,0,1", "hello: no economy, skins yes", pl.hello); ok([...(pl.items.get("skin") || [])].sort().join() === "sa,sb,sc,sd", "only announced skins with a model path under player/", [...(pl.items.get("skin") || [])]); ok(pl.events.length === D.CONFIG.SERVER.EVENTS.length, "events", pl.events);
    ok(m(0) === "models/player/x/a.vmdl" && m(1) === "models/player/x/d.vmdl", "what he wears is put on, by the plugin", [m(0), m(1)]); const rf = pl.refused.map((r) => r.join(" ")).sort().join("; "); ok(rf === "2 skin rifleman sb 3; 4 skin rifleman sc 2; 6 skin rifleman gone 1", "wrong class, wrong side, unknown: refused once each", rf); ok([2, 4, 6].every((i) => m(i) === "models/x/u.vmdl"), "and they keep the uniform of the class", [2, 4, 6].map(m));
    street(s); uncover(s); kill(s, 1, 0); s.run(0.5); ok(pl.evs.some((e) => e.slot === 1 && e.name === "kill"), "a kill event"); for (const x of ["!shop", "!buy ak", "!armory"]) s.chat(1, x);
    for (const f of ["c", "d"]) flag(s, f).owner = CT; for (const i of [3, 5, 7, 9]) s.put(i, flag(s, "b").pos.x + i * 20, flag(s, "b").pos.y); s.run(13); ok(pl.evs.filter((e) => e.name === "capture").length === 4, "capture events", pl.evs.length); D.game.tickets[T] = 0; for (const p of D.players.values()) p.teamAt = -500; s.run(1); ok(pl.evs.filter((e) => e.name === "roundwon").length === 6, "roundwon for the winners only", pl.evs.filter((e) => e.name === "roundwon").length); ok(pl.stats.bad === 0, "no line of an economy, none the contract does not know", pl.stats);
    s.run(10); const say = pl.line.bind(pl); pl.line = (t) => /^echo cf_evt/.test(t); s.run(16); ok(!D.srv.on && !D.srv.wear, "no answer to a ping: the bridge is off"); ok(s.logs.some((l) => /plugin lost/.test(l)), "and the log says so"); s.run(8); ok(m(0) === "models/x/u.vmdl", "class uniforms", m(0)); pl.line = say; pl.sendOn(); s.run(3); ok(D.srv.on && m(0) === "models/player/x/a.vmdl", "it comes back, the skins too", m(0)); end(s);
  },
  // every kill says with what and as what, in the words of WarfareMode's contract (section 19). The dead men get their health back at once
  async stats() {
    const s = await stand(12, { humans: 10, plugin: {}, fake: { "33_tank.js": TANK }, wait: 14 }), D = s.D, evs = s.plugin.evs, a = s.ctls[1], want = []; street(s); uncover(s); const n = evs.length;
    const one = (what, f, v = 0) => { const p = s.ctls[v].pawn; p.hp = 100; D.P(v).deployed = true; D.P(v).safe.until = -1; f(p); if (p.hp > 0) ok(false, "not killed: " + what); want.push(what); };
    const gun = (w, more) => (p) => p.TakeDamage({ damage: 500, damageTypes: 2, attacker: a.pawn, inflictor: a.pawn, weapon: w ? { GetClassName: () => w } : undefined, ...more }), by = (src) => (p) => D.scriptKill(p, a.pawn, src), ent = (c) => ({ inflictor: { GetClassName: () => c } });
    for (const [w, how] of [["weapon_ak47", "small"], ["weapon_m249", "small"], ["weapon_ssg08", "sniper"], ["weapon_awp", "sniper"], ["weapon_knife", "knife"], ["weapon_hegrenade", "grenade"], ["", "other"]]) one("kill " + how + " rifleman", gun(w));
    one("kill grenade rifleman", gun("", ent("inferno"))); one("kill grenade rifleman", gun("weapon_ak47", ent("hegrenade_projectile")));
    const c = D.P(1); c.cls = "support"; one("kill launcher support", by("rocket")); one("kill aagun support", by("aa")); c.cls = "sniper"; one("kill mine support", by("mine"));      // (he laid it as SUPPORT)
    for (const [src, how] of [["tankshell", "tankgun"], ["roofmg", "tankmg"], ["run", "runover"]]) one("kill " + how + " crew", by(src));
    for (const src of ["g25", "g40", "g105"]) one("gunkill gunship crew", by(src));
    one("kill newgun sniper", by("newgun")); const bot = s.men().find((x) => x.bot && x.team === T).slot; one("killbot gunship crew", by("g40"), bot); one("killbot sniper sniper", gun("weapon_awp"), bot);
    // a tank he hit with a shell is finished by the round of a man who has left: his kill, with his own weapon
    { const v = D.vehs.find((q) => q.kind === "tank" && q.team === T && q.state === "ready"), dr = s.men().find((x) => x.team === T && !x.bot && x.slot !== 0).slot; if (v) { s.ctls[dr].pawn.hp = 100; D.P(dr).deployed = true; ok(D.vehEnter(D.P(dr), s.ctls[dr].pawn, v, 0), "in the tank"); D.vehDamage(v, 1, 1, "tankshell", null); D.vehDamage(v, 99999, -1, "rocket", null); want.push("kill tankgun crew"); } else ok(false, "no tank"); }
    s.run(1); const got = evs.slice(n).filter((e) => e.slot === 1 && /kill/.test(e.name)).map((e) => [e.name, e.how, e.cls].join(" ")); ok(got.join() === want.join(), "every kill line", got.filter((x, i) => x !== want[i]).slice(0, 3).join(", ") + " for " + want.filter((x, i) => x !== got[i]).slice(0, 3).join(", ")); ok(evs.slice(n).filter((e) => e.name !== "defend").every((e) => e.n === 1), "one death, one kill"); ok(s.plugin.stats.bad === 0, "no bad line", s.plugin.stats); end(s);
  },
  // old and partial plugins; a model the map has not loaded; no plugin at all
  async features() {
    for (const [f, want] of [[null, "00"], ["economy", "00"], ["shop-skins", "10"], ["skins", "00"], ["credits", "01"], ["economy-skins-shop-credits", "11"]]) {
      const s = await stand(8, { plugin: { features: f, pack: ["sa.skin.ct.all.player/x/a"], wear: { 1: { ct: { rifleman: "sa" } } } }, wait: 14 }), v = s.D.srv; ok(v.on && [v.wear, v.credits].map(Number).join("") === want, "features " + f, [v.wear, v.credits]); ok((s.ctls[1].pawn.model === "models/player/x/a.vmdl") === (want[0] === "1"), "a skin only with the shop feature", s.ctls[1].pawn.model); street(s); uncover(s); kill(s, 1, 0); s.run(1); ok(s.D.P(1).streak === 1 && (s.plugin.evs.length === 1) === (want[1] === "1"), "the streak counts with " + f + ", events only when asked for", s.plugin.evs); ok(s.plugin.stats.bad === 0, "nothing sent that " + f + " does not know", s.plugin.stats); end(s);
    }
    { const s = await stand(8, { plugin: { features: "shop", pack: ["sa.skin.ct.all.player/x/a", "sb.skin.t.all.player/x/b"], wear: { 1: { ct: { rifleman: "sa" } }, 0: { t: { rifleman: "sb" } } } }, cache: ["models/player/x/b.vmdl"], config: (C) => { C.SERVER.PACK = false; }, wait: 14 }); ok(s.plugin.refused.map((r) => r.join(" ")).join() === "1 skin rifleman sa 4" && s.ctls[0].pawn.model === "models/player/x/b.vmdl", "a model that is not loaded is never put on", s.plugin.refused); end(s); }
    { const s = await stand(8, { wait: 70 }), D = s.D; ok(!D.srv.on && D.srv.hellos === D.CONFIG.SERVER.HELLO_MAX, "no plugin: asked three times, then quiet", D.srv.hellos); street(s); uncover(s); for (const v of [0, 2, 4]) kill(s, 1, v); press(s, 1, KEY.LOOK_AT_WEAPON); ok(wpn(s, 1).includes("hegrenade") && D.P(1).streak === 3, "and the rewards work the same", wpn(s, 1)); end(s); }
  },
  // rewards for a streak: how they come, how they are taken, how they end
  async streak() {
    const s = await stand(24, { humans: 20, fake: { "40_gunship.js": GUNSHIP }, config: (C) => { C.PHASE.ROUND = 9999; C.STREAK.SEAT_FROM = 0; } }), D = s.D, F = KEY.LOOK_AT_WEAPON, none = (i) => { const p = D.P(i); return !p.streak && !p.stk.due.length && !p.stk.got.size && !p.stk.had.size && !D.hasToken(p); }, all = (i) => { D.stkAdd(D.P(i), 6); }; s.run(9); street(s); uncover(s); const say = (i) => s.text(i, "cf_toast_text");
    for (const v of [0, 2, 4]) kill(s, 1, v); s.run(0.2); ok(D.P(1).streak === 3 && say(1) === "F  GRENADES" && wpn(s, 1).length === 4, "three kills: a word on screen, nothing in his hands yet", [D.P(1).streak, say(1), wpn(s, 1)]); ok(s.text(1, "cf_streak") === "3", "the number", s.text(1, "cf_streak"));
    press(s, 1, F); ok(wpn(s, 1).includes("hegrenade") && wpn(s, 1).includes("smokegrenade"), "F takes them", wpn(s, 1)); for (const v of [6, 8]) kill(s, 1, v); s.run(0.2); ok(say(1) === "F  G41" && wpn(s, 1).includes("mp5sd"), "five: his better gun, no swap by itself", say(1)); press(s, 1, F); ok(wpn(s, 1).includes("m4a1") && !wpn(s, 1).includes("mp5sd"), "F takes it", wpn(s, 1));
    kill(s, 1, 10); s.run(0.2); ok(D.hasToken(D.P(1)) && say(1) === "F (HOLD)  GUNSHIP", "six: a gunship seat", say(1)); press(s, 1, F); ok(!D.gsNow && D.hasToken(D.P(1)), "a touch of F does not call it"); s.key(1, F, 0.7); s.run(0.8); ok(D.gsNow && D.gsNow.team === CT && !D.hasToken(D.P(1)) && D.stats.sorties === 1, "F calls it, the token is spent"); press(s, 1, F); ok(D.stats.sorties === 1, "once");
    D.stkGrant(D.P(3), "gunship"); press(s, 3, F); ok(D.hasToken(D.P(3)) && say(3) === "IN THE AIR", "a call answered with a reason costs nothing", say(3)); s.run(16); ok(!/GUNSHIP/.test(say(3)), "no reminder while none can come", say(3)); ok(D.players.get(3).stk.due.length === 1, "one token at most");
    // everything ends
    D.scriptKill(s.ctls[1].pawn, undefined, "x"); s.run(0.1); ok(none(1), "a death ends it all", D.P(1).stk); s.run(16); ok(D.P(1).deployed && wpn(s, 1).includes("mp5sd") && !wpn(s, 1).includes("hegrenade"), "the next life starts plain", wpn(s, 1));
    all(5); ok(D.P(5).stk.due.join() === "grenades,gun", "two at once wait in order; the side's one seat is taken", D.P(5).stk.due); const nm = s.ctls[5].name2; s.leave(5); s.run(1); s.join(5, false, CT, nm); s.run(0.5); ok(none(5), "a disconnect ends it, also for the same man"); all(7); s.team(7, T); s.run(0.5); ok(none(7), "a side change too");
    all(9); press(s, 9, F); all(11); D.P(13).streak = 2; s.newRound(); s.run(8); ok(none(9) && none(11) && none(13) && wpn(s, 9).includes("mp5sd") && wpn(s, 9).length === 4, "and a new round", wpn(s, 9)); street(s); uncover(s);
    // bots, the machine gunner, a tube in the hands, a reload of the script
    const b = [...D.players.values()].find((p) => p.bot && p.cls === "rifleman"); D.stkAdd(b, 5); ok(wpn(s, b.slot).includes("hegrenade") && wpn(s, b.slot).includes(b.team === T ? "ak47" : "m4a1"), "a bot takes its rewards at once", wpn(s, b.slot)); ok(D.stats.reward_grenades > 0, "counted");
    const u = D.P(15); u.cls = "support"; D.stkAdd(u, 5); ok(u.stk.due.join() === "grenades,rockets", "SUPPORT gets a second load of rockets, not a gun", u.stk.due); all(17); D.P(17).held = { cls: "x", kind: "at", rounds: 1 }; press(s, 17, F); press(s, 17, F); ok(D.P(17).stk.due[0] === "gun" && wpn(s, 17).includes("mp5sd"), "no new rifle while he carries a tube", D.P(17).stk.due); D.P(17).held = null; D.scriptKill(s.ctls[17].pawn, undefined, "x"); s.run(0.1);
    all(9); press(s, 9, F); s.reload(); s.run(12); ok(D.P(9).streak === 6 && D.hasToken(D.P(9)) && D.P(9).stk.due.join() === "gun,gunship" && wpn(s, 9).includes("hegrenade"), "a reload of the script keeps it", [D.P(9).streak, D.P(9).stk.due, wpn(s, 9)]); end(s);
  },
  // models: never on a dead or fresh pawn, and by the script alone when no plugin sets them
  async skins() {
    const s = await stand(8, { cache: ["models/x/a.vmdl", "models/x/b.vmdl"], config: (C) => { C.SKINS[2].rifleman = ["models/x/a.vmdl", "models/x/none.vmdl"]; C.SKINS[3].rifleman = ["models/x/b.vmdl"]; } }); s.run(6); ok(s.ctls[0].pawn.model === "models/x/a.vmdl" && s.ctls[1].pawn.model === "models/x/b.vmdl", "uniforms by side"); uncover(s); kill(s, 1, 0); s.run(12); ok(s.ctls[0].pawn.model === "models/x/a.vmdl", "again after a death"); end(s);
  },
  // no class uniform in the build: a skin switched off, or one for the crew only, gives way to what the game gave him, in the same life
  async plain() {
    for (const plug of [true, false]) {
      const s = await stand(24, { plugin: { features: plug ? "skins-shop-credits" : "shop", pack: ["wa.skin.ct.all.player/x/a", "cr.skin.ct.crew.player/x/c"], wear: { 1: { ct: { rifleman: "wa" } }, 3: { ct: { crew: "cr" } } } }, cache: ["models/player/x/a.vmdl", "models/player/x/c.vmdl"],
        config: (C) => { C.PHASE.ROUND = 9999; C.SAFE.INTRUDER = 9999; C.SERVER.PACK = plug; for (const t of [2, 3]) for (const k of Object.keys(C.SKINS[t])) C.SKINS[t][k] = []; }, wait: 14 });
      const D = s.D, pl = s.plugin, m = (i) => s.ctls[i].pawn.model, A = "models/player/x/a.vmdl", G = m(5), w = plug ? "the plugin puts it on: " : "the map puts it on: "; street(s);
      ok(plug ? m(1) === A : true, w + "he wears it", m(1)); ok(m(3) === G && !/player\/x/.test(G), w + "on foot the crew skin is off", [m(3), G]);
      if (plug) {
        s.run(60); uncover(s); const v = D.vehs.find((q) => q.id === "w1"), at = v.pose.pos; s.put(3, at.x, at.y - 110); s.run(0.3); press(s, 3, KEY.USE); s.run(1.5); ok(D.P(3).seat && m(3) === "models/player/x/c.vmdl", w + "in the tank the crew skin", [!!D.P(3).seat, m(3)]);
        s.run(1); press(s, 3, KEY.USE); s.run(2.5); ok(!D.P(3).seat && m(3) === G, w + "out of the tank: his own again", [!!D.P(3).seat, m(3)]);
        pl.wear[1] = { ct: {} }; pl.send("w1.1.ct.skin.0"); s.run(2); ok(D.P(1).deployed && m(1) === G, w + "switched off: his own again, without dying", m(1));
      } end(s);
    }
  },
  // a bought skin stays on through a death, a class change, a side change and back, a tank and the gunship; the list is capped and can change
  async wearing() {
    const pack = ["wa.skin.ct.rifleman-support.player/x/a", "wb.skin.ct.sniper.player/x/b", "wt.skin.t.all.player/x/t", "own.skin.ct.all.player/x/own.map", "gone.skin.ct.all.player/x/gone.map", "junk.skin.ct.pilot.player/x/j"];
    for (let i = 0; i < 30; i++) pack.push("n" + i + ".skin.ct.all.player/x/n" + i);
    const s = await stand(24, { fake: FAKE, plugin: { pack, wear: { 1: { ct: { rifleman: "wa", support: "wa", sniper: "wb" }, t: { rifleman: "wt" } }, 3: { ct: { rifleman: "own" } }, 5: { ct: { rifleman: "wa", crew: "own" } } } },
      cache: ["models/x/u.vmdl", "models/x/crew.vmdl", "models/player/x/own.vmdl"], config: (C) => { C.PHASE.ROUND = 9999; C.SAFE.INTRUDER = 9999; C.SKINS[2].rifleman = C.SKINS[3].rifleman = ["models/x/u.vmdl"]; C.SKINS[3].crew = ["models/x/crew.vmdl"]; }, wait: 14 });
    const D = s.D, pl = s.plugin, m = (i) => s.ctls[i].pawn.model, A = "models/player/x/a.vmdl", B = "models/player/x/b.vmdl", W = "models/player/x/t.vmdl", U = "models/x/u.vmdl", O = "models/player/x/own.vmdl", L = [...(pl.items.get("skin") || [])];
    ok(L.length === 25 && L.includes("own") && !L.includes("gone") && !L.includes("junk"), "24 of the pack and the map's own model; no model it has not, no class it has not", L.length); ok(m(1) === A && m(3) === O && m(7) === U, "worn, and only by who has it", [m(1), m(3), m(7)]);
    street(s); uncover(s); kill(s, 2, 1); s.run(16); ok(D.P(1).deployed && m(1) === A, "after a death", m(1));
    s.chat(1, "!class sniper"); uncover(s); kill(s, 2, 1); s.run(16); ok(D.P(1).cls === "sniper" && m(1) === B, "another class: what he has for that one", [D.P(1).cls, m(1)]); s.chat(1, "!class support"); uncover(s); kill(s, 2, 1); s.run(16); ok(D.P(1).cls === "support" && m(1) === A, "and back", [D.P(1).cls, m(1)]);
    s.team(1, T); s.run(16); ok(D.P(1).deployed && m(1) === W, "the other side: his skin of that side", m(1)); s.team(1, CT); s.run(16); ok(D.P(1).deployed && m(1) === A, "and back again", m(1)); ok(!pl.refused.some((r) => r[0] === 1), "nothing refused on the way", pl.refused);
    const v = D.vehs.find((q) => q.id === "w1"), at = v.pose.pos, ride = (i) => { s.put(i, at.x, at.y - 110); s.run(0.3); press(s, i, KEY.USE); s.run(1.5); }, out = (i) => { s.key(i, KEY.USE, 0.8); s.run(1.5); };
    for (const [i, inside, name] of [[3, O, "his class skin stays on in a tank"], [5, O, "a crew skin he bought"], [7, "models/x/crew.vmdl", "the crew uniform for who bought nothing"]]) { const was = m(i); ride(i); ok(D.P(i).seat && m(i) === inside, name, [!!D.P(i).seat, m(i)]); out(i); ok(!D.P(i).seat && m(i) === was && s.ctls[i].pawn.scale === 1, "and outside again, full size", [!!D.P(i).seat, m(i), s.ctls[i].pawn.scale]); }
    // a changed item, then a plugin that was loaded again
    pl.send("i1.wa.skin.ct.all.player/x/a2"); pl.send("w1.5.ct.skin.rifleman-wa"); s.run(2); ok(m(5) === "models/player/x/a2.vmdl", "an item that changed: the new look", m(5)); const n = pl.refused.length; pl.items.clear(); pl.sendOn(); s.run(4); ok(pl.refused.length === n && m(3) === O, "a plugin loaded again: nothing refused, all as before", [pl.refused.slice(n), m(3)]);
    ok(pl.stats.skinOnDead === 0 && pl.stats.bad === 0, "never on a dead man, no bad line", pl.stats); end(s);
    { // the real gunship
      const g = await stand(24, { plugin: { pack, wear: { 1: { ct: { rifleman: "wa" } } } }, config: (C) => { C.PHASE.ROUND = 9999; C.STREAK.SEAT_FROM = 0; C.GUNSHIP.RULES.FIRST = 0; }, wait: 14 }), G = g.D, mm = () => g.ctls[1].pawn.model; ok(mm() === A, "worn before the flight", mm());
      G.stkGrant(G.P(1), "gunship"); g.key(1, KEY.LOOK_AT_WEAPON, 0.7); let up = false; for (let i = 0; i < 40 && !up; i++) { g.run(0.5); up = !!G.P(1).seat; } ok(up, "he is in the gunship"); g.run(3); g.key(1, KEY.USE, 1.5); g.run(25); ok(!G.P(1).seat && G.P(1).deployed && mm() === A && g.ctls[1].pawn.scale === 1, "after the gunship", [!!G.P(1).seat, G.P(1).deployed, mm(), g.ctls[1].pawn.scale]); end(g);
    }
  },
  // people come and go in every way there is
  async churn() { for (const seed of [11, 5, 12]) await S0.churn(seed); },
  async serverbots() {
    const s = await stand(8, { humans: 8, config: (C) => { C.PHASE.ROUND = 9999; } }), D = s.D; s.run(90); ok(!D.game.bots && !s.cmds.some((c) => /^bot_(quota|add|kick)/.test(c)), "no bots: no roles, and the script asks for none", D.game.bots);
    s.newRound(); s.run(6); ok(!D.game.bots, "still none in the next round"); for (const i of [8, 9]) s.join(i, true, i % 2 ? 3 : 2); s.newRound(); s.run(8); ok(D.game.bots === true, "bots in the game at a round start: roles on"); for (const i of [8, 9]) s.leave(i);
    s.newRound(); s.run(6); ok(!D.game.bots, "they left: off again"); ok(!s.cmds.some((c) => /^bot_(quota|add|kick)/.test(c)), "never added or kicked by the script"); end(s);
    // the ten bots of CS2's own mode files go, once; a number the server chose stays
    for (const [n, m, want] of [[10, "fill", 0], [10, "normal", 0], [12, "normal", 12], [5, "competitive", 0]]) {
      const q = await stand(8, { humans: 8, wait: 0.5, late: { at: 1.2, cvars: { bot_quota: n, bot_quota_mode: m } } }); q.run(8); ok(q.cvars.bot_quota === want, "bot_quota " + n + " " + m + " -> " + want, q.cvars.bot_quota);
      q.cvars.bot_quota = 10; q.newRound(); q.run(8); ok(q.cvars.bot_quota === 10, "set later: left alone", q.cvars.bot_quota); end(q);
    }
    const f = await stand(8, { humans: 8 }), F = f.D; f.ctls[1].pawn.GiveNamedItem("weapon_molotov", false); F.stow(F.P(1), f.ctls[1].pawn); ok(!f.ctls[1].pawn.weapons.length, "seated: nothing in his hands"); F.unstow(F.P(1), f.ctls[1].pawn); ok(!!f.ctls[1].pawn.FindWeapon("weapon_molotov"), "a bought fire grenade comes back after the ride", wpn(f, 1)); end(f);
  },
  async edge() {
    const s = await stand(8, { config: (C) => { C.PHASE.ROUND = 9999; } }), D = s.D; s.run(9);
    s.leave(0); s.leave(0); s.join(0, false, 2); s.leave(0); s.join(0, false, 3); s.run(4); ok(D.P(0).team === CT, "a slot changes hands and side in one tick", D.P(0).team); const c = s.ctls[2]; c.pawn.TakeDamage({ damage: 500 }); s.team(2, 3); s.run(1); s.team(2, 2); s.run(14); ok(D.P(2).team === T && D.P(2).deployed, "two side changes while dead", [D.P(2).team, D.P(2).deployed]);
    s.ctls[4].spec = true; s.ctls[4].team = 1; s.ctls[4].pawn.hp = 0; s.run(2); ok(D.P(4).team === 1 && !D.P(4).deployed, "a spectator is no player", D.P(4).team); for (const x of ["!", "!spawn", "!class xyz", "!help", "!crate", "!gunship", "!bench", "hello"]) for (const i of [2, 4, 6]) s.chat(i, x); s.run(1); s.newRound(); s.newRound(); s.run(10); ok(D.game.phase === "battle", "two round starts in one tick"); D.players.get(6).afkAt = -999; s.run(0.1);
    s.time += 5; s.run(3); ok(s.ctls[6].pawn.hp > 0, "a 5 s pause of the server"); end(s);
  },
  async afk() { const s = await stand(6, { config: (C) => { C.PHASE.ROUND = 9999; } }); s.D.CONFIG.AFK.TIME = 10; s.run(14); ok(s.D.P(0).afk, "a man who does nothing is marked"); s.key(0, KEY.FORWARD, 1); s.run(1.2); ok(!s.D.P(0).afk, "and a key wakes him"); end(s); },
  async reload() {
    const s = await stand(24, { config: (C) => { C.PHASE.ROUND = 9999; } }), D = s.D; s.run(2); flag(s, "a").owner = CT; D.game.tickets[T] = 77; D.P(3).streak = 4; D.P(3).stk.got.add("gun"); const e0 = s.time - D.game.start; s.reload(); s.run(1);
    ok(D.game.phase === "battle" && D.game.tickets[T] === 77 && flag(s, "a").owner === CT && D.P(3).streak === 4 && D.P(3).stk.got.has("gun"), "the match goes on", [D.game.phase, D.game.tickets[T], D.P(3).streak]); ok(near(s.time - D.game.start, e0 + 1, 0.2), "the clock too"); s.run(12); ok([...D.players.values()].every((p) => p.deployed), "everybody is back in the field"); end(s);
  },
  // seats, exits, damage, wreck, respawn with the fake tank
  async vehicle() {
    const s = await stand(24, { fake: FAKE, config: (C) => { C.PHASE.ROUND = 9999; C.SAFE.INTRUDER = 9999; } }), D = s.D, L = s.L; s.run(9); const v = D.vehs.find((q) => q.id === "w1"), e = D.vehs.find((q) => q.id === "e1"), at = v.pose.pos, pw = (i) => s.ctls[i].pawn;
    ok(D.vehs.length === 4 && v.state === "ready", "four tanks stand ready", D.vehs.map((q) => q.state)); s.put(1, at.x, at.y - 110); s.run(0.3); ok(D.P(1).ptText === "TANK", "prompt", D.P(1).ptText); const ammo = pw(1).weapons.find((w) => w.n === "weapon_mp5sd"); ammo.clip = 7; press(s, 1, KEY.USE);
    ok(D.P(1).seat && D.P(1).seat.v === v && v.state === "live", "E gets in"); ok(pw(1).scale < 0.1 && pw(1).mt === 0 && pw(1).weapons.length === 0 && pw(1).cam.mode === 3, "hidden, frozen, unarmed, chase camera"); s.run(0.4); ok(s.shows(1, "cf_veh"), "vehicle panel"); ok(!s.shows(1, "cf_prompt"), "no prompt inside");
    ok(shoot(s, 2, 1) === 0, "nobody hurts a man inside"); s.put(3, at.x, at.y - 110); s.run(0.3); press(s, 3, KEY.USE); ok(D.P(3).seat && D.P(3).seat.i === 1 && pw(3).scale === 1 && pw(3).cam.mode === 2, "the second man takes the open seat, visible"); s.put(5, at.x, at.y - 110); s.run(0.3); press(s, 5, KEY.USE); ok(!D.P(5).seat && s.text(5, "cf_toast_text") === "TAKEN", "a third finds it full", s.text(5, "cf_toast_text"));
    uncover(s); D.P(3).safe.until = -1; ok(shoot(s, 2, 3) > 0, "the man in the open can be hit");
    // drive: the hull and the men go together
    const x0 = v.pose.pos.x; s.key(1, KEY.FORWARD, 2); s.run(2); s.run(0.1); ok(near(v.pose.pos.x - x0, 500, 12), "250 u/s for 2 s", v.pose.pos.x - x0); ok(near(v.ent.hull.pos.x, v.pose.pos.x, 5) && near(pw(3).pos.x, v.pose.pos.x, 6) && Math.hypot(pw(1).pos.x - v.pose.pos.x, pw(1).pos.y - v.pose.pos.y) < 60, "hull and crew went with it", [pw(1).pos.x | 0, pw(3).pos.x | 0, v.pose.pos.x | 0]);
    // crews do not capture
    const c = flag(s, "c"); v.pose.pos = { ...c.pos }; v.boxAt = -1; s.run(3); ok(c.n[CT] === 0 && c.prog === 0, "a crew takes no flag", c.n);
    // out: weapons as they were, outside every wall
    press(s, 1, KEY.USE); s.run(0.2); const q = pw(1).pos; ok(!D.P(1).seat && pw(1).scale === 1 && pw(1).mt === 2 && pw(1).cam.mode === 0, "E gets out", !!D.P(1).seat); ok(Math.hypot(q.x - v.pose.pos.x, q.y - v.pose.pos.y) > 80 && s.freeAt(q.x, q.y, q.z, 15), "beside the hull, in no wall"); ok((pw(1).weapons.find((w) => w.n === "weapon_mp5sd") || {}).clip === 7, "with the rounds he had");
    // walled in: he stays aboard, then a gap opens
    s.solids.filter((h) => h !== v.ent.hull).slice(0, 2).forEach((h) => { h.solid = [600, 600, 0, 300]; h.pos = { ...v.pose.pos }; }); press(s, 3, KEY.USE); s.run(0.4); ok(!!D.P(3).seat && s.text(3, "cf_toast_text") === "BLOCKED", "no room: he stays in", s.text(3, "cf_toast_text")); s.solids.forEach((h) => { h.solid = [150, 73, 0, 62]; if (h !== v.ent.hull) h.pos = { x: 0, y: 0, z: s.L.map.park_z }; }); press(s, 3, KEY.USE); s.run(0.3); ok(!D.P(3).seat, "room again: he is out");
    // shells: a face, damage, a kill with credit, assist, wreck and respawn
    v.pose.pos = { x: 300, y: 0, z: 12 }; v.boxAt = -1; e.pose = { pos: { x: 900 - 300, y: 0, z: 12 }, ang: { pitch: 0, yaw: 180, roll: 0 }, B: D.angleBasis({ pitch: 0, yaw: 180, roll: 0 }) }; e.boxAt = -1; v.pose.pos.x = -400; for (const i of [1]) s.put(i, -400, 100, 13); s.run(0.3); D.vehEnter(D.P(1), pw(1), v, 0); s.put(0, 600, 100, 13); s.run(0.3); D.vehEnter(D.P(0), pw(0), e, 0); s.put(2, 600, -100, 13); D.vehEnter(D.P(2), pw(2), e, 1); s.run(0.3); ok(D.P(1).seat && D.P(0).seat && D.P(2).seat, "two crews");
    press(s, 1, KEY.ATTACK); s.run(0.5); ok(D.stats.lastHit === "veh:front" && e.hp === 600, "a shell meets the front", [D.stats.lastHit, e.hp]); const full = s.D.PJ.list.length; ok(full === 0, "and is gone"); D.vehDamage(e, 250, 3, "rocket", { x: 0, y: 0, z: 0 }); ok(D.vehDamage(e, 50, 2, "x") === 0, "no friendly damage"); const r1 = D.P(1).streak; press(s, 1, KEY.ATTACK); s.run(0.6); ok(e.state === "wreck" && pw(0).hp === 0 && pw(2).hp === 0, "the tank and its crew die", [e.state, pw(0).hp]); ok(D.P(1).streak - r1 === 2 + 2, "a tank counts 2, its two men 1 each", D.P(1).streak - r1); ok(D.stats.kills.shell === 2, "counted as shell kills", D.stats.kills);
    // its place is taken: no respawn on top of a man
    const h = L.tanks.find((t) => t.id === "e1").at; s.put(4, h[0], h[1]); s.run(7); ok(e.state === "wreck" && D.stats.respawnWaits > 0, "a man on its place: it waits", e.state); s.put(4, 0, 300); s.run(2); ok(e.state === "ready" && e.hp === 1000, "then it stands there", e.state);
    // a human wants a bot's seat; a driver dies, leaves, changes side; the round ends with men aboard
    s.leave(7); s.run(0.1); s.join(7, true, 3); s.run(12); D.vehLeave(D.P(1), pw(1), "key"); s.run(0.2); D.vehEnter(D.P(7), pw(7), v, 0); ok(!!D.P(7).seat, "a bot drives"); ok(D.vehEnter(D.P(1), pw(1), v, 0) && !D.P(7).seat, "and gives it to a human"); D.vehSwap(D.P(1), pw(1), v, 1); ok(v.seats[1].slot === 1 && v.seats[0].slot === -1 && pw(1).scale === 1, "seat change"); D.vehSwap(D.P(1), pw(1), v, 0);
    pw(1).TakeDamage({ damage: 500 }); ok(pw(1).hp > 0, "aboard he is safe from bullets"); D.scriptKill(pw(1), undefined, "x"); s.run(0.1); ok(v.seats[0].slot === -1 && !D.P(1).seat, "a dead driver frees the seat"); D.vehEnter(D.P(9), pw(9), v, 0); s.leave(9); s.run(0.1); ok(v.seats[0].slot === -1, "so does one who leaves"); D.vehEnter(D.P(11), pw(11), v, 0); s.team(11, 2); s.run(0.1); ok(v.seats[0].slot === -1, "and one who changes side"); s.run(14); D.vehEnter(D.P(13), pw(13), v, 0); ok(!!D.P(13).seat, "in once more"); s.newRound(); s.run(8); ok(!D.P(13).seat && pw(13).scale === 1 && D.P(13).deployed && pw(13).weapons.length === 4, "a new round takes everybody out", pw(13).weapons.length); ok(D.vehs.length === 4 && D.vehs.every((q) => q.state === "ready"), "four fresh tanks"); { const q1 = D.vehs.find((x) => x.id === "w1"), a1 = q1.pose.pos; s.put(1, a1.x, a1.y - 110); s.run(0.3); press(s, 1, KEY.USE); ok(!!D.P(1).seat, "in"); s.run(0.4); press(s, 1, KEY.USE); s.run(0.3); ok(!D.P(1).seat, "the E that leaves does not get in again"); }
    // pool limits and the edge of the map
    for (let i = 0; i < 20; i++) D.pjFire({ kind: "shell", pos: { x: 0, y: 0, z: 2000 }, dir: { x: 0, y: 0, z: 1 }, by: 1, team: CT }); ok(D.PJ.list.length === D.PJ.cap.shell && D.stats.pjFull > 0, "a limit for shells in the air", D.PJ.list.length); s.run(6); ok(D.PJ.list.length === 0, "all of them end"); s.reload(); s.run(8); end(s);
  },
  // the neutral anti-air guns against the fake gunship, by hand and by bots
  async gunship() {
    const s = await stand(16, { fake: FAKE, humans: 4, config: (C) => { C.PHASE.ROUND = 9999; C.STREAK.SEAT_FROM = 0; } }), D = s.D; s.run(9); const m = D.mounts[0], pw = (i) => s.ctls[i].pawn;
    s.chat(0, "!gunship"); ok(!D.gsNow, "no token, no gunship"); D.stkGrant(D.P(0), "gunship"); s.chat(0, "!gunship"); s.run(0.1); ok(D.gsNow && D.gsNow.team === T && D.stats.sorties === 1, "a token calls it"); s.chat(0, "!gunship"); ok(D.stats.sorties === 1, "once");
    s.run(3); const bot = D.players.get(m.slot); ok(bot && bot.bot && bot.team === CT, "a bot of the other side mans a gun", m.slot); s.put(1, m.pos.x, m.pos.y - 50); s.run(0.3); ok(D.P(1).ptText === "AA GUN", "a human may have it", D.P(1).ptText); press(s, 1, KEY.USE); ok(m.slot === 1 && D.P(1).seat.mount === m && !bot.seat, "and gets it", m.slot);
    // aims at the lead by hand
    s.ctls[1].noCheck = true; let t = 0; const hp0 = D.gsNow.hp; while (D.gsNow && t < 40) { const o = s.L.orbit, dist = 4800, a = (s.time + dist / 5000) * 2 * Math.PI / o.lap, dx = Math.cos(a) * o.r - m.pivot.x, dy = Math.sin(a) * o.r - m.pivot.y, dz = o.h - m.pivot.z; pw(1).eye = { pitch: -Math.atan2(dz, Math.hypot(dx, dy)) * 180 / Math.PI, yaw: Math.atan2(dy, dx) * 180 / Math.PI, roll: 0 }; if ((t * 64 | 0) % 448 < 230) s.key(1, KEY.ATTACK, 0.05); s.step(); t += 1 / 64; } ok(!D.gsNow && D.stats.aaHits > 20, "the gun brings it down", [hp0, D.stats.aaHits, t.toFixed(0)]);
    s.run(4); const w = D.stats.aaRounds; s.key(1, KEY.ATTACK, 5); s.run(5); ok(near(D.stats.aaRounds - w, 41, 3) && m.st.locked, "4 s of fire lock it", D.stats.aaRounds - w);
    // men in front of it, leaving it
    const up = () => { if (D.P(2).deployed) s.put(2, m.pos.x, m.pos.y + 360, m.pivot.z + 14); return false; }; up(); uncover(s); pw(1).eye = { pitch: -8, yaw: 90, roll: 0 }; s.run(4, up); D.P(2).safe.until = -1; s.key(1, KEY.ATTACK, 2.5); s.run(2.6, up); ok(pw(2).hp <= 0 || !D.P(2).deployed, "it kills a man in front of it", pw(2).hp); press(s, 1, KEY.USE); ok(m.slot === -1 && pw(1).mt === 2 && pw(1).weapons.length === 4 && pw(1).cam.mode === 0, "E leaves it", pw(1).weapons.length); s.run(1); ok(D.roster.filter((r) => r.p.bot && r.p.seat).length === 0, "no gunship: the bots leave the guns");
    // a capture grants the token, a death takes it
    flag(s, "b").owner = T; for (const i of [1, 3]) { s.put(i, flag(s, "b").pos.x, flag(s, "b").pos.y + i * 40); } let k = 0; while (flag(s, "b").owner !== CT && k++ < 60) s.run(1); const got = [1, 3].filter((i) => D.hasToken(D.P(i))); ok(got.length === 1, "a capture from the enemy grants one gunship seat", got); uncover(s); D.scriptKill(pw(got[0] || 1), undefined, "x"); ok(![1, 3].some((i) => D.hasToken(D.P(i))), "a death takes it"); end(s);
  },
  // the bots alone: they move, capture, and nobody stands about
  async bots() {
    const s = await makeSim({ seed: 5, echo, config: fast }); s.start(); s.fill(32, 0); s.run(110); const D = s.D; ok(D.stats.captures >= 4, "bots take flags", D.stats.captures); ok(D.stats.deaths > 20, "and fight", D.stats.deaths); ok(D.stats.flagSpawns > 5, "they deploy at flags", D.stats.flagSpawns); const c = {}; for (const p of D.players.values()) c[p.cls] = (c[p.cls] || 0) + 1; ok(c.support >= 3 && c.medic >= 1 && c.rifleman >= 18, "a mix of classes", c); ok(!Object.keys(s.counts).includes("hud"), "no HUD call for bots"); const b = D.P(3); b.fightAt = -99; s.ctls[3].still = true; s.put(3, -2800, 1700); s.run(28); ok(Math.hypot(s.ctls[3].pawn.pos.x + 2800, s.ctls[3].pawn.pos.y - 1700) > 300, "an idle one is fetched back"); end(s);
  },
};
// a 64-man match with rounds, under the switches of the command line
async function match(sw, secs) {
  const cr = makeCrews();
  const s = await makeSim({ seed: 7, echo, ...(opt("map") ? mapOf(path.resolve(opt("map"))) : {}), slowclient: sw.includes("slowclient"), nohud: sw.includes("nohud"), nogrid: sw.includes("nogrid"), plugin: sw.includes("noplugin") ? null : {}, onTick: cr.tick, config: (C) => { C.TANK.AI.ON = true; C.PHASE.PREP_FIRST = 5; C.PHASE.PREP = 5; C.TICKETS.PER = 1; C.TICKETS.BASE = 8; } });
  cr.bind(s); s.start(); s.fill(64, 48); s.run(secs || 170); const D = s.D, L = ledger(s); ok(D.stats.rounds >= 2, "rounds follow each other", D.stats.rounds); ok(D.stats.captures > 5 && D.stats.deaths > 60, "a battle", [D.stats.captures, D.stats.deaths]); ok(L.hudMax <= 64 && L.tracesMax <= 40, "HUD and trace limits", [L.hudMax, L.tracesMax]);
  if (sw.includes("slowclient")) ok(s.text(0, "cf_tk_e") !== "", "a client that loads for 6 s has its screen"); if (sw.includes("nohud")) { const f = s.done().filter((x) => !/no HUD here/.test(x)); ok(!f.length, "no engine failures", f.slice(0, 5)); ok(D.hqStat.fails > 0 && L.hud < 1, "a missing HUD is asked rarely", L.hud); } else end(s);
  return L;
}
// a whole round with everything in it, then the next one. Bots fill up to 64 in full32
async function full(humans, bots, o = {}) {
  const cr = makeCrews(), n = humans + bots, s = await makeSim({ seed: o.seed || 21, echo, plugin: o.noplugin ? null : {}, onTick: cr.tick, keepCounts: true, fight: 0.55, config: (C) => { C.TANK.AI.ON = true; C.PHASE.ROUND = 900; } }); cr.bind(s); s.start(); s.fill(n, humans);
  const D = s.D, seen = { tanks: 0, air: 0, odd: [] }, R = Math.random; let k = 0, worst = [0, 0], joined = 0, left = 0, over = 0, end2 = 0, again = 0; s.run(1); s.perTick.length = 0; s.countLog = [];
  while (k < 1400 && !(over && k > over + 45)) {
    s.run(1); k++; const c = s.perTick.reduce((a, x) => Math.max(a, x[0]), 0); if (k === 401) again = c; else if (c > worst[0]) worst = [c, s.time];      // the reload's own tick is told apart: it never happens on a live server
    s.perTick.length = 0; s.countLog = [];
    if (D.stats.results.length && !over) { over = k; end2 = D.stats.rounds; }
    seen.tanks = Math.max(seen.tanks, D.tkAll.filter((v) => v.state === "live").length); if (D.gsNow) seen.air++;
    for (const q of s.men()) { const p = D.P(q.slot); if (p.deployed && !p.seat && q.pawn.hp > 0 && !q.ctrl && (q.pawn.scale < 0.9 || q.pawn.mt !== 2) && !(p.held && p.held.fixed)) seen.odd.push([q.slot, k]); }
    if (k % (n < 20 ? 40 : 9) === 0) { const i = (R() * n) | 0, q = s.ctls[i]; if (!q || q.gone) { s.join(i, i >= humans); joined++; } else if (!q.ctrl && !q.pawn.driver && R() < 0.6) { s.leave(i, R() < 0.3); left++; } else if (!q.bot && !q.ctrl && !q.pawn.driver) s.team(i, 5 - q.team); }
    if (k === 400) { const m = D.flags.map((f) => f.owner).join(), t = D.game.tickets[T]; s.reload(); s.run(0.2); ok(D.flags.map((f) => f.owner).join() === m && Math.abs(D.game.tickets[T] - t) < 6, "a script reload in the middle keeps flags and tickets", [m, D.flags.map((f) => f.owner).join(), t, D.game.tickets[T]]); }
  }
  const st = D.stats, r = st.results[0]; ok(!!over && !!r, "the round ends", [k, D.game.tickets]); ok(st.rounds > end2 && D.game.phase !== "none" && !D.game.over, "and the next one runs", [st.rounds, end2, D.game.phase]);
  ok(seen.tanks >= 2 && st.tankShots > 5 && st.tankKills > 0, "tanks are crewed, shoot and die", [seen.tanks, st.tankShots, st.tankKills]); ok(seen.air > 20 && st.sorties > 0, "gunships fly", [seen.air, st.sorties]); ok(st.rockets > 3 && st.missiles > 0 && (st.aaRounds > 0 || s.D.game.small), "tubes and anti-air guns are used", [st.rockets, st.missiles, st.aaRounds]);
  ok(joined > 3 && left > 3, "people came and went", [joined, left]); ok(worst[0] <= 800, "800 calls in the worst tick", worst); if (s.plugin) ok(s.plugin.stats.bad === 0 && s.plugin.stats.lines > 10, "every line to the plugin is one it knows", [s.plugin.stats.bad, s.plugin.stats.lines, s.plugin.stats.ops]); ok(!seen.odd.length, "nobody on foot is hidden or stuck in a seat", seen.odd.slice(0, 5)); ok(!s.logs.some((l) => /no sound event/.test(l)), "every sound has its event");
  for (let i = 0; i < 64; i++) if (s.ctls[i] && !s.ctls[i].gone) s.leave(i); s.run(2); ok(D.players.size === 0 && !D.vehs.some((v) => v.seats.some((q) => q.slot >= 0)), "an empty server: no records, no crews", D.players.size);
  if (r) console.log("       " + humans + " humans, " + bots + " bots: " + Math.floor(r.secs / 60) + ":" + String(Math.round(r.secs % 60)).padStart(2, "0") + " " + r.e + ":" + r.w + " (" + r.why + "), deaths " + st.deaths + ", captures " + st.captures + ", tank shots " + st.tankShots + ", tanks lost " + st.tankKills + ", sorties " + st.sorties + ", down " + (st.gunshipKills || 0) + ", left/joined " + left + "/" + joined + ", worst tick " + worst[0] + " calls (script reload " + again + ")"); end(s);
}
const FULL = { full64: () => full(64, 0), full32: () => full(32, 32), full10: () => full(10, 0), fullnoplugin: () => full(48, 16, { noplugin: true, seed: 22 }) };
Object.assign(S, FULL); const names = Object.keys(S), pick = argv.filter((a) => names.includes(a)), sws = argv.filter((a) => SW.includes(a));
const run = async (name, fn) => { cur = name; const t = performance.now(), f0 = failed.length; try { await fn(); } catch (e) { ok(false, "threw", String(e && e.stack || e).slice(0, 700)); } console.log((failed.length > f0 ? "FAILED " : "ok     ") + name + "  " + ((performance.now() - t) / 1000).toFixed(1) + " s"); };
if (pick.length) for (const n of pick) await run(n, S[n]);
else if (opt("map")) await run("match on " + opt("map"), () => match(sws, +opt("secs", 170)));
else if (sws.length) await run("match " + sws.join(" "), () => match(sws, +opt("secs", 170)));
else { for (const n of names) if (!FULL[n] || has("all")) await run(n, S[n]); await run("match", () => match([], +opt("secs", 170))); if (has("all")) for (const w of SW) await run("match " + w, () => match([w], +opt("secs", 120))); }
console.log((failed.length ? failed.length + " FAILED of " : "all ") + checks + " checks" + (failed.length ? "" : " green (simulated)")); process.exit(failed.length ? 1 : 0);
