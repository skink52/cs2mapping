// What a shot of the tank's gun looks like, as far as the script has a part in it: the blast at the muzzle, the dust on the ground, the round's light and trail,
// the kick (src/32, 33, 43; CONFIG.TANK.FX) against test/engine.mjs.   node test/test_shot.mjs [<scenario>...] [echo]
// SHOT_SRC=<folder> takes 05, 32, 33 and 43 from there: that is how each check was seen to fail without its line. AI-generated (Claude) for skink52. "Simulated", never "works in game".
import fs from "node:fs";
import path from "node:path";
import { makeSim, KEY, ROOT } from "./engine.mjs";
const argv = process.argv.slice(2), echo = argv.includes("echo"), want = argv.filter((a) => a !== "echo"), D2R = Math.PI / 180;
let checks = 0, cur = ""; const failed = [];
const ok = (c, name, more) => { checks++; if (!c) { const t = cur + ": " + name + (more !== undefined ? " (" + JSON.stringify(more) + ")" : ""); failed.push(t); console.log("  FAIL " + t); } return !!c; };
const r2 = (x) => Math.round(x * 100) / 100, dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z), dir = process.env.SHOT_SRC || path.join(ROOT, "src"), read = (f) => fs.readFileSync(path.join(dir, f), "utf8");
const TAIL = "\nglobalThis.__sh = { TC, tkAll, taApply, tkPose, grHeight, grSurf, v3, angOf, pjSpent, pjEnts, tkMenBy };";
async function stand(n, o = {}) {
  const fake = { "05_cfg_tank.js": read("05_cfg_tank.js"), "32_tank_apply.js": read("32_tank_apply.js"), "33_tank.js": read("33_tank.js"), "43_proj.js": read("43_proj.js") + TAIL };
  const s = await makeSim({ still: true, seed: 3, echo, ...o, fake, config: (C) => { C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.ROUND = 9999; C.AFK.TIME = 9999; C.TANK.RULE.FIRST = 1; C.SMALL.TANK = {}; C.SMALL.GUN = {}; C.SAFE.INTRUDER = 9999; C.TANK.PAD.SAFE_S = 0; C.TANK.HOG.BASE = C.TANK.HOG.IDLE = 9999; if (o.config) o.config(C); } });
  s.start(); s.fill(n, n); s.run(12); const k = (s.k = globalThis.__sh); s.F = s.D.CONFIG.TANK.FX;
  s.tank = (id) => k.tkAll.find((v) => v.id === id); s.P = (i) => s.D.P(i); s.pw = (i) => s.ctls[i].pawn; s.e = (name) => s.world.get(name); s.st = (q) => s.D.stats[q] || 0;
  for (const c of s.ctls) if (c) s.P(c.slot).safe.until = -1;
  s.tp = (v, x, y, yaw) => { v.pose.pos = k.v3(x, y, k.grHeight(x, y)); k.taApply.reset(v, { x, y, z: v.pose.pos.z, yaw }); k.tkPose(v, 1); v.boxAt = -1; };
  s.sit = (i, v, seat) => s.D.vehEnter(s.P(i), s.pw(i), v, seat);
  s.away = () => { for (const c of s.ctls) if (c && c.pawn.hp > 0 && !s.P(c.slot).seat) s.put(c.slot, (c.slot % 2 ? -1 : 1) * 2700, -500 + (c.slot >> 1) * 40); s.run(0.1); };
  s.look = (i, yaw, pitch) => { s.pw(i).eye = { pitch: pitch || 0, yaw, roll: 0 }; };
  // one shot now, whatever the loader says; the turret has settled before
  s.shot = (i, v) => { v.data.reload = 0; const n0 = s.st("tankShots"); s.key(i, KEY.ATTACK, 0.05); s.run(0.08, () => s.st("tankShots") > n0); s.ctls[i].drv.holdTill = 0; return s.time; };
  // what CS2 would play: a Start on an effect that is off
  s.plays = (re) => { let n = 0; for (const [name, e] of s.world) if (re.test(name)) n += e.plays || 0; return n; };
  s.on = (re) => [...s.running].filter((e) => e.valid && re.test(e.name)).map((e) => e.name);
  s.shellOf = () => s.D.PJ.list.find((q) => q.kind === "shell");
  return s;
}
const FX = /^cf_fx_shot|^cf_shell_\d+_trail$/;
const DUST1 = /^cf_fx_shot(dust|pave)_1$/;
const end = (s) => { const deaf = Object.keys(s.deaf).filter((n) => FX.test(n)); ok(!deaf.length, "no Start fell on a running effect or into the tick of its Stop", s.deaf); const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 5)); ok(!s.D.stats.errors, "no script errors", s.logs.filter((t) => /error/.test(t)).slice(0, 3)); };

