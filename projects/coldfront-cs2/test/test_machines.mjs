// Tests of what our own models ask of the script (LAYOUT.models as tools/export_layout.py --own writes it): body groups, skins, hit boxes, the gunner's place, wreck pieces,
// twin barrels and sight of the AA guns, tubes that change with the flag, the gunner's uniform. And that a map with stock models gets none of it.
//   node test/test_machines.mjs [real=<layout.json>]      real = also check that layout: made by export_layout.py --own gunships,aa,launchers
// Simulated: nothing here was seen in CS2. AI-generated (Claude) for skink52.
import fs from "node:fs"; import path from "node:path";
import { fileURLToPath } from "node:url";
import { makeSim, KEY, ROOT } from "./engine.mjs";
import { synth, ownModels, ownCache } from "./layout_synth.mjs";
const arg = (process.argv.find((a) => a.startsWith("real=")) || "").slice(5), T = 2, CT = 3;
let n = 0, bad = 0; const ok = (v, t, x) => { n++; if (!v) { bad++; console.log("  FAIL " + t + (x === undefined ? "" : " (" + JSON.stringify(x) + ")")); } };
const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z), near = (a, b, e) => Math.abs(a - b) <= (e || 0.01);
const SKINS = ["cf_west_gunner", "cf_east_gunner", "cf_west_rifle_1", "cf_east_rifle_1", "cf_west_crew", "cf_east_crew"].map((s) => "models/player/gmod/" + s + "/" + s + ".vmdl");
const read = (f) => fs.readFileSync(path.join(ROOT, "src", f), "utf8");
const TAIL = "\nglobalThis.__m = { get GS() { return GS; }, gsPose, gsPoseOf, gsHit, gsDamage, gsDropFlares, gsCall, gsSeatEye, gsModel, get racks() { return laRacks; }, get picks() { return laPicks; }, laGive, laDrop, laLaunch, laDress, local, dirOf, ent, vehEnter, mountTake, mountStand, tracers };";
async function sim(own, men) {
  const S = synth(), L = JSON.parse(JSON.stringify(S.L)); if (own) ownModels(L);
  const s = await makeSim({ still: true, seed: 5, layout: L, boxes: S.boxes, ground: S.ground, cache: own ? ownCache.concat(SKINS) : [], fake: { "45_launcher.js": read("45_launcher.js") + TAIL },
    config: (C) => { C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.ROUND = 2700; C.AFK.TIME = 9999; C.SAFE.INTRUDER = 9999; C.GUNSHIP.RULES.FIRST = 0; C.GUNSHIP.RULES.GAP = 0; C.LAB.ZOOM = "none"; } });
  s.X = globalThis.__m; s.start(); s.fill(men || 8); s.run(6); return s;
}
const all = (s, word) => [...s.world.values()].filter((e) => e.last && e.last.input === word), last = (s, name, input) => { const e = s.world.get(name); return e && e.last && (!input || e.last.input === input) ? e.last.value : undefined; };
const end = (s, t) => { const f = s.done(); ok(!f.length, t + ": no engine failures", f.slice(0, 4)); };
async function gunship(team) {
  const s = await sim(true), X = s.X, D = s.D, k = team === T ? "e" : "w", W = (q) => s.world.get("cf_gunship_" + k + "_" + q), M = X.gsModel(team), G = D.CONFIG.GUNSHIP, log = [], L = s.L;
  for (const q of ["body", "prop1", "prop2", "prop3", "prop4", "station"]) { const e = W(q), f = e.FireInput; e.FireInput = function (o) { log.push([q, o.input, o.value]); return f.call(this, o); }; }
  const got = (q, i, v) => log.some((x) => x[0] === q && x[1] === i && (v === undefined || x[2] === v)), slot = team === T ? 0 : 1;
  const call = () => { ok(X.gsCall(team, D.P(slot)) === "", k + ": called"); X.GS.want = -1; s.run(40, () => X.GS && X.GS.st === "station"); return X.GS; };
  let S = call(); ok([1, 2, 3, 4].every((i) => got("prop" + i, "SetBodyGroup", "state,1")) && got("body", "SetBodyGroup", "wing_l,0") && got("body", "Skin", 0), k + ": discs, whole wing, clean skin", log); ok(!got("station", "TurnOn"), k + ": nobody aboard, no gunner's place");
  ok(X.vehEnter(D.P(slot), s.ctls[slot].pawn, S.v, 0), k + ": aboard"); s.run(1); ok(got("station", "TurnOn"), k + ": his place is drawn"); ok(s.ctls[slot].pawn.model.endsWith(team === T ? "cf_east_gunner.vmdl" : "cf_west_gunner.vmdl"), k + ": the gunner's uniform", s.ctls[slot].pawn.model);
  ok(dist(X.gsSeatEye(S.v), X.local(S.v.pose.pos, S.v.pose.B, M.eye)) < 1, k + ": the eye is where his place has it");
  X.gsDropFlares(S); s.run(0.05); const P = X.gsPose(s.time), f1 = s.world.get("cf_gunship_flare_1"); ok(dist(f1.pos, X.local(P.pos, P.B, M.flares[0])) < 60, k + ": flares out of the dispensers", dist(f1.pos, X.local(P.pos, P.B, M.flares[0])));
  // the boxes are the model's own: a shot at its nose or tail end meets it, one just beyond does not
  const B = M.hit[0], shot = (x, y, z) => { const q = X.gsPose(s.time), at = X.local(q.pos, q.B, [x, y, z]), up = X.local(q.pos, q.B, [x, y, z + 900]), dn = X.local(q.pos, q.B, [x, y, z - 900]); return X.gsHit(dn, up, s.time, s.time) || null; };
  ok(shot(B.c[0] + B.h[0] + 15, 0, 0) && shot(B.c[0] - B.h[0] - 15, 0, 0), k + ": nose and tail end count"); ok(!shot(B.c[0] + B.h[0] + 25, 0, 0) && !shot(B.c[0] - B.h[0] - 25, 0, 0), k + ": beyond them nothing");
  ok(M.hit.every((q) => Math.hypot(Math.abs(q.c[0]) + q.h[0] + G.HIT.PAD, Math.abs(q.c[1]) + q.h[1] + G.HIT.PAD, Math.abs(q.c[2]) + q.h[2] + G.HIT.PAD) < G.HIT.R), k + ": the first look (HIT.R) misses no box");
  X.gsDamage(S.v.hpMax * 0.55, team === T ? 1 : 0, "aa"); s.run(0.1); const sm = s.world.get("cf_gunship_smoke"); ok(got("body", "Skin", 1) && dist(sm.pos, X.local(S.v.pose.pos, S.v.pose.B, M.smoke)) < 80, k + ": first damage skin, smoke at the engine");
  X.gsDamage(S.v.hpMax * 0.25, team === T ? 1 : 0, "aa"); s.run(0.1); ok(got("body", "Skin", 2), k + ": second damage skin"); log.length = 0; X.gsDamage(9999, team === T ? 1 : 0, "aa"); s.run(0.1);
  ok(got("body", "SetBodyGroup", "wing_l,1") && got("prop1", "SetBodyGroup", "state,0") && got("prop2", "SetBodyGroup", "state,0") && got("prop3", "SetBodyGroup", "state,1"), k + ": the wing goes, the left engines stand still", log); ok(got("station", "TurnOff"), k + ": his place goes with him");
  const C = S.crash; s.run(20, () => C.done); s.run(0.2); const i = L.crash.findIndex((c) => Math.hypot(c[0] - C.p1.x, c[1] - C.p1.y) < 1), yaw = Math.atan2(C.p1.y - C.p0.y, C.p1.x - C.p0.x) * 180 / Math.PI, row = L.wrecks[i] && L.wrecks[i][((Math.round(yaw / 45) % 8) + 8) % 8];
  if (row) ["tail", "wing", "engine"].forEach((q, j) => { const e = W("wreck_" + q); if (!row[j]) ok(e.pos.z < -500, k + ": no room for the " + q + ": it stays away"); else ok(Math.hypot(e.pos.x - row[j][0], e.pos.y - row[j][1]) < 1 && near(e.ang.yaw, row[j][4]) && near(e.ang.pitch, row[j][3]) && e.scale === row[j][6], k + ": the " + q + " lies where the layout says", [e.pos, e.ang, e.scale, row[j]]); });
  else ok(W("wreck_tail").pos.z > -500, k + ": a crash place without a table takes the config's offsets");
  s.run(12); log.length = 0; D.game.over = false; S = call(); ok(got("body", "SetBodyGroup", "wing_l,0") && got("body", "Skin", 0) && got("prop1", "SetBodyGroup", "state,1"), k + ": whole again for the next flight", log); end(s, "gunship " + k);
}
async function guns() {
  // from every side, by the key as a player does it: a test that only calls mountTake would not notice a gun nobody can get on
  for (const team of [T, CT]) { const s = await sim(true), D = s.D, m = D.mounts[team === T ? 0 : 1], slot = team === T ? 0 : 1; s.run(1); let n = 0; const no = [];
    for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4, x = m.pos.x + 80 * Math.cos(a), y = m.pos.y + 80 * Math.sin(a); s.put(slot, x, y); D.P(slot).safe.until = -1; s.ctls[slot].pawn.eye = { pitch: 5, yaw: k * 45 - 180, roll: 0 }; s.run(0.4); s.key(slot, KEY.USE, 0.06); s.run(0.3);
      if (D.P(slot).seat && D.P(slot).seat.mount === m) { n++; s.key(slot, KEY.USE, 0.06); s.run(0.6); } else no.push(k * 45); if (D.P(slot).seat) { s.key(slot, KEY.JUMP, 0.06); s.run(0.6); } }
    ok(n === 8, "gun " + m.id + ": a man gets on from all eight sides", no); end(s, "gun " + m.id); }
  const s = await sim(true), D = s.D, X = s.X, A = D.CONFIG.AA, m = D.mounts[0]; s.run(1); s.put(1, 0, 640); D.P(1).safe.until = -1; ok(X.mountTake(D.P(1), s.ctls[1].pawn, m), "on the gun"); s.run(0.3);
  ok(near(m.pivot.z - m.pos.z, 60) && m.muzzle === 88 && near(m.stand, 68), "trunnion, muzzle and seat of the model", [m.pivot, m.muzzle, m.stand]); const f = s.ctls[1].pawn.cam.follow; ok(f.cameraOffset.x === -30 && f.cameraOffset.z === 24, "the camera at the model's sight", f.cameraOffset);
  const mz = []; for (let i = 1; i <= s.L.pools.muzzle; i++) { const e = s.world.get("cf_fx_muzzle_" + i), t = e.Teleport; e.Teleport = function (o) { if (o.position) mz.push([o.position, m.yaw, m.pitch]); return t.call(this, o); }; }
  s.key(1, KEY.ATTACK, 2); s.run(2); const side = mz.map(([q, yaw]) => { const a = yaw * Math.PI / 180; return -(q.x - m.pivot.x) * Math.sin(a) + (q.y - m.pivot.y) * Math.cos(a); }); ok(side.length > 6 && side.some((v) => v > 4) && side.some((v) => v < -4) && side.every((v) => near(Math.abs(v), 5.2, 0.6)), "flashes from both barrels in turn", side.slice(0, 6)); end(s, "guns");
}
async function tubes() {
  const s = await sim(true), D = s.D, X = s.X, L = s.L, model = (q) => s.world.get(q).model, r = X.racks.find((q) => q.id === "rw3"), K = L.models.tubes; ok(!!r && r.flag === "a", "a rack at a flag"); const f = D.flags.find((q) => q.id === "a");
  for (const [team, k] of [[T, "e"], [CT, "w"], [T, "e"]]) {
    f.owner = team; s.run(0.6); const e = s.world.get("cf_rack_rw3_t1"), sl = K["at" + k].slots[0], y = (L.racks.find((q) => q.id === "rw3").yaw || 0) * Math.PI / 180; ok(model("cf_rack_rw3_t1") === K["at" + k].rack && model("cf_rack_rw3_t3") === K["at" + k].rack, "flag of " + k + ": its tubes on the rack", model("cf_rack_rw3_t1"));
    ok(near(e.pos.x, r.pos.x + sl[0] * Math.cos(y) - sl[1] * Math.sin(y), 0.1) && near(e.pos.z, r.pos.z + sl[2], 0.1) && near(e.ang.pitch, sl[3]) && near(Math.abs(e.ang.roll), 180), "in the rack's slots", [e.pos, e.ang]);
  }
  const looks = s.looks; s.run(3); ok(s.looks === looks, "no model is set twice", s.looks - looks);
  s.put(0, r.pos.x + 60, r.pos.y); D.P(0).safe.until = -1; s.run(0.3); ok(X.laGive(D.P(0), s.ctls[0].pawn, "at", "rack", 1, r.look) && D.P(0).held.make === "e", "he gets what the rack shows", D.P(0).held && D.P(0).held.make); s.put(0, 0, 200); s.run(0.3); X.laDrop(D.P(0), s.ctls[0].pawn, "key"); s.run(0.2);
  const p = X.picks[0], e = p && s.world.get("cf_pickup_" + p.n); ok(p && e.model === K.ate.ground && e.ang.roll === 90 && e.pos.z > -500, "the dropped tube looks like itself and lies on its side", e && [e.model, e.ang]);
  for (const k of ["w", "e"]) { X.laLaunch(D.P(0), s.ctls[0].pawn, "at", "rack", { x: 0, y: 200, z: 300 }, { x: 0, y: 0, z: 1 }, k); const q = D.PJ.list[D.PJ.list.length - 1]; ok(q && q.ent && q.ent.model === K["at" + k].round, "rocket of " + k, q && q.ent && q.ent.model); } end(s, "tubes");
}
async function stock() {
  const s = await sim(false), X = s.X, D = s.D; ok(X.gsCall(CT, D.P(1)) === "", "called"); X.GS.want = -1; s.run(40, () => X.GS && X.GS.st === "station"); ok(X.vehEnter(D.P(1), s.ctls[1].pawn, X.GS.v, 0), "aboard"); s.run(0.5); X.gsDamage(9999, 0, "aa"); s.run(9); D.flags[0].owner = T; s.run(1);
  ok(!Object.keys(s.fires).some((k) => /SetBodyGroup|TurnO|_body\.Skin/.test(k)) && !s.looks, "stock models: no body group, no skin, no other model", [Object.keys(s.fires).filter((k) => /SetBodyGroup|TurnO/.test(k)), s.looks]); ok(s.world.get("cf_gunship_w_wreck_tail").pos.z > -500, "the wreck lies by the config's offsets"); end(s, "stock");
}
function real(file) {
  const L = JSON.parse(fs.readFileSync(file, "utf8")), M = L.models, P = JSON.parse(fs.readFileSync(path.join(ROOT, "models", "gunships", "parts.json"), "utf8"));
  for (const s of ["w", "e"]) { const G = M["gunship_" + s], q = P["cf_gunship_" + s]; ok(G.eye.join() === q.points.gunner_eye.join() && G.guns.length === 3 && G.guns.every((g) => g[1] > 60), s + ": eye and muzzles"); ok(G.hit && G.hit.length === 4, s + ": hit boxes from the hulls"); ok(M["aa_" + s].trunnion[2] === 60, s + ": trunnion"); }
  ok(M.gunship_w.hit.every((b, i) => b.h.join() === M.gunship_e.hit[i].h.join()), "both sides' boxes are equally large"); ok(L.aa.every((a) => a.kind === (a.at[0] < 0 ? "rh202" : "zu23")), "the west's gun stands in the west");
  ok(L.wrecks.length === L.crash.length && L.wrecks.every((w) => w.length === 8 && w.every((r) => r.length === 3)), "wreck table for every crash place"); const none = L.wrecks.flat(2).filter((q) => !q).length; ok(none < 24, "wreck pieces without a place", none);
}
await gunship(CT); await gunship(T); await guns(); await tubes(); await stock(); if (arg) real(arg);
console.log(bad ? bad + " of " + n + " FAILED" : "all " + n + " checks passed (simulated)"); process.exit(bad ? 1 : 0);
