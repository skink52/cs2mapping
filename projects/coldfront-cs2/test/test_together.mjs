// How the systems act together: two things in the same second (a seat and a death, a flag and a prompt, the end of both sides, a round and the next one).
//   node test/test_together.mjs [<scenario>...] [seeds=n] [map=out/real/layout.json]     map: for the fuzz alone. fuzz: men with random keys, seats, deaths, side changes, leavers and round ends; the rules every tick must keep
// AI-generated (Claude) for skink52. Everything here is simulated.
import fs from "node:fs"; import path from "node:path";
import { makeSim, KEY, ROOT } from "./engine.mjs"; import { synth } from "./layout_synth.mjs"; import { mapOf } from "./mapfile.mjs";
const argv = process.argv.slice(2), want = argv.filter((a) => !/=|^tell2?$/.test(a)), SEEDS = +((argv.find((a) => a.startsWith("seeds=")) || "seeds=3").slice(6)), MAP = (argv.find((a) => a.startsWith("map=")) || "").slice(4), T = 2, CT = 3, F = KEY.LOOK_AT_WEAPON;
let n = 0, cur = ""; const failed = [], ok = (c, t, x) => { n++; if (!c) { const s = cur + ": " + t + (x === undefined ? "" : " (" + JSON.stringify(x) + ")"); failed.push(s); console.log("  FAIL " + s); } return !!c; };
const TAIL = "\nglobalThis.__t = { TC, tkAll, taApply, tkPose, grHeight, v3, bkAll, laRacks, laPicks, mines, laGive, laDrop, gsCall, gsDamage, gsWhy, get GS() { return GS; }, get gsSide() { return gsSide; }, crateKey, crateEnd, crates, enStock, stkEnd, forget, stkPick, dropAll, sideCount, safeSpot, PJ, laDue, blastWait, vehRespawn, gsCancel };\n";
async function stand(men, o = {}) {
  const src = o.map ? mapOf(path.resolve(o.map)) : synth(), layout = o.map ? src.layout : JSON.parse(JSON.stringify(src.L)); if (!o.map) layout.bikes = [["w1", -2300, 420, 0], ["w2", -2300, 490, 0], ["e1", 2300, 420, 180], ["e2", 2300, 490, 180]].map(([id, x, y, yaw]) => ({ id, side: id[0], at: [x, y, 0], yaw }));
  const s = await makeSim({ still: true, seed: o.seed || 3, stackOk: true, layout, boxes: src.boxes, ground: src.ground, ...o, fake: { "90_main.js": fs.readFileSync(path.join(ROOT, "src", "90_main.js"), "utf8") + TAIL },
    config: (C) => { C.PHASE.PREP_FIRST = 1; C.PHASE.PREP = 1; C.PHASE.END = 2; C.PHASE.ROUND = 9999; C.AFK.TIME = 9999; C.LAUNCHER.BOT.ON = false; C.TANK.RULE.FIRST = C.SMALL.TANK.FIRST = C.BIKE.RULE.FIRST = 1; C.SAFE.INTRUDER = 9999; if (o.config) o.config(C); } });
  s.k = globalThis.__t; s.start(); s.fill(men, o.humans === undefined ? men : o.humans); s.run(o.wait === undefined ? 8 : o.wait); s.bare = () => { for (const p of s.D.players.values()) p.safe.until = -1; }; s.bare();
  s.pw = (i) => s.ctls[i].pawn; s.P = (i) => s.D.P(i); s.guns = (i) => s.pw(i).weapons.map((w) => w.n.slice(7)); s.say = (i) => s.text(i, "cf_toast_text"); s.press = (i, b, secs) => { s.key(i, b, secs || 0.06); s.run((secs || 0.06) + 0.08); };
  s.look = (i, pitch, yaw) => { s.pw(i).eye = { pitch, yaw: yaw || 0, roll: 0 }; }; s.tank = (id) => s.k.tkAll.find((v) => v.id === id); s.flag = (id) => s.D.flags.find((f) => f.id === id);
  s.die = (i, by) => { const A = by === undefined ? undefined : s.pw(by); return s.pw(i).TakeDamage({ damage: 999, damageTypes: 2, attacker: A, inflictor: A, weapon: A && A.weapons[0] }); }; s.age = (secs) => { s.D.game.start = s.time - secs; };
  return s;
}
const end = (s) => { const f = s.done(); ok(!f.length, "no engine failures", f.slice(0, 5)); };

