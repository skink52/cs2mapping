// handlers_hook.mjs: how much work the script does INSIDE CS2's own events. CS2 drops a player when the handling of his messages takes more than about 200 ms; a team choice, a chat word, a click
// and a spawn after them run our handlers in there. AI-generated (Claude) for skink52, 26 Dec 2026.
//   node [--jitless] test/mock.mjs 64 400 humans=48 plugin=1 scenario=churn hook=test/handlers_hook.mjs [most=<engine calls allowed in one event, default 150>]
export function makeHook(E) {
  const { hooks, stats, world, opt, fail } = E, S = new Map(), NAMES = { reset: 'OnPlayerReset', pactivate: 'OnPlayerActivate', chat: 'OnPlayerChat', click: 'OnCustomHudClicked', disc: 'OnPlayerDisconnect', round: 'OnRoundStart', activate: 'OnActivate', botctl: 'OnBotControl' };
  let n = 0; const count = (o, f) => { if (typeof o[f] !== 'function' || o[f].counted) return; const g = o[f]; o[f] = function (...a) { n++; return g.apply(this, a); }; o[f].counted = true; };
  const H = world.get('mv_hud').constructor.prototype; for (const f of ['SetHasClass', 'SetHasClassForPlayer', 'SetDialogVariableStringForPlayer', 'ResetForPlayer', 'SetInputCaptureEnabled', 'IsInputCaptureEnabled']) count(H, f);
  const men = E.ctls.filter(Boolean).slice(0, 1);
  for (const e of [...world.values(), ...men, ...men.map((c) => c.pawn)]) for (let p = Object.getPrototypeOf(e); p && p !== Object.prototype; p = Object.getPrototypeOf(p)) for (const f of Object.getOwnPropertyNames(p)) if (f !== 'constructor' && /^(Set|Get|Is|Tele|Move|Find|Give|Drop|Remove|Destroy|Take|Add|Kill)/.test(f)) { const d = Object.getOwnPropertyDescriptor(p, f); if (d && typeof d.value === 'function') count(p, f); }
  for (const f of Object.keys(E.Instance)) if (/^(Trace|EntFire|Find|Get|Server|Client|Emit|Print|Debug)/.test(f) && f !== 'GetGameTime') count(E.Instance, f);
  const wrap = () => { for (const k of Object.keys(hooks)) { const g = hooks[k]; if (typeof g !== 'function' || g.timed || k === 'think' || k === 'mod' || k === 'bullet') continue; const w = hooks[k] = function (...a) { const n0 = n, h0 = stats.hud, t = process.hrtime.bigint(); let r; try { r = g.apply(this, a); } finally { const ms = Number(process.hrtime.bigint() - t) / 1e6, s = S.get(k) || S.set(k, { c: 0, ms: 0, n: 0, h: 0, max: 0, sum: 0 }).get(k); s.c++; s.sum += ms; s.max = Math.max(s.max, ms); if (n - n0 > s.n) { s.n = n - n0; s.at = E.time().toFixed(1); } s.h = Math.max(s.h, stats.hud - h0); } return r; }; w.timed = true; } };
  return { act() { wrap(); }, after() {}, end() {
    console.log('events (calls, most engine calls in one, most ms, average ms):'); for (const [k, s] of [...S].sort((a, b) => b[1].n - a[1].n)) console.log('  ' + (NAMES[k] || k) + ': ' + s.c + ', ' + s.n + ' (t ' + s.at + ', HUD ' + s.h + '), ' + s.max.toFixed(2) + ' ms, ' + (s.sum / s.c).toFixed(3) + ' ms');
    for (const k of ['reset', 'pactivate', 'chat', 'click']) if (S.get(k) && S.get(k).n > +(opt.most || 150)) fail((NAMES[k] || k) + ': ' + S.get(k).n + ' engine calls in one event');
  } };
}
