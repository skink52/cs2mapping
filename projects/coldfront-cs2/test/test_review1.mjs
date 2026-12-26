// One regression test for each fault of the first review that was confirmed (docs/SCRIPT_REVIEW_1.md; the numbers are its numbers). Real parts only, no fakes.
//   node test/test_review1.mjs [<scenario>...] [echo]
// Faults the stand-in engine now finds by itself in every test (11 men on each other, 12 unknown trace keys, 14 Teleport tick after tick, 16 a dead pawn as
// attacker, 19 a trail on a parked prop, 36 more than two ignored entities) are in test/engine.mjs. AI-generated (Claude) for skink52. "Simulated".
import fs from "node:fs";
import path from "node:path";
import { makeSim, KEY, ROOT } from "./engine.mjs";
import { makeCrews } from "./crews.mjs";
const argv = process.argv.slice(2), echo = argv.includes("echo"), want = argv.filter((a) => a !== "echo"), T = 2, CT = 3, F = KEY.LOOK_AT_WEAPON;
let checks = 0, cur = ""; const failed = [];
const ok = (c, name, more) => { checks++; if (!c) { const t = cur + ": " + name + (more !== undefined ? " (" + JSON.stringify(more) + ")" : ""); failed.push(t); console.log("  FAIL " + t); } return !!c; };
const near = (a, b, e) => Math.abs(a - b) <= e;
const OPEN = "\nglobalThis.__r = { TC, tkAll, taApply, tkPose, tkRepair, grHeight, grClear, v3, laRacks, laGive, flagSpots, freeSpot, points: () => points, gsWhy, gsNever, gsMissileOk, gsDamage, announce, perfLine, perfPct, perfTick, ignoreFor, hqCopy, bootQ, stkSeat, inZone, get gsSide() { return gsSide; }, get GS() { return GS; }, now: (t) => { TNOW = t; }, rosterRead, cachedModels, feedLines };\n";
const LAST = fs.readFileSync(path.join(ROOT, "src", "90_main.js"), "utf8");
async function stand(n, o = {}) {
  const s = await makeSim({ still: true, seed: 3, echo, ...o, fake: { "90_main.js": LAST + OPEN }, config: (C) => { C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.END = 2; C.PHASE.ROUND = 9999; C.AFK.TIME = 9999; C.LAUNCHER.BOT.ON = false; if (o.config) o.config(C); } });
  const k = s.k = globalThis.__r; s.start(); if (n) s.fill(n, o.humans === undefined ? n : o.humans); s.run(o.wait === undefined ? 7 : o.wait);
  s.bare = () => { for (const p of s.D.players.values()) p.safe.until = -1; }; s.bare();
  s.pw = (i) => s.ctls[i].pawn; s.P = (i) => s.D.P(i); s.st = (q) => s.D.stats[q] || 0; s.flag = (id) => s.D.flags.find((f) => f.id === id); s.tank = (id) => k.tkAll.find((v) => v.id === id); s.guns = (i) => s.pw(i).weapons.map((w) => w.n.slice(7)); s.say = (i) => s.text(i, "cf_toast_text");
  s.press = (i, b, secs) => { s.key(i, b, secs || 0.06); s.run((secs || 0.06) + 0.08); };
  s.age = (secs) => { s.D.game.start = s.time - secs; };      // the battle has run this long
  s.sit = (i, v, seat) => s.D.vehEnter(s.P(i), s.pw(i), v, seat);
  s.tp = (v, x, y, yaw) => { v.pose.pos = k.v3(x, y, k.grHeight(x, y)); k.taApply.reset(v, { x, y, z: v.pose.pos.z, yaw }); k.tkPose(v, 1); v.boxAt = -1; };
  s.die = (i, by) => { const A = by === undefined ? undefined : s.pw(by); return s.pw(i).TakeDamage({ damage: 999, damageTypes: 2, attacker: A, inflictor: A, weapon: A && A.weapons[0] }); };
  return s;
}
const end = (s) => { const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 5)); };
const TK = (C) => { C.TANK.RULE.FIRST = C.SMALL.TANK.FIRST = 1; C.SAFE.INTRUDER = 9999; };