const S = {
  // the word MINE only where one may be laid
  async mine_word() {
    const s = await stand(8), D = s.D, p = s.P(1), base = s.k.safeSpot(CT).pos; p.cls = "support"; p.eng = null;
    s.put(1, base.x, base.y); s.look(1, 70); s.run(0.5); const inBase = p.ptText; s.key(1, KEY.USE, 1.8); s.run(1.9); ok(inBase === "" && !D.stats.mines, "own base: no word for what is refused", [inBase, s.say(1)]);
    s.put(1, 0, 1110); s.run(0.6); ok(p.ptText === "(HOLD)  MINE", "in the street it is offered", p.ptText); s.key(1, KEY.USE, 1.8); s.run(1.9); ok(s.k.mines.length === 1, "and laid", [s.k.mines.length, s.say(1)]);
    s.run(0.5); ok(p.ptText === "", "not a second one on top of it", p.ptText); end(s);
  },
  // a reward that would give what he still carries waits
  async grenades_twice() {
    const s = await stand(8), D = s.D, p = s.P(1); p.cls = "medic"; p.kit = "rifle"; s.put(1, 0, 1110); D.stkAdd(p, 3); s.press(1, F); ok(s.guns(1).includes("hegrenade") && s.guns(1).includes("smokegrenade"), "first load", s.guns(1)); s.press(1, F); const boxes = s.k.crates.length;
    D.stkAdd(p, 2); ok(p.stk.due.join() === "grenades", "at five a MEDIC earns a second load", p.stk.due); s.press(1, F); ok(p.stk.due.join() === "grenades", "with both still in his pouch F does not use it up", [p.stk.due, boxes]);
    const w = s.pw(1); w.weapons = w.weapons.filter((q) => !/hegrenade|smoke/.test(q.n)); s.press(1, F); ok(s.guns(1).includes("hegrenade") && !p.stk.due.length, "thrown: now it does", [s.guns(1), p.stk.due]); end(s);
  },
  // the man who waits for the seat of a gunship that is shot down, and the one who comes too late
  async gunship_waiter() {
    const s = await stand(16, { config: (C) => { C.SMALL.PER_SIDE = 3; } }), D = s.D, p = s.P(1), k = s.k; s.age(400); p.stk.token = true; p.stk.due = ["gunship"]; ok(D.callGunship(p), "called"); s.put(1, 0, 1110); D.flags.forEach((f) => { f.owner = 0; }); s.run(60, () => k.GS && k.GS.st === "station"); s.run(1); ok(k.GS.want === 1 && !p.stk.token, "he is far out, his seat waits"); k.gsDamage(9999, 0, "aa"); s.run(0.3);
    ok(k.GS && k.GS.st === "crash" && p.stk.token, "shot down before he was aboard: the reward is still his", [p.stk.token, p.stk.due]); s.run(20);
    const q = s.P(0); q.stk.token = true; q.stk.due = ["gunship"]; k.gsSide[T].next = 0; ok(D.callGunship(q), "the other side's", k.gsWhy(q)); s.put(0, 0, 1000); s.run(60, () => k.GS && k.GS.st === "station" && k.GS.want < 0); s.run(0.3); ok(s.say(0) === "SEAT GIVEN UP", "too late for his seat: he is told", s.say(0)); end(s);
  },
  // a box is never put into a tank: nobody would see it there
  async box_and_tank() {
    const s = await stand(8), D = s.D, k = s.k, p = s.P(1), v = s.tank("w1"), P = v.pose, L = P.B.l, W = v.data && 73, at = (d) => [P.pos.x + L.x * d, P.pos.y + L.y * d]; p.cls = "medic"; const [x, y] = at(W + 34); s.put(1, x, y); s.look(1, 10, Math.atan2(-L.y, -L.x) * 57.2958); s.run(0.4); s.press(1, F); const c = k.crates[0];
    ok(!c || !D.vehHit({ x: c.pos.x, y: c.pos.y, z: c.pos.z + 60 }, { x: c.pos.x, y: c.pos.y, z: c.pos.z + 1 }, { team: 0, r: 2 }), "not inside the hull", c && c.pos); ok(!c && s.say(1) === "NO ROOM" && p.crateNext < s.time, "he is told, and no wait begins", [s.say(1), p.crateNext]);
    s.look(1, 10, Math.atan2(L.y, L.x) * 57.2958); s.run(0.2); s.press(1, F); ok(k.crates.length === 1, "away from it there is room", s.say(1)); end(s);
  },
  // the word of a thing behind a wall goes after one try, and the thing on his own side of the wall gets its turn
  async word_through_wall() {
    const s = await stand(8), D = s.D, q = s.k.laRacks.find((x) => x.kind === "at" && !x.flag && x.side === "w"), p = s.P(1), P = q.pos; p.cls = "rifleman"; let to = null; for (const [x, y] of [[75, 0], [-75, 0], [0, 75], [0, -75]]) if (s.freeAt(P.x + x, P.y + y, P.z, 17)) { to = [P.x + x, P.y + y]; break; }
    s.put(1, to[0], to[1]); s.look(1, 0, Math.atan2(P.y - to[1], P.x - to[0]) * 57.2958); s.run(0.3); ok(p.ptText === "ROCKET", "the word", p.ptText); const w = { valid: true, pos: { x: P.x + (to[0] - P.x) * 0.72, y: P.y + (to[1] - P.y) * 0.72, z: P.z }, ang: { yaw: 0 }, solid: to[0] === P.x ? [40, 2, 0, 90] : [2, 40, 0, 90] }; s.solids.push(w); s.press(1, KEY.USE); s.run(0.3); ok(!p.held && p.ptText === "", "refused through the wall: the word goes", p.ptText); w.valid = false; s.run(3.1); ok(p.ptText === "ROCKET", "and is asked again after a moment", p.ptText); s.press(1, KEY.USE); ok(!!p.held, "no wall: he has the tube"); end(s);
  },
  // a tank's driver has a crosshair of his own: ours stays away, and the watch over the panels does not put it up once a second
  async driver_crosshair() {
    const s = await stand(8), D = s.D, v = s.tank("w1"); D.vehEnter(s.P(1), s.pw(1), v, 0); s.run(4); let up = 0; const g0 = D.stats.hudGuard || 0; for (let i = 0; i < 640; i++) { s.step(); if (s.P(1).xhOk && s.shows(1, "cf_xh")) up++; } ok(!!s.P(1).xhOk, "he has his own"); ok(!up && (D.stats.hudGuard || 0) - g0 < 2, "ours is never up in 10 s", [up, (D.stats.hudGuard || 0) - g0]); end(s);
  },
  // a man leaves in the ticks between "deploy" and his place, and another gets his slot: the new one is not put out there in his name
  async slot_changes_hands() {
    let seen = 0, wrong = []; for (const slot of [9, 11, 12, 13, 14, 15]) { const s = await stand(16), D = s.D; s.die(slot, slot ^ 1); s.run(30, () => D.P(slot) && D.P(slot).deployDue); if (D.P(slot).deployDue) { seen++; s.leave(slot); s.join(slot, false); for (let i = 0; i < 24; i++) { s.step(); if (!D.P(slot).deployed && !s.inLobby(slot)) { wrong.push([slot, i]); break; } } } if (slot === 15) end(s); }
    ok(seen > 2, "caught in between", seen); ok(!wrong.length, "never out there without being deployed", wrong);
  },
  // both sides at their last ticket: who was out first has lost
  async last_tickets() {
    for (const [gap, first] of [[4, CT], [4, T]]) {
      const s = await stand(8), D = s.D, g = D.game; while ((D.TICK & 15) !== 6) s.step(); g.tickets[T] = g.tickets[CT] = 1; const a = first === T ? 0 : 1, b = 1 - a; s.die(a, b); for (let i = 0; i < gap; i++) s.step(); s.die(b, a + 2); s.run(1);
      ok(g.over && g.winner === (first === T ? CT : T), "the side whose last ticket went first has lost", [g.winner, g.end && g.end.title, g.end && g.end.sub]); end(s);
    }
  },
  // a tank comes back to a park where a bike of its own side stands with its riders
  async bike_on_pad() {
    const s = await stand(8), D = s.D, k = s.k, v = s.tank("w1"), b = k.bkAll.find((q) => q.team === CT && q.state !== "none"); D.vehKill(v, -1, "test"); s.run(1); ok(!!b, "a bike"); D.vehEnter(s.P(1), s.pw(1), b, 0); D.vehEnter(s.P(3), s.pw(3), b, 1); const h = v.home0.at;
    b.data.S.x = b.data.S.ox = h[0]; b.data.S.y = b.data.S.oy = h[1]; b.data.S.z = k.grHeight(h[0], h[1]); s.run(0.3); v.timers.spawnAt = 0; D.CONFIG.TANK.RULE.WRECK = 0; s.run(12); ok(s.pw(1).hp > 0 && s.pw(3).hp > 0 && s.P(1).deployed && s.P(3).deployed, "both riders live", [s.pw(1).hp, s.pw(3).hp, b.state, v.state, D.stats.bikeCrushed]);
    ok(b.state !== "wreck", "the bike stands or was waited for", [b.state, v.state]); end(s);
  },
  // two men and one thing in the same tick
  async same_tick() {
    const s = await stand(12), D = s.D, k = s.k, m = D.mounts[0]; for (const i of [1, 3]) s.put(i, m.pos.x + (i === 1 ? -60 : 60), m.pos.y - 40); s.look(1, 0, 30); s.look(3, 0, 150); s.run(0.4); s.key(1, KEY.USE, 0.06); s.key(3, KEY.USE, 0.06); s.run(0.3); ok([1, 3].filter((i) => s.P(i).seat).length === 1 && m.slot >= 0, "one man at the anti-air gun", [!!s.P(1).seat, !!s.P(3).seat]);
    const on = s.P(1).seat ? 1 : 3; s.press(on, KEY.USE); s.run(0.6); const b = k.bkAll.find((q) => q.team === CT && q.state !== "none"), P = b.pose.pos; s.put(5, P.x - 10, P.y + 45); s.put(7, P.x - 10, P.y - 45); s.look(5, 10, -90); s.look(7, 10, 90); s.run(0.4); s.key(5, KEY.USE, 0.06); s.key(7, KEY.USE, 0.06); s.run(0.4); ok(b.seats[0].slot >= 0 && b.seats[1].slot >= 0 && b.seats[0].slot !== b.seats[1].slot, "a bike: one drives, one rides", b.seats.map((q) => q.slot));
    const q = k.laRacks.find((x) => x.kind === "at" && !x.flag && x.side === "w") || k.laRacks.find((x) => x.kind === "at" && !x.flag); q.tubes = 1; q.nextAt = 1e9; const men = q.side === "e" ? [2, 4] : [9, 11]; for (const [j, i] of men.entries()) { s.P(i).cls = "rifleman"; s.put(i, q.pos.x + (j ? 45 : -45), q.pos.y + 45); s.look(i, 0, j ? -135 : -45); } s.run(0.4); for (const i of men) s.key(i, KEY.USE, 0.06); s.run(0.4);
    ok(men.filter((i) => s.P(i).held).length === 1 && q.tubes === 0, "the last tube of a rack: one man has it", [men.map((i) => !!s.P(i).held), q.tubes]); end(s);
  },
  // nothing of the first round is left in the second
  async second_round() {
    const s = await stand(16), D = s.D, k = s.k, p = s.P(1), q = s.P(3); s.age(400); p.cls = "support"; s.put(1, 0, 1110); s.look(1, 70); s.run(0.5); s.key(1, KEY.USE, 1.8); s.run(1.9); k.crateKey(p, s.pw(1), D.rosterAt[1]); D.stkAdd(q, 6); D.callGunship(q); D.vehEnter(s.P(5), s.pw(5), s.tank("w1"), 0); D.mountTake(s.P(7), s.pw(7), D.mounts[0]); s.k.laGive(s.P(9), s.pw(9), "at", "rack", 1); s.run(1);
    ok(k.mines.length && k.crates.length && k.GS && s.P(5).seat && s.P(7).seat && s.P(9).held, "a full first round", [k.mines.length, k.crates.length, !!k.GS, !!s.P(5).seat, !!s.P(7).seat, !!s.P(9).held]); D.game.tickets[T] = 0; s.run(1); s.newRound(); s.run(9, () => D.game.phase === "battle"); s.run(20, () => [...D.players.values()].every((x) => x.deployed)); ok(D.game.round === 2 && D.game.phase === "battle", "the second", [D.game.round, D.game.phase]);
    ok(!k.mines.length && !k.crates.length && !k.GS && !D.PJ.list.length && D.mounts.every((m) => m.slot < 0) && D.vehs.every((v) => v.seats.every((x) => x.slot < 0)) && !k.laPicks.length && !k.laDue.length, "mines, crates, sortie, rounds, seats, tubes"); ok([...D.players.values()].every((x) => !x.seat && !x.held && !x.stowed && !x.torch && !x.stk.due.length && !x.stk.token && !x.streak && !x.rk && x.crateNext < 0 && !x.hold.kind && !x.stk.fAt && !x.tkHold && x.deployed), "and every man anew", [...D.players.values()].filter((x) => x.stowed || x.held || x.streak || !x.deployed).map((x) => [x.slot, !!x.held, !!x.stowed, x.streak, x.rk, x.crateNext, x.hold.kind, x.stk.fAt, x.stk.due, x.tkHold, x.deployed])[0]); end(s);
  },
};
// ------------------------------------------------------------------ fuzz
async function fuzz(seed) {
  let r = seed * 7919 + 1; const rnd = () => (r = (r * 1103515245 + 12345) % 2147483648) / 2147483648, pick = (l) => l[Math.floor(rnd() * l.length)];
  const s = await stand(20, { seed, map: MAP, humans: 16, config: (C) => { C.GUNSHIP.RULES.FIRST = 0; C.GUNSHIP.RULES.GAP = 0; C.GUNSHIP.RULES.PER_SIDE = 99; C.STREAK.SEAT_FROM = 0; } }), D = s.D, k = s.k, seen = new Map(), log = [], did = {}, pairs = {};
  const odd = (t, x) => { const e = seen.get(t); if (e) e.n++; else seen.set(t, { n: 1, at: s.time.toFixed(2), x, log: log.slice(-5) }); }, live = () => s.ctls.filter((c) => c && !c.gone && c.pawn.hp > 0 && !s.inLobby(c.slot)), K = [KEY.USE, KEY.USE, F, KEY.ATTACK, KEY.FORWARD, KEY.USE | KEY.LEFT, KEY.JUMP];
  const near = () => { const c = pick(live()); if (!c || c.pawn.mt === 0) return; const L = [...D.vehs.filter((v) => v.kind !== "gunship" && v.state !== "none").map((v) => v.pose.pos), ...D.mounts.map((m) => m.pos), ...k.laRacks.map((q) => q.pos), ...D.flags.map((f) => f.pos), ...k.crates.map((q) => q.pos)], g = pick(L), a = rnd() * 6.28, d = 45 + rnd() * 60, x = g.x + Math.cos(a) * d, y = g.y + Math.sin(a) * d, z = s.ground(x, y, g.z + 40); if (!s.freeAt(x, y, z, 17)) return; s.put(c.slot, x, y); s.look(c.slot, rnd() < 0.4 ? 70 : 10, a * 57.3 + 180); return "near " + c.slot; };
  const acts = [[30, near], [40, () => { const c = pick(live()), b = pick(K); if (!c || c.bot) return; const secs = pick([0.06, 0.06, 0.6, 1.8]); s.key(c.slot, b, secs); return "key " + c.slot + " " + b + " " + secs; }],
    [6, () => { const c = pick(live()), q = pick(live()); if (c && q && q !== c) { s.die(c.slot, q.slot); return "die " + c.slot; } }], [2, () => { const c = pick(live().filter((q) => q.pawn.mt === 0)); if (c) { s.pw(c.slot).TakeDamage({ damage: 999, damageTypes: 2 }); return "seatdie " + c.slot; } }],
    [2, () => { const v = pick(D.vehs.filter((q) => q.state === "live")); if (v) { D.vehKill(v, pick([...D.players.keys()]), "test"); return "kill " + v.id; } }], [1, () => { const c = pick(live()); if (c && !c.bot) { s.team(c.slot, c.team === T ? CT : T); return "team " + c.slot; } }],
    [2, () => { const i = pick(live()); if (i && !i.bot) { const slot = i.slot; s.leave(slot); s.at(rnd() * 2, () => { if (!s.ctls[slot]) s.join(slot, false); }); return "leave " + slot; } }], [4, () => { const f = pick(D.flags); f.owner = pick([0, T, CT]); return "flag " + f.id; }],
    [6, () => { const p = pick([...D.players.values()].filter((q) => q.deployed)); if (p) { D.stkAdd(p, 1 + Math.floor(rnd() * 5)); return "streak " + p.slot; } }], [4, () => { const p = pick([...D.players.values()].filter((q) => !q.bot)); if (p) { s.chat(p.slot, pick(["!support", "!medic", "!sniper", "!rifleman", "!crate"])); return "chat " + p.slot; } }],
    [0.06, () => { if (D.game.over) return; D.game.tickets[pick([T, CT])] = 0; s.at(2.2, () => s.newRound()); return "over"; }], [0.15, () => { s.reload(); return "reload"; }], [1, () => { if (k.GS) { k.gsDamage(9999, pick([...D.players.keys()]), "aa"); return "shoot gs"; } }]];
  // men are put into seats and given tubes as the keys would, so that much happens at once
  const board = () => { const c = pick(live()), p = c && D.P(c.slot); if (!p || p.seat || p.held || !p.deployed) return; const L = [...D.vehs.filter((v) => v.kind !== "gunship" && v.team === c.team && ["ready", "live"].includes(v.state)), ...D.mounts], v = pick(L); if (!v) return;
    if (v.seats) { D.vehEnter(p, c.pawn, v, Math.floor(rnd() * v.seats.length)); return "board " + c.slot + " " + v.id; } D.mountTake(p, c.pawn, v); return "board " + c.slot + " " + v.id; }, tube = () => { const c = pick(live()), p = c && D.P(c.slot); if (!p || p.seat || p.held || !p.deployed) return; k.laGive(p, c.pawn, pick(["at", "aa"]), "rack", 1); return "tube " + c.slot; };
  acts.push([25, board], [5, tube], [4, () => { const L = live(), a = pick(L), p = a && D.P(a.slot); if (p && !p.deployed) return; if (p && !p.seat && !p.held) { p.cls = "support"; s.look(a.slot, 75); s.at(0.5, () => { if (s.ctls[a.slot] === a) s.key(a.slot, KEY.USE, 1.8); }); return "mine " + a.slot; } }], [3, () => { const p = pick([...D.players.values()].filter((q) => q.stk.token && !q.bot)); if (p) { D.callGunship(p); return "call " + p.slot; } }], [2, () => { const c = pick(live().filter((q) => { const p = D.P(q.slot); return p && p.seat; })); if (c && !c.bot) { s.team(c.slot, c.team === T ? CT : T); return "seatteam " + c.slot; } }], [2, () => { const c = pick(live().filter((q) => { const p = D.P(q.slot); return p && p.seat; })); if (c && !c.bot) { const slot = c.slot; s.leave(slot, rnd() < 0.3); s.at(3.5, () => { if (!s.ctls[slot]) s.join(slot, false); }); return "seatleave " + slot; } }]);
  // the word on the screen and what the key then does: every pair is counted; one that does nothing and says nothing is a fault
  const use = () => { const c = pick(live().filter((q) => { const p = D.P(q.slot); return !q.bot && p && p.ptText && !p.seat && !(q.keys || q.pawn.keys); })); if (!c) return; const p = D.P(c.slot), was = p.ptText, hold = /HOLD/.test(was), snap = () => [p.seat ? 1 : 0, p.held ? p.held.kind + p.held.rounds : "", c.pawn.weapons.map((w) => w.n + w.reserve).join(), k.mines.length, c.pawn.hp, p.aidAt, p.stowed ? 1 : 0].join("|"), a = snap(), n0 = D.stats.promptWalls || 0; s.key(c.slot, KEY.USE, hold ? 1.8 : 0.06); let said = "", h = false; const at = { ...c.pawn.pos }, say0 = s.text(c.slot, "cf_toast_text"), t0 = s.time;
    const look = () => { if (s.ctls[c.slot] !== c || c.pawn.hp <= 0) return; const q = s.text(c.slot, "cf_toast_text"); if (q !== say0) said = q; if (p.hold.kind || p.torch) h = true; if (s.time - t0 < (hold ? 2.1 : 0.4)) { s.at(0.05, look); return; } const key = was + " -> " + (snap() !== a ? "done" : h ? "held" : said ? "says " + said : "NOTHING"); if (/NOTHING/.test(key) && (Math.hypot(c.pawn.pos.x - at.x, c.pawn.pos.y - at.y) > 1 || D.game.phase !== "battle" || log.some((l) => +l.split(" ")[0] >= t0 - 0.2 && l.split(" ")[2] === String(c.slot) && !/ use /.test(l)))) return; if (/NOTHING/.test(key) && argv.includes("tell")) console.log(s.time.toFixed(2), key, "walls", (D.stats.promptWalls || 0) - n0, c.slot, p.cls, JSON.stringify(at), log.slice(-6).join("; ")); pairs[key] = (pairs[key] || 0) + 1; }; s.at(0.05, look); return "use " + c.slot + " " + was; };
  acts.push([25, use]);
  const sum = acts.reduce((a, q) => a + q[0], 0), rules = () => {
    const boot = D.players.size && !D.vehs.length; if (boot) return;
    for (const v of D.vehs) for (const [i, q] of v.seats.entries()) if (q.slot >= 0) { const p = D.players.get(q.slot); if (!p || !p.seat || p.seat.v !== v || p.seat.i !== i) odd("a seat holds a man who does not sit there", [v.id, i, q.slot, v.state]); else if (p.team !== v.team) odd("a man of the other side in a seat", [v.id, q.slot]); }
    for (const m of D.mounts) if (m.slot >= 0) { const p = D.players.get(m.slot); if (!p || !p.seat || p.seat.mount !== m) odd("the gun holds a man who does not sit there", [m.id, m.slot]); }
    for (const c of s.ctls) {
      if (!c || c.gone || c.ctrl || s.time - c.pawn.born < 0.4) continue; const p = D.players.get(c.slot), w = c.pawn; if (!p) { odd("a man without a record", c.slot); continue; } if (w.hp <= 0) { if (p.seat) odd("a dead man in a seat", c.slot); if (p.deployed) odd("a dead man counts as deployed", c.slot); continue; }
      if (p.seat && p.seat.v && p.seat.v.seats[p.seat.i].slot !== c.slot) odd("he sits in a seat that does not hold him", [c.slot, p.seat.v.id]);
      if (p.seat && p.seat.v && p.seat.v.kind !== "gunship" && !["ready", "live"].includes(p.seat.v.state)) odd("he sits in a wreck", [c.slot, p.seat.v.id]);
      if (!p.seat && (w.mt !== 2 || w.scale !== 1)) odd("on foot, but frozen or tiny", [c.slot, w.mt, w.scale]); if (!p.seat && w.cam && w.cam.mode) odd("on foot with a seat's camera", c.slot); if (!p.seat && p.stowed) odd("on foot, his weapons still put away", c.slot);
      if (p.deployed && !p.seat && s.time - p.deployedAt > 0.5) { const z = s.ground(w.pos.x, w.pos.y, w.pos.z + 30); p.lowT = w.pos.z < z - 30 ? (p.lowT || 0) + 1 : 0; if (p.lowT > 20) odd("on foot under the ground", [c.slot, w.pos, z]); if (!w.weapons.some((q) => /knife/.test(q.n))) odd("on foot without a knife", [c.slot, s.guns(c.slot)]); if (!p.held && w.weapons.filter((q) => !/knife|glock|hkp|grenade|molotov|healthshot|taser/.test(q.n)).length !== 1) p.noGun = (p.noGun || 0) + 1; else p.noGun = 0; if (p.noGun > 150) odd("not one main gun for more than 2 s", [c.slot, s.guns(c.slot)]); }
      if (p.deployed && !p.seat && !p.held && w.weapons.some((q) => /ump45|mp9|xm1014|sg556/.test(q.n))) { p.oddTube = (p.oddTube || 0) + 1; if (p.oddTube > 20) odd("a tube in the pack nobody knows of", [c.slot, s.guns(c.slot)]); } else p.oddTube = 0; if (p.deployed && !p.seat && w.weapons.some((q) => q.n === "weapon_g3sg1")) odd("the gunner's scope on foot", c.slot);
      if (!p.deployed && !s.inLobby(c.slot) && !p.seat) { p.outT = (p.outT || 0) + 1; if (p.outT > 40) odd("not deployed, but not in the briefing room", [c.slot, w.pos]); } else p.outT = 0; if (p.deployed && s.inLobby(c.slot) && !p.seat) odd("deployed, but in the briefing room", c.slot); if (!p.deployed && !D.game.over && D.game.phase === "battle") { p.waitT = (p.waitT || 0) + 1; if (p.waitT > 64 * 25) odd("waits in the briefing room for more than 25 s", [c.slot, p.deployAt - s.time]); } else p.waitT = 0;
      if (!c.bot && !p.hold.kind && !p.stk.fAt && !p.tkHold && s.shows(c.slot, "cf_hold")) { p.barT = (p.barT || 0) + 1; if (p.barT > 40) odd("a hold bar with no hold", c.slot); } else p.barT = 0; if (p.held && p.seat) odd("a tube in a seat", c.slot);
    }
    // one death, one ticket at most; what a man carries on foot after a seat is what he had
    { const q = D.stats, L = q.lost[T] + q.lost[CT] - q.bleed[T] - q.bleed[CT], n1 = q.deaths || 0, w = s.was; if (w && w.r === q.rounds && L - w.L > n1 - w.n) odd("more tickets lost than men", [L - w.L, n1 - w.n]); s.was = { L, n: n1, r: q.rounds }; }
    // the panels follow what is so within a second and a half; a vehicle that is gone comes back; no flag is taken by nobody
    if ((D.TICK & 3) === 0) for (const c of s.ctls) { if (!c || c.gone || c.bot || c.ctrl || s.loading.has(c.slot)) continue; const p = D.players.get(c.slot); if (!p) continue; const m = p.pnT = p.pnT || {}; for (const [id, f] of Object.entries(D.HUD_RULES)) { if (/feed/.test(id)) continue; let on = false; try { on = !!f(p); } catch (e) {} m[id] = on !== s.shows(c.slot, id) ? (m[id] || 0) + 4 : 0; if (m[id] > 96) odd("panel " + id + (on ? " missing" : " left on the screen"), [c.slot, p.deployed, !!p.seat, D.game.phase]); } }
    for (const v of D.vehs) if (v.kind !== "gunship" && !(v.kind === "tank" && /2$/.test(v.id))) { v.goneT = v.state === "none" && D.game.phase === "battle" ? (v.goneT || 0) + 1 : 0; if (v.goneT > 64 * 170) odd("a vehicle that never came back", v.id); }
    for (const f of D.flags) { const men = f.capTeam ? [...D.players.values()].filter((p) => p.team === f.capTeam && p.deployed && !p.seat && s.ctls[p.slot] && Math.hypot(s.pw(p.slot).pos.x - f.pos.x, s.pw(p.slot).pos.y - f.pos.y) < f.r + 60).length : 1; f.upT = !men && f.prog > (f.wasProg || 0) ? (f.upT || 0) + 1 : f.upT && f.prog === f.wasProg ? f.upT : 0; f.wasProg = f.prog; if (f.upT > 8) odd("a flag is being taken by nobody", [f.id, f.capTeam]); }
    for (const t of [T, CT]) if ([...D.players.values()].filter((p) => p.team === t && p.stk.token).length > 2) odd("three men of one side hold the gunship seat", [...D.players.values()].filter((p) => p.team === t && p.stk.token).map((p) => p.slot));
    for (const q of k.crates) if (!D.players.has(q.slot)) odd("a crate of a man who left", q.slot); if (k.mines.some((m) => !D.players.has(m.by))) odd("a mine of a man who left");
  };
  for (let t = 0; t < 64 * 240; t++) { if (rnd() < 0.12) for (let j = rnd() < 0.4 ? 2 : 1; j > 0; j--) { let q = rnd() * sum, a = acts[0]; for (const x of acts) if ((q -= x[0]) < 0) { a = x; break; } const w = a[1](); if (w) did[w.split(" ")[0]] = (did[w.split(" ")[0]] || 0) + 1; if (w) log.push(s.time.toFixed(2) + " " + w); if (log.length > 40) log.shift(); } s.step(); rules(); }
  for (const [t, e] of seen) ok(false, "seed " + seed + ": " + t, [e.n + " ticks, first at " + e.at, e.x, e.log]); if (argv.includes("tell")) console.log(JSON.stringify(pairs)); if (argv.includes("tell2")) console.log(JSON.stringify(did), JSON.stringify(Object.fromEntries(Object.entries(D.stats).filter(([, v]) => typeof v === "number" && v)))); ok(did.seatdie > 2 && did.board > 20 && did.seatteam > 0 && did.seatleave > 0, "seed " + seed + ": enough happened", did); const f = s.done(); ok(!f.length, "seed " + seed + ": no engine failures", f.slice(0, 5));
}
for (const [name, fn] of Object.entries(S)) if (!want.length || want.includes(name)) { cur = name; try { await fn(); } catch (e) { ok(false, "stopped: " + (e && e.stack || e)); } }
if (!want.length || want.includes("fuzz")) for (let i = 1; i <= SEEDS; i++) { cur = "fuzz"; try { await fuzz(i); } catch (e) { ok(false, "stopped: " + (e && e.stack || e)); } }
console.log(failed.length ? failed.length + " of " + n + " FAILED (simulated)" : "all " + n + " checks passed (simulated)"); process.exit(failed.length ? 1 : 0);
