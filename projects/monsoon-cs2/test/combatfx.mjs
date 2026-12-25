// combatfx.mjs: the combat effects (src/45_combatfx.js) measured and checked. docs: design/monsoon_combat/REPORT.md
//   node test/combatfx.mjs same base=<file built without them> [workers=1: three mocks at a time each] [part=1/2]    the game must be the same tick by tick (players, helicopters, flags,
//        tickets, script counters, random numbers); with CFX.ON=false the world and the screens too
//   node test/combatfx.mjs cost base=<file> [reps=3] [secs=70]               64 players in the storm (combatfx_hook.mjs): engine calls and script time a tick
//   node test/combatfx.mjs live                                              pools, run times, heights, calls a tick over rounds; every mv_fx command
import { spawn } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
import { build } from '../tools/build_script.mjs';
const here = path.dirname(fileURLToPath(import.meta.url)), argv = process.argv.slice(2), cmd = argv[0], opt = Object.fromEntries(argv.slice(1).map((a) => { const i = a.indexOf('='); return [a.slice(0, i), a.slice(i + 1)]; }));
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'mvcfx')), NEW = path.join(tmp, 'new.js'), BASE = opt.base && path.resolve(opt.base), hook = 'hook=' + path.join(here, 'combatfx_hook.mjs'); build(NEW);
let id = 0, bad = 0, i = 0;
const mock = (args, node = []) => new Promise((res) => { const k = ++id, out = path.join(tmp, k + '.json'), ch = spawn(process.execPath, [...node, path.join(here, 'mock.mjs'), ...args.map((a) => a.replace('OUT', out)), hook, 'tag=_cfx' + process.pid + '_' + k]); let o = '';
  ch.stdout.on('data', (d) => { o += d; }); ch.stderr.on('data', (d) => { o += d; }); ch.on('close', (code) => { let r = null; try { r = JSON.parse(fs.readFileSync(out, 'utf8')); } catch (e) {} res({ r, code, o }); }); });
