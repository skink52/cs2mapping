// roles.mjs: does everybody read his own HUD? Since 1.1.0 what a living innocent sees goes out once for everybody, and only what differs for a player is sent to him: a traitor must never read
// INNOCENT, nobody else TRAITOR or a traitor's name. A scenario of create/test/mock_point_script.mjs (run_mock.sh adds a line to the script that shows its state here). AI-generated (Claude) for skink52.
const NAMES = ['', 'INNOCENT', 'TRAITOR', 'DETECTIVE'], WAIT = 0, PREP = 1, ACTIVE = 2, POST = 3;
const n = { checks: 0, traitor: 0, shops: 0, boards: 0, red: 0, mates: 0, notred: 0, opened: 0, seen: 0, unseen: 0, secrets: 0, phase: {} }, bad = [], since = new Map();
const shop = new Map(), hard = (t) => { if (bad.length < 12) bad.push(t); };
const runs = new Map();
// a fault counts when it stands for three looks (24 ticks): a player's HUD is drawn every 8 ticks
const fail = (t, slot) => { const k = t.replace(/\d+/g, '#') + slot, r = runs.get(k); runs.set(k, r && r.look === look - 1 ? { look, n: r.n + 1 } : { look, n: r && r.look === look ? r.n : 1 }); if (runs.get(k).n >= 3 && bad.length < 12) bad.push(t); };
let look = 0;
let last = -1, at = 0;
export default {
  tick(api) {
    const T = globalThis.__ttt; if (!T) return;
    // everybody holds Tab; traitors and detectives hold F now and then, as a player does it, and press E and S in the open shop
    for (const p of T.players.values()) {
      const pw = api.pawn(p.slot); if (!pw) continue; pw.keys |= api.IN.SHOW_SCORES;
      if (T.phase === ACTIVE && pw.IsAlive() && p.role > 1) { const c = (api.tick + p.slot * 97) % 1280; if (c < 40) pw.keys |= api.IN.LOOK_AT_WEAPON; else if (!p.shopOpen) pw.keys &= ~api.IN.LOOK_AT_WEAPON; }
      // nothing holds him and nothing is sold before the box is on his screen, whole
      const w = shop.get(p.slot) || {}, box = api.hud(p.slot, 'ShopBox').has('stOpen'), text = box && !!api.hudVar(p.slot, 'ShopTitle', 'title') && !!api.hudVar(p.slot, 'ShopL0', 'row');
      if (p.shopOpen && !w.open) { n.opened++; w.seen = false; } if (text && !w.seen && p.shopOpen) { w.seen = true; n.seen++; }
      if (!p.shopOpen && w.open && !w.seen) n.unseen++;
      if (p.frozen && !text) hard(`slot ${p.slot} is held and sees no shop`); if (p.shopOpen && w.credits > p.credits && !w.text) hard(`slot ${p.slot} paid for something he could not see`);
      if (box && !text) hard(`slot ${p.slot} has an empty shop box`);
      w.open = p.shopOpen; w.credits = p.credits; w.text = text; shop.set(p.slot, w);
    }
    if (T.phase !== last) { last = T.phase; at = api.tick; }
    if (api.tick % 8 || api.tick - at < 24) return;                     // (a third of a second to redraw after a change of phase; the first moment is looked at below)
    look++; const rowsNow = []; for (let i = 0; i < 68; i++) rowsNow.push({ n: api.hudVar(0, 'SbN' + i, 'n'), tra: api.hud(63, 'SbR' + i).has('stT') });
    n.phase[T.phase] = (n.phase[T.phase] || 0) + 1;
    const mates = []; for (const p of T.players.values()) if (p.role === 2) mates.push(p.name.slice(0, 20));
    for (const p of T.players.values()) {
      const c = api.ctrl(p.slot), pw = api.pawn(p.slot); if (!c || !p.ctrl) continue;
      const alive = !!pw && pw.IsAlive(), see = (panel, v) => api.hudVar(p.slot, panel, v);
      const key = p.slot + '|' + alive + '|' + p.role + '|' + T.phase; if (since.get(p.slot + '') !== key) { since.set(p.slot + '', key); p.__t = api.tick; } if (api.tick - (p.__t || 0) < 24) continue;
      n.checks++;
      const want = T.phase === WAIT ? /^(WAITING|WARMUP)$/ : T.phase === PREP ? /^(PREPARING|WAITING)$/ : new RegExp('^' + (alive && p.role ? NAMES[p.role] : 'SPECTATING') + '$');
      if (!want.test(see('KRole', 'role'))) fail(`slot ${p.slot} (${NAMES[p.role]}, ${alive ? 'alive' : 'dead'}, phase ${T.phase}) reads "${see('KRole', 'role')}"`, p.slot);
      if (/You are INNOCENT/i.test(see('MsgB', 'msgb')) && p.role > 1) fail(`slot ${p.slot} (${NAMES[p.role]}) is told: "${see('MsgB', 'msgb')}"`, p.slot);
      const info = see('KInfo', 'info'), told = mates.filter((m) => m && info.includes(m)).length;
      if (T.phase >= ACTIVE && alive && p.role === 2) { n.traitor++; if (!/^Traitors: /.test(info) || !/Credits \d/.test(info)) fail(`traitor ${p.slot} reads "${info}"`, p.slot); if (!api.hud(p.slot, 'Ttt').has('stTra')) fail(`traitor ${p.slot} has no traitor's colour`, p.slot); }
      if (T.phase === ACTIVE && alive && p.role !== 2) { n.secrets++; if (told || /Traitors/.test(info)) fail(`slot ${p.slot} (${NAMES[p.role]}) reads the traitors: "${info}"`, p.slot); if (api.hud(p.slot, 'Ttt').has('stTra')) fail(`slot ${p.slot} has the traitor's colour`, p.slot); }
      // the board: red is a row with stT on a board with stSees (ttt_hud.css); nobody but a living traitor sees one while the round runs, and he sees every mate who is listed among the living
      const sb = api.hud(p.slot, 'Sb'), sees = sb.has('stSees'), marked = rowsNow.filter((r) => r.tra);
      if (sees && !(alive && p.role === 2 && T.phase === ACTIVE)) fail(`slot ${p.slot} (${NAMES[p.role]}, ${alive ? 'alive' : 'dead'}, phase ${T.phase}) can see red rows`, p.slot);
      if (T.phase === ACTIVE && alive && p.role === 2) { n.red++; if (!sees) fail(`traitor ${p.slot} sees no red rows`, p.slot);
        for (const q of T.players.values()) if (q !== p && q.role === 2 && q.ctrl && !q.confirmed) { n.mates++; if (!marked.some((r) => r.n === q.name)) { n.notred++; fail(`traitor ${p.slot} does not see his mate ${q.name} in red`, p.slot + '/' + q.slot); } } }
      // his own row is marked: its number in base 3
      let own = 0, digits = 0; 'ABCD'.split('').forEach((d, x) => { for (let v = 0; v < 3; v++) if (sb.has('m' + d + v)) { own += v * 3 ** x; digits++; } });
      const mine = rowsNow.findIndex((r) => r.n === p.name || r.n.startsWith(p.name + '  (')); if (mine >= 0 && (digits !== 4 || own !== mine)) fail(`slot ${p.slot}: the mark is on row ${digits === 4 ? own : '-'}, he is in row ${mine}`, p.slot);
      if (!api.hud(p.slot, 'Ttt').has('stOn')) fail(`slot ${p.slot} has no HUD`, p.slot);
      if (p.shopReady) { n.shops++; let all = ''; for (let i = 0; i < 7; i++) all += see('ShopL' + i, 'row'); if (!all.includes(p.role === 2 ? 'Assassin' : 'Zeus')) fail(`the shop of slot ${p.slot} (${NAMES[p.role]}) shows "${all}"`, p.slot); if (!see('ShopTitle', 'title').startsWith(NAMES[p.role])) fail(`shop title of slot ${p.slot}: "${see('ShopTitle', 'title')}"`, p.slot); }
      if (alive && !info.includes('Karma ' + Math.round(p.karmaBase))) fail(`slot ${p.slot} (${NAMES[p.role]}) reads "${info}", his karma is ${p.karmaBase}`, p.slot);
    }
    const rows = rowsNow.map((r) => r.n).join('\n'); if (rows.trim()) n.boards++;
    if (T.phase === ACTIVE && /\((innocent|traitor|detective)\)/i.test(rows.replace(/Confirmed dead[^]*/, ''))) fail('the board everybody has tells a role while the round runs: ' + rows.match(/.*\((innocent|traitor|detective)\)/i)[0]);
    if (T.phase === ACTIVE && /Missing in action/.test(rows)) fail('the board everybody has names the missing while the round runs');
  },
  check() {
    if (n.unseen) bad.push(n.unseen + ' of ' + n.opened + ' shops never came on the screen');
    if (n.checks < 200 || !n.traitor || !n.secrets || !n.boards) bad.push('roles.mjs saw too little: ' + JSON.stringify(n));
    console.log('roles: ' + JSON.stringify(n));
    return bad;
  },
};
