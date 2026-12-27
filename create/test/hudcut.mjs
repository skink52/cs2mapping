// hudcut.mjs: a script that sends at most so many HUD changes a tick must catch up. When the tick's budget cuts a drawing short and the script remembers it as done all the same, a line stays wrong until its text
// changes again (Space Racer 0.7.4 to 0.8.0: watchers without lap, field size and team score, the longest for 95 s; nothing was "refused", so hudsize.mjs saw nothing). AI-generated (Claude) for skink52. Simulated.
//   node create/test/hudcut.mjs <project folder> [seconds=1500] [late=1] [script=<file>] [only=<word>] [show=8] [budget=<fewer changes a tick, to cut more often>] [cmd=<more mock options>]
// The same game twice, with the same random numbers: once with the script's own budget, once without any (what a player should see). Fails when a panel, or a row of them, of a player differs for longer than `late` seconds
// while it is on his screen (worked out from "xml" and "css"; without them every panel counts: what is left on a hidden panel may differ).
// It takes the run from the project's test/hud64.json; there "cut" is the budget's name in the script's CONFIG ("HUD_BUDGET"), "cutopts" more options for the mock (one that makes
// it repeatable, "seed=7"), "cutlate" the seconds a row may lag (1), "cutignore" rows that may differ (a regular expression: what the game draws by chance). hud64.mjs calls it for every run that has one. When something differs, the game without a budget
// runs once more: two of those must be the same, else the mock is not repeatable and the result says nothing.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url'; import { parseCss, parseXml } from './hudclient.mjs';
const HERE = path.dirname(fileURLToPath(import.meta.url)), SIZE = path.join(HERE, 'hudsize.mjs'), EVERY = 8;

