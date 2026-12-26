// SUPPORT's blowtorch and repair by hand (src/47_engineer.js, CONFIG.TORCH, CONFIG.REPAIR) with the real tank code on the synthetic street grid.
//   node test/test_torch.mjs [<scenario>...] [echo]            node --jitless test/test_torch.mjs cost
// First rule of all (skink52): a knife is the player's own and is never touched. Every scenario with men watches theirs. AI-generated (Claude) for skink52. "Simulated", never "works in game".
import fs from "node:fs";
import path from "node:path";
import { makeSim, ledger, KEY, ROOT } from "./engine.mjs";
import { synth } from "./layout_synth.mjs";
const argv = process.argv.slice(2), echo = argv.includes("echo"), want = argv.filter((a) => a !== "echo"), T = 2, CT = 3, TORCH = "weapon_taser";
let checks = 0, cur = ""; const failed = [];
const ok = (c, name, more) => { checks++; if (!c) { const t = cur + ": " + name + (more !== undefined ? " (" + JSON.stringify(more) + ")" : ""); failed.push(t); console.log("  FAIL " + t); } return !!c; };
const near = (a, b, d) => Math.abs(a - b) <= d, src = (f) => fs.readFileSync(path.join(ROOT, "src", f), "utf8");
const TANK = src("33_tank.js") + "\nglobalThis.__tt = { tkAll, taApply, tkPose, tkDisable, tkHurtBy, tkLimp, grHeight, v3 };";
const ENG = src("47_engineer.js") + "\nglobalThis.__to = { toFires, shed: (n) => { SHED = n; }, change: (p, c) => changeClass(p, c), tube: (p, w) => laGive(p, w, \"at\", \"rack\", 1), untube: (p) => laDrop(p, pawnOf(p.slot), \"key\") };";
const quick = (C) => {
  C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.END = 2; C.PHASE.ROUND = 9999; C.AFK.TIME = 9999; C.TANK.RULE.FIRST = 1; C.TANK.RULE.SECOND = 2; C.TANK.RULE.IDLE = 9999; C.SMALL.TANK = {}; C.SMALL.GUN = {};
  C.SAFE.INTRUDER = 9999; C.TANK.PAD.SAFE_S = 0; C.TANK.HOG.BASE = C.TANK.HOG.IDLE = 9999; C.LAUNCHER.BOT.ON = false; C.DIRECTOR.LEASH_IDLE = 9999;
};
// slots: even = East, odd = West. The tank under test is West's first one, on the street, its nose along +x, so its rear is at x -150
async function stand(n, o = {}) {
  const s = await makeSim({ still: true, seed: 3, echo, plugin: null, ...(o.sim || {}), fake: { "33_tank.js": TANK, "47_engineer.js": ENG }, config: (C) => { quick(C); Object.assign(C.TORCH, o.torch || {}); if (o.config) o.config(C); } });
  const k = s.k = { ...globalThis.__tt, ...globalThis.__to }; s.start(); s.fill(n, o.humans === undefined ? n : o.humans); s.run(7);
  s.bare = () => { for (const p of s.D.players.values()) p.safe.until = -1; };
  s.pw = (i) => s.ctls[i].pawn; s.P = (i) => s.D.P(i); s.st = (q) => s.D.stats[q] || 0; s.tank = (id) => k.tkAll.find((v) => v.id === id);
  s.tp = (v, x, y, yaw = 0) => { v.pose.pos = k.v3(x, y, k.grHeight(x, y)); k.taApply.reset(v, { x, y, z: v.pose.pos.z, yaw }); k.tkPose(v, 1); v.boxAt = -1; };
  s.fresh = (v, hp) => { s.tp(v, 0, 0, 0); v.hp = hp; v.hitAt = -99; v.data.stopTill = v.data.limpTill = 0; v.vel = k.v3(0, 0, 0); s.run(0.05); };
  s.away = () => { for (const c of s.ctls) if (c && !c.gone && c.pawn.hp > 0 && !s.P(c.slot).seat) s.put(c.slot, (c.slot % 2 ? -1 : 1) * 2700, -500 + (c.slot >> 1) * 40); s.run(0.1); };
  s.rear = (i, v, off = 0) => { s.put(i, v.pose.pos.x - 185, v.pose.pos.y + off); s.pw(i).eye = { pitch: 10, yaw: 0, roll: 0 }; s.run(0.3); };
  s.hold = (i, secs) => s.key(i, KEY.USE, secs); s.go = (i) => { s.key(i, 0, 0); s.run(0.05); };
  s.has = (i) => s.pw(i).weapons.map((w) => w.n.slice(7)); s.act = (i) => (s.pw(i).active ? s.pw(i).active.n.slice(7) : ""); s.torch = (i) => s.pw(i).weapons.find((w) => w.n === TORCH);
  s.bar = (i) => (s.shows(i, "cf_hold") ? s.text(i, "cf_hold_text") : "");
  s.on = () => [...s.running].map((x) => x.name).filter((q) => /torch/.test(q)); s.hiss = (id) => { const e = s.world.get("cf_torch_" + id + "_snd"); return !!e && !!e.last && e.last.input === "StartSound"; };
  // his own knife counts every touch of the script. quiet = true while nothing may give or take one (an issue, a seat and a death do, as for every man)
  s.knives = [];
  s.watch = (i) => {
    const w = s.pw(i), k0 = w.weapons.find((q) => /knife/.test(q.n)); if (!k0) return;
    const r = { i, w, k: k0, n: 0 }; for (const m of ["SetClipAmmo", "SetReserveAmmo", "Remove"]) { const f = k0[m].bind(k0); k0[m] = (...a) => { r.n++; return f(...a); }; }
    if (!w.watched) {
      w.watched = true; const d = w.DestroyWeapon.bind(w), g = w.GiveNamedItem.bind(w), a = w.DestroyWeapons.bind(w), bad = () => { if (w.quiet) w.badKnife = (w.badKnife || 0) + 1; };
      w.DestroyWeapon = (q) => { if (q && /knife/.test(q.n)) w.badKnife = (w.badKnife || 0) + 1; return d(q); }; w.GiveNamedItem = (q, x) => { if (/knife/.test(q)) bad(); return g(q, x); }; w.DestroyWeapons = () => { bad(); return a(); };
    }
    w.quiet = true; s.knives.push(r);
  };
  s.mine = (i) => { const r = s.knives.filter((q) => q.i === i).pop(); return !!r && s.pw(i).weapons.includes(r.k) && r.n === 0 && !s.pw(i).badKnife; };
  // a class with the things it is issued
  s.cls = (i, c) => {
    const p = s.P(i), w = s.pw(i); p.cls = c; p.clsNext = ""; p.kit = c === "support" ? "mg" : c === "sniper" ? "scout" : "rifle"; w.weapons = []; w.active = null; w.quiet = false;
    const m = s.D.CONFIG.KITS[p.kit].weapon[p.team]; for (const q of ["weapon_knife", s.D.CONFIG.PISTOL[p.team], m]) w.GiveNamedItem(q, q === m); s.watch(i);
  };
  s.loud = (i) => { s.pw(i).quiet = false; };
  s.bare(); s.away(); return s;
}
const end = (s) => {
  for (const r of s.knives) ok(r.n === 0 && !r.w.badKnife, "his knife was never touched", [r.i, r.n, r.w.badKnife]);
  const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 5)); ok(!s.D.stats.errors, "no script errors", s.logs.filter((t) => /rror/.test(t)).slice(0, 3));
};

