// mock_fuzz.mjs: scenario=fuzz of test/mock.mjs. Many players do random things at random moments: keys, looks, chat commands (also nonsense),
// deaths, joins, leaves, side changes, taking over bots, helicopters shot at, fire missions, HUD clicks, rounds ending, the script reloaded,
// the server plugin silent / back / reloaded, a slow server. After EVERY script tick the mock's own invariants and the ones below are checked.
//   node test/mock.mjs 32 120 scenario=fuzz seed=1 [plugin=1] [humans=22] [fuzzlog=1] [fuzz=<kinds, e.g. keys,near,chat>]
export function makeFuzz(E) {
  const { opt, IN, DT, DF, hooks, ctls, stats } = E, R = Math.random, pick = (l) => l[Math.floor(R() * l.length)], int = (n) => Math.floor(R() * n);
  const KEYS = Object.entries(IN).filter(([k]) => k !== 'NONE' && k !== 'SHOW_SCORES').map(([, v]) => v), only = opt.fuzz ? opt.fuzz.split(',') : null;
  const done = {}, trail = [], watch = new Map();
  const note = (k, c, x) => { done[k] = (done[k] || 0) + 1; trail.push(E.time().toFixed(2) + ' ' + k + (c ? ' s' + c.slot + (c.bot ? 'b' : '') + '/' + c.team : '') + (x ? ' ' + x : '')); if (trail.length > 400) trail.shift(); };
  const alive = (c) => c && !c.gone && !c.spec && c.pawn.hp > 0, P = (c) => E.D().players.get(c.slot);
  const WORDS = ['!help', '!help 2', '!commands', '!controls', '!roles', '!class', '!class rifleman', '!class support', '!class sniper', '!class pilot', '!class constructor', '!class __proto__', '!pilot', '!air', '!infantry', '!artillery', '!rifle', '!mg', '!at', '!ak', '!m4',
    '!m4s', '!awp', '!sniper', '!constructor', '!__proto__', '!spawn', '!spawn a', '!spawn b', '!spawn e', '!spawn base', '!spawn heli', '!spawn gunner', '!spawn constructor', '!swap', '!pos', '!armory', '!armory ak', '!armory awp', '!armory pilot', '!armory frag', '!armory smoke', '!buy molotov', '!armory constructor', '!buy rifle', '!req',
    '!crate', '!ammo', '!looks', '!looks list', '!looks 1', '!looks constructor', '!bots 5', '!bots -3', '!bots 1e9', '!bots x', '!nohud', '!hud', '!', '!!', '! help', 'hello', '!keys', '!swap 2', '/help'];
  const spots = () => {
    const D = E.D(), l = [], add = (p, z) => { if (p) l.push({ x: p.x + (R() - 0.5) * 120, y: p.y + (R() - 0.5) * 120, z: (p.z || 0) + (z || 4) }); };
    const k = int(9);
    if (k < 3) { const h = pick([...D.helis[2], ...D.helis[3]].filter((x) => x.ent && x.state !== 'dead')); if (h) add(h.pos, h.state === 'flying' ? 0 : 4); }
    else if (k === 3) add(pick(D.mounts).seat.pos);
    else if (k === 4) { const g = pick([...D.guns[2], ...D.guns[3]]); add(pick([g.pos, g.seat && g.seat.pos, (E.world.get('mv_rack_' + g.tag) || {}).pos].filter(Boolean))); }
    else if (k === 5) add(pick(D.flags).pos);
    else if (k === 6) add({ x: (R() - 0.5) * 12800, y: (R() - 0.5) * 12800, z: undefined });
    else if (k === 7) { const c = pick(ctls.filter(alive)); if (c) add(c.pawn.pos); }
    else { const n = pick([...E.world.keys()].filter((x) => /^mv_kit_|^mv_spawn_/.test(x))), e = E.world.get(n); if (e) add(e.pos); }
    return l[0];
  };
  const kill = (c, how) => { note('die:' + how, c); c.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, damageFlags: DF.FORCE_DEATH, attacker: how === 'enemy' ? (ctls.find((x) => alive(x) && x.team !== c.team) || {}).pawn : undefined }); };
  const ACT = {
    chat: [6, () => { const c = pick(ctls.filter((x) => x && !x.gone && !x.bot)); if (c) { const w = pick(WORDS); note('chat', c, w); hooks.chat({ player: c, text: w, team: c.team }); } }],
    near: [6, () => { const c = pick(ctls.filter((x) => alive(x) && !x.bot && x.fz && P(x) && P(x).deployed && !P(x).heli && P(x).mount < 0 && !P(x).board)), s = c && spots(); if (s) { note('near', c); c.pawn.pos = { x: s.x, y: s.y, z: Number.isFinite(s.z) ? s.z : 0 }; const g = E.ground(s.x, s.y); if (!(c.pawn.pos.z > g)) c.pawn.pos.z = g; c.pawn.vel = { x: 0, y: 0, z: 0 }; if (R() < 0.7) c.q.push({ k: 0, n: 2 }, { k: IN.USE, n: 1 + int(90) }, { k: 0, n: 1 }); } }],
    points: [2, () => { const c = pick(ctls.filter((x) => alive(x) && !x.bot)), q = c && P(c); if (q && q.team) { note('points', c); if (E.plugin) E.plugin.setPoints(c.slot, int(E.plugin.cap + 1)); if (R() < 0.3) E.D().fn.grantSeat(q); q.msnTok = int(3); } }],
    nade: [1.5, () => { const c = pick(ctls.filter((x) => x && !x.gone && !x.bot)); if (c && E.plugin && E.plugin.chat) { const k = pick(['smoke', 'fire', 'frag']); note('nade', c, k + ' ' + E.plugin.chat(c.slot, k)); } }],
    die: [1.5, () => { const c = pick(ctls.filter(alive)); if (c) kill(c, pick(['self', 'enemy'])); }],
    seatdie: [1, () => { const c = pick(ctls.filter((x) => alive(x) && P(x) && (P(x).heli || P(x).mount >= 0 || P(x).board || P(x).chute || P(x).steal))); if (c) kill(c, 'seat'); }],
    leave: [1, () => { const c = pick(ctls.filter((x) => x && !x.gone)); if (!c) return; note('leave', c); const slot = c.slot, bot = c.bot; if (R() < 0.3) E.depart(c, 1 + R() * 4); else { hooks.disc({ playerSlot: slot }); c.pawn.valid = false; ctls[slot] = undefined; } E.at(R() * 8, () => { if (!ctls[slot]) E.addPlayer(R() < 0.8 ? bot : !bot, slot, R() < 0.3 ? 5 : 0); }); }],
    team: [1, () => { const c = pick(ctls.filter((x) => alive(x) && !x.ctrl)); if (!c) return; note('team', c); if (R() < 0.7) { c.pawn.hp = 0; E.die(c.pawn, undefined); } c.team = 5 - c.team; }],
    spec: [0.5, () => { const c = pick(ctls.filter((x) => alive(x) && !x.ctrl)); if (!c) return; note('spec', c); const t = c.team; c.pawn.hp = 0; E.die(c.pawn, undefined); c.team = 1; c.spec = true; E.at(1 + R() * 8, () => { if (ctls[c.slot] === c) { c.spec = false; c.team = pick([t, 5 - t]); E.spawn(c); } }); }],
    takeover: [0.7, () => {
      const b = pick(ctls.filter((x) => alive(x) && x.bot && !x.pawn.driver && P(x) && P(x).deployed)), a = b && pick(ctls.filter((x) => x && !x.gone && !x.bot && !x.spec && x.pawn.hp <= 0 && !x.ctrl && x.team === b.team)); if (!a || !hooks.botctl) return;
      note('takeover', a, 'of ' + b.slot); a.ctrl = b.pawn; b.pawn.driver = a; hooks.botctl({ controller: a });
      const bp = b.pawn, end = () => { if (a.ctrl !== bp) return; if (bp.valid && bp.hp > 0 && ctls[a.slot] === a && R() < 0.5) bp.TakeDamage({ damage: 500, damageTypes: DT.BULLET, damageFlags: DF.FORCE_DEATH }); a.ctrl = null; bp.driver = null; if (ctls[a.slot] === a) { hooks.botctl({ controller: a }); E.spawn(a); } };
      E.at(0.1 + R() * 10, end); }],
    heli: [0.6, () => { const D = E.D(), h = pick([...D.helis[2], ...D.helis[3]].filter((x) => x.ent && x.state !== 'dead')); if (!h) return; const c = pick(ctls.filter((x) => alive(x) && x.team !== h.team)); note('heli', c, h.tag + ' ' + h.state); D.fn.damageHeli(h, pick([5, 5, 15, 15, 40, 40, 200, 9999]), c ? c.slot : -1, pick(['rifle', 'at', 'helirocket', 'mount'])); }],
    mission: [1, () => { const D = E.D(), c = pick(ctls.filter((x) => alive(x) && !x.bot && P(x) && P(x).deployed)); if (!c) return; note('mission', c); const p = P(c); p.msnTok = Math.max(1, p.msnTok); const o = { x: (R() - 0.5) * 11000, y: (R() - 0.5) * 11000 }; D.fn.callMission(p, { ...o, z: E.ground(o.x, o.y) }); }],
    blast: [1, () => { const c = pick(ctls.filter(alive)), D = E.D(); if (!c) return; note('blast'); D.fn.blast({ pos: { ...c.pawn.pos }, radius: 300, damage: 150, team: pick([2, 3]), slot: pick(ctls.filter(Boolean)).slot, fo: -1, src: 'arty', quiet: true }); }],
    click: [1, () => { const c = pick(ctls.filter((x) => x && !x.gone && !x.bot)); if (c && hooks.click) { const e = E.world.get('mv_hud'), id = pick(['mv_cls_b1', 'mv_cls_b2', 'mv_cls_b4', 'mv_cls_b9', 'mv_brief_bsp', 'nonsense', '']); note('click', c, id); hooks.click({ player: c, layout: e, buttonId: id }); } }],
    drop: [0.5, () => { const c = pick(ctls.filter((x) => alive(x) && x.pawn.active && x.pawn.weapons.length > 2 && !/knife/.test(x.pawn.active.n) && P(x) && P(x).deployed && !P(x).heli)); if (c && hooks.wdrop) { const w = c.pawn.active; note('drop', c, w.n); c.pawn.DestroyWeapon(w); hooks.wdrop({ weapon: w, dropper: c.pawn }); } }],
    round: [0.05, () => { note('round'); E.D().game.tickets[pick([2, 3])] = 0; }],
    cs2round: [0.04, () => { note('cs2round'); E.restart(); }],
    reload: [0.05, () => { note('reload'); E.reload(); }],
    plugin: [0.25, () => { if (!E.plugin) return; const k = int(3); note('plugin', null, ['silent', 'back', 'reload'][k]); if (k === 0) { E.plugin.mute = true; E.at(R() * 25, () => { E.plugin.mute = false; }); } else if (k === 1) E.plugin.mute = false; else if (!E.plugin.mute) E.plugin.reload(); }],
  };
  const list = Object.entries(ACT).filter(([k]) => !only || only.includes(k)), total = list.reduce((a, [, x]) => a + x[0], 0), RATE = +(opt.fuzzrate || 0.12);
  let seen = 0;
  const bad = (m) => { E.fail(m); };
  // the first failures with what led to them; a slot in the message picks that player's own actions
  const tell = () => { while (opt.fuzzlog && seen < E.fails.length) { const m = E.fails[seen++], s = (/(?:player|pawn|slot|gunner) (\d+)/.exec(m) || [])[1]; if (seen < 9) console.log('FUZZ ' + E.time().toFixed(2) + ' ' + m + '\n  ' + (s ? 'his: ' + trail.filter((x) => new RegExp(' s' + s + '\\D').test(x)).slice(-7).join(' | ') + ' || ' : '') + 'last: ' + trail.slice(-9).join(' | ')); } };
  let now3 = new Set(), was3 = new Map();
  return {
    done, trail,
    collect: (m) => { now3.add(m.replace(/\(t [\d.]+|t [\d.]+\)/g, '')); },
    act() {
      for (const c of ctls) {      // the hands of every human: random keys, held or tapped, a random look now and then
        if (!c || c.bot || c.gone) continue;
        // half of them are the mock's own drivers (pilots, gunners, crews, observers ...), who meet everything else that happens
        if (c.fz === undefined) c.fz = R() < 0.5;
        if (!c.fz) continue;
        c.stunt = 'fuzz';
        if (only && !only.includes('keys')) continue;
        if (!c.q.length && R() < 0.05) { const m = int(3); let k = 0; for (let i = 0; i <= m; i++) k |= pick(KEYS); if (R() < 0.3) k |= IN.JUMP | IN.FORWARD; if (R() < 0.1) k = IN.USE; c.q.push({ k, n: 1 + int(R() < 0.5 ? 3 : 150), quick: R() < 0.2 ? pick(KEYS) : 0 }, { k: 0, n: 1 + int(20) }); }
        if (R() < 0.03) c.pawn.eye = { pitch: (R() - 0.5) * 178, yaw: (R() - 0.5) * 360, roll: 0 };
        if (alive(c) && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board && R() < 0.7) { const a = c.pawn.eye.yaw * Math.PI / 180, v = 3.5; c.pawn.pos.x += Math.cos(a) * v; c.pawn.pos.y += Math.sin(a) * v; c.pawn.pos.z = Math.max(c.pawn.pos.z, E.ground(c.pawn.pos.x, c.pawn.pos.y)); }
      }
      if (R() < RATE) { let x = R() * total; for (const [, a] of list) { x -= a[0]; if (x <= 0) { try { a[1](); } catch (e) { bad('a callback of the script threw: ' + String(e && e.stack).split('\n').slice(0, 3).join(' ').replace(/file:\S*\//g, '')); } break; } } }
    },
    // what must hold after every tick, over the mock's invariants()
    check() {
      const D = E.D(), t = E.time(), S = D.stats, C = D.CONFIG;
      { const n = new Map(); for (const m of now3) { const k = (was3.get(m) || 0) + 1; n.set(m, k); if (k === 4) bad(m); } was3 = n; now3 = new Set(); }
      for (const k in S) if (typeof S[k] === 'number' && (!Number.isFinite(S[k]) || S[k] < 0)) bad('counter ' + k + ' is ' + S[k]);
      for (const p of D.players.values()) {
        for (const k in p) { const v = p[k]; if (typeof v === 'number' && Number.isNaN(v)) bad('player field ' + k + ' is NaN'); }
        for (const k of ['msnTok', 'msnStreak', 'brgTok', 'rk', 'caps', 'defs', 'rdeaths', 'kills', 'hudOn', 'hudTxt', 'seatLives']) if (p[k] < 0) bad('player field ' + k + ' is ' + p[k]);
        if (p.cls && !Object.prototype.hasOwnProperty.call(C.GAME.CLASSES, p.cls)) bad('player class "' + String(p.cls).slice(0, 40) + '"');
        if (p.kit && !Object.prototype.hasOwnProperty.call(C.KITS, p.kit)) bad('player kit "' + String(p.kit).slice(0, 40) + '"');
        if (p.kitNext && !Object.prototype.hasOwnProperty.call(C.KITS, p.kitNext)) bad('next kit "' + String(p.kitNext).slice(0, 40) + '"');
        for (const u of p.unlocks) if (!Object.prototype.hasOwnProperty.call(C.UNLOCKS, u)) bad('unlock "' + String(u).slice(0, 40) + '"');
        if (p.heli && p.mount >= 0 || p.heli && p.board || p.mount >= 0 && p.board) bad('a player in two seats at once');
        if (p.heli && !D.helis[2].includes(p.heli) && !D.helis[3].includes(p.heli)) bad('a player sits in a helicopter that is not in the game');
        // nobody waits in the briefing room for ever
        const c = ctls[p.slot], w = watch.get(p.slot) || { c: null, lobby: t };
        if (w.c !== c || !alive(c) || p.deployed || D.game.phase !== 'battle' || c.ctrl) { w.c = c; w.lobby = t; }
        if (t - w.lobby > 40) { bad('a living player has waited ' + Math.round(t - w.lobby) + ' s in the briefing room (' + (c.bot ? 'bot' : 'human') + ', role ' + p.role + ', deployAt in ' + (p.deployAt - t).toFixed(1) + ' s)'); w.lobby = t; }
        watch.set(p.slot, w);
      }
      for (const tm of [2, 3]) {
        for (const h of D.helis[tm]) { for (const k of ['msl', 'brg', 'otT', 'coll', 'nr', 'rotorSpeed', 'padT', 'idleT']) if (h[k] !== undefined && h[k] !== null && !(h[k] >= -1e-9)) bad('helicopter ' + k + ' is ' + h[k]); const L = E.L.map.air; if (Math.abs(h.pos.x) > L[0] + 1200 || Math.abs(h.pos.y) > L[1] + 1200) bad('helicopter outside the world at ' + Math.round(h.pos.x) + ' ' + Math.round(h.pos.y)); }
        for (const g of D.guns[tm]) if (g.salvo < 0 || new Set(g.crew).size !== g.crew.length) bad('gun ' + g.tag + ' salvo ' + g.salvo + ' crew ' + g.crew);
        const T = D.missions[tm]; if (new Set(T.map((m) => m.idx)).size !== T.length) bad('two fire missions share a marker');
      }
      // every spawned entity is an ammo crate that is still down
      // (25 Dec) or a recon run's mark, one a man in the circle
      let sp = 0, mk = 0; for (const e of E.world.values()) if (e.spawned && e.valid) { if (/^mv_radar_s\d+$/.test(e.name)) mk++; else sp++; }
      const men = D.recons.reduce((n, r) => n + r.marks.size, 0); if (mk > men) bad(mk + ' radar marks for ' + men + ' marked men');
      if (sp > D.crates.length) bad(sp + ' spawned entities in the world for ' + D.crates.length + ' crates');
      for (const k of ['shells', 'rockets', 'missions', 'smokes', 'flashes']) { const l = D[k]; if (Array.isArray(l) && l.length > 60) bad(k + ' piles up: ' + l.length); }
      if (D.streakOrders.length > 40) bad('streak orders pile up: ' + D.streakOrders.length);
      for (const [k, q] of D.srv.pend) if (t - q.at > C.SERVER.ANSWER_WAIT + 0.1) bad('request ' + k + ' unanswered for ' + (t - q.at).toFixed(1) + ' s');
      if (!D.srv.on && D.srv.pend.size) bad('requests wait although the plugin is gone');
      tell();
    },
    end() { console.log('fuzz: ' + Object.entries(done).sort((a, b) => b[1] - a[1]).map(([k, v]) => k + ' ' + v).join(', ')); },
  };
}
