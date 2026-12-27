// guest_hook.mjs: who harms the map's guest dies (src/37_guest.js). AI-generated (Claude) for skink52, 26 Dec 2026.
//   node test/mock.mjs 64 200 humans=48 plugin=1 scenario=churn hook=test/guest_hook.mjs storm=1      (anybody, at any moment)
//   node test/mock.mjs 24 300 humans=16 scenario=fuzz fuzz=none plugin=1 hook=test/guest_hook.mjs [case=kill|twice|refuse|assist|seat|bot|leave|reload|all]
export function makeHook(E) {
  const { opt, ctls, world, stats, fail, hooks, plugin } = E, D = () => E.D(), P = (c) => D().players.get(c.slot), G = () => D().game, no = (m) => { throw new Error(m); }, S = () => D().stats;
  const Ent = E.Ent, WORDS = 'hurt Tom.', guest = new Ent('tom', 'prop_dynamic', { x: 0, y: 0, z: 0 });      // (his own entity: not one of the map script's)
  const alive = (c) => c && !c.gone && !c.spec && c.pawn.hp > 0 && P(c) && P(c).deployed, foot = (f) => ctls.find((c) => alive(c) && !c.stunt && !c.bot && P(c).cls !== 'pilot' && !P(c).heli && P(c).mount < 0 && !P(c).board && (!f || f(c)));
  const at = (c) => { guest.pos = { x: c.pawn.pos.x + 60, y: c.pawn.pos.y, z: c.pawn.pos.z + 20 }; }, hit = (c, o = {}) => { at(c); hooks.inputs.guest_hurt({ caller: guest, activator: c.pawn, ...o }); };
  const score = () => ctls.filter((c) => c && !c.gone && P(c)).map((c) => c.slot + ':' + [P(c).kills, P(c).merit, P(c).caps | 0, plugin ? plugin.events.filter((e) => e.slot === c.slot && /kill|assist|defend/.test(e.name)).length : 0].join('/')).join(' ');
  const line = (c) => ['mv_feed_1', 'mv_feed_2', 'mv_feed_3'].map((id) => E.hudText(c.slot, id)).find((t) => t && t.endsWith(WORDS)) || '';
  const man = function* (f) { for (let k = 0; k < 900; k++) { const c = foot(f); if (c && G().phase === 'battle' && !G().over) { c.stunt = 'x'; c.hold = 0; c.pawn.keys = 0; c.god = true; P(c).dmgBy.clear(); return c; } yield 0.1; } no('nobody on foot'); };
  const back = function* (c) { for (let k = 0; k < 900; k++) { if (alive(c)) return; P(c) && (P(c).deployAt = Math.min(P(c).deployAt, E.time())); yield 0.1; } no('he does not come back'); };
  const T = (c) => G().tickets[c.team], fresh = () => { D().fn.guest.done.clear(); };
  // the guest's death list for one man: dead at once, nobody credited, the line for everybody, tickets as told
  const dies = function* (c, cost, w) { G().tickets[2] = G().tickets[3] = 300; const t = T(c), s0 = score(), f0 = S().guestKills | 0; hit(c); if (c.pawn.hp > 0) no(w + ': he lives'); if (T(c) !== t - cost) no(w + ': ' + (t - T(c)) + ' tickets, want ' + cost); if (score() !== s0) no(w + ': somebody was credited\n' + s0 + '\n' + score()); if ((S().guestKills | 0) !== f0 + 1) no(w + ': counted ' + ((S().guestKills | 0) - f0)); hit(c); if (T(c) !== t - cost) no(w + ': a second hit on a dead man cost a ticket'); yield 0.1; };
  const CASES = {
    *kill() {
      const c = yield* man(), on = ctls.filter((x) => x && !x.bot && !x.gone && !x.spec && x !== c && P(x)); fresh(); yield* dies(c, 0, 'the first time'); yield 0.6;
      const seen = on.filter((x) => line(x) === D().fn.nameOf(c.slot) + ' ' + WORDS).length; if (seen < on.length - 1) no('the line stands on ' + seen + ' of ' + on.length + ' screens: "' + line(on[0]) + '"'); c.stunt = '';
    },
    *twice() {      // the second life costs a ticket, the next round starts anew; another man is free of his own
      const c = yield* man(), b = yield* man(); fresh(); yield* dies(c, 0, 'life 1'); yield* back(c); yield* dies(c, 1, 'life 2'); yield* dies(b, 0, 'another man'); yield* back(c); G().round++; yield* dies(c, 0, 'the next round'); c.stunt = b.stunt = '';
    },
    *refuse() {
      const c = yield* man(), b = yield* man(), n = S().guestKills | 0, live = (w) => { if (c.pawn.hp <= 0 || (S().guestKills | 0) !== n) no(w + ': he died'); };
      hit(c, { caller: b.pawn }); live('called by a player'); hit(c, { caller: undefined }); live('called by nobody'); hooks.inputs.guest_hurt({}); hooks.inputs.guest_hurt(undefined); live('no data');
      const x = new Ent('mv_chute_1', 'prop_dynamic', c.pawn.pos); hit(c, { caller: x }); live('another entity'); const w = new Ent('tom', 'weapon_knife', c.pawn.pos); hit(c, { caller: w }); live('a gun of that name'); const v = new Ent('tom', 'prop_dynamic', c.pawn.pos); v.valid = false; hit(c, { caller: v }); live('an entity that is gone'); hit(c, { caller: new Ent('', 'prop_dynamic', c.pawn.pos) }); live('a prop without a name');
      hit(c, { activator: undefined }); hit(c, { activator: guest }); live('no player named'); at(c); guest.pos.x += 900; hooks.inputs.guest_hurt({ caller: guest, activator: c.pawn }); live('from far away');
      const C = D().CONFIG.GUEST; C.ON = false; hit(c); live('switched off'); C.ON = true;
      const p = P(c); p.deployed = false; hit(c); live('in the briefing room'); p.deployed = true;
      const g2 = new Ent('guest:', 'prop_dynamic', { ...c.pawn.pos }), n0 = D().fn.guestWords(g2); if (n0 !== 'hurt a guest.') no('no words: "' + n0 + '"'); g2.name = 'guest:broke_the_vase.'; if (D().fn.guestWords(g2) !== 'broke the vase.') no('own words: ' + D().fn.guestWords(g2)); g2.name = 'guest:' + 'a\n\u2028_b'.repeat(40); if (D().fn.guestWords(g2).length > C.TEXT_MAX || /[\n\u2028]/.test(D().fn.guestWords(g2))) no('words not cleaned'); hit(c, { activator: ctls[c.slot] }); if (c.pawn.hp > 0) no('named by his controller: he lives'); c.stunt = b.stunt = ''; yield 0.1;
    },
    *early() {      // in the prep, a warm-up or after the end he dies too, with the line, but no ticket is touched and his free one stays
      const c = yield* man(); fresh(); const ph = G().phase; G().phase = 'prep'; const t = T(c); hit(c); if (c.pawn.hp > 0 || T(c) !== t) no('in the prep: ' + c.pawn.hp + ' health, ' + (t - T(c)) + ' tickets'); G().phase = ph; yield* back(c); yield* dies(c, 0, 'his free one after that'); yield* back(c); G().over = true; const u = T(c); hit(c); const hp = c.pawn.hp; G().over = false; if (hp > 0 || T(c) !== u) no('after the end: ' + hp + ' health, ' + (u - T(c)) + ' tickets'); c.stunt = ''; yield 0.1;
    },
    *assist() {      // an enemy and a mate have just hurt him: nobody gets anything; CS2 names the enemy as killer all the same: nor then
      const c = yield* man(), e = yield* man((q) => q.team !== c.team), m = yield* man((q) => q.team === c.team); fresh(); c.god = false;
      for (const q of [e, m]) { c.pawn.hp = 100; P(c).protectUntil = 0; hooks.damage({ player: c.pawn, damage: 60, damageTypes: 2, damageFlags: 0, hitGroup: 0, attacker: q.pawn }); } c.pawn.hp = 30; yield* dies(c, 0, 'hurt by others before');
      yield* back(c); const TD = c.pawn.TakeDamage; c.pawn.TakeDamage = function (d) { return TD.call(this, { ...d, attacker: e.pawn, inflictor: e.pawn }); }; const k = P(e).kills; yield* dies(c, 1, 'CS2 names an enemy'); delete c.pawn.TakeDamage; if (P(e).kills !== k) no('a kill for the enemy');
      for (const q of [c, e, m]) q.stunt = '';
    },
    *seat() {
      const c = yield* man(); fresh(); let h; for (let k = 0; k < 900 && !(h = D().helis[c.team].find((x) => x.ent && x.state === 'parked' && !x.engineOut && x.seats.some((s) => s.kind === 'gunner' && s.slot < 0))); k++) yield 0.1; if (!h) no('no helicopter');
      const i = h.seats.findIndex((s) => s.kind === 'gunner'); if (!D().fn.enterHeli(P(c), c.pawn, h, i)) no('not aboard'); yield 0.1; yield* dies(c, 0, 'in a helicopter'); if (h.seats[i].slot === c.slot) no('his seat is not free');
      yield* back(c); let m; for (let k = 0; k < 600 && !(m = D().mounts.find((x) => x.user < 0 && !x.flag && (!x.team || x.team === c.team))); k++) yield 0.1; if (m) { c.pawn.pos = { ...m.seat.pos }; D().fn.takeMount(P(c), c.pawn, m); yield 0.1; yield* dies(c, 1, 'at a gun'); if (m.user === c.slot) no('the gun is still his'); } c.stunt = '';
    },
    *bot() {      // a bot does it: he dies too
      let b; for (let k = 0; k < 600 && !(b = ctls.find((q) => alive(q) && q.bot && !q.stunt && !P(q).heli && P(q).mount < 0 && G().phase === 'battle')); k++) yield 0.1; if (!b) no('no bot'); fresh(); yield* dies(b, 0, 'a bot');
    },
    *leave() {      // he leaves and comes back in the same round: the free one is gone
      const c = yield* man(); fresh(); c.name = 'The Same Man'; yield* dies(c, 0, 'before he left'); const s = c.slot; E.depart(c, 0.1); hooks.disc({ playerSlot: s }); yield 1; const d = E.addPlayer(false, s); d.name = 'The Same Man'; d.team = c.team; yield* back(d); d.stunt = 'x'; d.god = true; yield* dies(d, 1, 'back again'); d.stunt = '';
    },
    *reload() { const c = yield* man(); fresh(); yield* dies(c, 0, 'before the reload'); E.reload(); yield 0.5; yield* back(c); c.stunt = 'x'; yield* dies(c, 1, 'after the reload'); c.stunt = ''; },
    *all() {      // everybody in one tick
      yield* man(); for (let k = 0; k < 600 && ctls.filter(alive).length < ctls.length * 0.6; k++) yield 0.1; fresh(); G().tickets[2] = G().tickets[3] = 300; const L = ctls.filter(alive), s0 = score(), h0 = stats.hud, t0 = process.hrtime.bigint(); for (const c of L) hit(c); const ms = Number(process.hrtime.bigint() - t0) / 1e6;
      if (L.some((c) => c.pawn.hp > 0)) no('somebody lives'); if (G().tickets[2] !== 300 || G().tickets[3] !== 300) no('tickets ' + G().tickets[2] + ' / ' + G().tickets[3]); if (score() !== s0) no('somebody was credited'); console.log('guest: ' + L.length + ' men in one tick, ' + ms.toFixed(1) + ' ms, ' + (stats.hud - h0) + ' HUD calls'); for (const c of ctls) if (c && c.stunt === 'x') c.stunt = ''; yield 1;
    },
  };
  let list = null, gen = null, wait = 0, now = '', n = 0, killed = 0;
  return {
    act() {
      if (opt.storm) { if (D() && D().game && E.time() > 20 && Math.random() < 0.02) { const L = ctls.filter((c) => c && !c.gone && !c.spec), c = L[Math.floor(Math.random() * L.length)]; if (c) { n++; const up = c.pawn.hp > 0; hit(c); if (up && c.pawn.hp <= 0) killed++; } } return; }      // (storm=1: anybody at any moment, beside fuzz or churn; the mock's own rules watch)
      for (const c of ctls) if (c && c.fz !== false) { c.fz = false; if (c.stunt === 'fuzz') c.stunt = ''; }
      if (!D() || !D().game || E.time() < 20) return; if (!list) { if (!hooks.inputs.guest_hurt) { fail('the script has no input guest_hurt'); list = []; } else list = Object.keys(CASES).filter((k) => !opt.case || opt.case.split('+').includes(k)); }
      if (!gen) { const k = list.shift(); if (!k) return; now = k; gen = CASES[k](); wait = 0; } if (E.time() < wait) return;
      if (now !== 'refuse') for (const t of [2, 3]) G().tickets[t] = Math.max(G().tickets[t], 100);
      try { const r = gen.next(); if (r.done) { gen = null; n++; } else wait = E.time() + r.value; } catch (e) { fail('guest, ' + now + ': ' + e.message + ' (t ' + E.time().toFixed(1) + ')'); gen = null; for (const c of ctls) if (c && c.stunt === 'x') c.stunt = ''; }
    },
    after() {},
    end() { if (opt.storm) { console.log('guest: storm, ' + n + ' calls, ' + killed + ' men killed'); if (!killed) fail('guest: storm: nobody died'); return; } if (gen || (list && list.length)) fail('guest: not finished: ' + now); console.log('guest: ' + n + ' cases, kills ' + (S().guestKills || 0) + ', free of a ticket ' + (S().guestFree || 0) + ', refused ' + (S().guestNo || 0)); },
  };
}
