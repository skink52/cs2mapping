// hudstuck.mjs: does anything of a watched player's HUD stay on somebody's screen? For maps whose custom_hud_layout has `observable 1`. AI-generated (Claude) for skink52.
//   node create/test/hudstuck.mjs <script.js> [option=value ...] -- <mock command, {script} stands for the script to run>
//   e.g. node create/test/hudstuck.mjs out/addon/maps/scripts/game.js expect=pass -- node test/mock_cs2.mjs 6 10 120 churn       (the mock reads the script's path from env GAME_SCRIPT: env=GAME_SCRIPT)
//   node create/test/hudstuck.mjs suite=projects/<name>/test/hudstuck.json [script=<file>] [only=<word>]     a project's runs: a control with the guard off (leftovers must be found), a small and a
//   larger game, one where the script is not told who watches whom, one where the client looks nothing up when somebody stops watching
// It runs any mock engine unchanged: a copy of the script gets a few lines in front that watch the layout calls and play the clients. Every human without a living pawn
// watches a living human (at once if he never lived, after half a second if he died) and stops when he lives. The clients are written after client.dll of 17 Dec 2026, not
// after a look at the game ("simulated"):
//   a layout holds entries (panel, class) -> on / off / not set, for everybody and per player; an entry is never taken away again (ResetForPlayer: "not set")
//   the shown player = the watched one on an observable layout, else himself; only his entries and everybody's reach the client
//   (while somebody still watches, letters and colours of the man he watched before are only counted, not a fault)
//   a changed entry: that class is looked up again: the shown player's value, then everybody's, else the layout file's own
//   another shown player: every entry THERE IS for him and for everybody is looked up again. What has none stays as it was: the fault
// options: env=NAME       the environment variable the mock reads the script's path from (otherwise {script} in the command)
//          stand=2.6      s a leftover may stand
//          vis=<regex>    look only at these "panel#class" (what makes a panel visible); without it at every class, letters and colours too
//          root=<regex>   with several layout copies: a copy on whose root none of these is on shows nothing and is left out
//          sharedon       the script shows things to everybody on purpose (a value for everybody may switch something on)
//          blind          the script is not told who watches whom (GetObserverPawn gives nothing): use with vis=
//          press=2048     everybody holds these buttons (2048 = Tab, the scoreboard)
//          none           the client looks nothing up when somebody stops watching (whether CS2 always does was not seen)
//          observable=0   the map with the keyvalue off
//          xml=<file>     the layout file: classes its panels have from the start
//          replace=A=>B   changes the script's text first (several: join with ;;), e.g. to switch the guard off
//          guardoff       the script's own switch off (HUD_GUARD: { ON: true -> false), for a control run
//          expect=fail    a control run: leftovers must be found (exit 0 then)
//          show           prints the mock's own output too
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';