function inside(OPT) {
  // runs in the script's own scope after its import line: what is on for each player, put down every OPT.every ticks for the rows that changed
  const st = new Map(), dirty = new Set(), done = new Set(), of = new Map(), out = []; let tick = 0;
  const proc = Instance.GetGameTime.constructor('return globalThis.process')(), fsm = proc.getBuiltinModule('node:fs');
  const row = (p) => { let r = of.get(p); if (r === undefined) of.set(p, r = p.replace(/_(\d+|o)$/, '')); return r; };
  const at = (s, p) => { const k = s + '|' + row(p); dirty.add(k); let m = st.get(k); if (!m) st.set(k, m = new Map()); return m; };
  function layout(e) { const P = Object.getPrototypeOf(e); if (done.has(P)) return; done.add(P);
    const wrap = (f, g) => { const o = P[f]; P[f] = function (...a) { const r = o ? o.apply(this, a) : undefined; g(...a); return r; }; };
    wrap('SetHasClassForPlayer', (s, p, k, on) => { const m = at(s, p); if (on) m.set(p + '#' + k, 1); else m.delete(p + '#' + k); });
    wrap('SetDialogVariableStringForPlayer', (s, p, v, t) => { const m = at(s, p); if (t) m.set(p + '$' + v, String(t).replace(/[\t\n\r]/g, '/')); else m.delete(p + '$' + v); });
    wrap('ResetForPlayer', (s) => { for (const [k, m] of st) if (k.startsWith(s + '|')) { m.clear(); dirty.add(k); } }); wrap('Reset', () => { for (const [k, m] of st) { m.clear(); dirty.add(k); } }); }
  const find = (o, names) => { for (const f of names) if (o && f in o && typeof o[f] === 'function') { const g = o[f]; o[f] = function (...a) { const r = g.apply(this, a); for (const e of Array.isArray(r) ? r : [r]) if (e && typeof e.SetHasClassForPlayer === 'function') layout(e); return r; }; } };
  // @ts-ignore
  find(Instance, ['FindEntityByName', 'FindEntitiesByName', 'FindEntitiesByClass']); if (typeof Entities !== 'undefined') find(Entities, ['FindByName', 'FindByClass']);
  const put = () => { fsm.appendFileSync(OPT.out, out.join('\n') + '\n'); out.length = 0; };
  const think = Instance.SetThink; Instance.SetThink = function (f) { return think.call(this, () => { const r = f(); if (++tick % OPT.every === 0 && dirty.size) {
    for (const k of dirty) { const m = st.get(k); out.push(tick + '\t' + k + '\t' + [...m].map(([a, b]) => (b === 1 ? a : a + '=' + b)).sort().join(' ')); } dirty.clear(); if (out.length > 5000) put(); } return r; }); };
  proc.on('exit', () => { out.push(tick + '\tEND\t'); put(); });
}
/** the script with the recorder in front @param {string} src @param {string} out the file it writes */
export function inject(src, out) {
  const im = /^import [^;]*from "cs_script\/point_script";?[^\n]*\n/m.exec(src); if (!im) throw new Error('no import line of cs_script/point_script'); const at = im.index + im[0].length;
  return src.slice(0, at) + ';(' + inside.toString() + ')(' + JSON.stringify({ out, every: EVERY }) + ');\n' + src.slice(at);
}
/** is a panel (or a panel of a row) on the screen of the player whose rows are `state`? @param {string} xml @param {string} css (texts) @returns {(state: Map<string, string>, who: string) => boolean} */
export function eyes(xml, css) {
  const tree = parseXml(xml), rules = parseCss(css).filter((r) => r.o.v !== undefined || r.o.o !== undefined), rows = new Map(), of = (id) => id.replace(/_(\d+|o)$/, '');
  (function walk(x, up) { x.up = up; if (x.id) { const k = of(x.id); if (!rows.has(k)) rows.set(k, []); rows.get(k).push(x); } for (const k of x.kids) walk(k, x); })(tree, null);
  return (state, who) => {
    const i = who.indexOf('|'), slot = who.slice(0, i), memo = new Map();
    const cls = (x) => { let c = memo.get(x); if (!c) { c = new Set(x.c); if (x.id) for (const v of (state.get(slot + '|' + of(x.id)) || '').split(' ')) if (v.startsWith(x.id + '#')) c.add(v.slice(x.id.length + 1)); memo.set(x, c); } return c; };
    const hit = (x, h) => (!h.t || h.t === x.t) && (!h.id || h.id === x.id) && h.c.every((c) => cls(x).has(c));
    const match = (r, x) => { let j = r.q.length - 1, y = x; if (!hit(y, r.q[j])) return false; while (j > 0) { const c = r.q[j].child; j--; y = y.up; if (c) { if (!y || !hit(y, r.q[j])) return false; } else { while (y && !hit(y, r.q[j])) y = y.up; if (!y) return false; } } return true; };
    const shown = (x) => { for (; x && x.up; x = x.up) { const o = { v: 1, o: 1 }; for (const r of rules) if (match(r, x)) Object.assign(o, r.o); if (!o.v || o.o < 0.05) return false; } return true; };
    const L = rows.get(who.slice(i + 1)); return !L || shown(L[0].up && L.length > 1 ? L[0].up : L[0]);
  };
}
/** where two recordings differ for longer than `late` seconds: [{ who, from, to, is, want }] @param {string} a the script as it is @param {string} b without a budget @param {number} late @param {(state: Map<string, string>, who: string) => boolean} [see] on his screen? */
export function compare(a, b, late, see) {
  const R = [a, b].map((t) => t.split('\n').filter(Boolean).map((l) => l.split('\t'))), S = [new Map(), new Map()], open = new Map(), bad = [], i = [0, 0], end = Math.min(...R.map((r) => +r[r.length - 1][0]));
  const close = (k, o, t) => { if (see ? o.seen > late * 64 : t - o.t > late * 64) bad.push({ who: k, from: o.t / 64, to: t / 64, is: o.is, want: o.want }); };
  for (let t = EVERY; t <= end; t += EVERY) {
    const seen = new Set(); for (const n of [0, 1]) while (i[n] < R[n].length && +R[n][i[n]][0] <= t) { const [, k, v] = R[n][i[n]++]; if (k !== 'END') { S[n].set(k, v); seen.add(k); } }
    for (const k of seen) { const x = S[0].get(k) || '', y = S[1].get(k) || '', o = open.get(k); if (x === y) { if (o) { close(k, o, t); open.delete(k); } } else if (!o) open.set(k, { t, is: x, want: y, seen: 0 }); else { o.is = x; o.want = y; } }
    if (see) for (const [k, o] of open) if (t - o.t > 32 && (see(S[1], k) || see(S[0], k))) o.seen += EVERY;      // (what lags a few ticks is not looked at)
  }
  for (const [k, o] of open) close(k, o, end); return bad;
}
/** both games of one run of test/hud64.json: [ok, text] @param {any} r @param {string} dir the project @param {any} o seconds, late, script, show, cmd */
export function cutRun(r, dir, o) {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'hudcut')), file = path.resolve(dir, o.script || r.script), src = fs.readFileSync(file, 'utf8'), rx = new RegExp('(\\b' + r.cut + ':\\s*)(\\d+)'), had = rx.exec(src); if (!had) return [false, 'FAIL: no ' + r.cut + ' in ' + file];
  // the same random numbers in both, also in a mock that has no seed of its own
  const seed = path.join(tmp, 'seed.mjs'); fs.writeFileSync(seed, 'let s = 7; Math.random = () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };\n');
  const seconds = String(o.seconds || 1500), late = +(o.late || r.cutlate || 1), skip = r.cutignore ? new RegExp(r.cutignore) : null, eye = (L) => (skip ? L.filter((x) => !skip.test(x.who.split('|')[1])) : L), opt = ['humans', 'watch', 'names=31', 'show']; for (const k of ['env', 'copies', 'press']) if (r[k]) opt.push(k + '=' + r[k]);
  const game = (name, text) => { const s = path.join(tmp, name, path.basename(file)), out = path.join(tmp, name + '.txt'); fs.mkdirSync(path.dirname(s)); fs.writeFileSync(s, inject(text, out)); fs.writeFileSync(out, '');
    const p = spawnSync(process.execPath, [SIZE, s, ...opt, '--', ...r.cmd.map((x) => x.replace('{seconds}', seconds)).map((x, i, L) => (i === L.length - 1 ? [x, r.cutopts, o.cmd].filter(Boolean).join(',') : x))], { cwd: dir, encoding: 'utf8', maxBuffer: 1 << 28, env: { ...process.env, ...(r.environment || {}), NODE_OPTIONS: '--import=' + new URL('file:///' + seed.replace(/\\/g, '/')).href } });
    const t = fs.readFileSync(out, 'utf8'); if (!/\tEND\t/.test(t)) throw new Error('the game "' + name + '" broke off:\n' + ((p.stdout || '') + (p.stderr || '')).slice(-1200)); return t; };
  try {
    const free = src.replace(rx, '$11e9'), see = r.xml ? eyes(fs.readFileSync(path.resolve(dir, r.xml), 'utf8'), [].concat(r.css).map((x) => fs.readFileSync(path.resolve(dir, x), 'utf8')).join('\n')) : undefined, a = game('own', o.budget ? src.replace(rx, (_, p) => p + o.budget) : src), b = game('free', free), bad = eye(compare(a, b, late, see)), n = +b.trimEnd().split('\n').pop().split('\t')[0];
    const what = `${(n / 64).toFixed(0)} s, ${r.cut} ${o.budget || had[2]} against none`; if (!bad.length) return [true, `pass: every row as wanted within ${late} s (${what})`];
    const again = eye(compare(game('free2', free), b, late, see)).length; if (again) return [false, `FAIL: the mock is not repeatable (${again} differences between two games without a budget): nothing can be said (${what})`];
    const w = [...bad].sort((x, y) => y.to - y.from - (x.to - x.from)), rows = {}; for (const x of bad) { const k = x.who.split('|')[1]; rows[k] = (rows[k] || 0) + 1; }
    return [false, `FAIL: ${bad.length} times a row was not as wanted for longer than ${late} s, for ${new Set(bad.map((x) => x.who.split('|')[0])).size} players, the longest ${(w[0].to - w[0].from).toFixed(0)} s (${what}); ` + Object.entries(rows).sort((x, y) => y[1] - x[1]).slice(0, 12).map(([k, v]) => k + ' ' + v).join(', ')
      + w.slice(0, +(o.show || 4)).map((x) => `\n    slot ${x.who.replace('|', ' ')}, ${x.from.toFixed(1)} to ${x.to.toFixed(1)} s: shows "${x.is.slice(0, 90)}", should show "${x.want.slice(0, 90)}"`).join('')];
  } catch (e) { return [false, 'FAIL: ' + e.message]; } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
}
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const A = process.argv.slice(2), dir = path.resolve(A[0] || '.'), O = Object.fromEntries(A.slice(1).map((a) => [a.slice(0, a.indexOf('=')), a.slice(a.indexOf('=') + 1)])); let bad = 0, n = 0;
  for (const r of JSON.parse(fs.readFileSync(path.join(dir, 'test/hud64.json'), 'utf8')).runs) { if (!r.cut || (O.only && !r.name.includes(O.only))) continue; n++; const [ok, t] = cutRun(r, dir, O); if (!ok) bad++; console.log(r.name + ': ' + t); }
  if (!n) { console.log('no run with "cut" in ' + dir + '/test/hud64.json'); process.exit(2); } process.exit(bad ? 1 : 0);
}
