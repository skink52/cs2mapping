// roles.mjs: does everybody read his own HUD? Since 1.1.0 what a living innocent sees goes out once for everybody, and only what differs for a player is sent to him: a traitor must never read
// INNOCENT, nobody else TRAITOR or a traitor's name. A scenario of create/test/mock_point_script.mjs (run_mock.sh adds a line to the script that shows its state here). AI-generated (Claude) for skink52.
const NAMES = ['', 'INNOCENT', 'TRAITOR', 'DETECTIVE'], WAIT = 0, PREP = 1, ACTIVE = 2, POST = 3;
const n = { checks: 0, traitor: 0, shops: 0, boards: 0, red: 0, secrets: 0, phase: {} }, bad = [], since = new Map();
const runs = new Map();
// a fault counts when it stands for three looks (24 ticks): a player's HUD is drawn every 8 ticks
const fail = (t, slot) => { const k = t.replace(/\d+/g, '#') + slot, r = runs.get(k); runs.set(k, r && r.look === look - 1 ? { look, n: r.n + 1 } : { look, n: r && r.look === look ? r.n : 1 }); if (runs.get(k).n >= 3 && bad.length < 12) bad.push(t); };
let look = 0;
let last = -1, at = 0;
export default {
  tick(api) {
    const T = globalThis.__ttt; if (!T) return;
    if (T.phase !== last) { last = T.phase; at = api.tick; }
    if (api.tick % 8 || api.tick - at < 24) return;                     // (a third of a second to redraw after a change of phase; the first moment is looked at below)
    look++; n.phase[T.phase] = (n.phase[T.phase] || 0) + 1;
    const mates = []; for (const p of T.players.values()) if (p.role === 2) mates.push(p.name.slice(0, 20));
    for (const p of T.players.values()) {
      const c = api.ctrl(p.slot), pw = api.pawn(p.slot); if (!c || !p.ctrl) continue;
      const alive = !!pw && pw.IsAlive(), see = (panel, v) => api.hudVar(p.slot, panel, v);
      const key = p.slot + '|' + alive + '|' + p.role + '|' + T.phase; if (since.get(p.slot + '') !== key) { since.set(p.slot + '', key); p.__t = api.tick; } if (api.tick - (p.__t || 0) < 24) continue;
      n.checks++;
      const want = T.phase === WAIT ? /^(WAITING|WARMUP)$/ : T.phase === PREP ? /^PREPARING$/ : new RegExp('^' + (alive && p.role ? NAMES[p.role] : 'SPECTATING') + '$');
      if (!want.test(see('KRole', 'role'))) fail(`slot ${p.slot} (${NAMES[p.role]}, ${alive ? 'alive' : 'dead'}, phase ${T.phase}) reads "${see('KRole', 'role')}"`, p.slot);
      if (/You are INNOCENT/i.test(see('MsgB', 'msgb')) && p.role > 1) fail(`slot ${p.slot} (${NAMES[p.role]}) is told: "${see('MsgB', 'msgb')}"`, p.slot);
      const info = see('KInfo', 'info'), told = mates.filter((m) => m && info.includes(m)).length;
      if (T.phase >= ACTIVE && alive && p.role === 2) { n.traitor++; if (!/^Traitors: /.test(info) || !/Credits \d/.test(info)) fail(`traitor ${p.slot} reads "${info}"`, p.slot); if (!api.hud(p.slot, 'Ttt').has('stTra')) fail(`traitor ${p.slot} has no traitor's colour`, p.slot); }
      if (T.phase === ACTIVE && alive && p.role !== 2) { n.secrets++; if (told || /Traitors/.test(info)) fail(`slot ${p.slot} (${NAMES[p.role]}) reads the traitors: "${info}"`, p.slot); if (api.hud(p.slot, 'Ttt').has('stTra')) fail(`slot ${p.slot} has the traitor's colour`, p.slot); }
      if (alive && p.role !== 2 && T.phase === ACTIVE && !info.includes('Karma ' + Math.round(p.karmaBase))) fail(`slot ${p.slot} reads the wrong karma: "${info}", he has ${p.karmaBase}`, p.slot);
      // the board: nobody but a traitor sees a red row while the round runs
      const red = []; for (let i = 0; i < 48; i++) if (api.hud(p.slot, 'SbR' + i).has('stTra')) red.push(see('SbN' + i, 'n')); if (red.length) n.red++;
      if (T.phase === ACTIVE && red.length && !(alive && p.role === 2)) fail(`slot ${p.slot} (${NAMES[p.role]}, ${alive ? 'alive' : 'dead'}) sees red rows: ${red.join(', ')}`, p.slot);
      if (T.phase === ACTIVE) for (const t of red) { const q = [...T.players.values()].find((x) => x.name && t.startsWith(x.name)); if (q && q.role !== 2) p.__red = (p.__red || 0) + 1; else p.__red = 0; if (p.__red > 12) fail(`traitor ${p.slot} sees ${t} in red, who is ${NAMES[q.role]}`, p.slot); }
      if (p.shopOpen) { n.shops++; const items = p.role === 2 ? 'Assassin' : 'Zeus'; let all = ''; for (let i = 0; i < 7; i++) all += see('ShopL' + i, 'row'); if (!all.includes(items)) fail(`the shop of slot ${p.slot} (${NAMES[p.role]}) shows "${all}"`, p.slot); if (!see('ShopTitle', 'title').startsWith(NAMES[p.role])) fail(`shop title of slot ${p.slot}: "${see('ShopTitle', 'title')}"`, p.slot); }
    }
    let rows = ''; for (let i = 0; i < 48; i++) rows += api.hudVar(0, 'SbN' + i, 'n') + '\n'; if (rows.trim()) n.boards++;
    if (T.phase === ACTIVE && /\((innocent|traitor|detective)\)/i.test(rows.replace(/Confirmed dead[^]*/, ''))) fail('the board everybody has tells a role while the round runs: ' + rows.match(/.*\((innocent|traitor|detective)\)/i)[0]);
    if (T.phase === ACTIVE && /Missing in action/.test(rows)) fail('the board everybody has names the missing while the round runs');
  },
  check() {
    if (n.checks < 200 || !n.traitor || !n.secrets || !n.boards) bad.push('roles.mjs saw too little: ' + JSON.stringify(n));
    console.log('roles: ' + JSON.stringify(n));
    return bad;
  },
};
