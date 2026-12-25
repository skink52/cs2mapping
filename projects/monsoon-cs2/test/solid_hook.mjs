// solid_hook.mjs: men are solid, as in CS2 with mp_solid_teammates 1 (test/mock.mjs hook=test/solid_hook.mjs solid=1; test/join.mjs runs it). A man who starts a step inside
// another can't move; one who would walk into another stops, or steps round him. Fails when the script puts a man into another, or leaves two stuck.
//   case=wave    every living man is sent to the briefing room at once, again and again: base, flags, pads, bots and humans, all in one tick
//   case=stack   men are put on one spot by the test (as CS2 itself might): the script's net frees them
//   case=room    the same in a room with walls and a roof 90 u up (roof=): nobody may end in or behind a wall; box=throw: the box trace is refused; w=40: too small for two, so they stay
//   case=exits   two men leave by one helicopter door, two rope down side by side, a man leaves a mounted gun with another at its seat, a bot comes for a gun
export function makeHook(E) {
  const I = E.Instance, engine = { TraceBox: I.TraceBox, TraceLine: I.TraceLine }; let room = null;
  const inRoom = (q) => Math.abs(q.x - room.x) < 700 && Math.abs(q.y - room.y) < 700, wall = (q) => Math.max(Math.abs(q.x - room.x), Math.abs(q.y - room.y));
  I.TraceBox = (o) => {
    if (E.opt.box === 'throw') throw new Error('refused');
    if (room && inRoom(o.start) && ((wall(o.start) < room.w && o.start.z + o.maxs.z > room.z + room.h) || Math.abs(wall(o.start) - room.w) < 20)) return { didHit: true, startedInSolid: true, fraction: 0, end: { ...o.start }, normal: { x: 0, y: 0, z: 1 } };
    return engine.TraceBox(o);
  };
  I.TraceLine = (o) => { if (room && inRoom(o.start) && (wall(o.start) < room.w) !== (wall(o.end) < room.w)) return { didHit: true, startedInSolid: false, fraction: 0.5, end: { ...o.start }, normal: { x: 1, y: 0, z: 0 } }; return engine.TraceLine(o); };
  const { opt, ctls, fail, stats } = E, D = () => E.D(), P = (c) => D().players.get(c.slot), prev = new Map(), stuck = new Map(), said = new Set(), n = { put: 0, blocked: 0, most: 0, waves: 0, stuckTicks: 0, flag: 0, pad: 0 };
  const once = (k, m) => { if (!said.has(k)) { said.add(k); fail('solid: ' + m + ' (t ' + E.time().toFixed(2) + ')'); } };
  const real = (c) => c && !c.gone && !c.spec && c.pawn.valid && c.pawn.hp > 0 && !c.pawn.driver && P(c) && P(c).deployed && !P(c).heli;
  const hit = (a, b, w) => Math.abs(a.x - b.x) < w && Math.abs(a.y - b.y) < w && Math.abs(a.z - b.z) < 70;
  const foot = (c) => real(c) && P(c).mount < 0 && !P(c).board && !P(c).ropeUntil;
  let next = 14, gen = null, wait = 0, done = !['room', 'exits'].includes(opt.case);
  const hum = () => ctls.filter((c) => foot(c) && !c.bot && P(c).cls !== 'pilot' && c.stunt !== 'x'), hold = (c) => { c.stunt = 'x'; c.q = []; c.hold = 0; c.pawn.keys = 0; c.god = true; }, put = (c, q) => { c.pawn.pos = { x: q.x, y: q.y, z: q.z }; prev.set(c.slot, { ...c.pawn.pos }); };
  const marks = [...E.world].filter(([k]) => /spawn|seat/.test(k)).map(([, e]) => e.pos);      // (the map's own points: the ground here is only roughly theirs)
  const no = (m) => { throw new Error(m); }, apart = (a, b) => !hit(a.pawn.pos, b.pawn.pos, 31);
  const SETS = {
    *room() {
      while (!(D().game.phase === 'battle' && hum().length > 4 && E.time() > 20)) yield 0.1; const s = E.world.get('mv_flagspawn_c_1').pos, f = { x: s.x, y: s.y, z: E.ground(s.x, s.y) }; const l = hum().slice(0, 3); l.forEach(hold);
      room = { ...f, w: +(opt.w || 80), h: +(opt.roof || 90) }; if (opt.box === 'throw') room.w = 120; l.forEach((c) => put(c, { ...f, z: f.z + 1 })); yield 5;
      for (const c of l) { const p = c.pawn.pos; if (wall(p) > room.w - 15) no('slot ' + c.slot + ' was moved into a wall or through it, ' + Math.round(wall(p)) + ' u from the middle of a room of ' + room.w); if (Math.abs(p.z - f.z) > 8) no('slot ' + c.slot + ' stands ' + Math.round(p.z - f.z) + ' u off the floor'); }
      if (!opt.w) for (const a of l) for (const b of l) if (a !== b && !apart(a, b)) no('slots ' + a.slot + ' and ' + b.slot + ' are still in each other');
    },
    *exits() {
      while (!(D().game.phase === 'battle' && hum().filter((c) => c.team === 2).length > 2 && E.time() > 20)) yield 0.1; const l = hum().filter((c) => c.team === 2).slice(0, 2), F = D().fn, h = D().helis[2].find((x) => x.ent && x.M.SEATS.filter((q) => q.kind === 'rider').length > 1), r1 = h.M.SEATS.findIndex((q) => q.kind === 'rider'); l.forEach(hold);
      const pose = (z, yaw) => { const r = yaw * Math.PI / 180; h.pos = { x: -1200, y: -700, z: E.ground(-1200, -700) + z }; h.vel = { x: 0, y: 0, z: 0 }; h.yaw = yaw; h.speed = 0; h.alt = z; h.landed = z === 0; h.state = z ? 'flying' : 'parked'; h.B = { f: { x: Math.cos(r), y: Math.sin(r), z: 0 }, l: { x: -Math.sin(r), y: Math.cos(r), z: 0 }, u: { x: 0, y: 0, z: 1 } }; h.guardUntil = 1e9; for (const q of h.seats) if (q.slot >= 0 && !l.some((c) => c.slot === q.slot)) F.unseat(P(ctls[q.slot]), ctls[q.slot].pawn, 'seat'); };
      pose(0, 0); for (const c of l) { if (!F.enterHeli(P(c), c.pawn, h, r1)) no('not aboard'); F.unseat(P(c), c.pawn, 'use'); } if (!apart(...l)) no('two men left by one door into each other'); yield 0.2;
      pose(350, 45); l.forEach((c, i) => F.enterHeli(P(c), c.pawn, h, r1 + i) || no('not aboard (rope)')); l.forEach((c) => F.unseat(P(c), c.pawn, 'seat')); if (hit(l[0].pawn.pos, l[1].pawn.pos, 32)) no('two men rope down into each other'); yield 1; h.guardUntil = 0;
      const m = D().mounts.find((x) => x.user < 0 && (!x.team || x.team === 2) && !x.flag) || D().mounts.find((x) => x.user < 0 && x.team !== 3), [a, b] = l; put(a, m.seat.pos); if (!F.takeMount(P(a), a.pawn, m)) no('the gun is not his'); put(b, { ...m.seat.pos, z: E.ground(m.seat.pos.x, m.seat.pos.y) }); yield 0.1; put(b, { ...m.seat.pos }); F.unseat(P(a), a.pawn, 'use'); if (!apart(a, b)) no('a man left the mounted gun into the one behind it');
      const bot = ctls.find((c) => foot(c) && c.bot && c.team === 2) || no('no bot'), st = F.mountStandPos(m, m.aimYaw); put(b, st); yield 0.05; put(b, st); const was = { ...st }; if (F.takeMount(P(bot), bot.pawn, m) || Math.hypot(b.pawn.pos.x - was.x, b.pawn.pos.y - was.y) > 1) no('a bot pushed a man from the grips');
      put(a, { ...st, x: st.x + 200 }); const foe = ctls.find((c) => foot(c) && c.team === 3) || no('no enemy'); put(b, { ...st, x: st.x + 300 }); foe.stunt = 'x'; put(foe, st); yield 0.05; put(foe, st); if (!F.takeMount(P(bot), bot.pawn, m)) no('an enemy at the grips keeps the bot off the gun');
      // a human at the grips when another human takes the gun; men the crash did not kill; a bot sat down at its howitzer where a man stands
      F.unseat(P(bot), bot.pawn, 'use'); put(foe, { ...st, x: st.x - 400 }); put(bot, { ...st, y: st.y + 400 }); foe.stunt = ''; put(a, { ...st, x: st.x + 200 }); put(b, st); yield 0.05; put(b, st); if (!F.takeMount(P(a), a.pawn, m)) no('the gun is not his (2)'); if (!apart(a, b)) no('a man took a mounted gun from inside the one at its grips'); F.unseat(P(a), a.pawn, 'use');
      pose(0, 0); h.hp = h.maxHp; put(b, { ...st, x: st.x + 500 }); for (const c of l) { c.pawn.pos = { ...h.pos }; if (!F.enterHeli(P(c), c.pawn, h, r1 + l.indexOf(c))) no('not aboard (crash)'); } h.guardUntil = 0; const kill = l.map((c) => [c, c.pawn.Kill, c.pawn.TakeDamage]); for (const [c] of kill) { c.pawn.Kill = () => {}; c.pawn.TakeDamage = () => 0; } const v0 = D().stats.crashSurvivors || 0; h.landed = true; F.damageHeli(h, 99999, -1, 'at');
      for (const [c, k, t] of kill) { c.pawn.Kill = k; c.pawn.TakeDamage = t; } if ((D().stats.crashSurvivors || 0) !== v0 + 2) no('survivors ' + ((D().stats.crashSurvivors || 0) - v0)); if (!apart(...l)) no('two men the crash did not kill stand in each other');
      const g = D().guns[2].find((x) => x.seat), cr = ctls.find((c) => foot(c) && c.bot && c.team === 2) || no('no bot (crew)'); yield 0.2; put(b, g.seat.pos); yield 0.05; put(b, g.seat.pos); const q = P(cr); q.aiRole = 'crew'; q.crew = D().guns[2].indexOf(g); F.aiDeploy(q, cr.pawn); prev.set(cr.slot, { ...cr.pawn.pos }); if (!apart(cr, b)) no('a bot was sat down at its gun inside a man'); F.unseat(q, cr.pawn, 'role'); q.aiRole = ''; q.crew = -1; g.ai = null; put(cr, { ...g.seat.pos, x: g.seat.pos.x + 200 }); D().fn.freeze(q, cr.pawn, false);
    },
  };
  if (!done) gen = SETS[opt.case]();
  return {
    act() {
      if (gen && E.time() >= wait) { try { const r = gen.next(); if (r.done) { gen = null; done = true; } else wait = E.time() + r.value; } catch (e) { fail('solid ' + opt.case + ': ' + e.message); gen = null; done = true; } }
      const men = ctls.filter(real), t = E.time();
      for (const c of men) {      // what the engine lets each man do of the step he wants
        const a = prev.get(c.slot), p = c.pawn.pos; if (!a || !foot(c)) continue;
        const others = men.filter((o) => o !== c && Math.abs(o.pawn.pos.x - a.x) < 80 && Math.abs(o.pawn.pos.y - a.y) < 80); if (!others.length) continue;
        if (Math.hypot(p.x - a.x, p.y - a.y) > 40) continue;      // (a test's own teleport)
        const was = (o) => prev.get(o.slot) || o.pawn.pos;
        if (others.some((o) => hit(a, was(o), 31))) { c.pawn.pos = { ...a }; n.stuckTicks++; continue; }
        const busy = (q) => others.some((o) => hit(q, o.pawn.pos, 32) || hit(q, was(o), 32)); if (!busy(p)) continue;
        n.blocked++; const dx = p.x - a.x, dy = p.y - a.y, tries = [[-dy, dx], [dy, -dx]].map(([x, y]) => ({ x: a.x + x, y: a.y + y, z: p.z })).filter((q) => !busy(q));
        c.pawn.pos = tries.length ? tries[c.slot % tries.length] : { ...a };
      }
      if (opt.case === 'wave' && t > next && D().game.phase === 'battle') {      // all of them back at once, some to a flag, some as PILOT
        next = t + 9; n.waves++; let k = 0;
        for (const f of D().flags) { f.owner = k++ % 2 ? 3 : 2; f.n[2] = f.n[3] = 0; }
        for (const c of ctls) { const q = c && !c.gone && !c.spec && P(c); if (!q || !q.team || c.pawn.hp <= 0) continue; if (q.heli || q.mount >= 0 || q.board || q.chute) continue; q.deployed = false; q.deployAt = t + 0.5; q.waveFrom = 0; q.spawnSel = c.slot % 3 === 0 ? D().flags.find((f) => f.owner === q.team).id : 'base'; if (!c.bot && c.slot % 7 === 1) { D().fn.grantSeat(q); q.cls = 'pilot'; q.clsPick = true; q.kitNext = 'pilot'; } }
      }
      if (opt.case === 'stack' && t > next && D().game.phase === 'battle') {
        const l = ctls.filter(foot).filter((c) => c.stunt !== 'x').slice(0, 5); if (l.length === 5) { next = t + 6; n.waves++; for (const c of l.slice(1)) c.pawn.pos = { ...l[0].pawn.pos };  }
      }
      for (const c of ctls) if (c) prev.set(c.slot, { ...c.pawn.pos });
    },
    after() {
      const men = ctls.filter(real), t = E.time(), now = new Set();
      for (const c of men) { const a = prev.get(c.slot), p = c.pawn.pos; if (a && Math.hypot(p.x - a.x, p.y - a.y, p.z - a.z) > 60) { c.putAt = t; n.put++; if (P(c).spawnSel !== 'base') n.flag++; if (P(c).cls === 'pilot' && !c.bot) n.pad++; } }
      for (const c of men) if (c.putAt === t && !room) { const p = c.pawn.pos, g = E.ground(p.x, p.y); if (foot(c) && p.z < g - 2 && !marks.some((m) => Math.hypot(m.x - p.x, m.y - p.y) < 3)) once('under', 'slot ' + c.slot + ' was put ' + Math.round(g - p.z) + ' u under the ground at ' + Math.round(p.x) + ' ' + Math.round(p.y)); }
      let same = 0; for (const c of men) if (c.putAt === t) same++; n.most = Math.max(n.most, same);
      for (let i = 0; i < men.length; i++) for (let j = i + 1; j < men.length; j++) {
        const a = men[i], b = men[j]; if (!hit(a.pawn.pos, b.pawn.pos, 31)) continue; const k = a.slot + ' ' + b.slot, s = stuck.get(k) || t; now.add(k); stuck.set(k, s);
        const who = (c) => 'slot ' + c.slot + (c.bot ? ' (bot, ' + (P(c).aiRole || 'infantry') : ' (human, ' + P(c).cls) + (P(c).mount >= 0 ? ', mounted gun' : P(c).board ? ', gun sight' : '') + ')';
        if (opt.case !== 'stack' && (a.putAt === t || b.putAt === t)) once('put', 'the script put ' + who(a) + ' and ' + who(b) + ' into each other at ' + Math.round(a.pawn.pos.x) + ' ' + Math.round(a.pawn.pos.y));
        if (t - s > 1.6 && !opt.w) once('stuck', who(a) + ' and ' + who(b) + ' have been stuck inside each other for ' + (t - s).toFixed(1) + ' s');
      }
      for (const k of [...stuck.keys()]) if (!now.has(k)) stuck.delete(k);
      for (const c of men) prev.set(c.slot, { ...c.pawn.pos });
    },
    end() { const S = D().stats; if (!done) fail('solid ' + opt.case + ' did not finish'); if ((opt.case === 'wave' || opt.case === 'stack') && (S.spotNone || 0) > 0) fail('solid: no spot found ' + S.spotNone + ' times'); if (['wave', 'stack'].includes(opt.case) && n.waves < 3) fail('solid: only ' + n.waves + ' waves'); console.log('solid: ' + n.put + ' men put somewhere, at most ' + n.most + ' in a tick (' + n.flag + ' at a flag, ' + n.pad + ' PILOTs), ' + n.waves + ' waves; spots taken ' + (S.spotTaken || 0) + ', none found ' + (S.spotNone || 0) + ', freed ' + (S.unstuck || 0) + '; steps blocked ' + n.blocked); },
  };
}
