// hudstuck_hook.mjs: what each client's screen shows, with players who watch others. AI-generated (Claude) for skink52, 26 Dec 2026. Run by test/hudstuck.mjs:
//   node test/mock.mjs 0 60 humans=0 hook=test/hudstuck_hook.mjs case=join          the join order of the evening of 26 Dec: he watches the first man's class menu, then takes a side
//   node test/mock.mjs 32 300 humans=20 scenario=churn hook=test/hudstuck_hook.mjs  every dead or spectating human watches a living one of his side, in a whole game with rounds and leavers
//   none=0: no `spec_target_updated` on the client when somebody stops watching (whether CS2 fires it then was not looked up)    observable=0: the map with the keyvalue off
// The client below is written after client.dll of 17 Dec 2026 (docs/HUD.md "A HUD that stays"), not after a look at the game:
//   a layout holds entries (panel, class) -> on / off / not set, for everybody and per player; an entry is never taken away again (ResetForPlayer: "not set")
//   the shown player = the watched one on an observable layout, else himself; only his entries and everybody's reach the client
//   a changed entry: that class is looked up again: the shown player's value, then everybody's, else the css's own (off)
//   another shown player: every entry THERE IS for him and for everybody is looked up again. What has none stays as it was: the fault
const NOT = -1;
export function makeHook(E) {
  const { opt, ctls, world, stats, fail } = E, OBS = opt.observable !== '0', NONE = opt.none !== '0', Hud = world.get('mv_hud').constructor, H = Hud.prototype;
  const lay = new Map(), cl = new Map(), n = { watched: 0, seen: 0, late: 0, worst: 0, checks: 0, peak: 0, own: 0 };
  const L = (name) => { let l = lay.get(name); if (!l) lay.set(name, l = { all: new Map(), by: new Map() }); return l; };
  const S = (l, s) => { let m = l.by.get(s); if (!m) l.by.set(s, m = new Map()); return m; };
  const value = (l, s, k) => { const m = l.by.get(s), v = m && m.has(k) ? m.get(k) : NOT; if (v !== NOT) return !!v; const g = l.all.has(k) ? l.all.get(k) : NOT; return g !== NOT ? !!g : false; };
  const scr = (c, name) => { let m = c.lay.get(name); if (!m) c.lay.set(name, m = new Map()); return m; };
  const look = (c, name, k) => scr(c, name).set(k, value(L(name), c.shown, k));
  const again = (c, name) => { const l = L(name); for (const k of l.all.keys()) look(c, name, k); for (const k of S(l, c.shown).keys()) look(c, name, k); };
  function put(name, s, k, v) {      // s undefined: everybody's
    const l = L(name), m = s === undefined ? l.all : S(l, s); if (m.has(k) && m.get(k) === v) return; m.set(k, v);
    for (const c of cl.values()) if (s === undefined || c.shown === s) look(c, name, k);
  }
  const wrap = (f, g) => { const o = H[f]; H[f] = function (...a) { const r = o.apply(this, a); g(this.name, ...a); return r; }; };
  wrap('SetHasClassForPlayer', (name, s, p, k, on) => put(name, s, p + '#' + k, on ? 1 : 0));
  if (H.SetHasClass) wrap('SetHasClass', (name, p, k, on) => put(name, undefined, p + '#' + k, on === undefined ? NOT : on ? 1 : 0));
  wrap('ResetForPlayer', (name, s) => { for (const k of [...S(L(name), s).keys()]) put(name, s, k, NOT); });
  const SW = /#(show|on|xh_\w+)$/, TOP = (k) => /#show$/.test(k) || /^mv_xhair#|^mv_p(gun|rkt|fpm|bore|msl)#/.test(k);
  const watch = (c, slot) => {      // slot -1: nobody any more
    const to = slot >= 0 && OBS ? slot : c.slot; if (slot >= 0 && !c.watching) n.watched++; c.watching = slot >= 0; if (to === c.shown) return;
    c.shown = to; if (slot >= 0 || NONE) for (const name of lay.keys()) again(c, name);
  };
  // what is on this screen though it is not the shown player's
  const wrong = (c) => { const o = []; for (const [name, m] of c.lay) for (const [k, on] of m) if (on && SW.test(k) && TOP(k) && !value(L(name), c.shown, k)) o.push(name + ' ' + k); return o; };
  const J = { a: null, b: null, at: -1, froze: false }, T = () => E.time();
  function join() {
    const t = T();
    if (!J.a && t > 6) J.a = E.addPlayer(false, 0, 0.5);
    if (J.a && !J.b && t > 7) { J.b = E.addPlayer(false, 1, 0.2); J.b.spec = true; J.b.watch0 = true; }
    if (t > 9 && !J.r1) { J.r1 = true; E.hardRound(); }                                      // "round 1 start"
    if (J.r1 && J.at < 0 && t > 10.2) { J.at = t; const c = cl.get(1), o = c ? [...c.lay.get('mv_hud') || []].filter(([k, on]) => on && /#show$/.test(k)).map(([k]) => k.slice(0, -5)) : []; J.seen = o; J.b.spec = false; J.b.watch0 = false; J.b.team = 2; J.b.pawn.Reset(); }      // he takes a side while the first man stands before his class menu
    if (J.at > 0 && !J.r2 && t > J.at + 3) { J.r2 = true; E.hardRound(); }                      // "round 2 start", CS2's own
  }
  return {
    act() {
      if (opt.case === 'join') join();
      for (const [s, c] of cl) if (!ctls[s] || ctls[s] !== c.ctl || ctls[s].gone) cl.delete(s);
      for (const c of ctls) {
        if (!c || c.bot || c.gone) continue;
        let q = cl.get(c.slot);
        if (!q) { cl.set(c.slot, q = { slot: c.slot, ctl: c, shown: c.slot, lay: new Map(), watching: false, out: 0, bad: new Map() }); for (const name of lay.keys()) again(q, name); }      // a new client: its panels are made and everything there is is put on them
        const away = c.spec || c.pawn.hp <= 0;
        if (!away) { q.out = 0; if (q.watching) { watch(q, -1); q.since = T(); } continue; }
        if (c.watch0) { if (ctls[0]) watch(q, 0); continue; }
        q.out++; if (q.out === 32 || q.watching && ctls[q.shown] && ctls[q.shown].pawn.hp <= 0 && q.shown !== q.slot) { const m = ctls.filter((x) => x && !x.bot && !x.gone && !x.spec && x !== c && x.pawn.hp > 0 && (c.spec || x.team === c.team)); if (m.length) watch(q, m[(c.slot * 7 + Math.floor(T())) % m.length].slot); }
      }
    },
    after(step) {
      if (step % 16) return;
      for (const c of cl.values()) {
        const w = wrong(c), now = new Set(w); n.checks++; if (w.length) n.seen++;
        for (const k of w) if (!c.bad.has(k)) c.bad.set(k, T());
        for (const [k, t0] of c.bad) { if (!now.has(k)) { c.bad.delete(k); continue; } const s = T() - t0; n.worst = Math.max(n.worst, s); if (s > +(opt.stand || 2.6) && !c.told) { c.told = true; n.late++; fail('slot ' + c.slot + ' has had ' + w.length + ' panels of another player on his screen for ' + s.toFixed(1) + ' s: ' + w.slice(0, 6).join(', ')); } }
      }
    },
    end() {
      // the size as CS2 packs it: an entry stays for good. panel, class, value: 4 to 6 bytes; 5 taken
      if (opt.entries) { const by = {}; for (const l of lay.values()) for (const m of l.by.values()) { const q = {}; for (const k of m.keys()) { const id = k.split('#')[0]; q[id] = (q[id] || 0) + 1; } for (const id in q) { const b = by[id] || (by[id] = [0, 0]); b[0] += q[id]; b[1] = Math.max(b[1], q[id]); } } console.log('entries by panel (all, most for one player): ' + Object.entries(by).sort((a, b) => b[1][0] - a[1][0]).slice(0, 24).map(([id, b]) => id + ' ' + b.join('/')).join(', ')); }
      let top = 0, who = ''; for (const [name, l] of lay) { let k = l.all.size; for (const m of l.by.values()) k += m.size; if (k > top) { top = k; who = name; } }
      if (opt.case === 'join') { const c = cl.get(1), p = E.D().players.get(1); if (!J.seen || !J.seen.includes('mv_obj') || !J.seen.includes('mv_brief') && !J.seen.includes('mv_cls')) fail('case=join: the first man\'s class menu was not on the second one\'s screen: ' + J.seen); if (!p || !p.deployed) fail('case=join: the second man never deployed'); if (c && !(c.lay.get('mv_hud_2') || new Map()).get('mv_obj#show')) fail('case=join: his own objective strip is not up'); console.log('join: he watched ' + J.seen.join(' ')); }
      else if (!n.watched) fail('hudstuck_hook: nobody watched anybody');
      { const c = E.D().hudCopies, mine = Math.max(...c.map((x) => x.entries || 0)); if (c[0] && c[0].seen && opt.hudremake !== '1' && Math.abs(mine + 27 - top) > 3) fail('the script counts ' + mine + ' entries, the fullest layout holds ' + top + ' with everybody\'s'); }
      console.log('HUD on the clients: ' + n.watched + ' times somebody watched another; a panel of another player stood ' + n.worst.toFixed(2) + ' s at most; ' + (stats.hudAll || 0) + ' calls for everybody (' + ((stats.hudAll || 0) / Math.max(1, E.time() * 64)).toFixed(1) + ' a tick); fullest layout ' + top + ' entries (' + who + ', about ' + (top * 5 / 1024).toFixed(1) + ' KB)');
    },
  };
}