function inside(OPT) {
  // runs in the script's own scope, straight after its import line: Instance (and Entities) are the mock's
  const NOT = -1, init = new Set(OPT.init), VIS = OPT.vis ? new RegExp(OPT.vis) : null, ROOT = OPT.root ? new RegExp(OPT.root) : null, lay = new Map(), cl = new Map();
  const n = { watched: 0, checks: 0, worst: 0, late: [], atStop: 0, stopSample: [], all: 0, lit: [], missing: 0, missingSample: [], texts: 0, mixed: 0 };
  let tick = 0;
  const L = (e) => { let l = lay.get(e); if (!l) lay.set(e, l = { name: e.GetEntityName ? e.GetEntityName() : 'layout', all: new Map(), by: new Map(), vall: new Map(), vby: new Map() }); return l; };
  const sub = (m, s) => { let q = m.get(s); if (!q) m.set(s, q = new Map()); return q; };
  const value = (l, s, k) => { const m = l.by.get(s), v = m && m.has(k) ? m.get(k) : NOT; if (v !== NOT) return !!v; const g = l.all.has(k) ? l.all.get(k) : NOT; return g !== NOT ? !!g : init.has(k); };
  const scr = (c, l) => sub(c.lay, l), look = (c, l, k) => scr(c, l).set(k, value(l, c.shown, k));
  const again = (c, l) => { for (const k of l.all.keys()) look(c, l, k); for (const k of sub(l.by, c.shown).keys()) look(c, l, k); for (const [k, v] of sub(l.vby, c.shown)) sub(c.txt, l).set(k, v); };
  function put(l, s, k, v) {
    const m = s === undefined ? l.all : sub(l.by, s); if (m.has(k) && m.get(k) === v) return; m.set(k, v);
    for (const c of cl.values()) if (s === undefined || c.shown === s) {
      const was = !!scr(c, l).get(k); look(c, l, k);
      if (s === undefined && !was && scr(c, l).get(k) && !init.has(k) && n.lit.length < 6) n.lit.push(k);      // a value for everybody must never switch something on
    }
  }
  const flag = (on) => (on === undefined ? NOT : on ? 1 : 0), done = new Set();
  function layout(e) {
    const P = Object.getPrototypeOf(e); if (done.has(P)) return; done.add(P);
    const wrap = (f, g) => { const o = P[f]; P[f] = function (...a) { const r = o ? o.apply(this, a) : undefined; g(L(this), ...a); return r; }; };
    wrap('SetHasClassForPlayer', (l, s, p, k, on) => put(l, s, p + '#' + k, flag(on)));
    wrap('SetHasClass', (l, p, k, on) => { n.all++; put(l, undefined, p + '#' + k, flag(on)); });
    wrap('SetDialogVariableStringForPlayer', (l, s, p, v, t) => { const k = p + '$' + v; sub(l.vby, s).set(k, t || ''); for (const c of cl.values()) if (c.shown === s) sub(c.txt, l).set(k, t || ''); });
    wrap('ResetForPlayer', (l, s) => { for (const k of [...sub(l.by, s).keys()]) put(l, s, k, NOT); for (const k of sub(l.vby, s).keys()) sub(l.vby, s).set(k, ''); });
    wrap('Reset', (l) => { for (const k of [...l.all.keys()]) put(l, undefined, k, NOT); for (const [s, m] of l.by) for (const k of [...m.keys()]) put(l, s, k, NOT); });
  }
  const find = (o, names) => { for (const f of names) if (o && typeof o[f] === 'function') {
    const g = o[f]; o[f] = function (...a) { const r = g.apply(this, a); for (const e of Array.isArray(r) ? r : [r]) if (e && typeof e.SetHasClassForPlayer === 'function') layout(e); return r; }; } };
  // @ts-ignore
  find(Instance, ['FindEntityByName', 'FindEntitiesByName', 'FindEntitiesByClass']); if (typeof Entities !== 'undefined') find(Entities, ['FindByName', 'FindByClass']);
  const held = new Set(); function press(c) { const w = c.GetPlayerPawn(), Q = w && Object.getPrototypeOf(w); if (!Q || held.has(Q)) return; held.add(Q); const o = Q.IsInputPressed; Q.IsInputPressed = function (b) { return !!(b & OPT.press) || o.call(this, b); }; }
  const alive = (c) => { const p = c.GetPlayerPawn(); return !!p && p.IsValid() && p.IsAlive(); };
  const ctrlDone = new Set();
  function observer(c) {
    const P = Object.getPrototypeOf(c); if (ctrlDone.has(P)) return; ctrlDone.add(P);
    P.GetObserverPawn = function () { const q = cl.get(this.GetPlayerSlot()); if (OPT.blind || !q || q.target < 0) return undefined;
      const t = controllers().find((x) => x.GetPlayerSlot() === q.target); return { IsValid: () => true, GetObserverMode: () => 2, GetObserverTarget: () => (t ? { IsValid: () => true, GetPlayerController: () => t } : undefined) }; };      // (a dead man's pawn is still there to look at)
  }
  const controllers = () => Instance.GetAllPlayerControllers().filter((c) => c && c.IsValid() && (!c.IsConnected || c.IsConnected()));
  const wrong = (c) => { const o = []; for (const [l, m] of c.lay) { if (ROOT && ![...m].some(([k, on]) => on && ROOT.test(k))) continue; for (const [k, on] of m) if (on && (!VIS || VIS.test(k)) && !value(l, c.shown, k)) o.push(k); } return o; };
  function watch(c, slot) {
    if (c.target === slot) return; const stop = slot < 0; if (!stop && c.target < 0) n.watched++; c.target = slot;
    const to = !stop && OPT.observable ? slot : c.slot; if (to === c.shown) return; c.shown = to; c.bad.clear();
    if (!stop || !OPT.none) for (const l of lay.values()) again(c, l);
    if (stop) { const w = wrong(c); if (w.length > n.atStop) { n.atStop = w.length; n.stopSample = w.slice(0, 40); } }
  }
  function before() {
    tick++; const T = tick / 64, all = controllers(), humans = all.filter((c) => !c.IsBot()), here = new Set();
    for (const e of [...lay.keys()]) if (e.IsValid && !e.IsValid()) { const l = lay.get(e); lay.delete(e); for (const c of cl.values()) { c.lay.delete(l); c.txt.delete(l); } }
    for (const h of humans) {
      observer(h); if (OPT.press) press(h); const s = h.GetPlayerSlot(); here.add(s); let c = cl.get(s);
      if (!c || c.ctl !== h) { cl.set(s, c = { slot: s, ctl: h, shown: s, target: -1, lay: new Map(), txt: new Map(), out: 0, hold: 0, lived: false, bad: new Map() }); for (const l of lay.values()) again(c, l); }
      if (alive(h)) { c.out = 0; c.lived = true; watch(c, -1); continue; }
      c.out++; const t = all.find((x) => x.GetPlayerSlot() === c.target);
      if (c.target >= 0 && t && alive(t)) { c.hold = 0; continue; }
      if (c.target >= 0 && t && c.hold++ < 16) continue;      // (he looks at a dead man for a moment before the next one)
      const m = humans.filter((x) => x !== h && alive(x)); if (!m.length) { if (c.target >= 0) watch(c, -1); continue; }
      if (!c.lived || c.out >= 32) watch(c, m[(s * 7 + Math.floor(T)) % m.length].GetPlayerSlot());
    }
    for (const s of [...cl.keys()]) if (!here.has(s)) cl.delete(s);
  }
  function after() {
    if (tick % 8) return; const T = tick / 64;
    for (const c of cl.values()) {
      const w = new Set(wrong(c)); n.checks++;
      for (const k of w) if (!c.bad.has(k)) c.bad.set(k, T);
      for (const [k, t0] of c.bad) { if (!w.has(k)) { c.bad.delete(k); continue; } if (c.target >= 0 && !VIS) { n.mixed++; c.bad.delete(k); continue; } n.worst = Math.max(n.worst, T - t0); if (T - t0 > OPT.stand && !c.told) { c.told = true; n.late.push('slot ' + c.slot + ' at ' + T.toFixed(1) + ' s: ' + w.size + ' (' + [...w].slice(0, 8).join(' ') + ')'); } }
      if (!OPT.none) for (const [l, m] of c.lay) for (const k of l.by.has(c.shown) ? l.by.get(c.shown).keys() : []) if (value(l, c.shown, k) && !m.get(k)) { n.missing++; if (n.missingSample.length < 6) n.missingSample.push(k); }
      if (c.target < 0) for (const [l, m] of c.txt) for (const [k, t] of m) if (t && !(sub(l.vby, c.shown).get(k)) && !sub(l.vby, c.shown).has(k)) n.texts++;
    }
  }
  const st = Instance.SetThink;
  Instance.SetThink = function (f) { return st.call(this, () => { before(); const r = f(); after(); return r; }); };
  const proc = Instance.GetGameTime.constructor('return globalThis.process')();      // (some mocks run the script in a vm context that has no process)
  proc.on('exit', () => {
    let top = 0, own = 0, who = ''; for (const l of lay.values()) { let k = l.all.size; for (const m of l.by.values()) k += m.size; if (k > top) { top = k; own = l.all.size; who = l.name; } }
    proc.stdout.write('\nHUDSTUCK ' + JSON.stringify({ ...n, late: n.late.slice(0, 4), lateN: n.late.length, ticks: tick, layouts: lay.size, top, own, who }) + '\n');
  });
}

