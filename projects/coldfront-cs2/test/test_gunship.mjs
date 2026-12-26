// Tests of the gunship (src/06_cfg_gunship.js, src/40_gunship.js): how it flies, what hits it, every way in and out of the seat, how often it is shot down.
//   node test/test_gunship.mjs [<scenario>...] [sims=<n>] [real] [echo]        no name = all but `time`
//   node --jitless test/test_gunship.mjs time                                  script time and calls of the gunship alone
// The parts beside it are the build's stubs and a small tank, so that a fault elsewhere does not show up here; `real` = whatever is in src/.
// GS_SRC=<folder> takes the two source files from there. Simulated: it proves the logic, never that something works in CS2. AI-generated (Claude) for skink52.
import fs from "node:fs";
import path from "node:path";
import { makeSim, ledger, pct, KEY, ROOT } from "./engine.mjs";
import { STUBS } from "../tools/build_script.mjs";
const argv = process.argv.slice(2), has = (w) => argv.includes(w), opt = (k, d) => { const a = argv.find((x) => x.startsWith(k + "=")); return a ? +a.slice(k.length + 1) : d; };
const T = 2, CT = 3, DEG = Math.PI / 180, dir = process.env.GS_SRC || path.join(ROOT, "src"), read = (f) => fs.readFileSync(path.join(dir, f), "utf8").replace(/\r\n/g, "\n");
let checks = 0, cur = ""; const failed = [];
const ok = (c, name, more) => { checks++; if (!c) { const t = cur + ": " + name + (more !== undefined ? " (" + (typeof more === "string" ? more : JSON.stringify(more)) + ")" : ""); failed.push(t); console.log("  FAIL " + t); } return !!c; };
const note = (t) => console.log("  " + t);
const near = (a, b, e) => Math.abs(a - b) <= e, dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z);

// ---------------------------------------------------------------- the stand-ins
const TAIL = `
globalThis.__gsx = { gsPoseOf, gsPlan, gsScale, gsHit, gsDamage, gsSortie, gsFlares, gsPhase, gsMissileOk, gsFullHp, gsLog, gsPlane, gsAllowed, gsEyeAt, gsPose, gsSeatEye, dirOf, angOf, local, players, tkAll,
  get GS() { return GS; }, set GS(v) { GS = v; }, get gsNow() { return gsNow; }, set gsNow(v) { gsNow = v; }, get gsSide() { return gsSide; }, setNow(t) { TNOW = t; } };`;
const TANK = STUBS["33_tank.js"].replace(/function tkHurtBy[^\n]*/, "const tkHits = [];\nfunction tkHurtBy(v, weapon, face, by) { tkHits.push([v.id, weapon, face, by]); return vehDamage(v, 100, by, weapon, null); }") + `
vehKind({ kind: "tank", count: 1, reach: 260, make(team, n) { const a = LAYOUT.tanks.find((t) => t.id === sideOf(team) + n), v = vehNew("tank", a.id, team, 1000, [{ key: "driver", cam: { mode: "eye", at: (q) => vadd(q.pose.pos, v3(0, 0, 1), 130) }, body: (q) => ({ pos: q.pose.pos, ang: q.pose.ang }) }]);
    v.pose.pos = arr3(a.at); v.state = "ready"; tkAll.push(v); return v; }, boxes: (v) => [{ key: "hull", o: vadd(v.pose.pos, v3(0, 0, 1), 31), B: v.pose.B, h: [150, 73, 31] }], exits: () => [], home: (v) => v.pose });
mod({ name: "tank", order: 6, reset() { tkAll.length = 0; } }); globalThis.__tkHits = tkHits;`;
const SOUND = "const sndLog = globalThis.__snd = []; function sndAt(name, pos) { sndLog.push([TNOW, name]); }\nfunction sndTo(p, name) {}\nfunction sndWarn(name, o) { sndLog.push([TNOW, name, o]); }\nfunction sndLoop(id, name, on) {}";
const SIGHT = "const arcLog = globalThis.__arcs = []; function drawSight(p, s) {}\nfunction edgeArc(p, yaw, tone, secs) {}\nfunction edgeArcAt(p, pos, tone, secs) { arcLog.push(p.slot); }";
const REAL = has("real");
/** @type {any} */ let X = null;
async function sim(n, o = {}) {
  const fake = { "06_cfg_gunship.js": read("06_cfg_gunship.js"), "40_gunship.js": read("40_gunship.js") + TAIL, "33_tank.js": TANK };
  if (!REAL) Object.assign(fake, { "45_launcher.js": STUBS["45_launcher.js"], "46_missile.js": STUBS["46_missile.js"], "47_engineer.js": STUBS["47_engineer.js"] + "\nfunction enBlast(pos, r) {}", "72_sight.js": SIGHT, "75_sound.js": SOUND });
  const s = await makeSim({ still: true, seed: 5, echo: has("echo"), ...o, fake, config: (C) => { C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.END = 2; C.PHASE.ROUND = 2700; C.AFK.TIME = 9999; C.SAFE.INTRUDER = 9999; C.LAB.ZOOM = o.zoom || "scope"; C.GUNSHIP.RULES.FIRST = 0; C.SMALL.PER_SIDE = C.GUNSHIP.RULES.PER_SIDE; if (o.config) o.config(C); } });
  X = globalThis.__gsx; s.start(); s.fill(n, o.humans); s.run(o.wait === undefined ? 5 : o.wait); return s;
}
// CS2's side of the seat's zoom, which the engine stand-in has not: the scoped rifle
function scopeOf(s) {
  const P = Object.getPrototypeOf(s.ctls[0].pawn), give = P.GiveNamedItem; if (P.gsDone) return; P.gsDone = true;
  P.GiveNamedItem = function (n, dep) { if (n !== "weapon_g3sg1") return give.call(this, n, dep); if (this.weapons.some((w) => w.n === n)) return give.call(this, "weapon_twice", dep); give.call(this, "weapon_awp", dep); this.weapons[this.weapons.length - 1].n = n; };
}
const end = (s) => { const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 5)); };
const token = (s, slot) => { const p = s.D.P(slot); p.stk.token = true; if (!p.stk.due.includes("gunship")) p.stk.due.push("gunship"); return p; };
// where a man may step aboard: his own base
const home = (s, slot) => { const b = s.L.bases[s.D.P(slot).team === T ? "e" : "w"].spawns[slot >> 1]; if (s.D.P(slot).deployed && !s.D.P(slot).seat) { s.put(slot, b[0], b[1]); s.D.P(slot).safe.until = -1; } };
const call = (s, slot) => { scopeOf(s); token(s, slot); s.D.callGunship(s.D.P(slot), s.ctls[slot].pawn); if (X.GS && X.GS.want === slot) home(s, slot); return X.GS; };
const pawn = (s, slot) => s.ctls[slot].pawn, tap = (s, slot, k) => { s.key(slot, k, 0.05); s.run(0.12); };
const station = (s) => { s.run(40, () => X.GS && X.GS.st === "station"); };
const aboard = (s, slot) => { const p = s.D.P(slot); return !!p && !!p.seat && !!p.seat.v && p.seat.v.kind === "gunship"; };
const aim = (e, q) => { const m = dist(q, e), a = X.angOf({ x: (q.x - e.x) / m, y: (q.y - e.y) / m, z: (q.z - e.z) / m }); return { pitch: a.pitch, yaw: a.yaw, roll: 0 }; };
const lookAt = (s, slot, x, y) => { pawn(s, slot).eye = aim(X.gsSeatEye(X.GS.v), { x, y, z: 0 }); };
const bare = (s, slot, x, y) => { s.put(slot, x, y); s.D.P(slot).safe.until = -1; pawn(s, slot).hp = 100; };
const field = (s, team) => { for (const c of s.men()) if (!s.inLobby(c.slot) && c.pawn.mt === 2 && (!team || c.team === team)) bare(s, c.slot, (c.slot - 8) * 70, 1110); };
// the ground the script works on, open enough for a man
const openAt = (s, x, y) => s.freeAt(x, y, 0, 18) && !s.sweep({ start: { x, y, z: 2500 }, end: { x, y, z: 40 }, ignorePlayers: true }, 0, 0).didHit;

