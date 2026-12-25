// perf.mjs: what the script costs a tick, and whether two builds play the same game (docs: design/monsoon_script/REPORT.md).
//   node test/perf.mjs cost [script=<built file>] [reps=3] [secs=180] [players=32,64] [plugin=0,1] [jit=0,1] [seed=7] [workers=3] [scen=normal|bal]
//     script time a tick (stand-in engine's time taken out; the best of reps for each tick, so noise of the machine goes), engine calls, garbage
//   node test/perf.mjs same base=<built file> [script=<built file>] [full=1]    the same seeds on both builds: a digest a tick must be equal
//   node test/perf.mjs dump file=<x.json>          prints the call table of a pm=count file
import { spawn } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url)), argv = process.argv.slice(2), cmd = argv[0];
const opt = Object.fromEntries(argv.slice(1).map((a) => { const i = a.indexOf('='); return [a.slice(0, i), a.slice(i + 1)]; }));
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'mvperf')), W = +(opt.workers || 3); let id = 0;
function mock(nodeArgs, args) {
  const k = ++id, out = path.join(tmp, k + '.json');
  return new Promise((res) => {
    const ch = spawn(process.execPath, [...nodeArgs, path.join(here, 'mock.mjs'), ...args, 'probe=1', 'pout=' + out, 'tag=_perf' + process.pid + '_' + k], { stdio: ['ignore', 'pipe', 'pipe'] });
    let o = ''; ch.stdout.on('data', (d) => { o += d; }); ch.stderr.on('data', (d) => { o += d; });
    ch.on('close', (code) => { let r = null; try { r = JSON.parse(fs.readFileSync(out, 'utf8')); fs.unlinkSync(out); } catch (e) { console.log('RUN FAILED', args.join(' '), o.slice(-600)); } res({ r, code, o }); });
  });
}
async function pool(jobs) { const res = []; let i = 0; await Promise.all(Array.from({ length: W }, async () => { while (i < jobs.length) { const k = i++; res[k] = await jobs[k](); } })); return res; }
const q = (a, f) => { const s = a.slice().sort((x, y) => x - y); return s.length ? s[Math.min(s.length - 1, Math.floor(s.length * f))] : 0; };
const avg = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0);
const world = (n, scen) => (scen === 'bal' ? [String(n), '1500', 'mode=balance', 'json=1', 'humans=' + Math.round(n * 22 / 32)] : [String(n), opt.secs || '180', 'humans=' + Math.round(n * 22 / 32)]);
const scr = opt.script ? ['script=' + path.resolve(opt.script)] : [], extra = Object.entries(opt).filter(([k]) => k.startsWith('cfg.')).map(([k, v]) => k + '=' + v);
if (cmd === 'cost') {
  const reps = +(opt.reps || 3), rows = [];
  for (const n of (opt.players || '32,64').split(',')) for (const pl of (opt.plugin || '0,1').split(',')) {
    const base = [...world(+n, opt.scen), 'seed=' + (opt.seed || 7), ...scr, ...extra, ...(pl === '1' ? ['plugin=1'] : [])];
    const jits = (opt.jit || '0,1').split(',');
    const jobs = [() => mock(['--max-semi-space-size=256'], [...base, 'pm=count'])];
    for (const j of jits) for (let i = 0; i < reps; i++) jobs.push(() => mock(j === '0' ? ['--jitless'] : [], [...base, 'pm=time']));
    const res = await pool(jobs), cnt = res[0].r;
    jits.forEach((j, ji) => {
      const rs = res.slice(1 + ji * reps, 1 + (ji + 1) * reps).map((x) => x.r).filter(Boolean), T = rs[0].ticks, best = T.map((_, i) => Math.min(...rs.map((r) => r.ticks[i].ms)));
      const at = (f) => { const a = best.filter((_, i) => i > 64 * 10 && f(T[i])); return a.length > 2 ? avg(a).toFixed(3) + ' / ' + q(a, 0.99).toFixed(2) : '-'; };
      const all = best.slice(64);
      rows.push({ run: n + ' players' + (pl === '1' ? ', plugin' : '') + (j === '0' ? ', jitless' : ', jit'), avg: avg(all).toFixed(3), p50: q(all, 0.5).toFixed(3), p99: q(all, 0.99).toFixed(3), p999: q(all, 0.999).toFixed(2), worst: Math.max(...all).toFixed(2),
        flying: at((t) => t.fly >= 2), arty: at((t) => t.sh > 0), wave: at((t) => t.wave >= 3), capture: at((t) => t.cap > 0) });
    });
    const ks = Object.entries(cnt.kinds).sort((a, b) => b[1][0] - a[1][0]), N = cnt.ticks.length, mem = cnt.ticks.slice(64).map((t) => t.mem).filter((x) => x >= 0), cs = cnt.ticks.slice(64).map((t) => t.n);
    console.log('\n' + n + ' players' + (pl === '1' ? ', plugin' : '') + ': engine calls a tick avg ' + avg(cs).toFixed(0) + ', p99 ' + q(cs, 0.99) + ', max ' + Math.max(...cs) + '; garbage avg ' + (avg(mem) / 1024).toFixed(1) + ' KB, p99 ' + (q(mem, 0.99) / 1024).toFixed(1) + ' KB a tick (stand-in engine included)');
    console.log(ks.slice(0, +(opt.top || 24)).map(([k, v]) => k + ' ' + (v[0] / N).toFixed(1) + ' (' + v[1] + ')').join(', '));
  }
  console.log('\n| run | avg ms | p50 | p99 | p99.9 | worst | 2+ helis flying avg / p99 | shells in the air | wave (3+ deploy) | flag moving |\n|---|---|---|---|---|---|---|---|---|---|');
  for (const r of rows) console.log('| ' + Object.values(r).join(' | ') + ' |');
} else if (cmd === 'same') {
  const runs = [['64', '180', 'humans=44', 'seed=7'], ['32', '180', 'humans=22', 'seed=11', 'plugin=1'], ['32', '150', 'humans=22', 'seed=5', 'scenario=churn'], ['64', '1500', 'mode=balance', 'json=1', 'humans=44', 'seed=101'], ['64', '1500', 'mode=balance', 'json=1', 'humans=0', 'seed=108'], ['64', '180', 'humans=44', 'seed=23', 'plugin=1', 'shopown=1']];
  if (opt.full) runs.push(['32', '200', 'scenario=edge', 'seed=3'], ['32', '300', 'scenario=reload', 'seed=3'], ['32', '300', 'scenario=restart', 'seed=9'], ['20', '240', 'scenario=pt9', 'humans=12'], ['32', '200', 'scenario=overhaul1', 'humans=20'], ['32', '420', 'scenario=overhaul2', 'humans=20'], ['20', '300', 'scenario=classes', 'humans=12', 'plugin=1'], ['4', '600', 'seed=7'], ['12', '1500', 'mode=balance', 'json=1', 'humans=0', 'seed=115'], ['48', '1500', 'mode=balance', 'json=1', 'humans=33', 'seed=122'], ['32', '1500', 'mode=balance', 'json=1', 'humans=22', 'seed=129']);
  // (the base's digests are kept in out/perf/digest, by the content of the script and of the test files)
  const hash = (f) => crypto.createHash('sha1').update(fs.readFileSync(f)).digest('hex'), keep = path.join(here, '../out/perf/digest'); fs.mkdirSync(keep, { recursive: true });
  const id0 = ['mock.mjs', 'mock_plugin.mjs', 'perf_probe.mjs'].map((f) => hash(path.join(here, f))).join('') + hash(path.resolve(opt.base));
  const kept = (a) => async () => { const f = path.join(keep, crypto.createHash('sha1').update(id0 + a.join(' ')).digest('hex') + '.json'); if (fs.existsSync(f)) return { r: JSON.parse(fs.readFileSync(f, 'utf8')) }; const x = await mock([], [...a, 'pm=digest', 'script=' + path.resolve(opt.base)]); if (x.r) fs.writeFileSync(f, JSON.stringify(x.r)); return x; };
  if (opt.only) runs.splice(0, runs.length, ...runs.filter((a, i) => opt.only.split(',').includes(String(i))));
  const jobs = runs.flatMap((a) => [kept(a), () => mock([], [...a, 'pm=digest', ...scr, ...extra])]);
  const res = await pool(jobs), CH = ['step', 'engine side (seed, pawns)', 'script side', 'counters', 'world', 'screens', 'chat + commands']; let bad = 0;
  runs.forEach((a, i) => {
    const A = res[2 * i].r, B = res[2 * i + 1].r; if (!A || !B) { bad++; return; }
    const d = []; for (let c = 1; c <= 6; c++) { let n = 0, first = -1; for (let t = 0; t < Math.max(A.length, B.length); t++) if (!A[t] || !B[t] || A[t][c] !== B[t][c]) { n++; if (first < 0) first = t; } if (n) d.push(CH[c] + ': ' + n + ' ticks, first ' + first); }
    if (d.length) bad++; console.log((d.length ? 'DIFF ' : 'same ') + a.join(' ') + ' (' + A.length + ' ticks) ' + d.join('; '));
  });
  process.exitCode = bad ? 1 : 0;
}
fs.rmSync(tmp, { recursive: true, force: true });