const A = process.argv.slice(2), cut = A.indexOf('--');
if (/^suite=/.test(A[0] || '')) {
  const f = path.resolve(A[0].slice(6)), S = JSON.parse(fs.readFileSync(f, 'utf8')), dir = path.resolve(path.dirname(f), '..'), arg = (k) => (A.find((a) => a.startsWith(k + '=')) || '').slice(k.length + 1);
  const script = path.resolve(arg('script') || path.join(dir, S.script)), O = [...(S.env ? ['env=' + S.env] : []), ...(S.options || [])], vis = 'vis=' + S.vis, off = S.control || ['guardoff'];
  const runs = [['control, the guard off', [...off, 'expect=fail'], S.small], ['small game', [], S.small], ['larger game', [], S.large], ['the script is not told who watches whom', ['blind', vis], S.small], ['the client looks nothing up', ['none', vis], S.small]];
  let bad = 0; console.log(path.basename(dir) + ': ' + script);
  for (const [name, o, cmd] of runs) if (arg('only') ? name.includes(arg('only')) : !S.only || S.only.includes(name)) {
    const r = spawnSync(process.execPath, [fileURLToPath(import.meta.url), script, ...O, ...o, '--', ...cmd], { cwd: dir, encoding: 'utf8', maxBuffer: 1 << 28, env: { ...(S.set || {}), ...process.env } });
    if (r.status) bad++; console.log('- ' + name + ': ' + (r.stdout || r.stderr).trim());
  }
  console.log(bad ? bad + ' runs failed' : 'all runs pass'); process.exit(bad ? 1 : 0);
}
if (cut < 1) { console.log('usage: node hudstuck.mjs <script.js> [option=value ...] -- <mock command>'); process.exit(2); }
const file = path.resolve(A[0]), O = {}, cmd = A.slice(cut + 1);
for (const a of A.slice(1, cut)) { const i = a.indexOf('='); if (i < 0) O[a] = '1'; else O[a.slice(0, i)] = a.slice(i + 1); }
let src = fs.readFileSync(file, 'utf8');
if (O.guardoff) O.replace = 'HUD_GUARD: { ON: true=>HUD_GUARD: { ON: false' + (O.replace ? ';;' + O.replace : '');
for (const r of (O.replace || '').split(';;').filter(Boolean)) { const [a, b] = r.split('=>'); if (!src.includes(a)) { console.log('FAIL replace: the script has no "' + a + '"'); process.exit(1); } src = src.replace(a, b); }
const init = [];
if (O.xml) for (const m of fs.readFileSync(O.xml, 'utf8').matchAll(/<\w+\s([^>]*)>/g)) { const id = /\bid="([^"]+)"/.exec(m[1]), c = /\bclass="([^"]+)"/.exec(m[1]); if (id && c) for (const k of c[1].split(/\s+/)) init.push(id[1] + '#' + k); }
const conf = { stand: +(O.stand || 2.6), vis: O.vis || '', root: O.root || '', blind: !!O.blind, none: !!O.none, press: +(O.press || 0), observable: O.observable !== '0', init };
const im = /^import [^\n]*from "cs_script\/point_script";?[^\n]*\n/m.exec(src);
if (!im) { console.log('FAIL no import line of cs_script/point_script in ' + file); process.exit(1); }
const at = im.index + im[0].length;
src = src.slice(0, at) + ';(' + inside.toString() + ')(' + JSON.stringify(conf) + ');\n' + src.slice(at);
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'hudstuck')), tmp = path.join(dir, path.basename(file));
fs.writeFileSync(tmp, src);
const r = spawnSync(cmd[0] === 'node' ? process.execPath : cmd[0], cmd.slice(1).map((a) => a.replace('{script}', tmp)), { encoding: 'utf8', maxBuffer: 1 << 28, env: { ...process.env, ...(O.env ? { [O.env]: tmp } : {}) } });
fs.rmSync(dir, { recursive: true, force: true });
const out = (r.stdout || '') + (r.stderr || ''); if (O.show) console.log(out);
const j = /HUDSTUCK (\{.*\})/.exec(out);
if (!j) { console.log('FAIL the mock gave no result:\n' + out.slice(-1500)); process.exit(1); }
const n = JSON.parse(j[1]), bad = [];
if (!n.watched) bad.push('nobody watched anybody');
if (n.lateN) bad.push(n.lateN + ' players had something of another player on their screen for more than ' + conf.stand + ' s: ' + n.late.join('; '));
if (n.lit.length && !conf.none && !O.sharedon) bad.push('a value for everybody switched something on: ' + n.lit.join(' '));
if (n.missing) bad.push('a player\'s own HUD was not all there: ' + n.missingSample.join(' '));
const left = n.lateN > 0, ok = O.expect === 'fail' ? left && bad.length === 1 : !bad.length;
console.log((ok ? 'pass' : 'FAIL') + (O.expect === 'fail' ? ' (control: leftovers ' + (left ? 'found' : 'NOT found') + ')' : '') + ': ' + n.watched + ' times somebody watched another; most left at the moment he stopped ' + n.atStop + ' classes; longest a leftover stood '
  + n.worst.toFixed(2) + ' s; ' + (n.all / Math.max(1, n.ticks)).toFixed(2) + ' calls for everybody a tick; fullest layout ' + n.top + ' entries, ' + n.own + ' of them for everybody (' + n.who + ')' + (n.texts ? '; texts of another player in ' + n.texts + ' checks' : '') + (n.mixed ? '; letters or colours of the man watched before in ' + n.mixed + ' checks' : '')
  + (O.expect === 'fail' ? '\n  ' + (n.late[0] || '') : bad.length ? '\n  ' + bad.join('\n  ') : ''));
if (O.list) console.log('  left at that moment: ' + n.stopSample.join(' '));
process.exit(ok ? 0 : 1);
