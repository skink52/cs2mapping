// Launch, motor and burst of rockets and missiles, with and without our weapons.vdata and our effects on the map. Simulated only.
//   node test/test_launch.mjs [<scenario>...]
// AI-generated (Claude) for skink52.
import { makeSim, KEY } from "./engine.mjs";
const want = process.argv.slice(2), T = 2, CT = 3; let checks = 0, cur = ""; const failed = [];
const ok = (c, name, more) => { checks++; if (!c) { const t = cur + ": " + name + (more !== undefined ? " (" + JSON.stringify(more) + ")" : ""); failed.push(t); console.log("  FAIL " + t); } return !!c; };
const near = (a, b, e) => Math.abs(a - b) <= e;
const OPEN = "\nglobalThis.__l = { laGive, laDrop, laClass, laHand, laTime, laLaunch, laFireFor, boomAt, v3, dirOf, angleBasis, pjFire, ent, msLock, get laMains() { return laMains; } };";
import fs from "node:fs"; import path from "node:path"; import { ROOT } from "./engine.mjs";
const SRC = fs.readFileSync(path.join(ROOT, "src", "48_break.js"), "utf8") + OPEN;
// o.clip: rounds the class's largest clip holds on this server (ours 1 and 2, stock 25); o.bare: a map from before, without the new effects
async function stand(o = {}) {
  const hands = []; for (const k of ["at_w", "at_e", "aa_msl_w", "aa_msl_e"]) for (const q of ["hand_loaded", "hand_empty", "racked"]) hands.push("models/cf/cf_" + k + "/cf_" + k + "_" + q + ".vmdl");
  const s = await makeSim({ still: true, seed: 3, humans: 4, fake: { "48_break.js": SRC }, cache: hands, ...o }), D = s.D; s.w = globalThis.__l; D.CONFIG.AMBIENT.ON = false; D.LAYOUT.models = { ...D.LAYOUT.models, tubes: Object.fromEntries([["atw", "at_w"], ["ate", "at_e"], ["aaw", "aa_msl_w"], ["aae", "aa_msl_e"]].map(([k, n]) => [k, { rack: "models/cf/cf_" + n + "/cf_" + n + "_racked.vmdl", ground: "", round: "", slots: [[0, -12, 30, 0, 0, 0], [0, 0, 30, 0, 0, 0], [0, 12, 30, 0, 0, 0]] }])) }; s.start();
  if (!o.old) { const E = s.world.get("cf_fx_boom_1").constructor, S = s.world.get("cf_snd_boom").constructor; for (const [k, n] of Object.entries(D.CONFIG.BOOM.FXPOOL)) for (let i = 1; i <= n; i++) s.world.set("cf_fx_" + k + "_" + i, new E("cf_fx_" + k + "_" + i, "info_particle_system", { x: 0, y: 0, z: -4000 }, {}));
    for (const k of ["rocket", "missile"]) for (let i = 1; i <= (k === "rocket" ? 12 : 4); i++) s.world.set("cf_" + k + "_" + i + "_snd", new S("cf_" + k + "_" + i + "_snd", "point_soundevent", { x: 0, y: 0, z: -4000 }, {})); }
  s.fill(8, 8); s.run(13); for (const p of D.players.values()) p.safe.until = -1; s.run(0.1);
  s.pw = (i) => s.ctls[i].pawn; const W = Object.getPrototypeOf(s.ctls.map((c) => c && c.pawn.weapons[0]).find((w) => w)); W.GetData = function () { const c = s.w.laClass[this.n]; return { GetMaxReserveAmmo: () => this.max, GetName: () => this.n, GetMaxClipAmmo: () => (o.clip || (c === "aa" ? 2 : 1)) }; };
  s.shot = (i) => { const w = s.pw(i).active; if (w && w.clip > 0) { w.clip--; s.hooks.OnGunFire({ weapon: w }); } s.key(i, KEY.ATTACK, 0.06); s.run(0.03); };
  s.tube = (i) => s.pw(i).weapons.find((q) => s.w.laClass[q.n]); s.n = (k) => s.fires[k] || 0; s.sum = (re) => Object.entries(s.fires).reduce((a, [k, v]) => a + (re.test(k) ? v : 0), 0); s.st = (k) => D.stats[k] || 0;
  for (let i = 0; i < 8; i++) s.put(i, -600 + i * 40, -250);
  return s;
}
const S = {
  async shot() {
    const s = await stand(), D = s.D, W = s.w, C = D.CONFIG.LAUNCHER; s.put(1, -560, 200); s.pw(1).eye = { pitch: 2, yaw: 0, roll: 0 }; W.laGive(D.P(1), s.pw(1), "at", "rack", 1); s.run(0.7);
    const w = s.tube(1); ok(w.clip === 1 && !D.P(1).held.bare && !w.model, "our file rules: one round, the class's own model", [w.clip, w.model]); s.shot(1); const p = D.PJ.list[0];
    ok(p && p.kind === "rocket" && s.st("rockets") === 1, "one shot, one rocket"); ok(w.clip === 0, "the clip is empty in the tick of the shot: the model shows an empty tube", w.clip);
    ok(s.n("cf_fx_launch_1.Start") === 1 && s.n("cf_fx_ldust_1.Start") === 1 && s.sum(/^cf_fx_(muzzle|smoke)_\d+\.Start/) === 0, "flash, gas and dust are ours, nothing of the stock gun"); ok(s.sum(/^cf_snd3d_rocket_\d\.StartSound$/) === 1, "its own launch sound");
    const e = s.world.get("cf_rocket_" + p.ei); ok(near(e.pos.y, p.pos.y - C.MOUTH[1], 1.2) && e.pos.z < p.pos.z - 2, "it comes out of the tube beside his eyes", [e.pos, p.pos]); ok(s.n("cf_rocket_" + p.ei + "_trail.Start") === 0, "no motor yet");
    const v0 = Math.hypot(p.vel.x, p.vel.y); s.run(C.AT.MOTOR - 0.05); ok(s.n("cf_rocket_" + p.ei + "_trail.Start") === 0 && near(Math.hypot(p.vel.x, p.vel.y), v0, 5), "thrown, not pushed, for 11 m"); const ei = p.ei;
    s.run(0.06); ok(s.n("cf_rocket_" + ei + "_trail.Start") === 1 && s.n("cf_rocket_" + ei + "_snd.StartSound") === 1 && s.sum(/^cf_snd3d_motorlit_\d\.StartSound$/) === 1, "then its motor lights: flame and noise, once"); ok(near(C.AT.V * C.AT.MOTOR / 39.37, 11, 0.5), "after 11 m", C.AT.V * C.AT.MOTOR / 39.37);
    s.run(0.1); ok(near(e.pos.y, p.pos.y, 0.3), "and it flies on the line of his cross", [e.pos.y, p.pos.y]); s.run(2, () => !D.PJ.list.includes(p)); ok(!D.PJ.list.includes(p), "it hits"); s.run(0.3); ok(s.n("cf_rocket_" + ei + "_trail.Stop") >= 1 && s.n("cf_rocket_" + ei + "_snd.StopSound") === 1, "flame and noise end with it");
    ok(s.sum(/^cf_fx_bl_(ground|wall)_\d\.Start$/) === 1 && s.sum(/^cf_fx_boom_\d+\.Start$/) === 0 && s.sum(/^cf_snd3d_rkhit_\d\.StartSound$/) === 1 && s.sum(/^cf_snd3d_boom_\d\.StartSound$/) === 0, "one burst of ours with its own sound", Object.entries(s.fires).filter(([k]) => /bl_|boom|rkhit/.test(k)));
    s.run(1); const used = []; for (let k = 0; k < 3; k++) { const q = W.pjFire({ kind: "rocket", pos: W.v3(-500, 200, 300), dir: W.v3(0, 0.05, 1), by: 1, team: CT }); used.push(q.ei); s.run(0.6, () => !D.PJ.list.includes(q)); D.PJ.list.slice().forEach((x) => { x.burst = true; }); s.run(0.3); } ok(new Set(used.concat(ei)).size === 4, "the next rocket takes the entity that rests longest: the smoke of the last one stays", [ei, used]);
    const c0 = s.sum(/^cf_rocket_\d+_trail\.Start$/), q = W.pjFire({ kind: "rocket", pos: W.v3(-500, 200, 150), dir: W.v3(0, 0, -1), by: 1, team: CT }); s.run(0.5); ok(!D.PJ.list.includes(q) && s.sum(/^cf_rocket_\d+_trail\.Start$/) === c0, "at arm's length it hits before the motor lights"); return s;
  },
  async air() {
    const s = await stand(), D = s.D, W = s.w; s.put(1, 0, 200); s.pw(1).eye = { pitch: -50, yaw: 0, roll: 0 }; W.laGive(D.P(1), s.pw(1), "aa", "rack", 1); s.run(0.7); ok(s.tube(1).clip === 0, "no lock: 0 in the clip, and the model reads that as loaded");
    s.shot(1); ok(s.st("missiles") === 0 && D.P(1).held.rounds === 1, "without a lock it stays"); D.P(1).ms = { state: "lock", frac: 1, pip: null, t: 9, badAt: 0, at: s.time, see: true }; s.tube(1).clip = 1; s.run(0.2); D.P(1).ms.state = "lock"; s.tube(1).clip = 1; const w = s.tube(1); w.clip--; s.hooks.OnGunFire({ weapon: w });
    ok(s.st("missiles") === 1, "with one it goes", D.stats); ok(w.clip === D.CONFIG.LAUNCHER.FIRED, "and the clip says fired", w.clip); ok(s.n("cf_fx_eject_1.Start") === 1, "thrown out by its small charge"); s.run(0.15); ok(s.sum(/^cf_missile_\d_trail\.Start$/) === 0, "motor still cold"); s.run(0.15); ok(s.sum(/^cf_missile_\d_trail\.Start$/) === 1 && s.sum(/^cf_missile_\d_snd\.StartSound$/) === 1, "then lit"); return s;
  },
  // a server that does not take our weapons.vdata: a real UMP in the hand
  async bare() {
    const s = await stand({ clip: 25 }), D = s.D, W = s.w; s.put(1, -560, 200); s.pw(1).eye = { pitch: 2, yaw: 0, roll: 0 }; const main = s.pw(1).weapons.find((q) => W.laMains.includes(q.n)).n; W.laGive(D.P(1), s.pw(1), "at", "rack", 1); s.run(0.7);
    ok(D.P(1).held.bare && s.tube(1).clip === 0, "seen at once: no round for the stock gun, so no bullet, flash, tracer or shot sound", s.tube(1).clip); ok(/_hand_loaded\.vmdl$/.test(s.tube(1).model), "the loaded tube in his hand", s.tube(1).model);
    s.hooks.OnGunFire({ weapon: s.tube(1) }); ok(s.st("rockets") === 0, "a stock shot does nothing"); s.shot(1); ok(s.st("rockets") === 1, "the key does"); ok(/_hand_empty\.vmdl$/.test(s.tube(1).model) && s.pw(1).active === s.tube(1) && s.tube(1).clip === 0, "the empty one in his hand in the same tick", s.tube(1).model);
    s.run(1.2); ok(!s.tube(1) && s.pw(1).weapons.filter((q) => q.n === main).length === 1, "then his rifle"); D.P(3).cls = "support"; s.put(3, -520, 200); s.pw(3).eye = { pitch: -40, yaw: 0, roll: 0 }; W.laGive(D.P(3), s.pw(3), "aa", "class", 2); ok(D.P(3).held.bare && /msl_\w_hand_loaded/.test(s.tube(3).model), "the anti-air tube too", s.tube(3).model);
    W.laDrop(D.P(3), s.pw(3), "key"); s.run(0.5); W.laGive(D.P(3), s.pw(3), "at", "class", 2); s.run(0.7); s.shot(3); ok(/_empty/.test(s.tube(3).model), "two rockets: empty after the first"); s.run(5.2); ok(/_loaded/.test(s.tube(3).model) && s.pw(3).weapons.filter((q) => W.laClass[q.n]).length === 1, "loaded again after 5 s, one tube"); return s;
  },
  async old() {
    const s = await stand({ old: true }), D = s.D, W = s.w; s.put(1, -560, 200); s.pw(1).eye = { pitch: 2, yaw: 0, roll: 0 }; W.laGive(D.P(1), s.pw(1), "at", "rack", 1); s.run(0.7); s.shot(1); s.run(1.5); ok(s.st("rockets") === 1 && s.sum(/^cf_fx_muzzle_\d\.Start/) === 1 && s.sum(/^cf_fx_boom_\d+\.Start$/) === 1, "a map without our effects plays the old ones", Object.entries(s.fires).filter(([k]) => /boom|muzzle|launch/.test(k))); return s;
  },
  async bursts() {
    const s = await stand(), D = s.D, W = s.w, up = (e) => W.angleBasis(e.ang).u; const V = W.v3;
    for (const [kind, n, pool, snd] of [["rocket", V(0, 0, 1), "bl_ground", "rkhit"], ["rocket", V(1, 0, 0), "bl_wall", "rkhit"], ["rocket", V(-0.6, 0.8, 0), "bl_wall", "rkhit"], ["rocket", V(0, 0, -1), "bl_wall", "rkhit"], ["armour", V(0, -1, 0), "bl_armour", "rkarmour"], ["shell", V(0.1, 0, 0.995), "bl_shell", "shellhit"], ["mine", null, "bl_mine", "minehit"], ["big", V(0, 0, 1), "bl_big", "bighit"]]) {
      const a = s.sum(new RegExp("^cf_fx_" + pool + "_\\d\\.Start$")), b = s.sum(new RegExp("^cf_snd3d_" + snd + "_\\d\\.StartSound$")); W.boomAt(kind, V(100, 200, 50), n); s.run(0.1); const k = (a % D.CONFIG.BOOM.FXPOOL[pool]) + 1, e = s.world.get("cf_fx_" + pool + "_" + k), u = up(e), want = n && n.z < 0.6 ? n : V(0, 0, 1);
      ok(s.sum(new RegExp("^cf_fx_" + pool + "_\\d\\.Start$")) === a + 1 && s.sum(new RegExp("^cf_snd3d_" + snd + "_\\d\\.StartSound$")) === b + 1, kind + ": its own effect and sound"); ok(near(u.x, want.x, 0.01) && near(u.y, want.y, 0.01) && near(u.z, want.z, 0.01), kind + ": looks out of the surface", [n, u]);
    }
    const a = s.sum(/^cf_snd3d_(boom|rkhit|shellhit)_\d\.StartSound$/); W.boomAt("crumble", V(0, 0, 0), null, V(0, 1, 0)); s.run(0.1); ok(s.n("cf_fx_bl_crumble_1.Start") === 1 && near(s.world.get("cf_fx_bl_crumble_1").ang.yaw, 90, 0.1) && s.sum(/^cf_snd3d_(boom|rkhit|shellhit)_\d\.StartSound$/) === a && s.sum(/^cf_snd3d_crumble_\d\.StartSound$/) === 1, "a rammed wall crumbles: stone, no bang"); return s;
  },
  async time() {
    const s = await stand(), D = s.D, W = s.w; let worst = 0; for (const d of [200, 440, 700, 1000, 1400, 2500, 4000]) { const p = W.pjFire({ kind: "rocket", pos: W.v3(0, 0, 2500), dir: W.v3(1, 0, 0), by: 1, team: CT }), t0 = s.time; p.until = 1e9; p.K = { ...p.K, veh: false, air: false }; s.run(3, () => p.pos.x >= d || !D.PJ.list.includes(p)); if (p.pos.x < d) continue; worst = Math.max(worst, Math.abs(s.time - t0 - W.laTime(d))); p.burst = true; s.run(0.1); } ok(worst < 0.035, "the bots' sum for the time of flight is right", worst); ok(near(W.laTime(1400), 1400 / 2200, 0.06), "to 1,400 u it takes as long as before", W.laTime(1400)); return s;
  },
};
for (const k of Object.keys(S)) { if (want.length && !want.includes(k)) continue; cur = k; const n = checks, t = Date.now(); let s; try { s = await S[k](); const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 5)); } catch (e) { ok(false, "threw " + (e && e.stack)); } console.log(k + ": " + (checks - n) + " checks, " + ((Date.now() - t) / 1000).toFixed(1) + " s"); }
console.log(failed.length ? failed.length + " of " + checks + " FAILED" : "all " + checks + " green (simulated)"); process.exit(failed.length ? 1 : 0);