const S = {
  // the whole course: words, his hands, the pause after a hit, flame, sparks, speed, one event, his gun back
  async hands() {
    const s = await stand(8), v = s.tank("w1"), D = s.D; s.cls(1, "support"); s.fresh(v, 1000); D.vehEnter(s.P(3), s.pw(3), v, 0); s.run(0.3); s.k.tkHurtBy(v, "shell", "front", 0); s.rear(1, v);
    ok(s.P(1).ptText === "(HOLD)  REPAIR" && !s.torch(1), "the word at the rear, no torch in his things", [s.P(1).ptText, s.has(1)]);
    s.hold(1, 6); s.run(5); ok(v.hp === 660 && s.bar(1) === "UNDER FIRE" && s.act(1) === "m249" && !s.torch(1) && !s.on().length, "5 s after the hit: the bar, his gun still in his hands, nothing repaired", [v.hp, s.bar(1), s.has(1), s.on()]);
    s.run(1.8); ok(s.act(1) === "m249" && !s.torch(1) && s.mine(1) && s.has(1).length === 3, "let go: his gun is back, the torch is gone", s.has(1)); ok(!s.bar(1), "no bar");
    s.run(3.3); s.hold(1, 4.2); s.run(0.8); ok(s.pw(1).active.clip === 1 && !s.on().length, "the flame waits until the torch is up", s.pw(1).active.clip);
    s.run(0.5); const f = s.world.get("cf_fx_torch_1"); ok(s.pw(1).active.clip === 0 && s.on().join() === "cf_fx_torch_1" && s.hiss(1), "after the pause: flame, sparks and hiss", [s.pw(1).active.clip, s.on()]); ok(s.bar(1) === "REPAIR", "the word", s.bar(1));
    ok(near(f.pos.x, -151.5, 3) && Math.abs(f.pos.y) < 74 && near(Math.abs(f.ang.yaw), 180, 1), "the sparks sit on the rear plate and fly away from it", [f.pos, f.ang]);
    s.pw(1).active.clip = 1; s.run(0.3); ok(s.pw(1).active.clip === 0, "CS2 filled the clip by itself: put back within 16 ticks", s.pw(1).active.clip);
    const y0 = f.pos.y, pl = f.plays; s.pw(1).eye = { pitch: 10, yaw: 30, roll: 0 }; s.run(0.2); ok(f.pos.y > y0 + 10 && s.on().length === 1 && f.plays === pl, "he looks along the plate: the sparks follow without a new start", [y0, f.pos.y, pl, f.plays]);
    s.run(2.5); ok(v.hp >= 995, "340 HP in under 4 s", v.hp); s.run(1); ok(!s.on().length && !s.hiss(1), "all effects off", s.on()); ok(s.st("repairs") === 1 && s.st("torches") === 1, "one event", [s.st("repairs"), s.st("torches")]);
    ok(s.fires["cf_snd3d_weld_1.StartSound"] >= 1, "it crackles", s.fires["cf_snd3d_weld_1.StartSound"]);
    s.go(1); s.fresh(v, 300); s.pw(1).SwitchToWeapon(s.pw(1).weapons[0]); s.rear(1, v); s.hold(1, 1.5); s.run(1.2); ok(s.act(1) === "taser", "up again"); s.run(1.2); ok(s.act(1) === "knife" && s.mine(1), "he had his knife in his hands: he has the same one again", s.act(1));
    s.hold(1, 3); s.run(1); s.pw(1).SwitchToWeapon(s.pw(1).weapons[2]); const h = v.hp; s.run(1); ok(s.act(1) === "m249" && near(v.hp - h, 150, 22), "he takes his gun while he works: left alone, and the speed is his class's", [s.act(1), v.hp - h]); ok(!!s.torch(1) && s.torch(1).clip === 1, "no flame on his belt", s.torch(1) && s.torch(1).clip);
    s.pw(1).SwitchToWeapon(s.torch(1)); s.run(0.1); ok(s.torch(1).clip === 0, "it burns again in his hands", s.torch(1).clip); s.pw(1).SwitchToWeapon(s.pw(1).weapons[2]);
    s.run(1.9); ok(!s.torch(1) && s.act(1) === "m249", "and the torch goes all the same", s.has(1)); end(s);
  },
  // a short press gets in, as before: no torch flashes up
  async tap() {
    const s = await stand(4), v = s.tank("w1"); s.cls(1, "support"); s.fresh(v, 300); s.rear(1, v); s.hold(1, 0.1); let seen = 0; s.loud(1); for (let i = 0; i < 40; i++) { s.run(1 / 64); if (s.torch(1)) seen++; } ok(!!s.P(1).seat && !seen, "a short E gets in", [!!s.P(1).seat, seen]); s.knives.length = 0; end(s);
  },
  // everybody repairs by hand, nobody but SUPPORT ever keeps the torch
  async others() {
    const s = await stand(8), v = s.tank("w1"); s.cls(1, "rifleman"); s.cls(3, "sniper"); s.cls(5, "support");
    for (const i of [1, 3]) {
      s.away(); s.fresh(v, 300); s.rear(i, v); ok(s.P(i).ptText === "(HOLD)  REPAIR", "the word", s.P(i).ptText); s.hold(i, 5); s.run(1); const a = v.hp; let seen = 0;
      for (let q = 0; q < 64; q++) { s.run(1 / 64); if (s.torch(i)) seen++; } ok(near(v.hp - a, 50, 8) && !seen && !s.on().length && s.act(i) !== "taser", "by hand 5 % a second, no torch, no sparks", [v.hp - a, seen, s.on()]); s.go(i);
    }
    v.hp = 900; s.k.tkHurtBy(v, "rack", "front", 0); const h = v.hp; s.hold(3, 9); s.run(8.8); ok(v.hp === h && h === 700 && s.bar(3) === "UNDER FIRE", "nothing by hand after a hit either", [v.hp, s.bar(3)]); s.run(1.5);
    s.pw(1).GiveNamedItem(TORCH, true); s.run(1.1); ok(!s.torch(1) && s.act(1) === "mp5sd" && s.mine(1), "a rifleman who got one from somewhere: gone within a second, his gun in his hands", s.has(1));
    s.pw(5).GiveNamedItem(TORCH, false); const own = s.torch(5); s.run(2); ok(s.torch(5) === own, "SUPPORT keeps one that a server gave him");
    s.away(); s.fresh(v, 300); s.rear(5, v); s.hold(5, 1.5); s.run(1.2); ok(s.pw(5).active === own && own.clip === 0, "and works with it", [s.act(5), own.clip]); s.run(1.5); ok(s.torch(5) === own && own.clip === 1 && s.act(5) === "m249", "it stays his, flame out", [s.has(5), own.clip]); end(s);
  },
  async drop() {
    const s = await stand(4), v = s.tank("w1"); s.cls(1, "support"); s.cls(3, "rifleman"); s.fresh(v, 200); s.rear(1, v); s.hold(1, 4); s.run(1.2); let gone = 0;
    const lay = (i, w) => { const p = s.pw(i); p.weapons = p.weapons.filter((q) => q !== w); if (p.active === w) p.active = p.weapons[2]; w.Remove = () => { gone++; }; s.hooks.OnWeaponDrop({ weapon: w, dropper: p }); };
    lay(1, s.torch(1)); s.run(0.5); ok(gone === 1 && !s.torch(1), "G: gone from the world, not given again in the same hold", [gone, s.has(1)]); const h = v.hp; s.run(1); ok(near(v.hp - h, 150, 22), "he works on", v.hp - h);
    s.run(2.2); s.hold(1, 1.5); s.run(1); ok(!!s.torch(1), "at the next hold he has one", s.has(1)); s.run(1.5);
    s.pw(3).GiveNamedItem(TORCH, true); lay(3, s.torch(3)); ok(gone === 2, "whoever drops one: it never lies about", gone); s.pw(3).GiveNamedItem("weapon_ak47", false); lay(3, s.pw(3).weapons.find((q) => q.n === "weapon_ak47")); ok(gone === 2, "anything else that is dropped is left alone", gone); end(s);
  },
  // straight from work into a seat, a mounted gun, a tube
  async seats() {
    const s = await stand(8), v = s.tank("w1"), D = s.D, work = () => { s.away(); s.cls(1, "support"); s.fresh(v, 300); s.rear(1, v); s.hold(1, 1.2); s.run(1.1); ok(!!s.torch(1), "at work", s.has(1)); s.go(1); }, same = "hkp2000,knife,m249";
    for (const seat of [0, 1]) {
      work(); s.loud(1); ok(D.vehEnter(s.P(1), s.pw(1), v, seat), "into seat " + seat); s.run(0.3); ok(!s.torch(1) && !s.P(1).torch && !s.on().length && !s.hiss(1), "no torch, no sparks in the seat", [s.has(1), s.on()]);
      s.run(1); D.vehLeave(s.P(1), s.pw(1), "key"); s.run(1.5); ok(!s.P(1).seat && s.has(1).sort().join() === same, "out again: exactly what he had", s.has(1));
    }
    const m = D.mounts[0]; if (ok(!!m, "there is a mounted gun")) { work(); s.loud(1); D.mountTake(s.P(1), s.pw(1), m); s.run(0.3); ok(!!s.P(1).seat && !s.torch(1) && !s.P(1).torch, "a mounted gun: the same", s.has(1)); s.run(0.5); s.key(1, KEY.USE, 0.05); s.run(1); ok(!s.P(1).seat && s.has(1).sort().join() === same, "and out", s.has(1)); }
    work(); ok(s.k.tube(s.P(1), s.pw(1)), "he takes a tube right after work"); s.run(1); ok(s.act(1) === "ump45" && !s.torch(1) && s.mine(1), "the tube is in his hands, the torch is gone", s.has(1));
    s.rear(1, v); ok(!/REPAIR/.test(s.P(1).ptText), "no repair with a tube", s.P(1).ptText); s.key(1, KEY.ATTACK2, 0.1); s.run(0.3); ok(!s.torch(1) && s.act(1) === "ump45", "and no torch", s.has(1));
    s.k.untube(s.P(1)); s.run(0.6); ok(s.has(1).sort().join() === same && s.mine(1), "put away: his gun, once", s.has(1)); s.run(21); s.rear(1, v); s.hold(1, 1.5); s.run(1.2); ok(s.act(1) === "taser", "now he can work", s.act(1)); s.run(1.5); ok(s.act(1) === "m249", "and has his gun again", s.act(1)); end(s);
  },
  async death() {
    const s = await stand(8), v = s.tank("w1"); s.cls(1, "support"); s.fresh(v, 200); s.rear(1, v); s.hold(1, 9); s.run(1.5); const dead = s.pw(1); ok(!!s.torch(1) && s.on().length === 1, "at work"); s.loud(1); s.D.scriptKill(dead, undefined, "rifle"); s.run(0.5);
    ok(!s.on().length && !s.hiss(1) && !dead.weapons.some((q) => q.n === TORCH), "he dies: torch, sparks and hiss are gone, nothing is left on the ground", [s.on(), dead.weapons.map((q) => q.n)]); ok(s.P(1).torch === null, "nothing kept");
    s.key(1, 0, 0); s.run(12); ok(s.pw(1).hp > 0 && !s.torch(1), "his next life has none", s.has(1)); end(s);
  },
  // class, side, leaving, round, script reload in the middle of the work
  async changes() {
    const s = await stand(10), D = s.D; let v = s.tank("w1"); const work = (i) => { s.away(); s.fresh(v, 200); s.cls(i, "support"); s.rear(i, v); s.hold(i, 9); s.run(1.5); ok(!!s.torch(i) && s.on().length === 1, "at work", [i, s.has(i), s.on()]); s.loud(i); };
    work(1); s.k.change(s.P(1), "rifleman"); s.run(0.5); ok(s.P(1).cls === "support" && !!s.torch(1), "another class counts from the next deploy: he works on", s.P(1).cls); s.go(1); s.run(1); D.scriptKill(s.pw(1), undefined, "rifle"); s.run(14);
    ok(s.P(1).cls === "rifleman" && s.P(1).deployed && !s.torch(1), "then he is a rifleman without a torch", [s.P(1).cls, s.has(1)]); s.away(); s.bare(); s.fresh(v, 200); s.rear(1, v); s.hold(1, 2); s.run(1.8); ok(!s.torch(1) && near(v.hp, 280, 20), "and repairs by hand", [s.has(1), v.hp]); s.run(0.4);
    work(3); s.team(3, T); s.run(1.5); ok(!s.on().length && !s.torch(3) && !s.P(3).torch, "he changes sides", [s.on(), s.has(3)]); s.go(3);
    work(5); const old = s.pw(5); s.leave(5); s.run(0.5); ok(!s.on().length && !old.weapons.some((q) => q.n === TORCH), "he leaves the server", s.on());
    work(7); s.newRound(); s.run(0.3); ok(!s.on().length && !s.P(7).torch && !s.torch(7), "a new round", [s.on(), s.has(7)]); s.go(7); s.run(10); s.bare(); v = s.tank("w1");
    work(9); s.key(9, 0, 0); s.reload(); s.run(1.5); ok(!s.on().length && !s.hiss(1) && !s.torch(9), "a script reload: no sparks go on by themselves, no torch stays", [s.on(), s.has(9)]); end(s);
  },
  async bots() {
    const s = await stand(8, { humans: 2 }), v = s.tank("w1"); let seen = 0; for (const i of [3, 5]) s.cls(i, "support"); s.fresh(v, 300); s.rear(3, v); s.hold(3, 20); for (let q = 0; q < 400; q++) { s.run(1 / 64); for (let i = 2; i < 8; i++) if (s.torch(i)) seen++; }
    ok(!seen && !s.on().length && v.hp === 300, "bots have no prompt and no torch, and repair as little as before", [seen, v.hp]); s.key(3, 0, 0);
    s.D.scriptKill(s.pw(1), undefined, "rifle"); s.run(0.3); s.takeover(1, 5); s.run(0.3); const body = s.ctls[5].pawn; ok(s.P(1).cls === "support" && !s.P(1).bot, "a human takes a bot's body over", s.P(1).cls); s.put(3, -2700, 0); s.fresh(v, 300);
    const at = () => { s.put(5, -185, 0); body.eye = { pitch: 10, yaw: 0, roll: 0 }; }; at(); s.run(0.4); ok(s.P(1).ptText === "(HOLD)  REPAIR", "he has the word", s.P(1).ptText);
    const press = (secs) => { s.hold(1, secs); s.hold(5, secs); }; s.loud(5); press(3); s.run(0.8); ok(body.weapons.some((q) => q.n === TORCH) && v.hp > 330, "and the torch in that body", [body.weapons.map((q) => q.n), v.hp]); s.run(3); ok(!body.weapons.some((q) => q.n === TORCH) && !s.on().length, "his own next deploy ends it: gone from that body", body.weapons.map((q) => q.n)); end(s);
  },
  async two() {
    const s = await stand(8), v = s.tank("w1"), rate = () => { const a = v.hp; s.run(1); return v.hp - a; }; s.cls(1, "support"); s.cls(3, "support"); s.cls(7, "rifleman"); s.fresh(v, 100); s.rear(7, v, 40); s.rear(1, v); s.hold(7, 6); s.run(1); ok(near(rate(), 50, 9), "by hand");
    s.hold(1, 9); s.run(1); ok(near(rate(), 150, 22), "the torch takes over at once"); ok(!s.bar(7) && s.bar(1) === "REPAIR" && !/REPAIR/.test(s.P(7).ptText), "one bar, no word for the other", [s.bar(7), s.bar(1), s.P(7).ptText]);
    s.rear(3, v, -40); s.hold(3, 3); s.run(1); ok(near(rate(), 150, 22) && !s.torch(3) && s.on().length === 1, "a second torch adds nothing and is not even drawn", [s.has(3), s.on()]);
    s.key(3, 0, 0); s.go(1); s.run(0.6); v.hp = 200; s.hold(3, 2); s.run(1.2); ok(!!s.torch(3) || !!s.P(3).seat, "the first one stops: now the second can", [s.has(3), s.P(3).ptText]); s.run(2); end(s);
  },
  // the other side's tank: SABOTAGE for SUPPORT only, empty ones only, outside its base
  async enemy() {
    const s = await stand(8), v = s.tank("w1"), D = s.D; s.cls(0, "support"); s.cls(2, "rifleman"); s.fresh(v, 1000); s.rear(2, v); ok(!s.P(2).ptText, "a rifleman: no word", s.P(2).ptText); s.hold(2, 2); s.run(1.8); ok(v.hp === 1000 && !s.torch(2), "nothing happens"); s.away();
    D.vehEnter(s.P(3), s.pw(3), v, 0); s.run(0.2); s.rear(0, v); ok(!s.P(0).ptText, "a man inside: no word", s.P(0).ptText); s.hold(0, 2); s.run(1.5); ok(v.hp === 1000 && !s.torch(0), "nothing happens", v.hp); s.go(0); D.vehLeave(s.P(3), s.pw(3), "deploy"); s.away(); s.rear(0, v);
    ok(s.P(0).ptText === "(HOLD)  SABOTAGE", "an empty one: SABOTAGE", s.P(0).ptText); s.hold(0, 5); s.run(0.2); ok(s.bar(0) === "SABOTAGE", "the word is there from the start", s.bar(0)); s.run(3); ok(near(v.hp, 1000 - 80 * 2.85, 14) && s.on().length === 1 && s.act(0) === "taser", "8 % a second, with sparks", [v.hp, s.on()]);
    ok(D.vehEnter(s.P(3), s.pw(3), v, 0), "its driver gets in"); s.run(0.4); const h = v.hp; s.run(1); ok(v.hp === h && !s.bar(0) && !s.on().length, "that ends it", [v.hp - h, s.bar(0), s.on()]); s.run(1); D.vehLeave(s.P(3), s.pw(3), "deploy"); s.away(); s.run(0.5);
    const n = s.st("tankKills"), pay = s.P(0).streak; v.crewedAt = -99; v.hp = 100; s.rear(0, v); s.hold(0, 4); s.run(3); ok(v.state === "wreck" && s.st("tankKills") === n + 1 && s.P(0).streak === pay, "the end: a wreck, no reward for one that stood empty for long", [v.state, v.hp, s.P(0).streak - pay]);
    s.run(0.5); ok(!s.on().length && !s.bar(0), "all off", s.on()); s.run(1); ok(!s.torch(0) && s.act(0) === "negev", "his gun is back", s.has(0));
    v.state = "ready"; v.hp = 1000; const b = s.L.bases.w, at = b.sanct ? b.sanct.pos : b.at; s.tp(v, at[0], at[1], 0); s.run(0.1); s.rear(0, v); ok(!/SABOTAGE/.test(s.P(0).ptText), "in its own base: no word", s.P(0).ptText);
    // an own tank that is stuck and given up: any shell of either side may wreck it, but a man with E held repairs it
    const e = s.tank("e1"); s.away(); s.tp(v, 0, 1110, 0); s.fresh(e, 500); e.open = true; s.rear(0, e); ok(s.P(0).ptText === "(HOLD)  REPAIR", "his own stuck tank is repaired, never sabotaged", s.P(0).ptText); s.hold(0, 2); s.run(1.8); ok(e.hp > 600, "and is", e.hp); s.run(1.2); end(s);
  },
  async moving() {
    const s = await stand(4), v = s.tank("w1"), k = s.k; s.cls(1, "support"); s.fresh(v, 300); s.D.vehEnter(s.P(3), s.pw(3), v, 0); s.run(0.3); s.rear(1, v); s.hold(1, 9); s.run(1.5); ok(!!s.torch(1) && s.on().length === 1, "at work"); s.key(3, KEY.FORWARD, 3); s.run(0.8); const h = v.hp; ok(v.vel.x > 30, "it drives", v.vel);
    s.run(0.4); ok(!s.on().length && !s.bar(1) && v.hp === h, "the work ends", [s.on(), s.bar(1), v.hp - h]); s.run(1); ok(!s.torch(1) && s.act(1) === "m249", "and his gun is back", s.has(1)); s.run(1); s.put(1, v.pose.pos.x - 185, v.pose.pos.y); s.key(3, KEY.FORWARD, 2); s.run(1); s.put(1, v.pose.pos.x - 185, v.pose.pos.y); s.run(0.1); ok(!/REPAIR/.test(s.P(1).ptText), "no word behind a moving tank", [s.P(1).ptText, v.vel.x]); end(s);
  },
  // a mine stopped it
  async track() {
    const s = await stand(8), v = s.tank("w1"), k = s.k, D = s.D; s.cls(1, "support"); s.cls(3, "rifleman"); s.fresh(v, 1000); D.vehEnter(s.P(5), s.pw(5), v, 0); s.run(0.2); k.tkHurtBy(v, "mine", "", 0); k.tkDisable(v, 9, "mine"); s.rear(3, v); s.hold(3, 3); s.run(2.8); ok(k.tkLimp(v) && s.bar(3) === "UNDER FIRE", "by hand: nothing", s.bar(3)); s.go(3); s.away();
    s.rear(1, v); s.hold(1, 3); s.run(1.2); ok(s.bar(1) === "TRACK" && s.on().length === 1, "torch: TRACK, also under fire", [s.bar(1), s.on()]); s.run(1.4); ok(!k.tkLimp(v) && v.hp === 600 && s.st("tracksFixed") === 1, "after 2 s it runs, no health given", v.hp);
    s.run(1.5); s.fresh(v, 1000); k.tkDisable(v, 9, "mine"); s.rear(1, v); ok(/REPAIR/.test(s.P(1).ptText), "also with full health", s.P(1).ptText); s.hold(1, 3); s.run(2.7); ok(!k.tkLimp(v), "freed"); s.run(1.5);
    s.fresh(v, 1000); k.tkDisable(v, 9, "mine"); s.rear(1, v); s.hold(1, 1.4); s.run(1.8); s.hold(1, 1.5); s.run(1.4); ok(k.tkLimp(v), "two halves do not make a whole"); s.run(1.5); end(s);
  },
  // the real stop of a mine, and a driver who keeps W down: he is told, and the tank waits for the man who frees it
  async wmine() {
    const s = await stand(8), v = s.tank("w1"), k = s.k, D = s.D; s.cls(1, "support"); s.fresh(v, 1000); D.vehEnter(s.P(5), s.pw(5), v, 0); s.run(0.2);
    for (const late of [0, 1, 2, 2.4]) {
      s.key(5, 0, 0); s.fresh(v, 1000); s.rear(1, v); k.tkHurtBy(v, "mine", "", 0); k.tkDisable(v, D.CONFIG.MINE.STOP, "mine"); const n = s.st("tracksFixed"), said = new Set(), t0 = D.TNOW; let at = 0; s.key(5, KEY.FORWARD, 12); s.run(0.05 + late); s.hold(1, 5);
      for (let i = 0; i < 64 * 4 && !at; i++) { s.run(1 / 64); for (const x of (s.hud.get(5) || new Map()).values()) if (typeof x === "string") said.add(x); if (s.st("tracksFixed") > n) at = D.TNOW - t0; }
      ok(at > 0 && at < late + 2.7 && said.has("TRACK  WAIT"), "SUPPORT comes " + late + " s after the mine: freed, and the driver was told", [at, [...said].filter((x) => /TRACK/.test(x))]); s.run(0.6); ok(v.vel.x > 30, "and off it goes", v.vel.x); s.go(1); s.key(5, 0, 0); s.run(10);
    }
    s.fresh(v, 1000); s.rear(1, v); k.tkDisable(v, D.CONFIG.MINE.STOP, "mine"); s.key(5, KEY.FORWARD, 12); s.run(2.4); s.hold(1, 1); s.run(2); ok(v.vel.x > 5 && k.tkLimp(v), "he lets go half-way: the tank is not held any longer", v.vel.x); s.key(5, 0, 0); s.run(1); end(s);
  },
  // his gun and the torch are two jobs: no HP, no sparks, no burning while he shoots
  async shoot() {
    const s = await stand(8), v = s.tank("w1"), m = () => s.pw(1).weapons.find((w) => w.n === "weapon_m249"), fire = (secs) => { for (let i = 0; i < 64 * secs; i++) { if (i % 6 === 0) s.hooks.OnGunFire({ weapon: m() }); s.run(1 / 64); } };
    s.cls(1, "support"); s.fresh(v, 100); s.rear(1, v); s.hold(1, 12); s.run(1); s.pw(1).SwitchToWeapon(m()); fire(0.3); const h = v.hp; fire(3); ok(v.hp === h && !s.on().length && s.bar(1) === "HOLD FIRE", "3 s of fire with E held: nothing repaired, no sparks", [v.hp - h, s.on(), s.bar(1)]); ok(!!s.torch(1) && s.torch(1).clip === 1, "no flame either");
    s.run(1.6); const h2 = v.hp; s.run(1); ok(near(v.hp - h2, 150, 22) && s.bar(1) === "REPAIR", "he stops shooting: it goes on, whatever he holds", [v.hp - h2, s.act(1), s.bar(1)]); s.go(1); s.run(1); ok(s.act(1) === "m249" && !s.torch(1), "his gun", s.has(1));
    const e = s.tank("e1"); s.away(); s.tp(v, 0, 1110, 0); s.fresh(e, 1000); s.rear(1, e); s.hold(1, 6); s.run(1.5); ok(e.hp < 1000, "he burns an enemy tank", e.hp); s.pw(1).SwitchToWeapon(m()); fire(0.2); const h3 = e.hp; fire(1.5); ok(e.hp === h3 && !s.on().length, "and not while he shoots", [e.hp - h3, s.on()]); s.go(1); s.run(1);
    s.cls(3, "rifleman"); s.away(); s.fresh(v, 300); s.rear(3, v); s.hold(3, 2); s.run(1.5); ok(v.hp > 330, "by hand as ever", v.hp); s.go(3); end(s);
  },
  // clicks with the torch: never one real Zeus shot after another
  async clicks() {
    for (const hook of [true, false]) {
      const s = await stand(6), v = s.tank("w1"); s.cls(1, "support"); let bangs = 0; const click = (secs) => { for (let i = 0; i < 64 * secs; i++) { const w = s.torch(1); if (w && s.pw(1).active === w && w.clip > 0 && i % 4 === 0) { w.clip--; bangs++; if (hook) s.hooks.OnGunFire({ weapon: w }); } s.run(1 / 64); } }, how = hook ? "" : " (CS2 does not report the shot)";
      s.fresh(v, 500); s.k.tkHurtBy(v, "rack", "front", 0); s.rear(1, v); s.hold(1, 9); s.run(0.5); click(8); ok(bangs === 0 && !s.torch(1), "under fire from the start: no torch, no shot" + how, [bangs, s.has(1)]); s.go(1); s.run(1.2);
      s.fresh(v, 300); s.rear(1, v); s.hold(1, 20); s.run(1.5); ok(s.act(1) === "taser", "at work"); click(1); ok(bangs === 0, "a click while it burns is an empty one" + how, bangs); s.k.tkHurtBy(v, "rack", "front", 0); s.run(0.3); click(8); ok(bangs === 1, "hit in the middle of the work: one shot at most in 8 s" + how, bangs);
      if (hook) ok(!s.torch(1) && s.act(1) === "m249" && s.bar(1) === "UNDER FIRE", "it was put away, his gun is back", [s.has(1), s.act(1)]);
      s.run(3); ok(s.act(1) === "taser" && s.torch(1).clip === 0 && s.on().length === 1, "work again: the torch is back and burns" + how, [s.act(1), s.on()]); s.go(1); s.run(1); ok(!s.torch(1) && s.act(1) === "m249" && s.mine(1), "and gone at the end", s.has(1)); end(s);
    }
    // a server's own one that he shoots under fire: put away, not taken, its round set back once
    const s = await stand(6), v = s.tank("w1"); s.cls(1, "support"); s.pw(1).GiveNamedItem(TORCH, false); const own = s.torch(1); s.fresh(v, 300); s.rear(1, v); s.hold(1, 9); s.run(1.5); s.k.tkHurtBy(v, "rack", "front", 0); s.run(0.3); own.clip = 0; s.hooks.OnGunFire({ weapon: own }); s.run(1); ok(s.torch(1) === own && own.clip === 1 && s.act(1) === "m249", "a server's own one stays his", [s.has(1), own.clip]); s.go(1); s.run(1); end(s);
  },
  // SABOTAGE needs the hull in sight
  async wall() {
    const q = synth(), one = async (name, box, blocked) => {
      const s = await stand(6, box ? { sim: { layout: q.L, boxes: [...q.boxes, box], ground: q.ground } } : {}), v = s.tank("w1"); s.cls(0, "support"); s.fresh(v, 1000); s.put(0, -224, 0); s.pw(0).eye = { pitch: 10, yaw: 0, roll: 0 }; s.run(0.3); s.hold(0, 5); s.run(4);
      if (blocked) ok(v.hp === 1000 && !s.on().length && !s.torch(0) && !s.bar(0) && s.st("sabotageWalls") === 1, name + ": nothing", [v.hp, s.on(), s.has(0)]); else ok(near(v.hp, 718, 20) && s.on().length === 1, name + ": it burns", [v.hp, s.on()]);
      if (box && blocked) { s.go(0); s.away(); s.fresh(v, 300); s.cls(1, "support"); s.put(1, -224, 0); s.pw(1).eye = { pitch: 10, yaw: 0, roll: 0 }; s.run(0.3); s.hold(1, 2); s.run(1.8); ok(v.hp > 450, "the own side's repair is as before", v.hp); s.go(1); }
      s.go(0); s.run(1); const f = s.done().filter((t) => !/inside a wall|set down on/.test(t)); ok(!f.length && !s.D.stats.errors, "no failures", f.slice(0, 3));
    }, wall = (o) => ({ at: [-198, 0], size: [12, 400], yaw: 0, z0: -80, z1: 380, tag: "house", ...o });
    await one("open street", null, false); await one("a house wall between", wall({}), true); await one("a low wall he looks over", wall({ z1: 40 }), false); await one("a wall that ends beside him", wall({ at: [-198, 210] }), false);
  },
  // who is paid for what: each tank for itself, and only what the enemy did
  async pay() {
    const s = await stand(6), v = s.tank("w1"), D = s.D; s.cls(1, "support"); const fix = () => { s.away(); s.rear(1, v); v.hitAt = -99; const n = s.st("repairs"); s.hold(1, 6); s.run(5.6); s.go(1); s.run(1); return s.st("repairs") - n; }, hit = () => { s.k.tkHurtBy(v, "shell", "side", 0); s.k.tkHurtBy(v, "rack", "front", 0); }, next = () => { D.vehKill(v, -1, "test"); s.run(0.2); D.vehRespawn(v, true); s.run(0.2); v.data.fresh = null; s.fresh(v, 1000); };
    s.fresh(v, 1000); v.open = true; s.k.tkHurtBy(v, "rack", "rear", 3); ok(v.hp < 750, "a team mate shoots the tank that is given up", v.hp); v.open = false; const c = fix(); ok(c === 0 && v.hp >= 995, "repaired, but nobody is paid", [c, v.hp]);
    next(); hit(); const lost = 1000 - v.hp, a = fix(), again = fix(); ok(lost === 700 && a === 2 && again === 0, "enemy damage once", [lost, a, again]);
    next(); hit(); const b = fix(); ok(b === a, "the side's next tank pays the same", [a, b]); end(s);
  },
  // CS2 gives none any more: he works on, and the log says it once
  async refused() {
    const s = await stand(4), v = s.tank("w1"); s.cls(1, "support"); const p = s.pw(1), g = p.GiveNamedItem.bind(p); let n = 0; p.GiveNamedItem = (c, d) => { if (c === TORCH && n++ > 0) return; g(c, d); };
    for (let k = 0; k < 3; k++) { s.fresh(v, 300); s.rear(1, v); s.hold(1, 2.2); s.run(2); ok(!!s.torch(1) === (k === 0) && near(v.hp, 545, 30) && s.on().length === 1, "hold " + (k + 1) + ": " + (k ? "no torch, the same speed" : "with it"), [s.has(1), v.hp, s.on()]); s.go(1); s.run(1); }
    ok(s.st("torchesMissing") === 2 && s.logs.filter((x) => /torch did not arrive/.test(x)).length === 1, "counted, one line in the log", [s.st("torchesMissing"), s.logs.filter((x) => /torch/.test(x))]); end(s);
  },
  // the gun he had is on the ground by the time he is done
  async prevgone() {
    const s = await stand(6), v = s.tank("w1"); s.cls(1, "support"); s.fresh(v, 200); s.rear(1, v); s.hold(1, 3); s.run(1); const p = s.pw(1), gun = p.weapons.find((w) => w.n === "weapon_m249"); p.weapons = p.weapons.filter((w) => w !== gun); s.hooks.OnWeaponDrop({ weapon: gun, dropper: p }); ok(gun.IsValid() && s.act(1) === "taser", "his gun lies there, still a real thing"); s.go(1); const sw = [], o = p.SwitchToWeapon.bind(p); p.SwitchToWeapon = (w) => { sw.push(p.weapons.includes(w)); o(w); }; s.run(1.5);
    ok(s.act(1) === "hkp2000" && !sw.includes(false) && s.mine(1), "his pistol, and never a switch to a thing that is not his", [s.act(1), sw]); end(s);
  },
  // SUPPORT is told of the torch once, near a damaged tank of his side
  async told() {
    const s = await stand(6), v = s.tank("w1"), said = (i) => [...(s.hud.get(i) || new Map()).values()].includes("E (HOLD)  TORCH"), at = (i) => { s.put(i, -420, 0); s.run(0.6); }; s.cls(1, "support"); s.cls(3, "rifleman"); s.fresh(v, 1000); at(1); ok(!said(1), "a whole tank: nothing"); v.hp = 500; at(1); ok(said(1), "a damaged one: told"); at(3); ok(!said(3), "a rifleman is not");
    s.run(6); s.toastAt = s.P(1).hudp.toastUntil; s.away(); at(1); ok(s.P(1).hudp.toastUntil === s.toastAt, "once"); s.cls(0, "support"); at(0); ok(!said(0), "the enemy's SUPPORT is not"); end(s);
  },
  // the driver hears of it, not all the time
  async driver() {
    const s = await stand(4), v = s.tank("w1"); s.cls(1, "support"); s.fresh(v, 1000); s.D.vehEnter(s.P(3), s.pw(3), v, 0); s.run(0.3); let n = 0; const all = () => [...(s.hud.get(3) || new Map()).values()].includes("REPAIRING"), was = all(); v.hp = 100; v.hitAt = -99; s.rear(1, v); s.hold(1, 30);
    let up = 0; for (let i = 0; i < 64 * 14; i++) { if (v.hp > 900) v.hp = 200; const a = v.rep ? v.rep.said : -99; s.run(1 / 64); if (v.rep && v.rep.said !== a && a > -99) up++; if (v.rep && a === -99 && v.rep.said > -99) up++; if (all()) n = 1; } ok(!was && n === 1, "the driver reads REPAIRING", n); ok(up === 2, "twice in 14 s", up); s.go(1); end(s);
  },
  // no plugin: all of the above. With one: not one new word, the same event
  async plugin() {
    const run = async (plugin) => {
      const s = await stand(4, { sim: { plugin } }), v = s.tank("w1"); s.cls(1, "support"); s.fresh(v, 1000); s.k.tkHurtBy(v, "shell", "front", 0); s.run(10.1); s.bare(); s.rear(1, v); s.hold(1, 4); s.run(1.5); const drawn = !!s.torch(1); s.run(2); const p = s.plugin;
      const r = { hp: Math.round(v.hp), torch: drawn, ops: [...new Set(s.cmds.filter((c) => /cf_evt/.test(c)).map((c) => c.split(" ")[3]))], bad: p ? p.stats.bad : 0, said: p ? Object.keys(p.stats.ops) : [], n: s.st("repairs"), says: s.says.length }; s.go(1); s.run(1); end(s); return r;
    };
    const a = await run(null), b = await run({ features: "skins-shop-credits" }); ok(a.hp === b.hp && a.hp > 900 && a.torch && b.torch && a.n === 1 && b.n === 1, "the same with and without", [a, b]); ok(b.bad === 0 && !b.said.some((o) => /torch|taser|repair/.test(o)), "no line the plugin does not know", b);
    ok(!a.ops.some((o) => /torch|taser|repair/.test(o)) && !a.says, "and nothing about it to an empty server, not a word in chat", [a.ops, a.says]);
  },
  // the weapon itself is harmless, whoever has it; the server settings that keep it as it is
  async harmless() {
    const s = await stand(4), of = (i, re) => s.pw(i).weapons.find((q) => re.test(q.n)); s.cls(1, "support"); s.away(); s.pw(1).GiveNamedItem(TORCH, true); const hit = (w, damage, damageTypes) => s.hooks.OnModifyPlayerDamage({ player: s.pw(0), attacker: s.pw(1), weapon: w, damage, damageTypes, inflictor: s.pw(1) });
    const r = hit(of(1, /taser/), 500, 256); ok(r && r.abort, "a Zeus hit does nothing", r); s.put(0, 0, 300); s.put(1, 100, 300); s.run(0.1); const w = of(1, /taser/); for (const [n, e] of [["the Zeus as what hit him", { inflictor: w }], ["nothing named, SHOCK", { damageTypes: 256 }], ["nothing named, SHOCK and more", { damageTypes: 256 | 2 }]]) { const q = s.hooks.OnModifyPlayerDamage({ player: s.pw(0), attacker: s.pw(1), damage: 500, damageTypes: 0, inflictor: s.pw(1), ...e }); ok(q && q.abort, "no weapon named: " + n, q); }
    const g = hit(of(1, /m249/), 20, 2), kn = hit(of(1, /knife/), 40, 4); ok(!g || !g.abort, "his gun still does", g); ok(!kn || (!kn.abort && kn.damage === undefined), "and so does his knife, unchanged", kn);
    s.hooks.OnGunFire({ weapon: of(1, /taser/) }); s.run(0.1); ok(!s.st("rockets") && !s.st("tubes_at"), "a click starts nothing"); s.run(1);
    const set = (q) => q.cvars.mp_taser_recharge_time === 1000000 && q.cvars.mp_death_drop_taser === 0 && q.cvars.mp_weapons_allow_zeus === -1; ok(set(s), "the three server settings are set");
    s.cvars.mp_taser_recharge_time = 1; s.cvars.mp_death_drop_taser = 1; s.cvars.mp_weapons_allow_zeus = 0; s.newRound(); s.run(3); ok(set(s), "and again after a mode file changed them", [s.cvars.mp_taser_recharge_time, s.cvars.mp_death_drop_taser, s.cvars.mp_weapons_allow_zeus]); s.knives.length = 0; end(s);
  },
  // each switch off, an old map, slow ticks
  async switches() {
    const one = async (name, torch, sim) => {
      const s = await stand(4, { torch, sim }), v = s.tank("w1"); s.cls(1, "support"); s.fresh(v, 300); s.rear(1, v); s.hold(1, 3); s.run(2.4); const r = { hp: Math.round(v.hp), torch: !!s.torch(1), clip: s.torch(1) && s.torch(1).clip, on: s.on().length, hiss: s.hiss(1) };
      s.go(1); s.run(1); ok(!s.torch(1) && !s.on().length && !s.hiss(1), name + ": all gone afterwards", [s.has(1), s.on()]); end(s); return r;
    }, fast = (r) => near(r.hp, 605, 25);
    let r = await one("ON false", { ON: false }); ok(near(r.hp, 402, 12) && !r.torch && !r.on, "ON false: by hand like everyone", r); r = await one("HANDS false", { HANDS: false }); ok(fast(r) && !r.torch && r.on === 1, "HANDS false: his speed and the sparks, no weapon", r);
    r = await one("LIT 2", { LIT: 2 }); ok(fast(r) && r.clip === 2, "LIT 2: never an empty weapon", r); r = await one("FX false", { FX: false }); ok(fast(r) && !r.on && r.hiss, "FX false: no sparks", r); r = await one("SOUND false", { SOUND: false }); ok(fast(r) && r.on === 1 && !r.hiss, "SOUND false: silent", r);
    r = await one("an older map", {}, { notorch: true }); ok(fast(r) && r.torch && !r.on && !r.hiss, "a map without the entities: he repairs, nothing is seen", r);
    const s = await stand(4, { torch: { SABOTAGE: 0, TRACK: 999 } }), v = s.tank("w1"); s.cls(0, "support"); s.fresh(v, 1000); s.rear(0, v); ok(!s.P(0).ptText, "SABOTAGE 0: no word", s.P(0).ptText);
    s.cls(1, "support"); s.fresh(v, 1000); s.k.tkDisable(v, 9, "mine"); v.hitAt = s.D.TNOW; s.rear(1, v); ok(!/REPAIR/.test(s.P(1).ptText), "TRACK 999: no word at a whole tank with a stopped track", s.P(1).ptText); v.hp = 900; s.hold(1, 4); s.run(3.5); ok(s.bar(1) === "UNDER FIRE" && !s.torch(1) && !s.on().length && s.k.tkLimp(v) && !s.st("tracksFixed"), "TRACK 999: a hurt one is only repaired, and not under fire", [s.bar(1), s.has(1), s.on()]); s.go(1); s.run(1); end(s);
    const q = await stand(4), u = q.tank("w1"); q.cls(1, "support"); q.fresh(u, 200); q.rear(1, u); q.hold(1, 4); q.run(1.5); ok(q.on().length === 1, "sparks"); for (let i = 0; i < 64; i++) { q.k.shed(4); q.run(1 / 64); } ok(!q.on().length && u.hp > 420, "slow ticks (SHED 4): no sparks, the work goes on", [q.on(), u.hp]); q.k.shed(0); q.run(0.5); ok(q.on().length === 1, "and they come back", q.on()); q.go(1); q.run(1); end(q);
  },
  // 64 humans, four tanks with a torch and a man by hand at each: what it costs. node --jitless
  async cost() {
    const s = await stand(64), V = ["w1", "w2", "e1", "e2"].map((id) => s.tank(id)); s.run(1); V.forEach((v, i) => { v.state = "ready"; v.hp = 200; v.hitAt = -99; s.tp(v, (i % 2 ? 1 : -1) * 500, i < 2 ? 0 : 1110, 0); }); s.away();
    const run = (secs) => { for (const q of Object.keys(s.D.modMs)) s.D.modMs[q] = 0; s.zero(); const n = secs * 64; for (let t = 0; t < n; t++) { for (const v of V) if (v.hp > 900) v.hp = 200; s.run(1 / 64); } return { L: ledger(s), foot: s.D.modMs.foot / n }; }, idle = run(8);
    const men = V.map((v, i) => { const a = 8 + i * 2 + (v.team === CT ? 1 : 0); return [v, a, a + 16]; }); for (const [v, a, b] of men) { s.cls(a, "support"); s.cls(b, "rifleman"); [a, b].forEach((i, j) => { s.put(i, v.pose.pos.x - 185, v.pose.pos.y + j * 45); s.pw(i).eye = { pitch: 10, yaw: 0, roll: 0 }; }); }
    s.run(0.3); for (const [, a, b] of men) { s.hold(a, 30); s.hold(b, 30); } s.run(1.5); const on = s.on().length, full = run(8);
    console.log("    64 men, 4 tanks, " + on + " torches: median " + idle.L.ms + " -> " + full.L.ms + " ms, calls " + idle.L.calls + "/" + idle.L.callsMax + " -> " + full.L.calls + "/" + full.L.callsMax + ", men on foot " + idle.foot.toFixed(3) + " -> " + full.foot.toFixed(3) + " ms");
    ok(on === 4, "every tank has its sparks", on); ok(full.L.calls - idle.L.calls < 30, "under 30 calls a tick more for all of them", [idle.L.calls, full.L.calls]); ok(full.L.callsMax < 800, "far from the limit of 800", full.L.callsMax);
    for (const [, a, b] of men) { s.key(a, 0, 0); s.key(b, 0, 0); } s.run(1); ok(!s.on().length && !s.men().some((c) => c.pawn.weapons.some((w) => w.n === TORCH)), "all off", s.on()); end(s);
  },
};
for (const n of want) if (!S[n]) { console.log("no scenario " + n + ": " + Object.keys(S).join(" ")); process.exit(1); }
for (const [n, f] of Object.entries(S)) {
  if (want.length && !want.includes(n)) continue; cur = n; const a = checks, t = Date.now(), b = failed.length;
  try { await f(); } catch (e) { ok(false, "stopped: " + (e && e.stack ? e.stack.split("\n").slice(0, 4).join(" | ") : e)); } console.log((failed.length > b ? "FAIL   " : "ok     ") + n + ": " + (checks - a) + " checks, " + ((Date.now() - t) / 1000).toFixed(1) + " s");
}
console.log(failed.length ? failed.length + " of " + checks + " failed" : "all " + checks + " green (simulated)"); process.exit(failed.length ? 1 : 0);
