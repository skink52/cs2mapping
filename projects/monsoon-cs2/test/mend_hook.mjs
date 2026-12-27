// mend_hook.mjs: the last mends of mv-2.11 (27 Dec 2026). AI-generated (Claude) for skink52.
//   node test/mock.mjs 24 300 humans=16 scenario=fuzz fuzz=none plugin=1 hook=test/mend_hook.mjs [case=infantry|slot|chat|over|cvars]
export function makeHook(E) {
  const { opt, ctls, stats, fail, hooks } = E, D = () => E.D(), P = (c) => D().players.get(c.slot), G = () => D().game, no = (m) => { throw new Error(m); }, say = (c, t) => hooks.chat({ player: c, text: t, team: false });
  const chat = () => (stats.chat || []).length, foot = (f) => ctls.find((c) => c && !c.gone && !c.spec && !c.bot && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board && P(c).cls !== 'pilot' && (!f || f(c)));
  const man = function* (f) { for (let k = 0; k < 900; k++) { const c = foot(f); if (c && G().phase === 'battle' && !G().over) { c.stunt = 'x'; c.hold = 0; c.pawn.keys = 0; c.god = true; return c; } yield 0.1; } no('nobody on foot'); };
  const CASES = {
    *infantry() {      // MON-2: a word near the base is no lift to the front
      const c = yield* man(), p = P(c), f = D().flags.find((x) => x.id === 'c') || D().flags[0]; const was = f.owner; f.owner = c.team; p.spawnSel = f.id; const b = D().fn.ssBase(c.team); c.pawn.pos = { x: b.x, y: b.y, z: b.z === undefined ? c.pawn.pos.z : b.z + 5 };
      p.cls = 'support'; p.clsPick = true; const at = { ...c.pawn.pos }; say(c, '!infantry'); const d = Math.hypot(c.pawn.pos.x - at.x, c.pawn.pos.y - at.y); f.owner = was; if (d > 60) no('!infantry moved him ' + d.toFixed(0) + ' u'); c.stunt = '';
    },
    *slot() {      // MON-3: what he shot at does not count for whoever takes his slot
      const c = yield* man(), v = yield* man((q) => q.team !== c.team), s = c.slot; const h = D().helis[v.team][0]; h.lastHitBy = s; P(v).dmgBy.set(s, { d: 60, at: E.time() }); D().crateLocal.set(s, { at: E.time(), alive: 0 });
      E.depart(c, 0.1); hooks.disc({ playerSlot: s }); if (h.lastHitBy === s) no('the crash credit stays with the slot'); if (P(v).dmgBy.has(s)) no('the assist stays with the slot'); if (D().crateLocal.has(s)) no('the crate wait stays with the slot'); v.stunt = ''; yield 1; E.addPlayer(false, s);
    },
    *chat() {      // MON-4: no flood; the switch itself always works
      const c = yield* man(), p = P(c); yield 14; const n0 = chat(); for (let k = 0; k < 20; k++) { say(c, '!nohud'); if (!p.hudOff) no('!nohud did not switch off'); say(c, '!hud'); if (p.hudOff) no('!hud did not switch on'); } say(c, '!nohud'); for (let k = 0; k < 10; k++) say(c, '!pos');
      if (chat() > n0) no('a line in the same tick'); yield 14; const L = stats.chat.slice(n0).map((x) => x.text).filter((t) => /HUD off|HUD back on| at x /.test(t)); say(c, '!hud'); if (L.length > 2) no(L.length + ' lines for all: ' + L.slice(0, 3).join(' | ')); if (!L.some((t) => / at x /.test(t))) no('!pos without a HUD got no answer'); c.stunt = '';
    },
    *over() {      // MON-5: nothing for sale on the win screen
      const c = yield* man(), p = P(c); if (!D().fn.armoryOpen()) return; p.rq = 60; const e0 = stats.evt | 0; G().over = true; const pend = D().srv.pend.size; say(c, '!armory rifle'); const n = D().srv.pend.size; G().over = false; if (n > pend) no('a rifle was sold on the win screen'); c.stunt = '';
    },
    *cvars() {      // MON-1: an empty server slept and its cvars are CS2's again: a man joins, all is ours again
      const C = E.cvars; Object.assign(C, { mp_respawn_on_death_t: 0, mp_respawn_on_death_ct: 0, mp_roundtime: 5, mp_give_player_c4: 1, mp_startmoney: 800, mp_timelimit: 5 }); hooks.round(); yield 1;
      for (const [k, v] of Object.entries({ mp_respawn_on_death_t: 1, mp_respawn_on_death_ct: 1, mp_roundtime: 21, mp_give_player_c4: 0, mp_startmoney: 0, mp_timelimit: 45 })) if (C[k] !== v) no(k + ' is ' + C[k] + ', wanted ' + v);
      yield 10; const n = stats.cmds.mp_startmoney; yield 10; if (stats.cmds.mp_startmoney !== n) no('the list goes out again and again'); G().over = true; C.mp_freezetime = 5; C.mp_ignore_round_win_conditions = 0; D().fn.enforceCvars('test'); G().over = false; if (C.mp_ignore_round_win_conditions !== 0) no('the round-end switch was set while the round ends'); if (C.mp_freezetime !== 0) no('mp_freezetime');
      C.mp_ignore_round_win_conditions = 1;
    },
  };
  let list = null, gen = null, wait = 0, now = '', n = 0;
  return {
    act() {
      for (const c of ctls) if (c && c.fz !== false) { c.fz = false; if (c.stunt === 'fuzz') c.stunt = ''; }
      if (!D() || !D().game || E.time() < 20) return; if (!list) list = Object.keys(CASES).filter((k) => !opt.case || opt.case.split('+').includes(k));
      if (!gen) { const k = list.shift(); if (!k) return; now = k; gen = CASES[k](); wait = 0; } if (E.time() < wait) return;
      try { const r = gen.next(); if (r.done) { gen = null; n++; } else wait = E.time() + r.value; } catch (e) { fail('mend, ' + now + ': ' + e.message + ' (t ' + E.time().toFixed(1) + ')'); gen = null; for (const c of ctls) if (c && c.stunt === 'x') c.stunt = ''; }
    },
    after() {}, end() { if (gen || (list && list.length)) fail('mend: not finished: ' + now); console.log('mend: ' + n + ' cases'); },
  };
}