/** @type {{ [name: string]: () => Promise<any> }} */
const S = {
  // ------------------------------------------------ the circle
  async orbit() {
    const s = await sim(0, { wait: 0.1 }), G = s.D.CONFIG.GUNSHIP, T0 = G.TIME, wing = G.HIT.BOX.find((b) => b.key === "wing").h[1], O = X.gsPlane;
    for (const team of [T, CT]) {
      const P = X.gsPlan(team, 1000), F = (t) => X.gsPoseOf(P, t), a0 = 1000 - T0.IN, a1 = P.t1 + T0.OUT; let gap = 0, dv = 0, turn = 0, lo = 1e9, hi = 0, prev = F(a0), slow = 1e9, fast = 0;
      for (let t = a0 + 1 / 64; t <= a1; t += 1 / 64) {
        const q = F(t), n = F(t + 1e-3), sp = Math.hypot(q.vel.x, q.vel.y, q.vel.z); gap = Math.max(gap, dist(q.pos, prev.pos)); turn = Math.max(turn, Math.abs(((q.ang.yaw - prev.ang.yaw + 540) % 360) - 180));
        if (Math.abs(t - 1000) > 0.02 && Math.abs(t - P.t1) > 0.02 && t < a1 - 0.02) dv = Math.max(dv, dist(q.vel, { x: (n.pos.x - q.pos.x) * 1000, y: (n.pos.y - q.pos.y) * 1000, z: (n.pos.z - q.pos.z) * 1000 }));
        slow = Math.min(slow, sp); fast = Math.max(fast, sp); lo = Math.min(lo, q.pos.z); hi = Math.max(hi, q.pos.z); prev = q;
      }
      ok(gap < 9, "no jump: under 9 u a tick", gap); ok(dv < 2, "the speed it tells is the speed it has", dv); ok(turn < 0.3, "no turn over 0.3 deg a tick", turn); ok(slow > 300 && fast < 560, "300 to 560 u/s", [slow, fast]);
      ok(lo >= s.L.datum + O.h - 1 && hi < s.L.datum + G.FAR.TOP, "between its height and the top", [lo, hi]);
      const q = F(1000), b = s.L.bases[team === T ? "e" : "w"].spawns[0], e = F(a0).pos, d = Math.atan2(e.y, e.x) - Math.atan2(b[1], b[0]); ok(Math.abs(Math.atan2(Math.sin(d), Math.cos(d))) < 0.35, "it comes from its own base", d);
      const l = X.local(q.pos, q.B, [0, 500, 0]); ok(Math.hypot(l.x, l.y) < Math.hypot(q.pos.x, q.pos.y) && l.z < q.pos.z, "the left wing is on the inside and low"); ok(near(X.gsScale(P, 1000 + T0.HURT_FROM), 1, 1e-6) && X.gsScale(P, a0) < 0.2, "full size when it can be hit");
    }
    // the wing tip against the play areas. The test layout's own is smaller than the circle, so it is not in this list
    const real = "D:/work/warfare3/design/combined/layout.json", areas = [["12x10", [[-6000, -5000], [6000, -5000], [6000, 5000], [-6000, 5000]]], ["10x8", [[-5000, -4000], [5000, -4000], [5000, 4000], [-5000, 4000]]]], res = {};
    if (fs.existsSync(real)) { const L = JSON.parse(fs.readFileSync(real, "utf8")); if (L.boundary) areas.push(["design", L.boundary]); }
    const inside = (P, x, y) => { let c = false; for (let i = 0, j = P.length - 1; i < P.length; j = i++) if (P[i][1] > y !== P[j][1] > y && x < (P[j][0] - P[i][0]) * (y - P[i][1]) / (P[j][1] - P[i][1]) + P[i][0]) c = !c; return c; };
    for (const [name, poly] of areas) { let out = 0, worst = 0, n = 0; for (let a = 0; a < 360; a++) { const c = Math.cos(a * DEG), k = Math.sin(a * DEG); let r = O.r + wing; n++; if (inside(poly, c * r, k * r)) continue; out++; while (r > 0 && !inside(poly, c * r, k * r)) r -= 10; worst = Math.max(worst, O.r + wing - r); } res[name] = { share: +(out / n).toFixed(2), worst }; }
    ok(res["12x10"].share === 0 && res["10x8"].share === 0, "the wing tip stays inside", res); note("wing tip outside the play area (share of a lap, most u): " + JSON.stringify(res));
    // what the gunner can reach, and at what angle
    let far = 0, flat = 90, steep = 0, seen = 0, n = 0; const P = X.gsPlan(CT, 0);
    for (let t = 0; t < 60; t += 5) for (let x = -4000; x <= 4000; x += 500) for (let y = -2600; y <= 2600; y += 400) { const v = X.gsPoseOf(P, t), e = X.local(v.pos, v.B, [G.SEAT.EYE[0], G.SEAT.EYE[1], G.SEAT.EYE[2]]), a = aim(e, { x, y, z: 0 }), off = Math.abs(((a.yaw - v.ang.yaw - 90) % 360 + 540) % 360 - 180); n++; if (off > G.GUNS.ARC || a.pitch < G.GUNS.DOWN_MIN || a.pitch > G.GUNS.DOWN_MAX) continue; seen++; far = Math.max(far, dist(e, { x, y, z: 0 })); flat = Math.min(flat, a.pitch); steep = Math.max(steep, a.pitch); }
    ok(seen / n > 0.6, "most of the field is in the arc at any moment", seen / n); ok(far < G.GUNS.RANGE, "inside the guns' reach", far); note("field in the arc " + (100 * seen / n).toFixed(0) + " %, slant up to " + far.toFixed(0) + " u, " + flat.toFixed(0) + " to " + steep.toFixed(0) + " deg down");
    // what an anti-air gun can reach
    const A = s.D.CONFIG.AA, row = [];
    for (const r of [1500, 2000, 2600, 3000]) { let hit = 0, m = 0, a = 90, b = 0; for (let t = 0; t < 60; t += 0.25) { const v = X.gsPoseOf(P, t).pos, g = { x: r, y: 0, z: 60 }, e = Math.asin((v.z - 60) / dist(v, g)) / DEG; m++; a = Math.min(a, e); b = Math.max(b, e); if (dist(v, g) <= A.RANGE && e >= -A.DOWN && e <= A.UP) hit++; } row.push(r + " u: " + (100 * hit / m).toFixed(0) + " % (" + a.toFixed(0) + "-" + b.toFixed(0) + " deg)"); ok(hit / m >= 0.9, "an anti-air gun " + r + " u out reaches it nearly all the time", hit / m); }
    note("anti-air guns reach it: " + row.join(", ")); end(s);
  },
  // the swept boxes against a brute-force march in the moving frame, and the anti-air gun's own lead
  async boxes() {
    const s = await sim(16); call(s, 1); station(s); s.run(1); const G = s.D.CONFIG.GUNSHIP, t = s.time, R = (a) => (Math.random() * 2 - 1) * a; let bad = 0, hits = 0, slip = 0, extra = 0;
    for (let k = 0; k < 600; k++) {
      const P = X.gsPose(t), dt = k % 3 ? 1 / 64 : 0, q = X.local(P.pos, P.B, [R(420), R(520), R(120)]), d = { x: R(1), y: R(1), z: 0.2 + Math.random() }, m = Math.hypot(d.x, d.y, d.z), L = k % 2 ? 900 : 60, p0 = { x: q.x - d.x / m * L, y: q.y - d.y / m * L, z: q.z - d.z / m * L }, p1 = { x: q.x + d.x / m * L, y: q.y + d.y / m * L, z: q.z + d.z / m * L }, r = X.gsHit(p0, p1, t - dt, t); let f = -1;
      for (let i = 0; i <= 1500 && f < 0; i++) { const u = i / 1500, W = X.gsPoseOf(X.GS, t - dt + dt * u), e = [p0.x + (p1.x - p0.x) * u - W.pos.x, p0.y + (p1.y - p0.y) * u - W.pos.y, p0.z + (p1.z - p0.z) * u - W.pos.z], c = ["f", "l", "u"].map((a) => e[0] * W.B[a].x + e[1] * W.B[a].y + e[2] * W.B[a].z); if (G.HIT.BOX.some((b) => b.h.every((h, j) => Math.abs(c[j] - b.c[j]) <= h + G.HIT.PAD))) f = u; }
      if (f >= 0) hits++; if (f >= 0 && !r) bad++; else if (f < 0 && r) extra++; else if (r && Math.abs(r.t - f) > 0.01) slip++;
    }
    ok(hits > 200 && bad <= 3 && slip <= 6 && extra <= 6, "boxes agree with a march", { hits, bad, slip, extra }); ok(!X.gsHit({ x: 0, y: 0, z: 0 }, { x: 3000, y: 0, z: 100 }, t, t), "nothing near the ground touches it");
    let good = 0; for (let k = 0; k < 100; k++) { const pos = { x: R(2500), y: R(2000), z: 80 }; let q = X.gsPose(s.time).pos; for (let j = 0; j < 5; j++) q = X.gsPose(s.time + dist(pos, q) / s.D.CONFIG.AA.V).pos; const m = dist(q, pos), h = s.D.PJ.kind.aa.solve({ pos, dir: { x: (q.x - pos.x) / m, y: (q.y - pos.y) / m, z: (q.z - pos.z) / m }, team: T }); if (h && h.hit) good++; }
    ok(good === 100, "an anti-air round at the lead mark always hits", good); end(s);
  },
  // ------------------------------------------------ a whole sortie
  async sortie() {
    const s = await sim(16), D = s.D, G = D.CONFIG.GUNSHIP, T0 = G.TIME, body = () => s.world.get("cf_gunship_w_body"); field(s);
    D.callGunship(D.P(1), pawn(s, 1)); ok(!X.GS, "no token, no gunship"); const t0 = s.time; call(s, 1); if (!X.GS) note("why: " + X.gsSortie(token(s, 1)) + " " + JSON.stringify([D.game.phase, s.text(1, "cf_toast_text"), D.P(1).stk.due])); ok(X.GS && X.GS.st === "called" && !D.P(1).stk.token, "called, the token is spent"); ok(D.gsNow === null, "not in the sky yet"); ok(X.gsPhase().state === "called" && near(X.gsPhase().left, 20, 0.1), "20 s to the station", X.gsPhase());
    ok(near(X.GS.v.hpMax, D.CONFIG.GUNSHIP.HP.PER_ENEMY * 8, 0.1), "HP by the enemies there are", X.GS.v.hpMax); s.run(0.3); ok(s.text(0, "cf_ann_title") === "ENEMY GUNSHIP" && s.text(1, "cf_ann_title") === "OUR GUNSHIP", "both sides hear of it", [s.text(0, "cf_ann_title"), s.text(1, "cf_ann_title")]);
    ok(REAL || globalThis.__snd.some((x) => x[1] === "siren" && x[2].team === T), "the siren is for the other side"); ok(s.fires["cf_aa_1_lamp.Enable"] === 1, "the lamp on the anti-air gun");
    const why = (slot) => X.gsSortie(token(s, slot)); ok(why(0) === "ONE IN THE SKY" && why(3) === "ONE IN THE SKY", "one in the sky");
    s.run(T0.SIREN + 1); const at = X.gsPose(s.time).pos; ok(D.gsNow && X.GS.st === "in", "it is in the sky"); ok(!X.gsHit(at, at, s.time, s.time) && !aboard(s, 1), "it cannot be hit yet, and the caller still walks");
    s.run(T0.IN - T0.BOARD); ok(aboard(s, 1) && body().scale > 0.9, "aboard 4 s before the station", body().scale); const w = pawn(s, 1); ok(w.cam.mode === 2 && dist(w.cam.pos, X.gsSeatEye(X.GS.v)) < 1, "his camera is at the eye"); ok(w.weapons.length === 1 && w.weapons[0].n === "weapon_g3sg1" && w.weapons[0].clip === 0, "a scoped rifle with no rounds", w.weapons.map((q) => q.n)); ok(w.eye.pitch === 40, "he looks down at the field", w.eye);
    s.key(1, KEY.ATTACK, 1); s.run(1); ok(X.GS.shots === 0, "no shot before the station"); station(s); ok(s.time - t0 >= 19.95, "20 s from the siren to the first round", s.time - t0);
    s.key(1, KEY.ATTACK, 0.5); for (let i = 0; i < 32; i++) { lookAt(s, 1, 0, 1110); s.step(); } ok(near(X.GS.shots, G.GUNS.g25.RPS / 2, 1.6), "25 mm: its rounds a second", X.GS.shots); s.run(0.3); ok(s.shows(1, "cf_gun") && /^0:5\d$|^1:00$/.test(s.text(1, "cf_gun_left")), "his panel", s.text(1, "cf_gun_left"));
    ok(near(dist(X.gsEyeAt(X.GS, s.time - G.GUNS.LAG).o, X.gsSeatEye(X.GS.v)), G.GUNS.LAG * 335, 8), "rounds start from where he saw it"); for (let k = 0; k < 6; k++) { s.run(9); lookAt(s, 1, 100 * k, 0); s.step(); }
    s.run(X.GS.t1 - s.time + T0.OFF + 0.6); ok(!aboard(s, 1) && s.inLobby(1) && w.hp === 100 && w.scale === 1 && w.cam.mode === 0, "home: in the briefing room, alive, with his own eyes", [aboard(s, 1), s.inLobby(1), w.hp, w.scale, w.cam.mode]); ok(D.P(1).rdeaths === 0, "no death counted", D.P(1).rdeaths);
    s.run(T0.OUT); ok(!X.GS && D.gsNow === null && body().pos.z < s.L.map.lobby_z, "gone, the body parked", body().pos); s.run(8); ok(D.P(1).deployed && !w.weapons.some((q) => q.n === "weapon_g3sg1") && w.weapons.length >= 3, "he deploys again with his own weapons", w.weapons.map((q) => q.n));
    ok(/^WAIT \d:\d\d$/.test(why(1)), "a wait before the side's next one", why(1)); ok(X.gsLog.length === 1 && X.gsLog[0].how === "went home" && X.gsLog[0].manned > 55, "one line for the log", X.gsLog); ok(why(0) === "", "the other side may have one now"); end(s);
  },
  // the three guns: flight time, warning before damage, men, tanks, reload, heat, arc, sanctuary
  async guns() {
    const s = await sim(16, { config: (C) => { C.WAVE.RESPAWN = 1; C.WAVE.BASE = 2; C.WAVE.MIN = 2; C.WAVE.CAP = 2; } }), D = s.D, G = D.CONFIG.GUNSHIP, g = G.GUNS; field(s, CT); call(s, 1); station(s); const S0 = X.GS;
    // a place in the open with room round it
    let C = null; for (let r = 0; r < 1600 && !C; r += 100) for (let a = 0; a < 360 && !C; a += 30) { const x = Math.round(r * Math.cos(a * DEG)), y = Math.round(r * Math.sin(a * DEG)); if ([[0, 0], [60, 0], [300, 0], [0, 60], [-60, 0]].every(([i, j]) => openAt(s, x + i, y + j)) && !s.sweep({ start: { x, y, z: 60 }, end: { x: x + 300, y, z: 60 }, ignorePlayers: true }, 0, 0).didHit) C = { x, y }; }
    if (!ok(!!C, "an open place on the test map")) return; const at = (dx, dy) => lookAt(s, 1, C.x + dx, C.y + dy), hold = (k, secs, dx, dy) => { s.key(1, k, secs); for (let i = 0; i < secs * 64; i++) { at(dx, dy); s.step(); } };
    const E105 = Math.round((g.g105.R_FULL + g.g105.R_EDGE) / 2); for (let i = 8; i < 16; i += 2) bare(s, i, -2300, 40 * i); bare(s, 0, -2300, 0); bare(s, 2, C.x, C.y); bare(s, 4, C.x + E105, C.y); bare(s, 6, C.x > 0 ? C.x - 750 : C.x + 750, C.y); hold(KEY.RIGHT, 0.1, 0, 0); ok(S0.gun === 2, "D: the 105"); if (!REAL) globalThis.__arcs.length = 0;
    const t0 = s.time; hold(KEY.ATTACK, 0.06, 0, 0); const pj = D.PJ.list.find((q) => q.kind === "g105"); ok(!!pj && dist(pj.to, { ...C, z: 0 }) < 60, "fired, and it lands where he looked", pj && pj.to); if (!pj) return; ok(near(S0.ready105, t0 + g.g105.RELOAD, 0.2), "its reload to the next", S0.ready105 - t0);
    ok(REAL || (globalThis.__arcs.includes(2) && globalThis.__arcs.includes(4)), "the men under it are warned at the trigger", REAL || globalThis.__arcs); ok(REAL || globalThis.__snd.some((x) => x[1] === "whistle"), "and hear it"); ok(pawn(s, 2).hp === 100, "no damage yet"); const e = pj.ent, z0 = e && e.pos.z; s.run(0.8); ok(e && e.pos.z < z0 - 1000, "its shell is on the way", e && [z0, e.pos.z]); let hitAt = 0; s.run(1.5, () => { if (pawn(s, 2).hp < 100) hitAt = s.time; return !!hitAt; }); ok(near(hitAt - t0, g.g105.FLIGHT, 0.08), "1.7 s of flight: the warning is that long", hitAt - t0);
    s.run(0.05); ok(pawn(s, 2).hp <= 0, "a man under it dies", pawn(s, 2).hp); ok(pawn(s, 4).hp < 80 && pawn(s, 4).hp > 0, "half way to its edge: hurt", pawn(s, 4).hp); ok(pawn(s, 6).hp === 100, "750 u: nothing", pawn(s, 6).hp); ok(D.P(1).rk === 1 && S0.kills === 1, "his kill, counted for the sortie", [D.P(1).rk, S0.kills]);
    // killed by it: half its damage for the first 15 s back
    s.run(12, () => D.P(2).deployed); ok(D.P(2).deployed, "he is back"); hold(KEY.LEFT, 0.1, 0, 0); bare(s, 2, C.x, C.y); bare(s, 4, C.x + 34, C.y); s.run(0.05); D.PJ.kind.g25.onHit({ id: 1, by: 1, team: CT }, { pos: { x: C.x + 17, y: C.y, z: pawn(s, 2).pos.z + 4 } }); s.run(0.1); const a = 100 - pawn(s, 2).hp, b = 100 - pawn(s, 4).hp; ok(b > 0 && near(a / b, 0.5, 0.03), "a man it has killed takes half", [a, b]);
    // 40 mm: one clip, then the reload
    bare(s, 4, -2300, 160); bare(s, 2, -2300, 200); bare(s, 8, C.x, C.y); hold(KEY.BACK, 0.1, 0, 0); const n0 = D.stats.gs_g40 || 0; hold(KEY.ATTACK, 2.6, 0, 0); ok(D.stats.gs_g40 - n0 === g.g40.CLIP && S0.clip === 0, "one clip", D.stats.gs_g40 - n0); ok(S0.load40 - s.time > g.g40.RELOAD - 2.7 && S0.load40 - s.time < g.g40.RELOAD, "then the reload", S0.load40 - s.time); s.run(1.3); ok(D.P(8).rdeaths === 1 && S0.kills === 2, "two hits kill", [D.P(8).rdeaths, S0.kills]);
    // 25 mm: hot after 3 s
    hold(KEY.LEFT, 0.1, 0, 0); s.run(3); const n1 = D.stats.gs_g25 || 0; hold(KEY.ATTACK, 3.6, 0, 0); ok(S0.g25.locked && near(D.stats.gs_g25 - n1, g.g25.HEAT * g.g25.RPS, 3), "3 s of fire, then hot", D.stats.gs_g25 - n1);
    // outside the arc or into the other side's base: no shot
    s.run(4); const sh = S0.shots; pawn(s, 1).eye = { pitch: 40, yaw: S0.v.pose.ang.yaw - 90, roll: 0 }; s.key(1, KEY.ATTACK, 0.3); s.run(0.3); ok(S0.shots === sh, "not over the other wing"); ok(s.shows(1, "cf_gun", "limit"), "and the sight shows it");
    const q = s.L.bases.e.sanct.pos; for (let i = 0; i < 20; i++) { lookAt(s, 1, q[0], q[1]); s.key(1, KEY.ATTACK, 0.05); s.step(); } ok(S0.shots === sh, "not into the enemy's base", S0.shots - sh); s.run(X.GS.t1 - 5 - s.time > 0 ? 0.1 : 0); const E = X.gsEyeAt(S0, s.time); ok(X.gsAllowed(S0, E, E.yaw, 45) && !X.gsAllowed(S0, E, E.yaw, 10) && !X.gsAllowed(S0, E, E.yaw + 80, 45), "arc and pitch limits");
    // tanks: a 105 on it, near it, a 40 on it, near it; an own tank never
    const H = globalThis.__tkHits, tk = X.tkAll.find((v) => v.team === T), own = X.tkAll.find((v) => v.team === CT), boom = (k, x, y) => D.PJ.kind[k].onHit({ id: 1, by: 1, team: CT }, { pos: { x, y, z: 0 } }); H.length = 0; tk.pose.pos = { x: 0, y: -600, z: 0 }; own.pose.pos = { x: 0, y: -1700, z: 0 }; tk.boxAt = own.boxAt = -1; boom("g105", 0, -500); boom("g105", 0, -400); boom("g40", 0, -520); boom("g40", 0, -400); boom("g105", 0, -1700); ok(H.map((h) => h[1]).join() === "g105,g105near,g40", "tank hits by its own table", H); end(s);
  },
  // everything that takes the caller aboard, and home
  async boarding() {
    for (const from of ["foot", "tank", "aa", "lobby", "dead"]) {
      const s = await sim(16), D = s.D, p = D.P(1); field(s); const S0 = call(s, 1); s.run(12);
      if (from === "tank") { const v = X.tkAll.find((q) => q.team === CT), b = s.L.bases.w.spawns[0]; v.pose.pos = { x: b[0], y: b[1], z: b[2] }; ok(D.vehEnter(p, pawn(s, 1), v, 0), "in the tank, in his base"); }
      if (from === "aa") ok(D.mountTake(p, pawn(s, 1), D.mounts[0]), "on the gun");
      if (from === "lobby") { p.deployed = false; p.deployAt = s.time + 99; pawn(s, 1).DestroyWeapons(); const l = s.L.bases.w.lobby[0]; s.put(1, l[0], l[1], l[2]); s.run(0.1); }
      if (from === "dead") { s.run(3.5); D.scriptKill(pawn(s, 1), undefined, "leash"); }
      if (from === "aa") { s.run(5); ok(!aboard(s, 1) && D.mounts[0].slot === 1, "nobody is taken from a gun out in the field"); D.mounts[0].slot = -1; p.seat = null; pawn(s, 1).mt = 2; home(s, 1); }
      s.run(from === "dead" ? 12 : 5); ok(aboard(s, 1), "aboard from: " + from, [S0.st, S0.want]); ok(D.mounts[0].slot !== 1 && X.tkAll.every((v) => v.seats[0].slot !== 1), "no second seat"); station(s); s.run(0.2);
      s.key(1, KEY.USE, 0.5); s.run(0.8); ok(aboard(s, 1), "a short E does nothing"); s.key(1, KEY.USE, 1.3); s.run(1.5); ok(!aboard(s, 1) && s.inLobby(1), "E for a second: out, " + from); ok(S0.st === "station", "it flies on"); s.run(9); ok(p.deployed && pawn(s, 1).mt === 2 && pawn(s, 1).scale === 1, "and he deploys again", [p.deployed, pawn(s, 1).mt]); end(s);
    }
  },
  // griefing and bad luck: idle, quitting, changing sides, a stuck key, G, the round end
  async seat() {
    let s = await sim(16), D = s.D, S0; field(s); S0 = call(s, 1); station(s); ok(aboard(s, 1), "aboard"); token(s, 3); s.run(16); ok(!aboard(s, 1) && s.inLobby(1) && D.stats.gsIdle === 1, "15 s without a hand on anything: out", D.stats.gsIdle); ok(/SEAT FREE|GUNSHIP/.test(s.text(3, "cf_toast_text")) && !/SEAT FREE|GUNSHIP/.test(s.text(0, "cf_toast_text")), "a man with a token hears of it, the enemy does not", s.text(3, "cf_toast_text"));
    home(s, 3); ok(X.gsSortie(D.P(3)) === "", "and takes the seat"); s.run(0.3); ok(aboard(s, 3) && X.gsSide[3].n === 1, "same sortie", X.gsSide[3]); s.leave(3); s.run(0.3); ok(S0.st === "station" && S0.v.seats[0].slot === -1, "he quits: it flies on"); const sh = S0.shots; for (let k = 0; k < 15; k++) { field(s, T); s.run(1); } ok(S0.shots > sh, "with the crew's own fire", S0.shots - sh); end(s);
    s = await sim(16); D = s.D; field(s); S0 = call(s, 1); s.run(2); s.leave(1); s.run(16); ok(S0.want === -1 && S0.st === "in", "the caller quits before boarding"); station(s); s.run(S0.t1 - s.time + 9); ok(!X.GS, "it comes and goes without him"); end(s);
    s = await sim(16); D = s.D; field(s); S0 = call(s, 1); station(s); s.team(1, T); s.run(0.5); ok(S0.v.seats[0].slot === -1 && !D.P(1).seat, "changing sides empties the seat"); s.run(2); ok(X.gsSortie(token(s, 1)) === "ONE IN THE SKY", "he cannot take the enemy's"); end(s);
    s = await sim(16); D = s.D; field(s); S0 = call(s, 1); s.key(1, KEY.USE, 23); station(s); s.run(1.5); ok(aboard(s, 1), "an E held since the radio does not throw him out"); s.run(2); const w = pawn(s, 1); w.weapons = []; w.active = null; s.run(0.7); ok(w.weapons.length === 1 && w.weapons[0].n === "weapon_g3sg1", "G drops the scope: he gets it back", w.weapons.map((q) => q.n));
    D.endGame(T, "test"); s.run(0.3); const n = S0.shots; s.key(1, KEY.ATTACK, 0.5); s.run(0.5); ok(S0.shots === n, "no shot after the end of the round"); s.run(9); ok(!X.GS && D.gsNow === null && !aboard(s, 1) && D.game.round === 2 && X.gsSide[3].n === 0, "a new round clears the sky", D.game.round); s.run(4); ok(D.P(1).deployed && pawn(s, 1).scale === 1, "and he plays"); end(s);
  },
  // the rules of a side
  async rules() {
    const s = await sim(16, { config: (C) => { C.GUNSHIP.RULES.FIRST = 60; C.GUNSHIP.RULES.GAP = 5; C.PHASE.ROUND = 900; } }), D = s.D, G = D.CONFIG.GUNSHIP, R = (slot) => X.gsSortie(token(s, slot)), clear = () => s.run(X.GS.t1 + G.TIME.OUT + 0.1 - s.time); scopeOf(s); field(s);
    ok(R(1) === "NOT YET", "none in the first minutes", R(1)); s.run(60); for (let i = 0; i < 3; i++) { ok(R(1) === "", "number " + (i + 1)); clear(); s.run(1); } ok(R(1) === "NONE LEFT", "three a side", R(1)); ok(R(0) === "", "the other side has its own three"); clear(); s.run(D.game.start + 900 - 99 - s.time); ok(R(0) === "TOO LATE", "none that the end would cut short", R(0)); ok(X.gsPhase().state === "none", "the sky is empty"); end(s);
  },
  // shot down: credit, crash, wreck, what is left behind
  async down() {
    for (const crash of [true, false]) {
      const s = await sim(16), D = s.D, G = D.CONFIG.GUNSHIP, W = (n) => s.world.get("cf_gunship_" + n); field(s); if (!crash) D.LAYOUT.crash = []; else if (!(D.LAYOUT.crash || []).length) D.LAYOUT.crash = [[1800, 900, 0], [-1800, -900, 0]]; const S0 = call(s, 1); station(s); s.run(3); const hp = S0.v.hpMax, b = W("w_body");
      ok(X.gsDamage(50, 3, "aa") === 0, "own side: nothing"); X.gsDamage(hp * 0.51, 0, "aa"); s.run(0.1); ok(S0.smoke && !S0.burn && s.fires["cf_gunship_smoke.Start"] === 1 && W("smoke").parent === b, "smoke at half"); X.gsDamage(hp * 0.25, 2, "aa"); s.run(0.1); ok(S0.burn, "fire at a quarter");
      const at = X.gsPose(s.time).pos, k0 = D.P(0).rk; X.gsDamage(9999, 0, "aa"); const C = S0.crash; ok(C && D.gsNow === null && S0.st === "crash", "down"); s.run(0.05); ok(pawn(s, 1).hp <= 0 && !D.P(1).seat && D.P(1).rdeaths === 1, "the gunner dies with it, once", [pawn(s, 1).hp, D.P(1).rdeaths]); ok(D.P(0).rk === k0 + 1 && D.stats.gunshipKills === 1, "the last shooter's kill", D.P(0).rk - k0); s.run(0.3); ok(s.text(0, "cf_ann_title") === "GUNSHIP DOWN" && s.text(3, "cf_ann_title") === "GUNSHIP LOST", "both sides hear of it", [s.text(0, "cf_ann_title"), s.text(3, "cf_ann_title")]); ok(X.gsDamage(50, 0, "aa") === 0 && !X.gsHit(at, at, s.time, s.time), "a falling one takes nothing more");
      let gap = 0, prev = { ...b.pos }, roll = 0; s.run(C.at + C.secs - s.time - 0.1, () => { gap = Math.max(gap, dist(b.pos, prev)); prev = { ...b.pos }; roll = Math.max(roll, Math.abs(b.ang.roll)); return false; }); ok(gap < 45, "it falls without a jump", gap); ok(roll > 60, "rolling over", roll); ok(C.secs >= 4 && C.secs <= 7, "in 4 to 7 s", C.secs); ok(X.gsSortie(token(s, 0)) === "ONE IN THE SKY", "none while it falls");
      const g = C.p1; bare(s, 6, g.x + 60, g.y); s.run(0.6); ok(C.done, "on the ground"); if (openAt(s, g.x + 60, g.y)) ok(pawn(s, 6).hp < 100, "who stands there is hurt", pawn(s, 6).hp);
      const tail = W("w_wreck_tail"), away = (e) => e.pos.z < s.L.map.lobby_z; ok(crash ? dist(tail.pos, g) < 500 : away(tail), crash ? "the wreck lies there" : "no crash place: no wreck", tail.pos); ok(away(b), "the body is parked", b.pos.z); s.run(G.TIME.WRECK_SKY + 0.2); ok(!X.GS, "the sky is free"); ok(/shot down by aa/.test(X.gsLog[X.gsLog.length - 1].how), "log", X.gsLog[X.gsLog.length - 1].how); ok(X.gsSortie(token(s, 0)) === "", "the next one"); s.run(10.2); ok(away(tail), "clears the wreck away", tail.pos.z); end(s);
    }
  },
  // the limits of each source
  async damage() {
    const s = await sim(64, { config: (C) => { C.GUNSHIP.AI.COVER = false; } }), D = s.D, G = D.CONFIG.GUNSHIP; let k = 0; for (const c of s.men()) if (c.team === T) bare(s, c.slot, -1100 + (k % 16) * 140, k++ < 16 ? 1110 : 1190);
    const S0 = call(s, 1); { const H = D.CONFIG.GUNSHIP.HP; ok(S0.v.hpMax === H.PER_ENEMY * H.MEN && X.gsFullHp(1) === H.MIN && X.gsFullHp(H.MEN - 1) === H.PER_ENEMY * (H.MEN - 1), "HP by the enemies, not under MIN, no more than MEN count", S0.v.hpMax); } s.run(10.5); ok(X.gsDamage(50, 0, "aa") === 0, "cannot be hurt far out"); station(s); const h0 = S0.v.hp, t0 = s.time; let shots = 0; s.zero();
    // 32 rifles that all point at it, ten rounds a second each
    for (let i = 0; i < 64 * 6; i++) { const P = X.gsPose(s.time).pos; for (const c of s.men()) if (c.team === T && c.pawn.mt === 2 && c.pawn.active && (i + c.slot) % 6 === 0) { c.pawn.eye = aim({ ...c.pawn.pos, z: c.pawn.pos.z + 64 }, P); shots++; s.hooks.OnGunFire({ weapon: c.pawn.active }); } s.step(); }
    const rate = (h0 - S0.v.hp) / (s.time - t0), L = ledger(s); ok(shots > 1500 && rate > 2 && rate <= G.RIFLE.CAP + G.RIFLE.BURST / 6 + 0.01, "32 rifles take 3 HP a second, not more", [rate, shots]); note("32 rifles at it: calls " + L.calls + " / " + L.callsMax + " a tick, traces " + L.traces + " / " + L.tracesMax); const q = S0.v.hp; for (let i = 0; i < 9; i++) X.gsDamage(100, 0, "missile"); ok(q - S0.v.hp === 100 * G.MISSILE.MAX_SORTIE, "so many missiles count, no more", q - S0.v.hp); end(s);
    const r = await sim(64), R0 = call(r, 1); station(r); let m = R0.v.hp; for (let i = 0; i < 320; i++) { X.gsDamage(3, 0, "roofmg"); r.step(); } ok(near((m - R0.v.hp) / 5, G.TANK_MG.CAP + 1, 1.1), "tank machine guns: 5 HP a second for the side", (m - R0.v.hp) / 5); m = R0.v.hp; X.gsDamage(900, 0, "rocket"); ok(m - R0.v.hp === 100, "a rocket: 100", m - R0.v.hp); ok(X.gsMissileOk(), "missiles may be fired"); R0.msSeen = 6; ok(X.gsMissileOk(), "six that flares drew off do not count"); R0.msHits = G.MISSILE.MAX_SORTIE; ok(!X.gsMissileOk(), "as many as may hit it"); end(r);
  },
  async flares() {
    const s = await sim(16), D = s.D, G = D.CONFIG.GUNSHIP; field(s); const S0 = call(s, 1), press = () => tap(s, 1, KEY.JUMP); ok(X.gsFlares() === null, "none yet"); station(s); press(); const f = X.gsFlares(); ok(f && f.active && near(f.until - s.time, G.FLARES.BEAT, 0.2) && S0.flares === 1, "SPACE: a burst for 3 s", f); ok(s.fires["cf_gunship_flare_1.Start"] === 1 && dist(s.world.get("cf_gunship_flare_1").pos, S0.v.pose.pos) < 800, "seen behind it"); s.run(1); ok(X.gsFlares().pos.z < f.pos.z, "it falls"); press(); ok(S0.flares === 1, "not twice in 12 s"); s.run(3); ok(!X.gsFlares().active, "over");
    s.run(9); press(); ok(S0.flares === 0, "the second"); s.run(13); press(); ok(S0.flares === 0 && !X.gsFlares().active, "no third"); end(s);
  },
  // zoom routes: the client's own scope, the moving camera, none
  async zoom() {
    let s = await sim(16), D = s.D, S0; field(s); call(s, 1); station(s); const w = pawn(s, 1); tap(s, 1, KEY.ATTACK2); ok(w.cam.mode === 2 && w.weapons.length === 1, "scope: the client's own business, the camera stays"); end(s);
    s = await sim(16, { zoom: "dolly" }); D = s.D; field(s); S0 = call(s, 1); station(s); const p = pawn(s, 1), cam = () => S0.v.seats[0].cam.mode; ok(!p.weapons.length, "dolly: no rifle", p.weapons.length); lookAt(s, 1, 0, 0); s.run(0.1); tap(s, 1, KEY.ATTACK2); ok(p.cam.mode === 3 && p.cam.follow.cameraOffset.x > 1500 && cam() === "dolly", "the camera moves in", [p.cam.mode, p.cam.follow && p.cam.follow.cameraOffset]); if (p.cam.follow) { const c = X.gsSeatEye(S0.v).z + X.dirOf(p.eye).z * p.cam.follow.cameraOffset.x; ok(c > 700, "and stays over the roofs", c); }
    s.run(1); ok(dist(s.world.get("cf_gunship_cam").pos, X.gsSeatEye(S0.v)) < 12, "its anchor rides along"); const n = S0.shots; lookAt(s, 1, 0, 0); s.key(1, KEY.ATTACK, 0.3); s.run(0.3); ok(S0.shots > n, "the shots still come from the aircraft"); tap(s, 1, KEY.ATTACK2); ok(p.cam.mode === 2 && cam() === "eye", "and out again", p.cam.mode); end(s);
    s = await sim(16, { zoom: "none" }); S0 = call(s, 1); station(s); lookAt(s, 1, 0, 0); tap(s, 1, KEY.ATTACK2); ok(pawn(s, 1).cam.mode === 2 && !pawn(s, 1).weapons.length && aboard(s, 1), "none: no zoom, no rifle"); lookAt(s, 1, 0, 0); s.key(1, KEY.ATTACK, 0.3); s.run(0.4); ok(S0.shots > 0, "but it shoots"); end(s);
  },
  // bots: only on a side with no human, the body stays on the ground; how well the crew shoots
  async crew() {
    const s = await sim(16, { humans: 1 }), D = s.D; field(s); ok(X.gsSortie(token(s, 2)) === "WAIT", "a bot takes none from a human"); ok(X.gsSortie(token(s, 1)) === "", "on the side with no human it may"); const S0 = X.GS; ok(S0.bot === 1 && S0.want === -1, "in its name"); s.run(14); ok(!D.P(1).seat && D.P(1).deployed, "it stays on the ground"); D.mounts.length = 0; station(s);
    // one burst in nine can hit (aim error 60 u, a shell reaches 30): one sortie of 16 bursts may well hit nobody, so eight of them with different luck are counted together
    let hurt = 0, kills = 0, most = 0, shots = 0, few = 1e9, secs = 0;
    const fly = (s, S0) => { let k = 0; for (; k < 55; k++) { for (const c of s.men()) if (c.team === T && s.D.P(c.slot).deployed) { s.put(c.slot, c.slot * 180 - 1200 + 60 * Math.sin(k * 0.7 + c.slot), 1110 + 60 * Math.cos(k * 0.7 + c.slot)); s.D.P(c.slot).safe.until = -1; if ((c.pawn.hp || 100) < 100) hurt++; } s.run(1); } secs += k; shots += S0.shots; few = Math.min(few, S0.shots); kills += S0.kills; most = Math.max(most, S0.kills); end(s); };
    fly(s, S0); for (let seed = 6; seed < 13; seed++) { const r = await sim(16, { humans: 1, seed }); field(r); X.gsSortie(token(r, 1)); r.run(14); r.D.mounts.length = 0; station(r); fly(r, X.GS); }
    ok(few > 60, "it shoots", few); ok(most <= 12, "worse than a man", most); ok(hurt + kills > 0, "but it hits somebody", [hurt, kills]); note("crew alone against 8 men in the open, 8 sorties: " + shots + " rounds, " + kills + " kills, " + hurt + " times somebody seen hurt in " + secs + " s");
  },
  // a script reload in the sky: the side's count is kept, nobody is left up there
  async reload() {
    const s = await sim(16); field(s); call(s, 1); station(s); ok(aboard(s, 1), "aboard"); const m = s.reload(); ok(JSON.stringify(m).includes('"side"'), "the sortie count is saved"); s.run(1); ok(!aboard(s, 1) || !!X.GS, "no seat without an aircraft"); s.run(30); ok(pawn(s, 1).hp <= 0 || pawn(s, 1).scale === 1, "he is on his feet", pawn(s, 1).scale); end(s);
  },
  // the script starts a round by itself, no new CS2 round: the entities are the old ones and have to be tidied
  async soft() {
    const s = await sim(16), D = s.D, W = (n) => s.world.get("cf_gunship_" + n); field(s); if (!(D.LAYOUT.crash || []).length) D.LAYOUT.crash = [[1800, 900, 0]]; call(s, 1); station(s); X.gsDamage(400, 0, "aa"); s.run(0.2); ok(aboard(s, 1) && X.GS.smoke, "in the air, smoking"); D.resetRound(true); s.run(0.3); ok(!X.GS && !D.gsNow && !aboard(s, 1) && W("w_body").pos.z < s.L.map.lobby_z && !W("smoke").parent && s.fires["cf_gunship_smoke.Stop"] > 0, "the sky is tidy"); s.run(7); ok(D.P(1).deployed && pawn(s, 1).scale === 1 && pawn(s, 1).cam.mode === 0, "he plays on foot", D.P(1).deployed);
    field(s); call(s, 1); station(s); X.gsDamage(9999, 0, "aa"); s.run(8); ok(W("w_wreck_tail").pos.z > -500, "a wreck", W("w_wreck_tail").pos.z); D.resetRound(true); s.run(0.3); ok(W("w_wreck_tail").pos.z < s.L.map.lobby_z, "is gone in the next round"); end(s);
  },
  // no orbit in the layout: no gunship, no fault
  async none() {
    const syn = { ...(await import("./layout_synth.mjs")).synth() }; syn.L = JSON.parse(JSON.stringify(syn.L)); delete syn.L.orbit; const s = await sim(16, { layout: syn.L, boxes: syn.boxes, ground: syn.ground }); ok(X.gsSortie(token(s, 1)) === "NO GUNSHIP", "says so"); s.run(3); s.newRound(); s.run(3); end(s);
  },
  // ------------------------------------------------ how often is it shot down? research g1's behaviour figures with the script's own pose, boxes, lead, limits and HP
  async balance() {
    const N = opt("sims", 400), pc = (x) => (100 * x).toFixed(0) + " %", out = []; for (const men of [8, 16, 24, 32]) out.push(await shootout(men, 0, N, { own: 0.75 }));
    for (const r of out) note("against " + r.men + ": shot down " + pc(r.down) + ", after " + r.t.toFixed(0) + " s (median of those), HP " + r.hp + ", lost to " + Object.entries(r.lost).sort().map(([k, v]) => k + " " + pc(v)).join(" "));
    const all = out.reduce((a, r) => a + r.down, 0) / out.length; ok(all > 0.25 && all < 0.5, "3 to 4 in 10 are shot down (a cross-check: the HP come from whole rounds, sim_balance)", all); ok(out.every((r) => r.down > 0.1 && r.down < 0.56), "at every size of side", out.map((r) => r.down));
    // own = how often a side can use a gun. g1 said half the time for guns that belong to a flag; they are neutral now, so three quarters. What moves it:
    const v = []; for (const [name, men, sk, o] of [["each gun half the time", 32, 0, {}], ["both guns free to take", 32, 0, { own: 1 }], ["good aim", 32, 0.65, {}], ["poor aim", 32, 0.3, {}], ["no missiles", 32, 0, { ms: 0 }], ["no anti-air guns", 32, 0, { aa: 0 }], ["no flares used", 32, 0, { notice: 0 }], ["nobody shoots at the gun crews", 32, 0, { die: 0 }], ["rifles and tanks alone", 32, 0, { aa: 0, ms: 0 }]]) v.push([name, (await shootout(men, sk, N / 2, o)).down]);
    note("32 a side: " + v.map(([k, x]) => k + " " + pc(x)).join(", ")); ok(v[v.length - 1][1] === 0, "rifles and tank guns alone never do it", v[v.length - 1][1]);
  },
  async time() {
    const jl = process.execArgv.includes("--jitless"), row = async (name, prep) => { const s = await sim(64, { still: false, fight: 0.4 }); prep(s); s.run(1); s.zero(); for (const k of Object.keys(s.D.modMs)) s.D.modMs[k] = 0; s.run(12); const L = ledger(s), m = s.D.modMs.gunship / L.ticks; console.log("  " + name + ": gunship " + m.toFixed(3) + " ms a tick (mean), whole script " + L.ms + " ms median, p95 " + L.p95 + ", calls " + L.calls + " / " + L.callsMax + ", traces " + L.traces + " / " + L.tracesMax + ", HUD " + L.hud + " / " + L.hudMax); s.done(); return { m, L }; };
    const drive = (s) => { s.ctls[1].seatDrive = (c, p, t) => { if (X.GS && t % 0.25 < 0.016) lookAt(s, 1, 600 * Math.sin(t), 400 * Math.cos(t)); p.keys |= KEY.ATTACK; if (t % 3 < 0.02) p.keys |= [KEY.LEFT, KEY.BACK, KEY.RIGHT][Math.floor(t / 3) % 3]; }; };
    const a = await row("no gunship   ", () => {}), b = await row("with a gunner", (s) => { call(s, 1); drive(s); station(s); }), c = await row("crew alone   ", (s) => { call(s, 1); station(s); s.leave(1); s.run(4); }); console.log("  average calls more: gunner " + (b.L.calls - a.L.calls) + ", crew " + (c.L.calls - a.L.calls) + (jl ? "" : "   (run it with node --jitless for CS2's speed)")); if (jl) ok(b.m < 0.3 && c.m < 0.3, "the gunship under 0.3 ms", [b.m, c.m]);
  },
};
// n sorties in steps of 0.1 s, no engine. The figures in C are g1's guesses about people: how many man the guns, how well they aim, how often a missile comes
let bal = null;
const pickSkill = () => [0.3, 0.5, 0.65][Math.floor(Math.random() * 3)];
async function shootout(men, skill, n, o = {}) {
  const s = bal || (bal = await sim(0, { wait: 0.1 })), D = s.D, G = D.CONFIG.GUNSHIP, A = D.CONFIG.AA, dt = 0.1, rnd = Math.random, hp = Math.max(G.HP.MIN, G.HP.PER_ENEMY * Math.min(men, G.HP.MEN)), v = D.vehs.find((q) => q.kind === "gunship" && q.team === CT);
  const C = { own: 0.5, manned: { 8: 0.45, 16: 0.65, 24: 0.78, 32: 0.85 }[men], duty: 0.57, los: 0.85, ms: (men / 32) ** 0.7 / 11, msHit: 0.8, notice: 0.85, die: 1 / 20, tank: 0.4, tankHp: 2.5, rifles: 0.9, aa: 1, ...o }, lost = {}, times = []; let down = 0;
  X.players.clear(); X.players.set(0, { slot: 0, team: T, name: "x", bot: true, streak: 0, stk: { due: [], got: new Set(), had: new Set(), token: false }, dmgBy: new Map(), hudp: {}, hold: {}, safe: { until: -1 }, rk: 0 });
  for (let k = 0; k < n; k++) {
    X.setNow(1000); Object.assign(v, { hp, hpMax: hp, state: "live", crewedAt: 1000, last: { slot: -1, src: "", at: -99 } }); v.dmgBy.clear(); v.seats[0].slot = -1;
    const S0 = { ...X.gsPlan(CT, 1000), v, team: CT, st: "station", want: -1, bot: -1, small: { lvl: 0, at: 990 }, tank: { lvl: 0, at: 990 }, msHits: 0, msSeen: 0, lost: {}, flares: G.FLARES.COUNT, flAt: -99, shots: 0, kills: 0, manned: 0, crew: 0, crash: null, smoke: true, burn: true }; X.GS = S0; X.gsNow = v;
    const guns = [1, -1].map((i) => ({ pos: { x: -1600 * i, y: 2480 * i, z: 60 }, man: false, skill: skill || pickSkill(), back: rnd() < C.own * C.manned ? 994 + rnd() * 16 : 1e9 })), tank = rnd() < C.tank; let safe = 0, now = 1000 + G.TIME.HURT_FROM;
    for (; now < S0.t1 + G.TIME.HURT_TILL && !S0.crash; now += dt) {
      X.setNow(now);
      if (C.aa) for (const g of guns) {
        if (!g.man) { if (now < g.back) continue; g.man = true; } if (now > 1000 && now < S0.t1 && rnd() < C.die * dt) { g.man = false; g.skill = skill || pickSkill(); g.back = now + 10 + rnd() * 15; continue; } if (rnd() > C.duty * C.los) continue;
        // one round. `skill` of them are on the mark, the others 6 deg and more beside it; the hit itself is the script's own
        let q = X.gsPose(now).pos; for (let j = 0; j < 4; j++) q = X.gsPose(now + dist(g.pos, q) / A.V).pos; const m = dist(q, g.pos); if (m > A.RANGE || Math.asin((q.z - 60) / m) / DEG > A.UP) continue; const w = rnd() < g.skill ? 0.006 : 0.5, h = D.PJ.kind.aa.solve({ pos: g.pos, dir: X.dirOf({ ...aim(g.pos, q), pitch: aim(g.pos, q).pitch + (rnd() - 0.5) * w / DEG }), team: T }); if (h && h.hit && !S0.crash) X.gsDamage(A.HIT_AIR, 0, "aa");
      }
      if (!S0.crash && C.ms && now > 1003 && X.gsMissileOk() && rnd() < C.ms * dt) { S0.msSeen++; if (now > safe) { if (S0.flares > 0 && now - S0.flAt > G.FLARES.GAP && rnd() < C.notice) { S0.flares--; S0.flAt = now; safe = now + G.FLARES.BEAT; } else if (rnd() < C.msHit) X.gsDamage(D.CONFIG.MISSILE.DAMAGE, 0, "missile"); } }
      if (!S0.crash && now > 1002 && rnd() < C.rifles) for (let j = 0; j < men / 4 && !S0.crash; j++) X.gsDamage(G.RIFLE.HIT, 0, "rifle"); if (!S0.crash && tank) X.gsDamage(C.tankHp * dt, 0, "roofmg");
    }
    if (S0.crash) { down++; times.push(Math.max(0, now - 1000)); } for (const [q, x] of Object.entries(S0.lost)) lost[q] = (lost[q] || 0) + x; X.GS = null; X.gsNow = null;
  }
  const sum = Object.values(lost).reduce((a, b) => a + b, 0) || 1; return { men, skill, hp, down: down / n, t: pct(times, 0.5), lost: Object.fromEntries(Object.entries(lost).map(([k, x]) => [k, x / sum])) };
}
const names = argv.filter((a) => S[a]), list = names.length ? names : Object.keys(S).filter((k) => k !== "time");
for (const n of list) { cur = n; const t = Date.now(), f = failed.length; console.log(n); try { await S[n](); } catch (e) { ok(false, "stopped", e && e.stack ? e.stack.split("\n").slice(0, 4).join(" | ") : String(e)); } console.log("  " + (failed.length > f ? "FAILED" : "ok") + ", " + ((Date.now() - t) / 1000).toFixed(1) + " s"); }
if (bal) bal.done();
console.log(failed.length ? "FAILED " + failed.length + " of " + checks + " checks:\n  " + failed.join("\n  ") : "all " + checks + " checks passed (" + list.join(" ") + "), simulated"); process.exit(failed.length ? 1 : 0);