const S = {
  // 1, 20: what cannot be had now blocks nothing
  async "01_reward_order"() {
    const s = await stand(24), D = s.D, p = s.P(1), G = D.CONFIG.GUNSHIP.RULES; s.put(1, 0, 1110);
    p.stk.token = true; p.stk.due = ["gunship"]; D.stkAdd(p, 5); s.press(1, F); ok(s.guns(1).includes("hegrenade"), "a gunship seat first in the list: F gives the grenades", [s.guns(1), p.stk.due]); s.press(1, F); ok(s.guns(1).includes("m4a1"), "F again the gun", s.guns(1)); ok(p.stk.token && p.stk.due.join() === "gunship", "the seat is still his", p.stk.due);
    s.press(1, F); ok(s.say(1) === "NOT YET", "too early: why, in two words", s.say(1)); s.age(200); s.run(16); ok(!/GUNSHIP/.test(s.say(1)), "no reminder for one that cannot come", s.say(1)); s.age(G.FIRST + 1); s.run(0.5); ok(s.say(1) === "F (HOLD)  GUNSHIP", "said once when it can", s.say(1));
    k: { const q = s.P(3); s.k.gsSide[CT].n = 9; q.stk.token = true; q.stk.due = ["gunship"]; s.put(3, 100, 1110); D.stkAdd(q, 3); s.run(0.5); ok(!q.stk.token && q.stk.due.join() === "grenades", "none left in this round: the seat is gone, the grenades are not", q.stk.due); s.press(3, F); ok(s.guns(3).includes("hegrenade"), "and F gives them"); break k; } end(s);
  },
  // 2, 10: the server's own config comes after the script's, at the start and at every round
  async "02_round_config"() {
    const cv = { mp_freezetime: 15, mp_team_intro_time: 6.5, mp_respawn_on_death_t: 0, mp_respawn_on_death_ct: 0, mp_ignore_round_win_conditions: 0, mp_solid_teammates: 0, mp_free_armor: 2, mp_roundtime: 1.9, mp_halftime: 1 };
    const s = await stand(8, { wait: 0.5, warmup: true, late: { at: 1.2, rounds: true, cvars: cv } }), D = s.D, E = D.CONFIG.ROUNDCFG.ENFORCE, off = () => Object.keys(E).filter((n) => s.cvars[n] !== E[n]); s.run(12);
    ok(!off().length, "a config executed after the script is put right", off()); ok(s.warm === false && s.warmEnds === 1, "the warmup is ended, once", [s.warm, s.warmEnds]); ok(D.game.phase === "battle" && [...D.players.values()].every((p) => p.deployed), "and the battle runs", D.game.phase);
    s.newRound(); ok(off().length > 5, "(the round brings it back)", off()); s.run(3); ok(!off().length, "put right again", off()); const n = s.counts.cmd || 0; s.run(20); ok((s.counts.cmd || 0) - n < 4, "nothing is sent once it is right", (s.counts.cmd || 0) - n);
    D.game.tickets[T] = 0; s.run(1); ok(D.game.over, "over"); ok(s.cvars.mp_ignore_round_win_conditions === 0, "the end of a round is not held up by it", s.cvars.mp_ignore_round_win_conditions); end(s);
  },
  // 3, 23: people are still loading when the first battle starts
  async "03_tickets_grow"() {
    const s = await stand(4), D = s.D, C = D.CONFIG, g = D.game, per = C.TICKETS.PER, sp = C.SMALL.PER; ok(g.full === C.SMALL.BASE + 2 * sp && g.small, "four men: a small battle", g.full); D.loseTicket(T, 5); const e = g.tickets[T]; for (let i = 4; i < 12; i++) s.join(i, false); s.run(8); ok(g.full === C.SMALL.BASE + 6 * sp && g.tickets[T] >= e + 4 * sp - 3, "eight more while it is young: their share for both sides", [g.full, g.tickets]);
    for (let i = 12; i < 24; i++) s.join(i, false); s.run(30); ok(!g.small && g.full === C.TICKETS.BASE + 12 * per, "24: five flags and the tickets of a full battle", [g.small, g.full]); s.age(C.TICKETS.YOUNG + 5); const f = g.full; for (let i = 24; i < 32; i++) s.join(i, false); s.run(10); ok(g.full === f, "not any more once it is old", g.full); for (let i = 8; i < 32; i++) s.leave(i); s.run(5); ok(g.full === f && !g.small, "and never less"); end(s);
  },
  // 4: a class asked for in the field, then another one chosen in the briefing room
  async "04_class_choice"() {
    const s = await stand(12), D = s.D, p = s.P(5); s.chat(5, "!sniper"); ok(p.clsNext === "sniper", "asked for"); s.die(5); s.run(3, () => s.inLobby(5) && s.pw(5).hp > 0 && p.cls === "sniper"); s.run(0.7); ok(p.cls === "sniper" && !p.clsNext, "due in the briefing room", [p.cls, p.clsNext]); s.press(5, KEY.ATTACK); const c = p.cls; ok(c !== "sniper", "he takes the next one", c); s.run(20, () => p.deployed); s.run(0.2); ok(p.cls === c, "and gets what he chose last", [p.cls, c]); end(s);
  },
  // 5: a driver who is away, his tank between walls
  async "05_afk_driver"() {
    const s = await stand(6, { config: TK }), v = s.tank("w1"), p = s.P(1); ok(s.sit(1, v, 0), "drives"); s.D.CONFIG.AFK.TIME = 3; const w = s.solids.filter((h) => h !== v.ent.hull).slice(0, 1); w.forEach((h) => { h.solid = [600, 600, 0, 300]; h.pos = { ...v.pose.pos }; }); s.run(4.2); ok(p.afk && p.seat, "marked, no room to get out"); s.run(9); ok(!p.seat && !p.deployed && s.inLobby(1), "tried again, then home", [!!p.seat, p.deployed]); s.D.CONFIG.AFK.TIME = 9999; end(s);
  },
  // 6: from a seat to the briefing room and out again without a new body
  async "06_fresh_deploy"() {
    const s = await stand(8), D = s.D, p = s.P(1); p.eng = { mines: 0 }; s.pw(1).hp = 23; p.deployed = false; ok(D.deploy(p, s.pw(1)) === true, "deploys"); ok(s.pw(1).hp === 100 && p.eng === null, "with full health and a full load", [s.pw(1).hp, p.eng]); end(s);
  },
  // 7: the E of an earlier ride
  async "07_seat_key"() {
    const s = await stand(6, { config: TK }), v = s.tank("w1"), D = v.data; s.sit(1, v, 0); D.use0 = 1; D.use1 = 1; s.sit(3, v, 1); ok(D.use0 === 0 && D.use1 === 0, "a new man starts both timers anew", [D.use0, D.use1]); D.use1 = 5; s.D.vehLeave(s.P(3), s.pw(3), "key"); ok(D.use1 === 0, "one who leaves too"); s.run(1); ok(s.P(1).seat && s.P(1).seat.i === 0, "the driver was not moved by it"); end(s);
  },
  // 8: a gun picked up from the ground
  async "08_found_gun"() {
    const s = await stand(6, { config: TK }), v = s.tank("w1"), w = s.pw(1); w.weapons = w.weapons.filter((q) => q.n !== "weapon_mp5sd"); w.GiveNamedItem("weapon_ak47", true); w.weapons.find((q) => q.n === "weapon_ak47").clip = 11; ok(s.sit(1, v, 0) && w.weapons.every((q) => q.n === s.D.CONFIG.TANK.XHAIR_GUN && !q.clip && !q.reserve), "aboard, nothing in the hands but the empty pistol for his crosshair"); s.D.vehLeave(s.P(1), w, "key"); s.run(0.4); const g = w.weapons.find((q) => q.n === "weapon_ak47"); ok(!s.P(1).seat && g && g.clip === 11, "the gun he found is still his", s.guns(1)); end(s);
  },
  // 9: taken tubes hang on the rack again, at the rack
  async "09_rack_tubes"() {
    const s = await stand(4), q = s.k.laRacks.find((x) => x.home.some((t) => t.ent)), at = q.home.map((t) => t.ent && { ...t.ent.pos }), away = () => q.home.filter((t, i) => t.ent && Math.hypot(t.ent.pos.x - at[i].x, t.ent.pos.y - at[i].y, t.ent.pos.z - at[i].z) > 1).length; ok(!!q, "a rack with tubes");
    s.put(1, q.pos.x + 50, q.pos.y); q.tubes = 0; const g = s.k.laRacks.indexOf(q); void g; s.reload(); s.run(1); const q2 = s.k.laRacks.find((x) => x.id === q.id); ok(q2.tubes === 0, "a reload keeps it empty", q2.tubes); q2.home.forEach((t) => { if (t.ent) t.ent.pos = { x: 0, y: 0, z: s.L.map.park_z }; });
    s.reload(); s.run(1); const q3 = s.k.laRacks.find((x) => x.id === q.id); ok(q3.home.every((t, i) => !t.ent || Math.hypot(t.pos.x - at[i].x, t.pos.y - at[i].y, t.pos.z - at[i].z) < 1), "and knows where they hang although they are parked", q3.home.map((t) => t.pos)); s.D.resetRound(true); s.run(1); q.home = q3.home; const q4 = s.k.laRacks.find((x) => x.id === q.id); ok(q4.tubes === s.D.CONFIG.LAUNCHER.RACK.TUBES, "a restart by the script alone fills it", q4.tubes); q.home = q4.home; ok(away() === 0, "and they are back in their place", away()); end(s);
  },
  // 11: a whole side deploys in one wave, twice as many as the flag has places for
  async "11_no_stacks"() {
    const s = await stand(64, { stackOk: false }), D = s.D, f = s.flag("c"); f.owner = CT; s.bare(); for (let i = 1; i < 64; i += 2) { s.P(i).spawnSel = "c"; s.D.scriptKill(s.pw(i), undefined, "x"); } s.run(16); const men = []; for (let i = 1; i < 64; i += 2) if (s.P(i).deployed) men.push(s.pw(i).pos);
    let bad = 0; men.forEach((a, i) => men.forEach((b, j) => { if (j > i && Math.abs(a.x - b.x) < 31 && Math.abs(a.y - b.y) < 31) bad++; })); ok(men.length >= 30 && !bad, "32 men, nobody inside another", [men.length, bad]); ok(s.st("flagSpawns") > 5, "many of them at the flag", s.st("flagSpawns")); end(s);
  },
  // 13: a map with fewer HUD copies than the config says
  async "13_hud_copies"() { const s = await stand(12, { hudCopies: 2 }); s.run(3); ok([0, 1, 5, 11].every((i) => s.text(i, "cf_tk_e") !== ""), "everybody has a screen", [0, 1, 5, 11].map((i) => s.text(i, "cf_tk_e"))); ok(new Set([0, 1, 2, 3].map(s.k.hqCopy)).size === 2, "spread over the copies there are"); end(s); },
  // 16: a rocket whose shooter is dead when it lands
  async "16_dead_shooter"() {
    const s = await stand(12), D = s.D; s.put(1, -900, 1110); s.put(0, 900, 1110); s.put(2, 900, 1160); s.run(0.1); s.bare(); D.pjFire({ kind: "rocket", pos: { x: -800, y: 1110, z: 60 }, dir: { x: 1, y: 0, z: -0.012 }, by: 1, team: CT }); s.run(0.1); s.D.scriptKill(s.pw(1), undefined, "x"); s.run(4); ok(s.pw(0).hp < 100 || s.pw(2).hp < 100 || s.st("blasts") > 0, "it still goes off", [s.pw(0).hp, s.pw(2).hp]); end(s);
  },
  // 17: recorders are no players
  async "17_recorders"() { const s = await stand(6, { wait: 1 }); for (const [i, n] of [[10, "SourceTV"], [12, "Slime Demo Recorder"]]) s.join(i, false, T, n); s.run(8); ok(s.P(10).bot && s.P(12).bot, "counted as bots", [s.P(10).bot, s.P(12).bot]); ok(!s.hud.get(10) || !s.hud.get(10).size, "no HUD calls for them"); end(s); },
  // 18: the sky is no wall
  async "18_sky"() {
    const s = await stand(4), D = s.D, n = s.st("blasts"), up = { x: 0.2, y: 0, z: 0.98 }; for (const kind of ["shell", "rocket"]) D.pjFire({ kind, pos: { x: 0, y: 0, z: s.L.map.sky_z - 900 }, dir: up, by: 1, team: CT }); s.run(4); ok(s.st("skyHits") === 2 && s.st("blasts") === n && !D.PJ.list.length, "a shell and a rocket that meet it just end", [s.st("skyHits"), s.st("blasts") - n, D.PJ.list.length]); end(s);
  },
  // 21: one seat a capture, for the man who did the work, and it runs out
  async "21_one_seat"() {
    const s = await stand(24), D = s.D, b = s.flag("b"), who = () => [...D.players.values()].filter((p) => p.stk.token).map((p) => p.slot), take = (first, rest) => { s.put(first, b.pos.x, b.pos.y); s.run(3); rest.forEach((i, n) => s.put(i, b.pos.x + 60 + n * 45, b.pos.y)); s.run(40, () => b.owner === CT); s.run(0.2); };
    s.age(300); b.owner = 0; take(3, [1, 5, 7]); ok(b.owner === CT && !who().length, "a neutral flag gives none", who()); b.owner = T; s.age(100); s.run(0.1); take(3, [1, 5, 7]); ok(!who().length, "none in the first three minutes", who());
    for (const i of [1, 3, 5, 7]) s.put(i, 0, 1000 + i * 40); s.run(1); b.owner = T; s.age(300); take(3, [1, 5, 7]); ok(who().join() === "3", "from the enemy: the one who stood there longest", who()); D.stkGrant(s.P(9), "gunship"); ok(who().join() === "3" && !s.P(9).stk.due.includes("gunship"), "one a side at a time", who()); ok(D.stkGrant(s.P(0), "gunship") && who().join() === "0,3", "the other side has its own", who());
    s.run(D.CONFIG.STREAK.SEAT + 2); ok(!who().includes(3), "not used for 90 s: over", who()); const q = s.P(11), n = q.streak; D.hurt(s.pw(0), 999, s.pw(11), 64, "g105"); s.run(0.1); ok(s.pw(0).hp <= 0 && q.streak === n, "a kill with the gunship's guns is no streak", [n, q.streak]); end(s);
  },
  // 22: men on the pad do not keep a tank away
  async "22_pad_blocked"() {
    const s = await stand(12, { config: (C) => { TK(C); C.TANK.RULE.RESPAWN = C.SMALL.TANK.RESPAWN = 3; C.TANK.RULE.WRECK = 0.5; } }), v = s.tank("e1"), h = v.home0.at, P = s.D.CONFIG.TANK.PAD; s.D.vehKill(v, 1, "x"); s.put(4, h[0], h[1]); s.put(6, h[0] + 60, h[1] + 20); s.put(1, h[0], h[1] - 60); s.put(8, h[0], h[1] + 170); s.run(3.6); ok(v.state !== "ready" && s.say(4) === "STAND CLEAR", "they are asked away", [v.state, s.say(4)]); s.run(P.ASK + 1.5); ok(v.state === "ready", "then it comes all the same", v.state);
    const out = [4, 6, 1].filter((i) => s.pw(i).hp > 0 && s.k.TC.inHull(v.data.V, s.pw(i).pos.x, s.pw(i).pos.y, s.pw(i).pos.z, 0)); ok(!out.length && [4, 6, 1].every((i) => s.pw(i).hp > 0), "nobody is inside it, nobody is dead", [out, [4, 6, 1].map((i) => s.pw(i).hp)]); ok(near(s.pw(8).pos.y, h[1] + 170, 2), "a man 170 u away is left alone"); end(s);
  },
  // a tank fresh from its pad, and one that is only sat in (review of the design, group 1)
  async "22b_pad_rules"() {
    const s = await stand(12, { config: TK }), v = s.tank("w1"), D = s.D, C = D.CONFIG.TANK; ok(D.vehDamage(v, 200, 2, "shell") === 0 && v.hp === v.hpMax, "nobody hurts it on its pad"); s.sit(1, v, 0); s.run(C.PAD.SAFE_S + 1); ok(D.vehDamage(v, 200, 2, "shell") === 200, "10 s after he got in they do"); v.hp = v.hpMax;
    s.D.vehLeave(s.P(1), s.pw(1), "key"); s.run(0.5); s.tp(v, -2420, 0, 0); s.sit(1, v, 0); s.run(20, () => { s.key(1, KEY.LEFT, 0.1); return false; }); ok(!!s.P(1).seat, "20 s at home: still his"); s.run(C.HOG.BASE - 18, () => { s.key(1, KEY.LEFT, 0.1); return !s.P(1).seat; }); ok(!s.P(1).seat, "40 s in his own base in a whole tank: out", !!s.P(1).seat); s.run(0.3); ok(!s.sit(1, v, 0) && s.sit(3, v, 0), "others first", s.say(1)); end(s);
  },
  // 24: with few men the round is as long as with many: fewer tickets, three flags, a drain from two flags on
  async "24_small_battle"() {
    const s = await stand(10), D = s.D, C = D.CONFIG, g = D.game, f = (k) => D.flags.find((q) => q.id === k); ok(g.small && g.full === C.SMALL.BASE + 5 * C.SMALL.PER && D.flags.filter((q) => q.active).length === 3, "10 men: three flags, tickets of a small battle", [g.full]);
    for (const c of s.men()) s.put(c.slot, 0, 1110 + c.slot * 60); f("b").owner = CT; f("c").owner = CT; const t0 = g.tickets[T], c0 = g.tickets[CT]; s.run(60); ok(near(t0 - g.tickets[T], C.SMALL.BLEED * 5, 1.1) && g.tickets[CT] === c0, "two flags: BLEED x 5 a minute", [t0 - g.tickets[T], C.SMALL.BLEED * 5]); end(s);
  },
  // 25: the count in the enemy's base is seen, runs back slowly and cannot be reset with one step
  async "25_enemy_base"() {
    const s = await stand(8), D = s.D, I = D.CONFIG.SAFE.INTRUDER, b = s.L.bases.e.at, go = (inn) => s.put(3, inn ? b[0] : 0, inn ? b[1] + 260 : 1000); go(true); s.run(2); ok(/^LEAVE  [345]$/.test(s.say(3)), "the seconds he has", s.say(3)); go(false); s.run(0.6); go(true); s.run(2); go(false); s.run(0.6); go(true); s.run(I - 3.2); ok(s.pw(3).hp <= 0 || !s.P(3).deployed, "in and out does not start it anew", D.players.get(3).safe.enemyT);
    s.L.bases.e.zone = undefined; end(s);
  },
  // 26: nobody is taken out of a fight
  async "26_where_he_boards"() {
    const s = await stand(24), D = s.D, p = s.P(1), T0 = D.CONFIG.GUNSHIP.TIME; s.age(300); s.put(1, 300, 1110); D.stkGrant(p, "gunship"); s.press(1, F); ok(!s.k.GS, "a touch of F is not enough"); s.press(1, F, 0.7); ok(!!s.k.GS && s.k.GS.want === 1, "held: called", s.say(1)); s.run(T0.SIREN + T0.IN - T0.BOARD + 1); ok(!p.seat && near(s.pw(1).pos.x, 300, 5), "in the field: he stays there", [!!p.seat, s.pw(1).pos.x]); ok(s.say(1) === "GO TO A FLAG", "and is told where to go", s.say(1));
    const f = s.flag("c"); f.owner = CT; s.put(1, f.pos.x + 40, f.pos.y); s.run(1); ok(p.seat && p.seat.v && p.seat.v.kind === "gunship", "at an own flag he goes aboard"); end(s);
    const q = await stand(24), P = q.P(1); q.age(300); q.put(1, 300, 1110); q.D.stkGrant(P, "gunship"); q.press(1, F, 0.7); ok(q.k.GS.want === 1 && !P.stk.token, "called"); q.press(1, F); ok(q.k.GS.want !== 1 && P.stk.token, "F again gives the seat back, and it is his to take once more", [q.k.GS.want, P.stk.token]); end(q);
  },
  // 27: E at a damaged tank
  async "27_get_in_or_repair"() {
    const s = await stand(8, { config: TK }), v = s.tank("w1"), p = s.P(1), rear = () => { const S1 = v.data.S; s.put(1, S1.x - S1.c * 185, S1.y - S1.s * 185); s.pw(1).eye = { pitch: 0, yaw: S1.yaw, roll: 0 }; s.run(0.4); }; v.hp = 500; rear(); ok(/REPAIR|TANK/.test(p.ptText), "a word at its rear", p.ptText); s.press(1, KEY.USE); s.run(0.2); ok(!!p.seat && p.seat.v === v, "a short E gets in", p.ptText); s.D.vehLeave(p, s.pw(1), "deploy"); v.hp = 500; rear(); s.key(1, KEY.USE, 3); s.run(3.1); ok(!p.seat && v.hp > 500, "a held E repairs", [!!p.seat, v.hp]); end(s);
  },
  // 28: missiles that a flare drew off do not close the lock for the rest of the flight
  async "28_missile_limit"() {
    const s = await stand(24), D = s.D; s.age(300); D.stkGrant(s.P(0), "gunship"); s.put(0, s.L.bases.e.at[0], s.L.bases.e.at[1]); s.press(0, F, 0.7); s.run(30, () => s.k.GS && s.k.GS.st === "station"); const G = s.k.GS, M = D.CONFIG.GUNSHIP.MISSILE.MAX_SORTIE; ok(!!G, "on station"); G.msSeen = 20; ok(s.k.gsMissileOk(), "twenty seen, none hit: the next one may go"); G.v.hp = 1e6; G.v.hpMax = 1e6; for (let i = 0; i < M; i++) s.k.gsDamage(200, 1, "missile"); ok(!s.k.gsMissileOk(), "the limit is on hits", G.msHits); end(s);
  },
  // 29: a bay that is nobody's
  async "29_neutral_bay"() { const s = await stand(6, { config: TK }), v = s.tank("w1"), b = s.L.bays.find((q) => !q.side); ok(!!b, "there is one"); s.sit(1, v, 0); s.tp(v, b.at[0], b.at[1], 0); v.hp = 400; v.hitAt = -99; s.run(6); ok(v.hp > 420, "it repairs either side", v.hp); end(s); },
  // 31: the weighty line stays, the light one waits
  async "31_announcements"() { const s = await stand(6); s.run(5); const p = s.P(1), t = () => s.text(1, "cf_ann_title"); s.k.announce(p, "ENEMY GUNSHIP", "", "warn", 4, 3); s.run(0.3); s.k.announce(p, "B TAKEN", "", "good", 3, 1); s.run(0.3); ok(t() === "ENEMY GUNSHIP", "a flag does not wipe out the gunship", t()); s.run(4.2); ok(t() === "B TAKEN", "it comes after it", t()); s.k.announce(p, "GUNSHIP DOWN", "", "good", 4, 3); s.run(0.3); ok(t() === "GUNSHIP DOWN", "the other way round at once", t()); end(s); },
  // 32: the way out for a tank that is stuck is no short cut
  async "32_no_free_ride"() {
    const s = await stand(6, { config: TK }), v = s.tank("w1"); s.sit(1, v, 0); s.tp(v, -1510, 300, 90); s.run(0.2); const x = { ...v.pose.pos }; for (let i = 0; i < 24; i++) { s.key(1, i & 1 ? KEY.BACK : KEY.FORWARD, 0.4); s.run(0.4); } ok(s.st("tankFreed") === 0 && Math.hypot(v.pose.pos.x - x.x, v.pose.pos.y - x.y) < 120, "swaying in the open moves nobody", [s.st("tankFreed"), v.pose.pos.x - x.x]); end(s);
  },
  // 33: the start of a round and a reload of the script are spread over ticks
  async "33_staged_start"() {
    const cr = makeCrews(), s = await stand(64, { still: false, onTick: cr.tick, keepCounts: true }), D = s.D; cr.bind(s); s.run(20); const top = () => { const i = s.perTick.reduce((b, x, k, a) => (x[0] > a[b][0] ? k : b), 0), c = (s.countLog || [])[i] || {}; return [s.perTick[i][0], Object.entries(c).sort((a, b) => b[1] - a[1]).slice(0, 4).map((x) => x.join(" ")).join(", ")]; };
    s.zero(); s.countLog = []; s.newRound(); s.run(2); const a = top(); ok(a[0] <= 800, "a new round: at most 800 calls in a tick", a); ok(!s.k.bootQ.length, "every part is in"); s.run(12); ok([...D.players.values()].filter((p) => p.deployed).length > 50 && D.tkAll.length === 4, "and everybody plays", D.tkAll.length); s.run(20); const t = { ...D.game.tickets }, own = D.flags.map((f) => f.owner).join();
    s.zero(); s.countLog = []; s.reload(); s.run(2); const b = top(); ok(b[0] <= 800, "a reload in the middle: at most 800", b); ok(D.flags.map((f) => f.owner).join() === own && Math.abs(D.game.tickets[T] - t[T]) < 12, "the battle goes on", [own, D.flags.map((f) => f.owner).join()]); ok(s.run(16, () => [...D.players.values()].filter((p) => p.deployed).length > 45), "with its men"); console.log("       new round " + a[0] + " calls, reload " + b[0]); end(s);
  },
  // 37: the performance line without a sort over thousands of samples
  async "37_perf_line"() {
    const s = await stand(2), k = s.k, P = s.D.perf; P.n = 0; P.hist.fill(0); P.hand = 0; for (let i = 0; i < 1000; i++) k.perfTick(i < 985 ? 1.1 : 9.9); ok(near(k.perfPct(0.5), 1.25, 0.26) && near(k.perfPct(0.99), 10, 0.3), "percentiles from the counters", [k.perfPct(0.5), k.perfPct(0.99)]); P.hand = 5; k.perfTick(1); ok(P.max >= 6, "time in events counts to the next tick", P.max); end(s);
  },
  // v16: CS2 deletes a cache prop it does not like (prop_dynamic with a model that has propdata). The models of the others still count
  async "38_cache_hole"() {
    const s = await stand(2, { cache: ["a/one.vmdl", null, "a/three.vmdl"] }), M = s.k.cachedModels; ok(M.has("a/one.vmdl") && M.has("a/three.vmdl"), "the ones after the hole are known", [...M]); end(s);
  },
  // the guest of another addon was knifed: input guest_hurt (src/83_guest.js)
  async "39_guest_hurt"() {
    const s = await stand(8), D = s.D, g = D.game, guest = s.newEnt("mittens", "prop_dynamic"), ours = s.newEnt("cf_x", "prop_dynamic"), other = s.newEnt("mittens", "func_button"), hurt = (i, by) => s.inputs.guest_hurt({ activator: i === undefined ? undefined : s.pw(i), caller: by }), up = (i) => { s.run(20, () => s.P(i).deployed && s.pw(i).hp > 0); s.bare(); }, p = s.P(1), foe = [0, 2, 4].find((i) => s.P(i).team !== p.team);
    const t0 = g.tickets[p.team]; for (const c of [undefined, ours, other]) hurt(1, c); ok(s.pw(1).hp === 100, "nobody, one of ours, another class: nothing happens", s.pw(1).hp); hurt(undefined, guest); hurt(2, guest); up(2);
    s.pw(1).TakeDamage({ damage: 60, damageTypes: 2, attacker: s.pw(foe), inflictor: s.pw(foe), weapon: s.pw(foe).weapons[0] }); ok(p.dmgBy.size === 1, "(an enemy hurt him before)"); const f = s.P(foe), now = () => JSON.stringify([f.rk, f.streak, s.st("assists")]), was = now(), t1 = g.tickets[p.team];
    hurt(1, guest); ok(s.pw(1).hp === 0 && !p.deployed, "dead in the same tick"); ok(g.tickets[p.team] === t1, "the first time costs no ticket", [t1, g.tickets[p.team]]); ok(now() === was, "no kill, no assist", [was, now()]);
    ok(s.k.feedLines.some((q) => q.text === p.name + " hurt Mittens."), "one line for everybody", s.k.feedLines.map((q) => q.text)); hurt(1, guest); ok(s.st("guestKills") === 2, "a dead man is not killed again", s.st("guestKills"));
    up(1); const t2 = g.tickets[p.team]; hurt(1, guest); ok(s.pw(1).hp === 0 && t2 - g.tickets[p.team] === D.CONFIG.TICKETS.DEATH, "the second time costs the normal ticket", [t2, g.tickets[p.team]]); up(1); const t3 = g.tickets[p.team]; s.die(1, foe); ok(t3 - g.tickets[p.team] === D.CONFIG.TICKETS.DEATH, "and an ordinary death too");
    s.run(20, () => s.pw(1).hp > 0); p.deployed = false; const hp = s.pw(1).hp; hurt(1, guest); ok(s.pw(1).hp === hp, "in the briefing room: not our matter"); s.newRound(); s.run(12); up(1); const t4 = g.tickets[p.team]; hurt(1, guest); ok(s.pw(1).hp === 0 && g.tickets[p.team] === t4, "free again in the next round", [t4, g.tickets[p.team]]); end(s);
  },
};
for (const n of want.length ? Object.keys(S).filter((k) => want.some((w) => k.startsWith(w))) : Object.keys(S)) { cur = n; const t = performance.now(), f0 = failed.length; try { await S[n](); } catch (e) { ok(false, "threw", String(e && e.stack || e).slice(0, 600)); } console.log((failed.length > f0 ? "FAILED " : "ok     ") + n + "  " + ((performance.now() - t) / 1000).toFixed(1) + " s"); }
console.log((failed.length ? failed.length + " FAILED of " : "all ") + checks + " checks" + (failed.length ? "" : " green (simulated)")); process.exit(failed.length || !checks ? 1 : 0);
