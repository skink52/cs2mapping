// bail_hook.mjs: the ways out of a helicopter's seats with a SOLID hull (src/31_hull.js, 33_chute.js), and the gunner's seat as a deploy point (35_gunseat.js).
//   node test/mock.mjs 24 600 humans=16 scenario=fuzz fuzz=none river=1 hook=test/bail_hook.mjs [case=exits|noclip|net|pilot|gunseat|abuse|points] [script=<old build>]
// CS2 does this with a man who is put into a solid hull: he can't move and goes with it (playtest 14, 26 Dec 2026). The mock had no hulls, so it never showed.
export function makeHook(E) {
  const { opt, ctls, fail, stats, IN, plugin } = E, D = () => E.D(), P = (c) => D().players.get(c.slot), F = () => D().fn, said = [], no = (m) => { throw new Error(m); };
  const boom = [[-220, -49, 22, -71, 50, 150], [-367, -12, 75, -219, 13, 137]];
  const HULL = { hip: [[75, -69, 0, 224, 72, 141], [-73, -96, 6, 76, 98, 158], ...boom], hip_gun: [[75, -69, 0, 224, 72, 141], [-73, -133, 6, 75, 135, 157], ...boom],
                 apache: [[-60, -90, 15, 60, 90, 150], [60, -65, 6, 105, 65, 135], [105, -45, 18, 160, 45, 105], [-398, -40, 60, -60, 40, 140]] };      // (inside the model's own hull, measured)
  const inside = (h, p) => {
    if (!h || !h.ent || h.state === 'dead') return false;
    const o = { x: h.pos.x, y: h.pos.y, z: h.pos.z + h.groundOff }, dot = (a, b) => a.x * b.x + a.y * b.y + a.z * b.z;
    for (let k = 0; k <= 6; k++) for (const i of [-15, 0, 15]) for (const j of [-15, 0, 15]) { const d = { x: p.x + i - o.x, y: p.y + j - o.y, z: p.z + k * 12 - o.z }, q = [dot(d, h.B.f), dot(d, h.B.l), dot(d, h.B.u)]; if (HULL[h.kind].some((b) => q[0] > b[0] && q[0] < b[3] && q[1] > b[1] && q[1] < b[4] && q[2] > b[2] && q[2] < b[5])) return true; }
    return false;
  };
  const watch = new Map(), toasts = new Map(); let held = null, wall = null, mostStuck = 0;
  const TL = E.Instance.TraceLine; E.Instance.TraceLine = (o) => { if (wall && Math.min(o.start.x, o.end.x) < wall.x1 && Math.max(o.start.x, o.end.x) > wall.x0 && Math.min(o.start.y, o.end.y) < wall.y && Math.max(o.start.y, o.end.y) > wall.y && Math.min(o.start.z, o.end.z) < wall.z) return { didHit: true, startedInSolid: false, fraction: 0.5, end: { ...o.start }, normal: { x: 0, y: -1, z: 0 } }; return TL(o); };
  const free = (team) => ctls.find((c) => c && !c.gone && !c.spec && !c.stunt && !c.bot && c.team === team && c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).role === 'infantry' && P(c).cls !== 'pilot' && !P(c).heli && P(c).mount < 0 && !P(c).board);
  const take = (c) => { c.stunt = 'x'; c.q = []; c.hold = 0; c.pawn.keys = 0; P(c).protectUntil = 0; const q = c.pawn; q.TakeDamage = function (d) { return d.mine || (d.damageTypes & 32) || (d.damageFlags || 0) & 0x100000 || q.hp <= 0 ? Object.getPrototypeOf(q).TakeDamage.call(q, d) : 0; }; c.god = false;
    q.GetGroundEntity = function () { const w = watch.get(c); return w && w.stuck ? w.h.ent : Object.getPrototypeOf(q).GetGroundEntity.call(q); }; return c; };
  const man = function* (team) { for (let k = 0; k < 900; k++) { const c = free(team); if (c) return take(c); if (k > 40) for (const q of ctls) if (q && !q.gone && !q.stunt && !q.bot && q.team === team && P(q) && P(q).deployed && q.pawn.hp > 0 && (P(q).mount >= 0 || P(q).board || P(q).heli)) { F().unseat(P(q), q.pawn, 'use'); q.pawn.pos = { ...D().flags[0].pos }; } yield 0.1; } no('no man on side ' + team); };
  const heli = function* (team) { for (let k = 0; k < 1500; k++) { const h = D().helis[team].find((x) => x.ent && x.state !== 'dead' && x.state !== 'crashing' && !x.engineOut); if (h) return h; yield 0.1; } no('no helicopter on side ' + team); };
  const HOME = { 2: { x: -1200, y: -700 }, 3: { x: 1400, y: -1100 } };
  const rot = (p, y, r) => { const a = Math.PI / 180, sp = Math.sin(p * a), cp = Math.cos(p * a), sy = Math.sin(y * a), cy = Math.cos(y * a), sr = Math.sin(r * a), cr = Math.cos(r * a); return { f: { x: cp * cy, y: cp * sy, z: -sp }, l: { x: sr * sp * cy - cr * sy, y: sr * sp * sy + cr * cy, z: sr * cp }, u: { x: cr * sp * cy + sr * sy, y: cr * sp * sy - sr * cy, z: cr * cp } }; };
  const setPose = (h, o) => {
    const at = o.at || HOME[h.team], r = (o.yaw || 0) * Math.PI / 180, g = E.ground(at.x, at.y);
    if (o.v && !o.top) o.top = g + o.z; h.pos = { x: at.x, y: at.y, z: o.top || g + o.z }; h.vel = { x: Math.cos(r) * (o.v || 0), y: Math.sin(r) * (o.v || 0), z: 0 }; h.yaw = o.yaw || 0; h.pitch = o.pitch || 0; h.roll = o.roll || 0; h.speed = o.v || 0; h.alt = o.z; h.landed = !o.z; h.state = o.state || (o.z ? 'flying' : 'parked');
    if (o.hp !== undefined) h.hp = o.hp; else h.hp = h.maxHp; h.engineOut = !!o.out; if (o.state === 'crashing') h.crashT = E.time(); if (h.owner >= 0 && ctls[h.owner] && ctls[h.owner].stunt === 'x') h.owner = -1; h.B = rot(h.pitch, h.yaw, h.roll); h.guardUntil = 1e9;
  };
  // held where the case wants it, tick after tick (with v it keeps its speed's numbers but stays put, unless go)
  const pose = (h, o0) => { const o = { ...o0 }; for (const s of h.seats) if (s.slot >= 0 && !(o.keep || []).some((c) => c.slot === s.slot)) { const c = ctls[s.slot]; if (c) F().unseat(P(c), c.pawn, 'seat'); } setPose(h, o); h.ai = null; held = o.go ? null : { h, o }; };
  const seats = (h, kind) => h.seats.map((s, i) => [s, i]).filter(([s]) => s.kind === kind).map(([, i]) => i);
  const sit = (c, h, i) => { if (P(c).heli) F().unseat(P(c), c.pawn, 'seat'); c.pawn.hp = 100; watch.set(c, { h, stuck: 0, t: 0 }); if (!F().enterHeli(P(c), c.pawn, h, i)) no('not aboard, seat ' + i); };
  const home = (h) => { const p = h.pad.pos; pose(h, { at: p, z: 0, yaw: h.pad.yaw }); h.pos = { ...p }; h.guardUntil = 0; held = null; };
  const done = (c) => { if (c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli) F().equip(P(c), c.pawn, false); delete c.pawn.TakeDamage; delete c.pawn.GetGroundEntity; watch.delete(c); c.stunt = ''; c.hold = 0; c.god = true; };
  const text = (c, id) => E.hudText(c.slot, id) || '';
  const press = function* (c, hold) { c.hold = IN.USE; yield hold ? 1.2 : 0.05; c.hold = 0; };
  const whole = (c, w) => { const p = c.pawn; if (p.hp !== 100) no(w + ': ' + p.hp + ' health'); if (P(c).chute) no(w + ': still under the canopy'); if (p.mt !== 2 || (p.scale || 1) !== 1 || p.weapons.length < 2) no(w + ': move type ' + p.mt + ', scale ' + p.scale + ', ' + p.weapons.length + ' weapons'); if (p.cam && p.cam.mode !== 0) no(w + ': the camera still looks from the helicopter'); };
  const down = function* (c, w, most) { const t = E.time(); while (c.pawn.pos.z > E.ground(c.pawn.pos.x, c.pawn.pos.y) + 6 || P(c).chute) { if (E.time() - t > most) no(w + ': still ' + Math.round(c.pawn.pos.z - E.ground(c.pawn.pos.x, c.pawn.pos.y)) + ' u up after ' + most + ' s' + (inside(watch.get(c).h, c.pawn.pos) ? ', inside the hull' : '')); yield 0.05; } };
  const CASES = {
    // every seat but the pilot's, from the ground up, level and tilted, a press and a hold: never inside the hull, down unhurt, armed, at full size
    *exits(team) {
      const h = yield* heli(team), c = yield* man(team); let n = 0;
      for (const o of [{ z: 0 }, { z: 60 }, { z: 130 }, { z: 420, v: 150 }, { z: 440, v: 420, yaw: 40 }, { z: 900 }, { z: 1500, v: 500, yaw: 120, pitch: 20, roll: -25 }, { z: 1300, state: 'crashing', pitch: 20, roll: 35, yaw: 70 }])
        for (const i of [...seats(h, 'gunner'), ...seats(h, 'rider')]) for (const hold of [false, true]) {
          const w = h.M.label + ' ' + h.seats[i].kind + ' ' + i + ' at ' + o.z + ' u' + (o.v ? ', ' + o.v + ' u/s' : '') + (o.state ? ', going down' : '') + (hold ? ', E held' : '');
          pose(h, { ...o, state: undefined }); sit(c, h, i); if (hold) yield 0.1; if (o.state) { pose(h, { ...o, keep: [c] }); } yield 0.05; const g0 = watch.get(c); g0.t = 0;
          yield* press(c, hold); const jumped = !!P(c).chute; if (P(c).heli) no(w + ': E did nothing');
          yield 0.4; if (g0.t > 0) no(w + ': stuck inside the hull for ' + g0.t + ' ticks');
          if (o.z >= 440 && !jumped) no(w + ': no parachute'); held = null; pose(h, { z: 2400, at: { x: 0, y: 0 } });
          yield* down(c, w, 14); yield 0.1; whole(c, w); n++;
        }
      // a wall at his own door: another door
      pose(h, { z: 0, yaw: 0 }); const g = seats(h, 'gunner')[0], e = h.M.EXIT[g], side = Math.sign(e[1]); sit(c, h, g); wall = { x0: h.pos.x - 400, x1: h.pos.x + 400, y: h.pos.y + side * 125, z: h.pos.z + 300 }; yield* press(c); wall = null;
      if (P(c).heli) no('a wall at the door: E did nothing'); if ((c.pawn.pos.y - h.pos.y) * side > 0) no('a wall at the door: put behind it'); yield 0.3; whole(c, 'the other door');
      said.push(h.M.label + ': ' + n + ' ways out'); done(c); home(h);
    },
    // an admin's noclip on before he boards, and given in the seat; taken back in the seat; he is on his feet afterwards
    *noclip(team) {
      const h = yield* heli(team), c = yield* man(team), g = seats(h, 'gunner')[0];
      for (const [w, a, b] of [['on before he boards', 5, 0], ['given in the seat', 0, 5], ['taken back in the seat', 5, 2]]) {
        pose(h, { z: 1000 }); if (a) c.pawn.mt = a; sit(c, h, g); if (b) c.pawn.mt = b; yield 0.4; if (c.pawn.mt !== 0) no('noclip ' + w + ': move type ' + c.pawn.mt + ' in the seat'); if (b) { c.pawn.mt = b; P(c).moveNone = false; }
        yield* press(c); yield 0.4; if (P(c).heli || watch.get(c).stuck) no('noclip ' + w + ': stuck'); if (c.pawn.mt !== 2) no('noclip ' + w + ': move type ' + c.pawn.mt); yield* down(c, 'noclip ' + w, 14); yield 0.1; whole(c, 'noclip ' + w);
      }
      done(c); home(h);
    },
    // the net: he is out of the seat and inside the hull all the same (put there by the test), on the ground, low, high; and a man who only stands beside it is left alone
    *net(team) {
      const h = yield* heli(team), c = yield* man(team), g = seats(h, 'gunner')[0], r = seats(h, 'rider')[0];
      for (const o of [{ z: 0 }, { z: 150 }, { z: 1200, yaw: 200 }]) for (const i of [g, r].filter((q) => q !== undefined)) {
        pose(h, o); sit(c, h, i); yield 0.05; yield* press(c); const n0 = D().stats.hullFreed || 0, s = h.seats[i].off; c.pawn.pos = { x: h.pos.x + h.B.f.x * s[0] + h.B.l.x * s[1], y: h.pos.y + h.B.f.y * s[0] + h.B.l.y * s[1], z: h.pos.z + h.groundOff + 30 };
        yield 0.6; if (inside(h, c.pawn.pos)) no('still inside at ' + o.z + ' u after 0.6 s'); if ((D().stats.hullFreed || 0) !== n0 + 1) no('put out ' + ((D().stats.hullFreed || 0) - n0) + ' times'); pose(h, { z: 2400, at: { x: 0, y: 0 } }); yield* down(c, 'the net at ' + o.z + ' u', 14); yield 0.1; whole(c, 'the net at ' + o.z);
      }
      pose(h, { z: 0 }); sit(c, h, g); yield 0.05; yield* press(c); const n0 = D().stats.hullFreed || 0; yield 3; if ((D().stats.hullFreed || 0) !== n0) no('a man beside it was moved'); done(c); home(h);
    },
    // the words: the gunner and the rider read what E does; the pilot why he can't, or bails with the switch on; TOO HIGH is gone
    *pilot(team) {
      const h = yield* heli(team), c = yield* man(team), C = D().CONFIG.CHUTE;
      for (const k of ['gunner', 'rider']) { const i = seats(h, k)[0]; if (i === undefined) continue;
        for (const [o, want] of [[{ z: 1200 }, 'E  BAIL OUT (PARACHUTE)'], [{ z: 300 }, 'E  FAST-ROPE'], [{ z: 0 }, '']]) { pose(h, o); sit(c, h, i); pose(h, { ...o, keep: [c] }); yield 0.3; if (text(c, 'mv_prompt_text') !== want) no(k + ' at ' + o.z + ' u reads "' + text(c, 'mv_prompt_text') + '"'); } }
      pose(h, { z: 1200 }); sit(c, h, seats(h, 'gunner')[0]); yield 0.1; yield* press(c); yield 0.3; if (text(c, 'mv_prompt_text') !== 'W A S D  STEER') no('under way: "' + text(c, 'mv_prompt_text') + '"'); pose(h, { z: 2400, at: { x: 0, y: 0 } }); yield* down(c, 'gunner', 12);
      pose(h, { z: 1200 }); sit(c, h, 0); yield 0.1; yield* press(c); if (!P(c).heli) no('the pilot left'); if (text(c, 'mv_toast_text') !== 'LAND FIRST: NO PILOT PARACHUTE') no('pilot: "' + text(c, 'mv_toast_text') + '"'); if (text(c, 'mv_prompt_text')) no('pilot: "' + text(c, 'mv_prompt_text') + '"');
      C.PILOT = true; yield 0.2; if (text(c, 'mv_prompt_text') !== 'E  BAIL OUT (PARACHUTE)') no('switch on: "' + text(c, 'mv_prompt_text') + '"'); yield* press(c); if (P(c).heli || !P(c).chute) no('switch on: the pilot stays'); C.PILOT = false; pose(h, { z: 2400, at: { x: 0, y: 0 } }); yield* down(c, 'pilot', 12); whole(c, 'pilot');
      C.GUNNER = false; pose(h, { z: 1200 }); sit(c, h, seats(h, 'gunner')[0]); yield 0.1; yield* press(c); C.GUNNER = true; if (!P(c).heli) no('a gunner without a parachute jumps to his death'); F().unseat(P(c), c.pawn, 'seat'); c.pawn.pos = { ...D().flags[0].pos }; c.pawn.vel = { x: 0, y: 0, z: 0 };
      done(c); home(h);
    },
    // the gunner's seat as a deploy point: offered while free, held for who asked first, not while it goes down; safe for a moment, until his first shot
    *gunseat(team) {
      const h = yield* heli(team), a = yield* man(team), b = yield* man(team), pl = yield* man(team), g = seats(h, 'gunner')[0], G = D().CONFIG.GUNSEAT, ch = (c) => F().spawnChoices(P(c)).includes('gunner');
      const wait = (c) => { if (P(c).heli) F().unseat(P(c), c.pawn, 'deploy'); P(c).deployed = false; P(c).deployAt = E.time() + 30; P(c).spawnSel = 'base'; P(c).gsNext = 0; P(c).lobbyAt = E.time(); c.pawn.hp = 100; const s = E.world.get('mv_spawn_t_1'); c.pawn.pos = { x: s.pos.x, y: s.pos.y, z: -3900 }; };
      const clean = (o) => { h.gsAt = undefined; h.gsN = 0; h.gsHold = 0; pose(h, { ...o, keep: [pl] }); for (const x of D().helis[team]) if (x !== h) x.gsHold = 1e9; };
      pose(h, { z: 1000 }); for (const x of D().helis[team]) if (x !== h) x.gsHold = 1e9; wait(a); wait(b); if (ch(a)) no('offered without a pilot'); sit(pl, h, 0);
      for (const [o, want] of [[{ z: 1000 }, true], [{ z: 0 }, true], [{ z: 1000, hp: 20 }, false], [{ z: 1000, out: true }, false], [{ z: 1000, state: 'crashing' }, false]]) { clean(o); if (ch(a) !== want) no(JSON.stringify(o) + ': offered ' + ch(a)); }
      clean({ z: 1000 }); F().P(a.slot).spawnSel = 'gunner'; if (F().gunSeatFor(P(a)) !== h) no('not his'); yield 0.1; if (ch(b)) no('offered to a second man while the first waits for it');
      yield 0.2; if (!/DEPLOY: GUNNER SEAT$/.test(text(a, 'mv_brief_spawn'))) no('the briefing card: "' + text(a, 'mv_brief_spawn') + '"'); P(b).spawnSel = 'gunner'; P(a).deployAt = P(b).deployAt = E.time(); yield 0.1;
      if (P(a).heli !== h || P(a).seat !== g) no('he is not at the gun'); if (P(b).heli || !P(b).deployed) no('the second man: in a seat or not deployed'); if (!/BASE/.test(text(b, 'mv_toast_text'))) no('the second man reads "' + text(b, 'mv_toast_text') + '"');
      if (text(pl, 'mv_toast_text') !== 'GUNNER ON BOARD') no('the pilot reads "' + text(pl, 'mv_toast_text') + '"'); if (P(a).spawnSel !== 'base') no('the choice stays'); if (!(P(a).protectUntil > E.time())) no('no cover'); a.hold = IN.ATTACK; yield 0.1; a.hold = 0; if (P(a).protectUntil) no('the cover outlives his first shot');
      // he bails: the seat is free for the next, but not at once after a gunner who came this way
      yield* press(a); if (!P(a).chute) no('he can not bail'); wait(b); if (ch(b)) no('offered again at once (EVERY)'); h.gsAt = E.time() - G.EVERY - 1; if (!ch(b)) no('not offered after EVERY'); clean({ z: 0 }); sit(b, h, g); P(b).deployed = true; yield 0.1; yield* press(b); wait(b); wait(a); if (ch(a)) no('no moment for the gunner who stepped out'); h.gsHold = 0; if (!ch(a)) no('not after HOLD');
      P(a).deployed = P(b).deployed = true; for (const c of [a, b]) { c.pawn.pos = { ...D().flags[0].pos }; c.pawn.vel = { x: 0, y: 0, z: 0 }; } for (const x of D().helis[team]) x.gsHold = 0; done(a); done(b); done(pl); home(h);
    },
    // against an endless stream of gunners: SORTIE a flight, the pad starts it again, AGAIN s for one man
    *abuse(team) {
      const h = yield* heli(team), a = yield* man(team), pl = yield* man(team), G = D().CONFIG.GUNSEAT; pose(h, { z: 1500 }); sit(pl, h, 0); h.gsAt = undefined; h.gsN = 0; h.gsHold = 0; for (const x of D().helis[team]) if (x !== h) x.gsHold = 1e9; let n = 0, t0 = E.time(), own = 0;
      while (E.time() - t0 < 100) { pose(h, { z: 1500, keep: [pl] }); const p = P(a); if (own++ % 2) p.gsNext = 0; p.deployed = false; p.deployAt = E.time(); p.spawnSel = 'gunner'; p.chute = null; yield 0.05; if (p.heli === h) { n++; F().unseat(p, a.pawn, 'deploy'); F().equip(p, a.pawn, false); } yield 1; }
      if (n !== G.SORTIE) no(n + ' gunners in 100 s of flight, want ' + G.SORTIE); const pad = h.pad.pos; held = null; setPose(h, { at: pad, z: 0, yaw: h.pad.yaw }); h.pos = { ...pad }; yield 0.2; if (h.gsN) no('the pad does not start it again'); P(a).gsNext = E.time() + 10; if (F().gunSeatFor(P(a))) no('the same man again within AGAIN');
      P(a).deployed = true; a.pawn.pos = { ...D().flags[0].pos }; a.pawn.vel = { x: 0, y: 0, z: 0 }; for (const x of D().helis[team]) x.gsHold = 0; done(a); done(pl); home(h);
    },
    // the Apache carries no passengers (CONFIG.HELI.RIDERS): two seats, no "HELICOPTER" among the deploy points, a word for whoever asks; the Mi-8 as before
    *rides(team) {
      const h = yield* heli(team), a = yield* man(team), b = yield* man(team), pl = yield* man(team), none = (D().CONFIG.HELI.RIDERS || {})[h.kind] === false, g = seats(h, 'gunner')[0], n = seats(h, 'rider').length;
      if (h.seats.length !== (none ? 2 : 4)) no(h.M.label + ' has ' + h.seats.length + ' seats'); if (h.M.EXIT.length < h.seats.length) no('a seat without a door');
      const others = D().helis[team].filter((x) => x !== h && x.ent); for (const x of others) x.gsHold = 1e9;
      pose(h, { z: 0 }); h.gsAt = undefined; h.gsN = 0; h.gsHold = 0; sit(pl, h, 0); for (const c of [a, b, pl]) { P(c).afk = false; P(c).afkAt = E.time() + 60; }      /* (they stood still through every case before: the script puts an AFK pilot out) */ P(a).gsNext = 0; for (const q of D().players.values()) { q.gsAsk = 0; if (q.spawnSel === 'gunner') q.spawnSel = 'base'; } yield 0.1; const ch = F().spawnChoices(P(a));
      if (ch.includes('heli') !== !!n) no('HELICOPTER offered ' + ch.includes('heli') + ' with ' + n + ' passenger seats'); if (!ch.includes('gunner')) no('the free gunner seat is not offered');
      if (none) {
        const say = (c, t) => { E.hooks.chat({ player: c, text: t }); };
        P(a).spawnSel = 'base'; P(a).deployed = false; P(a).deployAt = E.time() + 30; say(a, '!spawn heli'); yield 0.1; if (P(a).spawnSel !== 'gunner' || text(a, 'mv_toast_text') !== 'NO PASSENGERS: GUNNER SEAT') no('!spawn heli, seat free: ' + P(a).spawnSel + ', "' + text(a, 'mv_toast_text') + '"');
        P(a).spawnSel = 'base'; P(a).gsAsk = 0; sit(b, h, g); yield 0.1; say(a, '!spawn heli'); yield 0.1; if (P(a).spawnSel !== 'base' || text(a, 'mv_toast_text') !== 'NO PASSENGER SEATS') no('!spawn heli, seat taken: ' + P(a).spawnSel + ', "' + text(a, 'mv_toast_text') + '"');
        P(a).spawnSel = 'heli'; P(a).deployAt = E.time(); yield 0.1; if (P(a).heli || !P(a).deployed || P(a).spawnSel !== 'base') no('deployed with HELICOPTER chosen: ' + !!P(a).heli + ' ' + P(a).spawnSel); if (!/BASE/.test(text(a, 'mv_toast_text'))) no('he reads "' + text(a, 'mv_toast_text') + '"');
        yield 0.3; a.pawn.pos = { x: h.pos.x + 150, y: h.pos.y + 90, z: E.ground(h.pos.x + 150, h.pos.y + 90) }; a.pawn.vel = { x: 0, y: 0, z: 0 }; yield 0.2; yield* press(a); if (P(a).heli) no('a third man aboard'); if (text(a, 'mv_toast_text') !== 'NO FREE SEAT') no('at the full Apache he reads "' + text(a, 'mv_toast_text') + '"');
        say(b, '!swap'); yield 0.1; if (P(b).heli !== h || P(b).seat !== g || text(b, 'mv_toast_text') !== 'NO FREE SEAT') no('!swap of its gunner: seat ' + P(b).seat + ', "' + text(b, 'mv_toast_text') + '"');
      }
      for (const x of others) x.gsHold = 0; P(a).deployed = true; for (const c of [a, b, pl]) if (P(c).heli) F().unseat(P(c), c.pawn, 'seat'); for (const c of [a, b, pl]) { c.pawn.pos = { ...D().flags[0].pos }; c.pawn.vel = { x: 0, y: 0, z: 0 }; done(c); } home(h); said.push(h.M.label + ': ' + h.seats.length + ' seats');
    },
    // points: the scoreboard, "+2 KILL", the class card (with plugin=1); without a server CS2's own score is left alone
    *points(team) {
      const c = yield* man(team), p = P(c); c.score = 7; yield 1.2;
      if (!plugin) { if (c.score !== 7) no('no server, and the scoreboard was written: ' + c.score); if (!F().classMenuLines(p).some((l) => /PILOT .* {2}CAP A FLAG$/.test(l)) && F().classLocked(p, 'pilot')) no('class card: ' + F().classMenuLines(p).join(' | ')); done(c); return; }
      plugin.setPoints(c.slot, 12); yield 1.3; if (c.score !== 12) no('SCORE ' + c.score + ' with 12 points'); c.score += 2; yield 1.2; if (c.score !== 12) no('CS2 added its own: ' + c.score);
      plugin.setPoints(c.slot, 14, true); plugin.state(c.slot, 2, 'kill'); yield 0.4; if (text(c, 'mv_st_role') !== '14 PTS  +2 KILL') no('the tag: "' + text(c, 'mv_st_role') + '"'); plugin.setPoints(c.slot, 18, true); plugin.state(c.slot, 4, 'capture'); yield 0.4; if (text(c, 'mv_st_role') !== '18 PTS  +6 FLAG') no('the tag: "' + text(c, 'mv_st_role') + '"');
      yield 3.2; if (!/ {2}18 PTS$/.test(text(c, 'mv_st_role')) || c.score !== 18) no('after it: "' + text(c, 'mv_st_role') + '", score ' + c.score); const l = F().classMenuLines(p).find((x) => /PILOT/.test(x)), k = F().costOf('pilot'); if (F().classLocked(p, 'pilot') && F().airframeOpen(p) && !l.endsWith(k + ' PTS OR CAP A FLAG')) no('class card: ' + l); if (l.length > 54) no('too long: ' + l);
      plugin.setPoints(c.slot, 3); yield 1.3; if (c.score !== 3) no('spent, and SCORE ' + c.score); done(c);
    },
  };
  let gen = null, wait = 0, now = '', list = null, n = 0;
  return {
    act() {
      for (const c of ctls) if (c && c.fz !== false) { c.fz = false; if (c.stunt === 'fuzz') c.stunt = ''; }
      if (!D() || !D().game || E.time() < 14 || (D().game.phase !== 'battle' && !gen)) return;
      if (!list) list = Object.keys(CASES).filter((k) => !opt.case || opt.case.split('+').includes(k)).flatMap((k) => [[k, 2], [k, 3]]);
      if (!gen) { const k = list.shift(); if (!k) return; now = k.join(' '); gen = CASES[k[0]](k[1]); wait = 0; }
      D().game.tickets[2] = Math.max(D().game.tickets[2], 300); D().game.tickets[3] = Math.max(D().game.tickets[3], 300);
      if (held) { const o = held.o, r = (o.yaw || 0) * Math.PI / 180, q = o.at || HOME[held.h.team]; if (o.v) o.at = { x: q.x + Math.cos(r) * o.v / 64, y: q.y + Math.sin(r) * o.v / 64 }; setPose(held.h, o); }      // (with a speed it flies on, level)
      if (E.time() >= wait) { try { const r = gen.next(); if (r.done) { gen = null; n++; } else wait = E.time() + r.value; } catch (e) { fail('bail out, ' + now + ': ' + e.message + ' (t ' + E.time().toFixed(1) + ')'); gen = null; held = null; wall = null; for (const c of ctls) if (c && c.stunt === 'x') done(c); } }
      if (held) setPose(held.h, held.o);
      for (const c of ctls) if (c && !c.bot && P(c) && /TOO HIGH/.test(text(c, 'mv_toast_text'))) { fail('"TOO HIGH" on the screen of ' + c.slot); D().players.get(c.slot).toastUntil = 0; }
    },
    after() {
      for (const [c, w] of watch) {
        const p = c.pawn; if (c.gone || p.hp <= 0 || !P(c) || !P(c).deployed || P(c).heli) { w.stuck = 0; w.prev = null; continue; }
        if (inside(w.h, p.pos)) { const v = w.prev; if (w.stuck && v) p.pos = { x: v.x + w.h.pos.x - w.hx, y: v.y + w.h.pos.y - w.hy, z: v.z + w.h.pos.z - w.hz }; p.vel = { x: 0, y: 0, z: 0 }; w.stuck++; w.t++; mostStuck = Math.max(mostStuck, w.stuck); w.prev = { ...p.pos }; w.hx = w.h.pos.x; w.hy = w.h.pos.y; w.hz = w.h.pos.z; }
        else { w.stuck = 0; if (p.pos.z > E.ground(p.pos.x, p.pos.y) + 2) { p.pos.x += p.vel.x / 64; p.pos.y += p.vel.y / 64; } }
      }
    },
    end() { if (gen || (list && list.length)) fail('bail out: not finished: ' + now + ' (' + (list || []).length + ' to go)'); console.log('bail out: ' + n + ' cases; ' + said.join('; ') + '; longest stuck ' + mostStuck + ' ticks; put out of the hull ' + (D().stats.hullFreed || 0) + ', gun seats ' + (D().stats.gunSeats || 0)); },
  };
}