const S = {
  // each shot starts one effect, that of the tank itself, at the end of its barrel, and nothing is left on
  async blast() {
    const s = await stand(4), w = s.tank("w1"), e = s.tank("e1"), k = s.k; s.away(); s.sit(1, w, 0); s.sit(0, e, 0); s.tp(w, -1200, 0, 0); s.tp(e, 0, 600, 90); s.look(1, 0); s.look(0, 90); s.run(3);
    for (const [v, n] of [[w, "cf_fx_shot_w_1"], [e, "cf_fx_shot_e_1"]]) { const b = s.e("cf_tank_" + v.id + "_barrel"); s.tp(v, v.pose.pos.x, v.pose.pos.y, v.pose.ang.yaw); const m = k.TC.muzzle(v.data.V), x = s.e(n), B = k.TC.barrelPose(v.data.V); ok(x.parent === b && dist(x.pos, m.pos) < 0.01 && dist(m.pos, b.pos) > 231 && Math.abs(x.ang.yaw - B.ang.yaw) < 0.01 && Math.abs(x.ang.pitch - B.ang.pitch) < 0.01, n + " hangs on the barrel, at the muzzle, along the bore", [x.pos, m.pos, x.ang]); }
    s.run(3); const at = { m: s.plays(/^cf_fx_muzzle/) }; s.shot(1, w); s.run(0.05); ok(s.plays(/^cf_fx_shot_w_1$/) === 1 && s.plays(/^cf_fx_shot_/) === 1, "West fires: its effect, once, and no other", s.plays(/^cf_fx_shot_/)); s.run(0.3); s.shot(0, e); s.run(0.05); ok(s.plays(/^cf_fx_shot_e_1$/) === 1 && s.plays(/^cf_fx_shot_/) === 2, "East fires: its own", s.plays(/^cf_fx_shot_/)); ok(s.plays(/^cf_fx_muzzle/) === at.m, "and not the rifle's flash");
    s.run(s.F.STOP - 0.6); ok(s.on(/^cf_fx_shot_/).length === 2, "still on while the bore smokes", s.on(/^cf_fx_shot/)); s.run(0.7); ok(!s.on(/^cf_fx_shot/).length, "STOP s later all are off", s.on(/^cf_fx_shot/)); ok(s.F.STOP < s.D.CONFIG.TANK.GUN.RELOAD - 0.1, "that is before the next round is in");
    const n0 = s.st("tankShots"), p0 = s.plays(/^cf_fx_shot_w_1$/); w.data.reload = 0; s.key(1, KEY.ATTACK, 16); s.run(16); const n = s.st("tankShots") - n0; ok(n === 4 && s.plays(/^cf_fx_shot_w_1$/) - p0 === n, "MOUSE1 held for 16 s: a blast for each round", [n, s.plays(/^cf_fx_shot_w_1$/) - p0]);
    s.D.CONFIG.TANK.GUN.RELOAD = 0.5; const n1 = s.st("tankShots"), p1 = s.plays(/^cf_fx_shot_w_1$/), d1 = s.plays(DUST1); w.data.reload = 0; s.key(1, KEY.ATTACK, 3); s.run(3); s.run(0.2); const q = s.st("tankShots") - n1; ok(q >= 5 && s.plays(/^cf_fx_shot_w_1$/) - p1 === q && s.plays(DUST1) - d1 === q, "a loader faster than the smoke: still one blast and one dust a round", [q, s.plays(/^cf_fx_shot_w_1$/) - p1, s.plays(DUST1) - d1]); s.D.CONFIG.TANK.GUN.RELOAD = 5;
    s.shot(1, w); s.run(0.1); ok(s.on(/^cf_fx_shot/).length === 2, "blast and dust on"); s.D.vehKill(w, -1, ""); s.run(0.05); ok(!s.on(/^cf_fx_shot/).length && w.state === "wreck", "the tank is lost right after its shot: off", s.on(/^cf_fx_shot/)); end(s);
  },
  // all four in one tick: four blasts, four dusts, four trails, none shared
  async four() {
    const s = await stand(8, { config: (C) => { C.TANK.RULE.SECOND = 2; } }), id = ["w1", "w2", "e1", "e2"], at = [[-1690, -300, 90], [-1690, -700, -90], [1690, -300, 90], [1690, -700, -90]], V = id.map((q) => s.tank(q)); s.away(); V.forEach((v, i) => { const m = s.ctls.find((c) => s.P(c.slot).team === v.team && !s.P(c.slot).seat).slot; s.sit(m, v, 0); s.tp(v, ...at[i]); v.man = m; s.look(m, at[i][2], 2); }); s.run(3);
    ok(V.every((v) => v.seats[0].slot === v.man), "four crews", V.map((v) => v.seats[0].slot)); for (const v of V) { v.data.reload = 0; s.key(v.man, KEY.ATTACK, 0.05); } const n = s.st("tankShots"), c0 = s.perTick.length; s.run(0.13); ok(s.st("tankShots") === n + 4, "four shots", s.st("tankShots") - n); const on = s.on(FX), of = (re) => on.filter((q) => re.test(q)).length; ok(of(/^cf_fx_shot_[we]_[12]$/) === 4 && of(/^cf_fx_shot(dust|pave)_[1-4]$/) === 4 && of(/_trail$/) === 4, "four blasts, four dusts, four trails", on); ok(!s.plays(/^cf_fx_muzzle/), "none from the rifles' pool"); console.log("    calls in the ticks of the shots " + s.perTick.slice(c0, c0 + 8).map((q) => q[0]).join(" ")); s.run(4.6); ok(!s.on(FX).length, "all off", s.on(FX)); end(s);
  },
  // on the ground ahead of the muzzle, flat, the way the gun points; not for a gun held high
  async dust() {
    const s = await stand(4), v = s.tank("w1"), k = s.k, D = () => s.plays(DUST1); s.away(); s.sit(1, v, 0); s.tp(v, -1690, -300, 90); s.look(1, 82, 3); s.run(3); s.shot(1, v); s.run(0.05); const m = k.TC.muzzle(v.data.V), e = s.e(s.on(DUST1)[0] || "cf_fx_shotdust_1"), a = k.angOf(m.dir), at = { x: m.pos.x + Math.cos(a.yaw * D2R) * s.F.AHEAD, y: m.pos.y + Math.sin(a.yaw * D2R) * s.F.AHEAD };
    ok(D() === 1 && s.plays(/^cf_fx_shot(dust|pave)/) === 1, "dust once, out of the tank's own effect", s.plays(/^cf_fx_shot(dust|pave)/)); ok(Math.hypot(e.pos.x - at.x, e.pos.y - at.y) < 1 && Math.abs(e.pos.z - k.grHeight(at.x, at.y)) < 0.01, "on the ground AHEAD u in front of the muzzle", [e.pos, at]); ok(e.ang.pitch === 0 && e.ang.roll === 0 && Math.abs(e.ang.yaw - 82) < 1.5, "flat, turned as the gun", e.ang); s.run(4.4); ok(!s.on(/^cf_fx_shot(dust|pave)/).length, "and off again");
    s.look(1, 82, -40); s.run(2); const up = -k.angOf(k.TC.muzzle(v.data.V).dir).pitch; ok(up > 17, "the gun is up", r2(up)); s.F.TOP = 999; s.shot(1, v); s.run(0.05); s.F.TOP = 140; ok(D() === 1 && s.plays(/^cf_fx_shot_w_1$/) === 2, "pointing up: a blast, no dust", [D(), s.plays(/^cf_fx_shot_w_1$/)]); s.run(4.4);
    s.look(1, 82, 3); s.run(2); s.F.TOP = 40; s.shot(1, v); s.run(0.05); ok(D() === 1, "the muzzle higher over the ground than TOP: none", D()); s.F.TOP = 140; s.run(4.4); s.F.GROUND = 0; s.shot(1, v); s.run(0.05); ok(D() === 1, "GROUND 0: none"); s.F.GROUND = 1; s.run(4.4); s.shot(1, v); s.run(0.05); ok(D() === 2, "and back", D()); end(s);
  },
  // brown dust on the field, thin grey on street, road and yard; a map without the second one takes the first
  async paving() {
    for (const nopave of [false, true]) {
      const s = await stand(4, { nopave }), v = s.tank("w1"), k = s.k; s.away(); s.sit(1, v, 0); let n0 = 0; const spot = (soft) => { for (const y of [0, 64, -64, 128, -128, 256, -256, 384, -384, 512, -512, 640, -640, 768, -768, 1024, -1024, 1280, -1280, -1728, 1728]) for (let x = -1500; x <= 1000; x += 64) { let good = true; for (let d = 0; d <= 480 && good; d += 32) for (const w of [-90, 0, 90]) if (!Number.isFinite(k.grHeight(x + d, y + w)) || (k.grSurf(x + d, y + w) === 0) !== soft || k.grSurf(x + d, y + w) > 3 || !s.freeAt(x + d, y + w, k.grHeight(x + d, y + w) + 60, 20)) { good = false; break; } if (good) return [x, y]; } return null; };
      for (const soft of [true, false]) { const at = spot(soft); if (!ok(!!at, "a place on " + (soft ? "the field" : "paving"))) continue; s.tp(v, at[0], at[1], 0); s.look(1, 0, 2); s.run(3); const a = s.plays(/^cf_fx_shotdust_1$/), b = s.plays(/^cf_fx_shotpave_1$/); s.shot(1, v); s.run(0.05); const da = s.plays(/^cf_fx_shotdust_1$/) - a, db = s.plays(/^cf_fx_shotpave_1$/) - b, grey = !soft && !nopave; ok(s.plays(/^cf_fx_shot_w_1$/) === ++n0 && da === (grey ? 0 : 1) && db === (grey ? 1 : 0), (soft ? "field" : "paving") + (nopave ? ", no second effect in the map" : "") + ": " + (grey ? "the grey one" : "the brown one"), [n0, s.plays(/^cf_fx_shot_w_1$/), da, db, at, s.k.TC.muzzle(v.data.V).pos]); s.run(4.6); ok(!s.on(FX).length, "off again", s.on(FX)); }
      end(s);
    }
  },
  // the loader as slow as the smoke: the timed Stop and the next Start fall into one tick
  async reload() {
    for (const R of [4.1, 4.2, 4.21, 4.25]) { const s = await stand(4), v = s.tank("w1"); s.away(); s.sit(1, v, 0); s.tp(v, -1200, 0, 0); s.look(1, 0, 0); s.run(3); s.D.CONFIG.TANK.GUN.RELOAD = R; const n = s.st("tankShots"), p = s.plays(/^cf_fx_shot_w_1$/), d = s.plays(DUST1); v.data.reload = 0; s.key(1, KEY.ATTACK, 26); s.run(26); const q = s.st("tankShots") - n; ok(q >= 6 && s.plays(/^cf_fx_shot_w_1$/) - p === q && s.plays(DUST1) - d === q, "RELOAD " + R + ", STOP " + s.F.STOP + ": a flash and dust for each round", [q, s.plays(/^cf_fx_shot_w_1$/) - p, s.plays(DUST1) - d]); end(s); }
  },
  // lost in the tick of its own shot: the Starts still on their way are taken back, and the next tank shoots as ever
  async lost() {
    for (const again of [false, true]) { const s = await stand(4), v = s.tank("w1"); s.away(); s.sit(1, v, 0); s.tp(v, -1200, 0, 0); s.look(1, 0, 0); s.run(3); if (again) { s.shot(1, v); s.run(1); } s.shot(1, v); s.D.vehKill(v, -1, ""); s.run(0.2); ok(!s.on(FX).filter((n) => !/_trail$/.test(n)).length, "nothing stays on" + (again ? ", with the smoke of the shot before" : ""), s.on(FX)); s.D.CONFIG.TANK.RESPAWN = 1; s.D.vehRespawn(v, true); s.run(20, () => v.state === "ready" || v.state === "live"); s.run(1); if (!ok(v.state === "ready" || v.state === "live", "a new tank", v.state)) continue; const m = s.ctls.find((c) => c && c.pawn.hp > 0 && s.P(c.slot).team === v.team && !s.P(c.slot).seat).slot; s.sit(m, v, 0); s.tp(v, -1200, 0, 0); s.look(m, 0, 0); s.run(1); const p = s.plays(/^cf_fx_shot_w_1$/), d = s.plays(DUST1); s.shot(m, v); s.run(0.1); ok(s.plays(/^cf_fx_shot_w_1$/) === p + 1 && s.plays(DUST1) === d + 1, "its first shot has flash and dust", [s.plays(/^cf_fx_shot_w_1$/) - p, s.plays(DUST1) - d]); s.run(4.6); end(s); }
  },
  // the server gives work up: no dust, no kick; the flash stays
  async shed() {
    const s = await stand(4), v = s.tank("w1"); s.away(); s.sit(1, v, 0); s.tp(v, -1200, 0, 0); s.look(1, 0, 0); s.run(3); for (const lv of [3, 4]) { const p = s.plays(/^cf_fx_shot_w_1$/), d = s.plays(DUST1); v.data.kick = null; s.D.SHED = lv; s.shot(1, v); const kick = !!v.data.kick; s.D.SHED = 0; s.run(0.05); ok(s.plays(/^cf_fx_shot_w_1$/) === p + 1 && kick === lv < 4 && s.plays(DUST1) - d === (lv < 4 ? 1 : 0), "level " + lv + (lv < 4 ? ": all of it" : ": the flash alone"), [s.plays(/^cf_fx_shot_w_1$/) - p, kick, s.plays(DUST1) - d]); s.run(4.6); } end(s);
  },
  // glow and trail begin outside the fire and end with the round; the block is not drawn; props come back clean, for the tank and for the gunship
  async round() {
    const s = await stand(4), v = s.tank("w1"), D = s.D, T = /^cf_shell_\d+_trail$/; s.away(); s.sit(1, v, 0); s.tp(v, -1200, 0, 0); s.look(1, 0, 0); s.run(3); s.shot(1, v); const q = s.shellOf(), m = s.k.TC.muzzle(v.data.V).pos, name = "cf_shell_" + q.ei, prop = s.e(name), t0 = q.born;
    ok(prop.color && prop.color.a === 0, "the prop is not drawn", prop.color); ok(!s.on(T).length, "nothing at the muzzle"); s.run(0.3, () => s.on(T).length > 0); const far = dist(q.pos, m); ok(s.on(T).join() === name + "_trail" && far >= 400 && far < 560 && s.time - t0 >= 0.089, "its trail begins 400 u ahead", [s.on(T), r2(far), r2(s.time - t0)]);
    const last = { p: null, n: 0 }; s.run(3, () => { if (!s.shellOf()) return true; if (s.on(T).length === 1) last.n++; last.p = { ...prop.pos }; return false; }); ok(last.n > 5, "on all the way", last.n); s.run(0.07); ok(!s.on(T).length && prop.pos.z > s.L.map.park_z + 200, "off where it hit, before the prop goes away", [s.on(T), prop.pos.z]); s.run(0.3); ok(prop.pos.z < s.L.map.park_z + 200, "then it is parked");
    // point blank: the next tick, and some more
    const e = s.tank("e1"); for (const [d, what] of [[232 + 120, "one or two ticks of flight"], [232 + 73 + 270, "a short flight"]]) { s.tp(e, -1200 + d, 0, 90); e.hp = 1e6; s.look(1, 0, d > 400 ? 6 : 9); s.run(1.5); const n = s.plays(T), h = s.st("tankShells_veh"); v.data.reload = 0; s.shot(1, v); s.run(0.3); ok(s.st("tankShells_veh") === h + 1 && s.plays(T) === n && !s.on(T).length, what + ": hit before the trail is due, so none at all", [s.st("tankShells_veh") - h, s.plays(T) - n, s.on(T)]); } s.tp(e, 2160, -190, 180); s.look(1, 0, 0); s.run(4, () => !D.PJ.list.length); s.run(0.3);
    // many rounds from few props, the gunship's between them: its shells never trail, and nothing of the tank's is left on them
    D.CONFIG.POOL.SHELL = 2; delete s.k.pjEnts.cf_shell_; s.k.pjSpent.length = 0; const n0 = s.plays(T); let shots = 0, air = 0, bad = 0;
    for (let i = 0; i < 24; i++) { s.look(1, (i % 3) * 5, i % 2 ? 2 : 0); s.run(0.12); s.shot(1, v); shots++; const g = D.pjFire({ kind: i % 2 ? "g40" : "g105", pos: { x: 0, y: 0, z: 3000 }, dir: { x: 0, y: 0, z: -1 }, to: { x: 2500, y: 1500, z: -50 }, at: s.time + 0.35, by: -1, team: 3 }); if (g && g.ei) { air++; for (let t = 0; t < 26; t++) { s.run(1 / 64); if (s.on(T).includes("cf_shell_" + g.ei + "_trail") && D.PJ.list.includes(g)) bad++; } } s.run(3, () => !D.PJ.list.length); s.run(0.2); }
    s.run(1); ok(shots === 24 && air > 12 && !bad, "24 rounds and the gunship's shells out of two props: no trail on a shell of the gunship", { shots, air, bad }); ok(s.plays(T) - n0 === 24, "each round of the tank has its own trail", s.plays(T) - n0); ok(!s.on(T).length && !D.PJ.list.length, "all off at the end", s.on(T)); s.shot(1, v); s.run(0.12); s.newRound(); s.run(2); ok(!s.on(FX).length, "a new round in the middle of a flight: nothing is on", s.on(FX)); end(s);
  },
  // a map from before: the stock flash, the prop in sight, not a word in the log. The switches do the same on a new one
  async old() {
    const s = await stand(4, { noshotfx: true }), v = s.tank("w1"); s.away(); s.sit(1, v, 0); s.tp(v, -1200, 0, 0); s.look(1, 0, 0); s.run(3); const n = s.plays(/^cf_fx_muzzle/); s.shot(1, v); const q = s.shellOf(), m = s.k.TC.muzzle(v.data.V); s.run(0.05); const f = [1, 2, 3, 4, 5, 6, 7, 8].map((i) => s.e("cf_fx_muzzle_" + i)).find((e) => dist(e.pos, m.pos) < 3);
    ok(s.plays(/^cf_fx_muzzle/) === n + 1 && !!f, "the flash of before, at the muzzle", s.plays(/^cf_fx_muzzle/) - n); ok(q && !s.e("cf_shell_" + q.ei).color, "the prop stays in sight"); s.run(1); ok(!s.logs.some((l) => /missing entity cf_(fx_shot|shell)/.test(l)), "no complaint in the log"); ok(s.st("tankShells_world") + s.st("tankShells_veh") === 1, "the round hits as ever"); end(s);
    const t = await stand(4, { config: (C) => { Object.assign(C.TANK.FX, { SHOT: 0, BARE: 1, KICK: 0 }); } }), w = t.tank("w1"); t.away(); t.sit(1, w, 0); t.tp(w, -1200, 0, 0); t.look(1, 0, 0); t.run(3); const k = t.plays(/^cf_fx_muzzle/); t.shot(1, w); const u = t.shellOf(); t.run(0.05); ok(t.plays(/^cf_fx_muzzle/) === k + 1 && !t.plays(/^cf_fx_shot/) && !t.e("cf_shell_" + u.ei).color && !w.data.kick, "SHOT 0, BARE 1, KICK 0: as before"); end(t);
  },
  // the end of the barrel in a wall: the round goes off there, and no fire comes out on the other side
  async wall() {
    const s = await stand(4), v = s.tank("w1"); s.away(); s.sit(1, v, 0); s.tp(v, -1600, 560, 90); s.look(1, 180, 0); s.run(5); const w = s.k.TC.muzzle(v.data.S), inWall = !s.freeAt(w.pos.x, w.pos.y, w.pos.z, 1) || s.sweep({ start: w.trunnion, end: w.pos, ignorePlayers: true, ignoreEntity: s.e("cf_tank_w1_hull") }, 0, 0).didHit; ok(inWall, "the muzzle is in a wall", w.pos);
    const n = s.st("tankShells_world"), m = s.plays(/^cf_fx_(shot|muzzle)/), b = s.plays(/^cf_fx_boom/), T = s.plays(/^cf_shell_\d+_trail$/); s.shot(1, v); s.run(0.15); ok(s.st("tankShells_world") === n + 1 && s.plays(/^cf_fx_boom/) === b + 1, "it goes off there"); ok(s.plays(/^cf_fx_(shot|muzzle)/) === m && s.plays(/^cf_shell_\d+_trail$/) === T, "no blast, no dust, no trail", s.plays(/^cf_fx_(shot|muzzle)/) - m); end(s);
  },
  // the kick: seen, over in time, and nothing but a picture: the same shot without it leaves the same tank, aim, marks and men
  async kick() {
    /** @type {any} */ const R = {};
    for (const on of [0, 1]) {
      const s = await stand(6, { config: (C) => { C.TANK.FX.KICK = on; } }), v = s.tank("w1"), k = s.k; s.away(); s.sit(1, v, 0); s.tp(v, -1200, 0, 0); s.look(1, 20, 1); s.run(4); const H = s.e("cf_tank_w1_hull"), B = s.e("cf_tank_w1_barrel"), C = s.e("cf_tank_w1_cam"), L = s.e("cf_tank_w1_track_l"), rest = { h: H.ang.pitch, c: { ...C.pos }, b: { ...B.pos } }, moves = {}; for (const e of [H, B, C, L, s.e("cf_tank_w1_turret"), s.e("cf_tank_w1_roof_mg"), s.e("cf_tank_w1_track_r")]) { const M = e.Move.bind(e); e.Move = (o) => { moves[e.name] = (moves[e.name] || 0) + 1; M(o); }; }
      const log = [], pic = { lean: 0, back: 0, cam: 0, side: 0, late: 0, belt: 0 }; s.shot(1, v); const t0 = s.time, f = { ...s.pw(1).eye }, d = { x: Math.cos(f.pitch * D2R) * Math.cos(f.yaw * D2R), y: Math.cos(f.pitch * D2R) * Math.sin(f.yaw * D2R), z: -Math.sin(f.pitch * D2R) };
      for (let i = 0; i < 64; i++) { s.run(1 / 64); const S0 = v.data.S, m = k.TC.muzzle(S0); log.push([S0.x, S0.y, S0.z, S0.pitch, S0.roll, S0.yaw, S0.tyaw, S0.gpitch, m.pos.x, m.pos.z, v.data.aim.x, v.data.aim.y, v.data.aim.z, v.data.cam.x, v.data.cam.z].join()); const o = { x: C.pos.x - rest.c.x, y: C.pos.y - rest.c.y, z: C.pos.z - rest.c.z }, along = o.x * d.x + o.y * d.y + o.z * d.z, side = Math.hypot(o.x - d.x * along, o.y - d.y * along, o.z - d.z * along), lean = Math.abs(H.ang.pitch - rest.h) + Math.abs(H.ang.roll);
        pic.lean = Math.max(pic.lean, lean); pic.back = Math.max(pic.back, dist(B.pos, rest.b)); pic.cam = Math.max(pic.cam, -along); pic.side = Math.max(pic.side, side); pic.belt = Math.max(pic.belt, Math.abs(L.ang.pitch)); if (s.time - t0 > s.F.SECS + 0.035) pic.late = Math.max(pic.late, lean, dist(B.pos, rest.b), dist(C.pos, rest.c)); }
      R[on] = { log, pic, n: Object.values(moves).reduce((a, b) => a + b, 0), moves, nap: 0, end: { ...H.ang } }; s.D.vehLeave(s.P(1), s.pw(1), "key"); s.run(3); R[on].nap = v.data.nap; end(s);
    }
    const p = R[1].pic; ok(p.lean > 0.7 && p.lean < 2, "the hull leans", r2(p.lean)); ok(p.back > 6 && p.back < 14, "the barrel runs back", r2(p.back)); ok(p.cam > 6 && p.cam <= 10.01 && p.side < 0.01, "the camera is pushed back, along the line of sight only", [r2(p.cam), r2(p.side)]); ok(p.belt === 0, "the belts stay on the ground"); ok(p.late === 0 && R[1].end.pitch === R[0].end.pitch && R[1].end.roll === R[0].end.roll, "all exactly back after SECS (0.4 s)", r2(p.late));
    ok(R[0].log.length === 64 && R[0].log.join("|") === R[1].log.join("|"), "tank, turret, muzzle, aim point and camera of the rules: the same numbers in each of 64 ticks with and without"); ok(R[0].pic.lean === 0 && R[0].pic.cam === 0 && R[0].n === 0, "KICK 0: nothing moves", R[0].n); ok(R[1].n > 100 && R[1].n < 165, "calls of one kick of a standing tank", R[1].n); ok(R[0].nap === true && R[1].nap === true, "and it goes to sleep as ever", [R[0].nap, R[1].nap]); console.log("    lean " + r2(p.lean) + " deg, barrel " + r2(p.back) + " u, camera " + r2(p.cam) + " u; " + R[1].n + " moves for a standing tank " + JSON.stringify(R[1].moves));
  },
  // somebody on the deck or beside the hull: it stays still under him
  async deck() {
    const s = await stand(6), v = s.tank("w1"); s.away(); s.sit(1, v, 0); s.tp(v, -1200, 0, 0); s.look(1, 20, 1); s.run(4); const H = s.e("cf_tank_w1_hull"); let n = 0; const M = H.Move.bind(H); H.Move = (o) => { n++; M(o); };
    for (const [x, y, z, leans, what] of [[-1290, 0, 63, false, "on the deck"], [-1200, 100, null, false, "beside it"], [-1300, 180, null, false, "107 u from its side, running up"], [-1400, 300, null, true, "far off"]]) { s.put(3, x, y, z === null ? undefined : z + s.k.grHeight(x, y)); s.pw(3).mt = z === null ? 2 : 0; s.run(0.2); if (z === null) s.put(3, x, y); s.run(0.05); n = 0; const at = { ...s.pw(3).pos }; s.shot(1, v); s.run(0.5); ok(leans ? n > 15 : n === 0, "a man " + what + (leans ? ": it leans" : ": the hull is not moved at all"), n); if (!leans) ok(dist(at, s.pw(3).pos) < 0.01 && s.pw(3).hp === 100, "and he stands as he stood", [at, s.pw(3).pos, s.pw(3).hp]); s.pw(3).mt = 2; s.put(3, -2700, -500); s.run(0.2); s.put(3, -2700, -500); s.run(4); }
    n = 0; s.sit(3, v, 1); s.run(1); n = 0; s.shot(1, v); s.run(0.5); ok(n > 15, "the gunner at the roof gun is crew: it leans", n); end(s);
  },
  // while driving and turning the parts keep together and no part is moved twice in a tick (the engine stand-in fails that)
  async drive() {
    const s = await stand(4), v = s.tank("w1"), B = s.e("cf_tank_w1_barrel"), U = s.e("cf_tank_w1_turret"); s.away(); s.sit(1, v, 0); s.tp(v, -1200, 0, 0); s.look(1, 60, 2); s.key(1, KEY.FORWARD | KEY.LEFT, 12); let gap = 0; for (let i = 0; i < 12 * 64; i++) { if (i % 90 === 30) { v.data.reload = 0; s.pw(1).keys |= KEY.ATTACK; s.key(1, KEY.FORWARD | KEY.LEFT | KEY.ATTACK, 0.05); } else if (i % 90 === 36) s.key(1, KEY.FORWARD | KEY.LEFT, 12); s.run(1 / 64); gap = Math.max(gap, Math.abs(dist(B.pos, U.pos) - Math.hypot(48, 18))); } ok(s.st("tankShots") >= 7 && gap < 9, "the barrel never leaves the turret by more than its run", [s.st("tankShots"), r2(gap)]); s.run(5); ok(!s.on(FX).length, "nothing left on", s.on(FX)); end(s);
  },
};
const t0 = Date.now(); for (const [k, f] of Object.entries(S)) { if (want.length && !want.includes(k)) continue; cur = k; const t = Date.now(), c = checks, b = failed.length; try { await f(); } catch (e) { ok(false, "threw", String(e && e.stack || e).slice(0, 600)); } console.log((failed.length > b ? "FAIL " : "ok   ") + k + ": " + (checks - c) + " checks, " + r2((Date.now() - t) / 1000) + " s"); }
console.log("\n" + (checks - failed.length) + " of " + checks + " checks, " + r2((Date.now() - t0) / 1000) + " s"); if (!checks) console.log("NOTHING RAN: no check is called " + want.join(" ")); process.exit(failed.length || !checks ? 1 : 0);