async function pool(jobs) { const res = []; await Promise.all(Array.from({ length: +(opt.workers || (cmd === 'same' ? 1 : 4)) }, async () => { while (i < jobs.length) { const k = i++; res[k] = await jobs[k](); } })); i = 0; return res; }
const avg = (a) => a.reduce((x, y) => x + y, 0) / Math.max(1, a.length), q = (a, f) => a.slice().sort((x, y) => x - y)[Math.min(a.length - 1, Math.floor(a.length * f))];
if (cmd === 'same') {
  const runs = [['64', '180', 'humans=44', 'seed=7'], ['32', '150', 'humans=22', 'seed=5', 'scenario=churn'], ['64', '110', 'humans=44', 'seed=3', 'storm=1'], ['32', '1500', 'mode=balance', 'json=1', 'humans=22', 'seed=101'], ['64', '1500', 'mode=balance', 'json=1', 'humans=44', 'seed=108'], ['12', '1500', 'mode=balance', 'json=1', 'humans=0', 'seed=115'], ['32', '200', 'scenario=overhaul1', 'humans=20'], ['32', '400', 'mode=balance', 'json=1', 'humans=22', 'seed=131', 'round=200']].filter((_, k) => { const [a, b] = (opt.part || '1/1').split('/').map(Number); return k % b === a - 1; });
  const p = ['probe=1', 'pm=digest', 'pout=OUT'], CH = ['step', 'random numbers + pawns', 'game', 'counters', 'world', 'screens', 'chat + commands'];
  await pool(runs.map((a) => async () => {
    const [A, on, off] = await Promise.all([['script=' + BASE], ['script=' + NEW], ['script=' + NEW, 'cfg.CFX.ON=false']].map((x) => mock([...a, ...p, ...x])));
    for (const [name, X, must] of [['on ', on, [1, 2, 3]], ['off', off, [1, 2, 3, 4, 5, 6]]]) {
      if (!A.r || !X.r) { bad++; console.log('RUN FAILED', a.join(' '), (A.r ? X : A).o.slice(-400)); continue; }
      const d = {}, n = Math.max(A.r.length, X.r.length); for (let t = 0; t < n; t++) for (let c = 1; c <= 6; c++) if (!A.r[t] || !X.r[t] || A.r[t][c] !== X.r[t][c]) d[c] = (d[c] || 0) + 1;
      const wrong = must.filter((c) => d[c]); if (wrong.length) bad++; console.log((wrong.length ? 'DIFF ' : 'same ') + 'CFX ' + name + ' ' + a.join(' ') + ' (' + A.r.length + ' ticks)' + (Object.keys(d).length ? '; ticks that differ: ' + Object.keys(d).map((c) => CH[c] + ' ' + d[c]).join(', ') : ''));
    } }));
} else if (cmd === 'cost') {
  const a = ['64', opt.secs || '70', 'humans=44', 'seed=' + (opt.seed || 7), 'probe=1', 'pout=OUT', ...(opt.storm === '0' ? [] : ['storm=1'])], reps = +(opt.reps || 3), V = [['before', BASE], ['after', NEW]];
  const cnt = await pool(V.map(([, f]) => () => mock([...a, 'pm=count', 'script=' + f], ['--max-semi-space-size=256'])));
  // (timed two at a time, before and after side by side, so both see the same machine)
  opt.workers = opt.tworkers || 2; const tm = await pool(Array.from({ length: reps }, () => V).flat().map(([, f]) => () => mock([...a, 'pm=time', 'script=' + f], ['--jitless'])));
  const from = 26 * 64, R = V.map(([name], v) => { const rs = tm.filter((_, k) => k % 2 === v).map((x) => x.r).filter(Boolean), ms = rs[0].ticks.map((_, t) => Math.min(...rs.map((r) => r.ticks[t].ms))).slice(from), n = cnt[v].r.ticks.slice(from).map((t) => t.n), sh = cnt[v].r.ticks.slice(from).map((t) => t.sh > 0);
    return { name, calls: avg(n), callsShells: avg(n.filter((_, t) => sh[t])), callsP99: q(n, 0.99), callsMax: Math.max(...n), ms: avg(ms), msP99: q(ms, 0.99), msMax: Math.max(...ms) }; });
  console.log('64 players, ' + (opt.storm === '0' ? 'an ordinary battle' : 'the storm') + ', from 26 s; script time: best of ' + reps + ', --jitless'); const f = (x, d) => x.toFixed(d), pct = (k) => (100 * (R[1][k] / R[0][k] - 1)).toFixed(1) + ' %';
  console.log('| a tick | before | after | change |\n|---|---|---|---|'); for (const [k, t, d] of [['calls', 'engine calls, average', 1], ['callsShells', 'engine calls, shells in the air', 1], ['callsP99', 'engine calls, p99', 0], ['callsMax', 'engine calls, most', 0], ['ms', 'script ms, average', 3], ['msP99', 'script ms, p99', 3], ['msMax', 'script ms, worst', 2]]) console.log('| ' + t + ' | ' + f(R[0][k], d) + ' | ' + f(R[1][k], d) + ' | ' + pct(k) + ' |');
  if (R[1].calls > R[0].calls * 1.05 || R[1].ms > R[0].ms * 1.05) { bad++; console.log('over +5 %'); }
} else if (cmd === 'live') {
  const runs = [['64 storm, 180 s', ['64', '180', 'mode=balance', 'json=1', 'humans=44', 'seed=7', 'storm=1']], ['64, a whole round', ['64', '1500', 'mode=balance', 'json=1', 'humans=44', 'seed=108']], ['32, a whole round', ['32', '1500', 'mode=balance', 'json=1', 'humans=22', 'seed=101']], ['32 restarts, 300 s', ['32', '300', 'scenario=restart', 'seed=9']], ['every mv_fx command', ['20', '125', 'mode=balance', 'json=1', 'humans=12', 'cmds=1']]];
  const res = await pool(runs.map(([, a]) => () => mock([...a, 'ledger=1', 'lout=OUT', 'script=' + NEW])));
  runs.forEach(([name], k) => { const x = res[k], L = x.r, m = /FAIL \([\s\S]*/.exec(x.o); const ok = !!L && !x.code && !/combat fx:/.test(x.o); if (!ok) bad++;
    console.log('\n' + (ok ? 'pass ' : 'FAIL ') + name + (ok ? '' : '\n' + (m ? m[0] : x.o.slice(-800)).slice(0, 900))); if (!L) return;
    console.log('  calls to mv_cfx_* a tick: ' + (L.calls / L.ticks).toFixed(2) + ' average, ' + L.tickMax + ' most; lowest smoke ' + (L.low < 1e9 ? L.low.toFixed(0) + ' u over the ground' : '-') + '; missions ' + (L.missions || 0));
    console.log('  in use, average / most of the pool: ' + Object.entries(L.run).filter(([, v]) => v[1]).map(([p, v]) => p + ' ' + (v[0] / L.samples).toFixed(1) + '/' + v[1]).join(', '));
    console.log('  counts: ' + JSON.stringify(L.n)); console.log('  [s, craters, columns, smoke, wreck fires]: ' + L.line.filter((_, j) => j % Math.ceil(L.line.length / 12) === 0).map((r) => r.join(' ')).join(' | ')); });
}
fs.rmSync(tmp, { recursive: true, force: true }); console.log(bad ? '\n' + bad + ' failed' : '\nall pass'); process.exitCode = bad ? 1 : 0;
