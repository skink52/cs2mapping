// chute_hook.mjs: the parachute of a helicopter's gunner and passengers (src/33_chute.js), in the whole game. Run it through the mock:
//   node test/mock.mjs 24 300 humans=16 scenario=fuzz fuzz=none river=1 hook=test/chute_hook.mjs [chutes=0]      (chutes=0: a map without the canopy props)
// The mock's pawns only fall; this hook adds what CS2 does with a pawn's sideways speed, walls it does not. Every case runs on both airframes' rider seats.
export function makeHook(E) {
  const { opt, ctls, fail, stats, IN } = E, D = () => E.D(), P = (c) => D().players.get(c.slot), bare = opt.chutes === '0', said = [];
  const no = (m) => { throw new Error(m); }, C = () => D().CONFIG.CHUTE, S = () => D().stats, d2 = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  const props = () => [...E.world.values()].filter((e) => /^mv_chute_\d/.test(e.name) && e.valid), out = () => props().filter((e) => e.pos.z > -3000);
  const parked = (when) => { if (out().length) no(when + ': ' + out().map((e) => e.name + ' at ' + Math.round(e.pos.x) + ' ' + Math.round(e.pos.y) + ' ' + Math.round(e.pos.z)).join(', ') + ' still in the world'); };
  const hold = (c) => { c.stunt = 'x'; c.q = []; c.hold = 0; c.hold = 0; c.god = false; P(c).protectUntil = 0; P(c).protectBase = false;
    { const q = c.pawn; q.TakeDamage = function (d) { return d.mine || (d.damageTypes & 32) || q.hp <= 0 ? Object.getPrototypeOf(q).TakeDamage.call(q, d) : 0; }; } return c; };      // (the war around him is not the test's: only a fall, 32, and the test's own shots count)
  const free = (team, bot) => ctls.find((c) => c && !c.gone && !c.spec && !c.stunt && c.bot === bot && c.team === team && c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).role === 'infantry' && P(c).cls !== 'pilot' && !P(c).aiRole && !P(c).heli && P(c).mount < 0 && !P(c).board);
  const man = function* (team, bot = false) { for (let k = 0; k < 900; k++) { if (k > 50) for (const q of ctls) if (q && !q.gone && !q.stunt && q.bot === bot && q.team === team && P(q) && P(q).deployed && !P(q).aiRole && q.pawn.hp > 0 && (P(q).mount >= 0 || P(q).board || P(q).heli)) { D().fn.unseat(P(q), q.pawn, 'use'); D().fn.unseat(P(q), q.pawn, 'use'); q.pawn.pos = { ...D().flags[0].pos }; q.pawn.vel = { x: 0, y: 0, z: 0 }; if (P(q).cls === 'pilot') { P(q).cls = 'rifleman'; for (const h of D().helis[team]) if (h.owner === q.slot) h.owner = -1; } } const c = free(team, bot); if (c) return hold(c); yield 0.1; } no('no free ' + (bot ? 'bot' : 'man') + ' on side ' + team + ': ' + ctls.filter((c) => c && c.team === team && c.bot === bot).map((c) => c.slot + ' ' + [c.gone, c.spec, c.stunt, c.pawn.hp, P(c) && [P(c).deployed, P(c).role, P(c).cls, P(c).mount, P(c).board, !!P(c).heli]].join('/')).join('; ')); };
  const heli = function* (team) { for (let k = 0; k < 1200; k++) { const h = D().helis[team].find((x) => x.ent && x.state !== 'dead' && x.state !== 'crashing' && !x.engineOut); if (h) return h; yield 0.1; } no('no helicopter on side ' + team); };
  // the airframe held where the case wants it (z over the ground there, speed v along yaw); everybody else out of it
  const HOME = { 2: { x: -1200, y: -700 }, 3: { x: 1400, y: -1100 } };
  const pose = (h, o) => {
    const at = o.at || HOME[h.team], r = (o.yaw || 0) * Math.PI / 180, g = E.ground(at.x, at.y); for (const q of h.seats) if (q.slot >= 0) { const c = ctls[q.slot]; if (c && !(o.keep || []).includes(c)) D().fn.unseat(P(c), c.pawn, 'seat'); }
    h.pos = { x: at.x, y: at.y, z: g + o.z }; h.vel = { x: Math.cos(r) * (o.v || 0), y: Math.sin(r) * (o.v || 0), z: o.vz || 0 }; h.yaw = o.yaw || 0; h.pitch = h.roll = 0; h.speed = o.v || 0; h.alt = o.z; h.landed = !o.z; h.state = o.state || (o.z ? 'flying' : 'parked'); h.hp = h.maxHp; h.owner = -1; h.ai = null;
    h.B = { f: { x: Math.cos(r), y: Math.sin(r), z: 0 }, l: { x: -Math.sin(r), y: Math.cos(r), z: 0 }, u: { x: 0, y: 0, z: 1 } }; h.guardUntil = 1e9; if (o.z) { h.nr = h.rotorSpeed = 1; h.coll = 0.6; }      // (its rotor turns: without it the hull drops like a stone on the man who just jumped)
  };
  const seats = (h, kind) => h.seats.map((s, i) => [s, i]).filter(([s]) => s.kind === kind).map(([, i]) => i);
  const sit = (c, h, i) => { D().fn.unseat(P(c), c.pawn, 'seat'); c.pawn.hp = 100; if (!D().fn.enterHeli(P(c), c.pawn, h, i)) no('not aboard, seat ' + i); };
  const home = (h) => { const p = h.pad.pos; pose(h, { at: p, z: 0, yaw: h.pad.yaw }); h.pos = { ...p }; h.guardUntil = 0; };
  const leave = (c) => D().fn.unseat(P(c), c.pawn, 'use');      // what tickSeat does on E (30_heli); one case presses the key itself
  const kill = (c) => { delete c.pawn.TakeDamage; c.pawn.hp = 0; E.die(c.pawn); };
  const done = (c) => { delete c.pawn.TakeDamage; c.stunt = ''; c.hold = 0; c.god = true; };
  const whole = (c, w) => { const p = c.pawn; if (p.hp !== 100) no(w + ': ' + p.hp + ' health'); if (P(c).chute) no(w + ': still under the canopy'); if (p.mt !== 2 || (p.scale || 1) !== 1 || p.weapons.length < 2) no(w + ': frozen, shrunk or unarmed'); };
  const down = function* (c, most) { const t = E.time(); while (P(c).chute) { if (E.time() - t > most) no('still in the air after ' + most + ' s, ' + Math.round(c.pawn.pos.z - E.ground(c.pawn.pos.x, c.pawn.pos.y)) + ' u up'); yield 0; } return E.time() - t; };
  const CASES = {
    // E on the seat, high and fast: the canopy opens clear of the hull, he comes down slowly where he steers, unhurt and armed
    *bail(team) {
      const h = yield* heli(team), c = yield* man(team), i = seats(h, 'rider')[0], n0 = S().chutes || 0; pose(h, { z: 1600, v: 420, yaw: 30 }); sit(c, h, i); yield 0.05; pose(h, { z: 1600, v: 420, yaw: 30, keep: [c] });
      yield 0.3; const hint = E.hudText(c.slot, 'mv_prompt_text'); if (hint !== 'E  BAIL OUT (PARACHUTE)') no('the seat says "' + hint + '" at 1600 u');
      pose(h, { z: 1600, v: 420, yaw: 30, keep: [c] }); c.hold = IN.USE; yield 0.05; c.hold = 0; const S0 = P(c).chute; if (P(c).heli || !S0 || S().chutes !== n0 + 1) no('E at 1600 u opened no parachute');
      const z0 = c.pawn.pos.z; let fast = 0; while (P(c).chute && !P(c).chute.open) { fast = Math.max(fast, -c.pawn.vel.z); yield 0; } const fell = z0 - c.pawn.pos.z; if (fell < 250 || fell > 420) no('opened after ' + Math.round(fell) + ' u');
      yield 0.8; if (!bare) { if (out().length !== 1) no(out().length + ' canopies'); }
      if (!/W A S D {2}STEER/.test(E.hudText(c.slot, 'mv_prompt_text'))) no('no word of the steering: "' + E.hudText(c.slot, 'mv_prompt_text') + '"');
      const a = { ...c.pawn.pos }, t = E.time(); c.pawn.eye = { pitch: 0, yaw: 90, roll: 0 }; c.hold = IN.FORWARD; let off = 0;
      for (let k = 0; k < 128 && P(c).chute; k++) { yield 0; const e = out()[0]; if (e) off = Math.max(off, d2(e.pos, c.pawn.pos), Math.abs(e.pos.z - c.pawn.pos.z - C().UP)); }
      const b = { ...c.pawn.pos }, sink = (a.z - b.z) / (E.time() - t); if (sink < 170 || sink > 230) no('sinks ' + Math.round(sink) + ' u/s'); if (off > 12) no('the canopy is ' + Math.round(off) + ' u off him');
      if (b.y - a.y < 180) no('W, looking north, took him ' + Math.round(b.y - a.y) + ' u'); c.hold = IN.RIGHT; yield 1.6; const vx = c.pawn.vel.x; if (vx < 120) no('D, looking north, gives him ' + Math.round(vx) + ' u/s to the east'); c.hold = 0;
      const all = E.time() - t + (yield* down(c, 12)); yield 0.05; whole(c, 'down'); if (stats.falls && c.pawn.hp < 100) no('fall damage'); yield 0.8; parked('0.8 s after the landing');
      if ((c.pawn.scale || 1) !== 1) no('scale ' + c.pawn.scale); said.push(h.M.label + ': free fall ' + Math.round(fell) + ' u to ' + Math.round(fast) + ' u/s, sinks ' + Math.round(sink) + ' u/s, ' + Math.round(b.y - a.y) + ' u of W in 2 s, down after ' + (all + 1).toFixed(1) + ' s'); done(c); home(h);
    },
    // (26 Dec) the gunner gets one too; the pilot is told to land; a role change, a side change or a deploy is no jump either
    *others(team) {
      const h = yield* heli(team), g = seats(h, 'gunner')[0], c = yield* man(team), j0 = S().jumps; pose(h, { z: 1200, v: 100 }); sit(c, h, g); leave(c); if (!P(c).chute || P(c).heli) no('the gunner got no parachute, or stayed'); if (S().jumps !== j0 + 1) no('the gunner did not jump');
      yield* down(c, 10); yield 0.1; whole(c, 'the gunner'); done(c); const n0 = S().chutes || 0;
      const q = yield* man(team); pose(h, { z: 1200 }); sit(q, h, 0); h.owner = -1; q.hold = IN.USE; yield 0.05; q.hold = 0; if (!P(q).heli || P(q).chute) no('the pilot left in the air'); if (!/LAND FIRST/.test(E.hudText(q.slot, 'mv_toast_text'))) no('pilot: "' + E.hudText(q.slot, 'mv_toast_text') + '"');
      for (const why of ['role', 'deploy', 'seat']) { pose(h, { z: 1200 }); sit(q, h, seats(h, 'rider')[0]); D().fn.unseat(P(q), q.pawn, why); if (P(q).chute) no('a parachute for "' + why + '"'); E.world.get('mv_kit_t'); const p = D().flags[0].pos; q.pawn.pos = { ...p }; q.pawn.vel = { x: 0, y: 0, z: 0 }; }
      if ((S().chutes || 0) !== n0) no('counted'); kill(q); done(q); home(h);
    },
    // the other ways out stay: the door under 90 u, the rope low and slow; low but fast: the canopy from 200 u, a harmless hop under it
    *low(team) {
      const h = yield* heli(team), c = yield* man(team), i = seats(h, 'rider')[0], r0 = S().ropes; pose(h, { z: 400, v: 200 }); sit(c, h, i); leave(c); if (P(c).chute || S().ropes !== r0 + 1) no('no rope at 400 u, 200 u/s'); yield 3; whole(c, 'roped');
      pose(h, { z: 60 }); sit(c, h, i); leave(c); if (P(c).chute || c.pawn.pos.z > E.ground(c.pawn.pos.x, c.pawn.pos.y) + 10) no('60 u: not at the door'); yield 0.2;
      pose(h, { z: 190, v: 400 }); sit(c, h, i); leave(c); if (P(c).chute) no('a parachute at 190 u'); yield 1.5; whole(c, 'out at 190 u, fast');
      for (const z of [200, 260, 451]) { pose(h, { z, v: z < 450 ? 400 : 0 }); sit(c, h, i); leave(c); if (!P(c).chute) no('no parachute at ' + z + ' u'); yield* down(c, 6); yield 0.1; whole(c, 'out at ' + z + ' u'); yield 0.7; } parked('low exits'); done(c); home(h);
    },
    // killed under the canopy; gone from the server; to the other side; the next life has nothing of it
    *death(team) {
      const h = yield* heli(team), i = seats(h, 'rider')[0]; let c = yield* man(team); pose(h, { z: 1500 }); sit(c, h, i); leave(c); yield 2; if (!P(c).chute.open) no('not open'); const foe = ctls.find((x) => x && !x.gone && !x.spec && x.team === 5 - team && x.pawn.hp > 0 && P(x) && P(x).deployed && !P(x).heli && P(x).mount < 0 && !P(x).board) || no('no enemy');
      c.pawn.TakeDamage({ damage: 40, damageTypes: 2, mine: 1, attacker: foe.pawn }); if (c.pawn.hp >= 100) no('a bullet does nothing to him'); if (!P(c).chute) no('a wound ends it'); c.pawn.TakeDamage({ damage: 500, damageTypes: 2, mine: 1, attacker: foe.pawn }); if (c.pawn.hp > 0 || P(c).chute) no('dead, and the parachute stays'); yield 0.75; parked('0.75 s after his death'); done(c);
      if (!bare) { c = yield* man(team); pose(h, { z: 1500 }); sit(c, h, i); leave(c); yield 2; const was = c.pawn; D().fn.unseat(P(c), was, 'deploy'); if (P(c).chute || out().length) no('a deploy leaves the canopy'); kill(c); done(c); }
      c = yield* man(team); pose(h, { z: 1500 }); sit(c, h, i); leave(c); yield 2; c.team = 5 - team; yield 0.2; if (P(c).chute) no('another side, the same parachute'); yield 0.8; parked('after a side change'); c.pawn.hp = 0; E.die(c.pawn); done(c);
      home(h);
    },
    *gone(team) {
      const h = yield* heli(team), i = seats(h, 'rider')[0], c = yield* man(team), slot = c.slot; pose(h, { z: 1500 }); sit(c, h, i); leave(c); yield 2; E.depart(c, 0.1); yield 1.2; parked('the man has left the server'); if (D().players.has(slot) && D().players.get(slot).chute) no('his record keeps it'); home(h); yield 0.5; const q = E.addPlayer(false, slot, 1); q.name = 'back'; yield 1;
    },
    // the river, a roof, a ledge that is no ground
    *places(team) {
      const h = yield* heli(team), i = seats(h, 'rider')[0], c = yield* man(team), W = E.waterZ, p = () => c.pawn; let hurt = 0;
      let wet = null; for (let y = -3000; y < 3000 && !wet; y += 40) if (E.ground(team === 2 ? -1500 : 1500, y) < W - 50) wet = { x: team === 2 ? -1500 : 1500, y: y + 100 }; if (!wet) no('no river (river=1?)');
      const w0 = S().chuteWater || 0; pose(h, { at: wet, z: 900 }); sit(c, h, i); leave(c); let low = 0; while (P(c).chute) { low = p().pos.z; yield 0; } if (low > W + 12 || low < W - 12) no('let go ' + Math.round(low - W) + ' u over the water'); if ((S().chuteWater || 0) !== w0 + 1) no('not counted as the river'); p().pos.z = E.ground(p().pos.x, p().pos.y); yield 0.8; parked('in the river'); hurt += 100 - p().hp;
      pose(h, { z: 1200 }); sit(c, h, i); leave(c); const roof = E.ground(p().pos.x, p().pos.y) + 500, gge = p().GetGroundEntity; p().GetGroundEntity = function () { return this.pos.z <= roof + 1 ? E.world.get('mv_flagpole_c') || h.ent : undefined; };
      while (P(c).chute) { if (p().pos.z < roof - 30) no('through the roof'); if (p().pos.z < roof) { p().pos.z = roof; p().vel.z = 0; } yield 0; } if (Math.abs(p().pos.z - roof) > 30) no('let go ' + Math.round(p().pos.z - roof) + ' u over the roof'); p().GetGroundEntity = gge; p().pos.z = E.ground(p().pos.x, p().pos.y); hurt += 100 - p().hp; yield 0.8; parked('on a roof');
      pose(h, { z: 1200 }); sit(c, h, i); leave(c); yield 3; const z = p().pos.z, t = E.time(); while (P(c).chute && E.time() - t < 6) { p().pos.z = z; p().vel.z = 0; yield 0; } const hung = E.time() - t; if (P(c).chute || hung > 1.6) no('hung up for ' + hung.toFixed(1) + ' s'); p().pos.z = E.ground(p().pos.x, p().pos.y) + 400; p().vel.z = 0; yield 2; hurt += 100 - p().hp; if (hurt) no('hurt: ' + hurt); done(c); home(h);
    },
    // out over the edge of the area on foot at full speed: the wind takes him back in; and one who jumps out of a crash out there
    *edge(team) {
      const h = yield* heli(team), i = seats(h, 'rider')[0], c = yield* man(team), f = E.footOut, R = D().CONFIG.RING; let st = null;
      for (let k = 0; k < 500 && !st; k++) { const x = (team === 2 ? -1 : 1) * (1000 + 10 * k); if (f(x, 0) > -500) st = { x, y: 0 }; } const yaw = team === 2 ? 180 : 0;
      pose(h, { at: st, z: 1500, v: 60, yaw }); sit(c, h, i); leave(c); if (!P(c).chute) no('refused at ' + Math.round(f(st.x, 0))); c.pawn.eye = { pitch: 0, yaw, roll: 0 }; c.hold = IN.FORWARD; let most = -1e9; while (P(c).chute) { most = Math.max(most, f(c.pawn.pos.x, c.pawn.pos.y)); yield 0; } c.hold = 0;
      if (most > 60) no('steered ' + Math.round(most) + ' u past the line'); yield 0.3; if (P(c).ringOutAt) no('landed out of bounds');
      const far = { x: st.x + (team === 2 ? -700 : 700), y: 0 }; pose(h, { at: far, z: 1500, v: 300, yaw, state: 'crashing' }); h.crashT = E.time(); sit2(c, h, i); leave(c); if (!P(c).chute) no('no bail out of a crashing one'); const o0 = f(c.pawn.pos.x, c.pawn.pos.y); yield 3.5; if (!(c.pawn.hp > 0)) no('killed as out of bounds under the canopy'); yield* down(c, 15); const o1 = f(c.pawn.pos.x, c.pawn.pos.y);
      if (o1 > o0) no('the wind took him out: ' + Math.round(o0) + ' -> ' + Math.round(o1)); said.push('edge: at most ' + Math.round(most) + ' u from the line steering out, blown from ' + Math.round(o0) + ' to ' + Math.round(o1)); c.pawn.pos = { ...D().flags[0].pos }; done(c); home(h);
    },
    // two at once and a third a moment later: apart in the air; more men than canopies
    *many(team) {
      const h = yield* heli(team), rs = seats(h, 'rider'), a = yield* man(team), b = yield* man(team); pose(h, { z: 1500, yaw: 45 }); sit(a, h, rs[0]); sit(b, h, rs[1]); leave(a); leave(b); const A = a.pawn, B = b.pawn; if (d2(A.pos, B.pos) < 31) no('two men jump into each other'); yield 5; const gap = d2(A.pos, B.pos); if (gap < 150) no('two canopies ' + Math.round(gap) + ' u apart'); if (!bare && out().length !== 2) no(out().length + ' canopies for two'); yield* down(a, 10); yield* down(b, 3); yield 0.8; parked('two men');
      const K = C(), n = K.POOL; K.POOL = 1; pose(h, { z: 1200, yaw: 45 }); sit(a, h, rs[0]); sit(b, h, rs[1]); leave(a); leave(b); yield 2; if (!bare && out().length !== 1) no('one canopy in the pool, ' + out().length + ' out'); yield* down(a, 10); yield* down(b, 3); whole(a, 'down'); whole(b, 'down with no canopy to see'); K.POOL = n; yield 0.8; parked('pool of one'); said.push('two men ' + Math.round(gap) + ' u apart after 5 s'); done(a); done(b); home(h);
    },
    // a bot passenger bails out of a helicopter that is going down, and walks on; a flag is not taken from the air
    *bots(team) {
      const h = yield* heli(team), i = seats(h, 'rider')[0], c = yield* man(team, true); pose(h, { z: 1300, v: 250 }); sit(c, h, i); yield 0.1; if (P(c).chute) no('a bot jumps out of a sound helicopter'); pose(h, { z: 1300, v: 250, keep: [c], state: 'crashing' }); h.crashT = E.time(); yield 0.1; if (!P(c).chute) no('the bot stays in a crashing helicopter'); yield* down(c, 12); yield 0.1; whole(c, 'the bot'); done(c); home(h); if (h.state === 'crashing') no('test');
      const q = yield* man(team), f = D().flags[2], H = D().CONFIG.CONQUEST; pose(h, { at: f.pos, z: 1000 }); sit(q, h, i); leave(q); yield 0.5; let air = 0; while (P(q).chute) { q.pawn.pos.x = f.pos.x + 60; q.pawn.pos.y = f.pos.y; if (P(q).here && q.pawn.pos.z > f.pos.z + 40) air++; yield 0; } if (air) no('in the flag\'s circle from the air'); done(q); home(h); void H;
    },
    // the round ends while they hang there, CS2's way (new map entities) and the script's own
    *round(team) {
      for (const soft of [true, false]) {
        const h = yield* heli(team), i = seats(h, 'rider')[0], c = yield* man(team); pose(h, { z: 1600 }); sit(c, h, i); leave(c); yield 2; if (!P(c).chute) no('no parachute'); if (soft) E.softRound(); else E.hardRound(); yield 0.3; if (P(c).chute || D().fn.chutes().men) no((soft ? 'soft' : 'hard') + ' round: still under it'); parked((soft ? 'a soft' : 'a hard') + ' new round'); done(c);
        while (D().game.phase !== 'battle') yield 0.2; yield 6;
      }
    },
  };
  // boarding refuses a crashing airframe: aboard before it goes down
  const sit2 = (c, h, i) => { const s = h.state; h.state = 'flying'; sit(c, h, i); h.state = s; };
  let gen = null, wait = 0, now = '', list = null, n = 0;
  return {
    act() {
      for (const c of ctls) if (c && c.fz !== false) { c.fz = false; if (c.stunt === 'fuzz') c.stunt = ''; }      // (no random hands on anybody: test/mock_fuzz.mjs)
      if (!D() || !D().game || E.time() < 14 || (D().game.phase !== 'battle' && !gen)) return;
      if (!list) list = Object.keys(CASES).filter((k) => !opt.case || k === opt.case).flatMap((k) => [[k, 2], [k, 3]]);
      if (!gen) { const k = list.shift(); if (!k) return; now = k.join(' '); gen = CASES[k[0]](k[1]); wait = 0; }
      D().game.tickets[2] = Math.max(D().game.tickets[2], 300); D().game.tickets[3] = Math.max(D().game.tickets[3], 300);
      for (const c of ctls) if (c && c.stunt !== 'x' && P(c) && P(c).chute) { D().fn.unseat(P(c), c.pawn, 'deploy'); c.pawn.pos.z = E.ground(c.pawn.pos.x, c.pawn.pos.y); c.pawn.vel = { x: 0, y: 0, z: 0 }; }      // (a driver's own jump: not one of the canopies counted here)
      if (E.time() < wait) return;
      try { const r = gen.next(); if (r.done) { gen = null; n++; } else wait = E.time() + r.value; } catch (e) { fail('parachute, ' + now + ': ' + e.message + ' (t ' + E.time().toFixed(1) + ')'); gen = null; for (const c of ctls) if (c && c.stunt === 'x') done(c); }
    },
    after() { for (const c of ctls) if (c && !c.gone && c.stunt === 'x' && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && c.pawn.pos.z > E.ground(c.pawn.pos.x, c.pawn.pos.y) + 2) { c.pawn.pos.x += c.pawn.vel.x / 64; c.pawn.pos.y += c.pawn.vel.y / 64; } },
    end() { if (gen || (list && list.length)) fail('parachute: not finished: ' + now + ' (' + (list || []).length + ' to go)'); console.log('parachutes: ' + n + ' cases; ' + said.join('; ') + '; no prop for ' + (S().chuteNoProp || 0) + ' of ' + (S().chutes || 0)); },
  };
}
