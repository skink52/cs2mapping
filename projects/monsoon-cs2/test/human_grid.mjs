// all-human balance grid (no bots): both deploy styles (nobody / half at the front flag), both side orders, one row a cell and one a size.
//   node test/human_grid.mjs <script=built file> <seeds> <seed0> <size> [size ...] [cfg.X=json ...]      GRID rows; "D" = tickets T - CT of every match
import { spawnSync } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url)), a = process.argv.slice(2), kv = a.filter((x) => x.includes('=')), [seeds, seed0, ...sizes] = a.filter((x) => !x.includes('='));
const mean = (l) => l.reduce((x, y) => x + y, 0) / l.length;
const row = (name, R) => {
  const n = R.length, k = R.filter((r) => r.winner === 2).length, p = k / n, z = 1.96, D = 1 + z * z / n, c = (p + z * z / 2 / n) / D, h = z * Math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / D, d = R.map((r) => r.tickets.t - r.tickets.ct), m = mean(d);
  return `GRID ${name} n ${n} T ${(100 * p).toFixed(0)}% (${(100 * (c - h)).toFixed(0)}-${(100 * (c + h)).toFixed(0)}) tickets ${m.toFixed(0)}+-${(1.96 * Math.sqrt(mean(d.map((x) => (x - m) ** 2)) / n)).toFixed(0)} deaths ${mean(R.map((r) => r.deathsOn.t)).toFixed(0)}/${mean(R.map((r) => r.deathsOn.ct)).toFixed(0)} bleed ${mean(R.map((r) => r.bleedOn.t)).toFixed(0)}/${mean(R.map((r) => r.bleedOn.ct)).toFixed(0)} min ${(mean(R.map((r) => r.secs)) / 60).toFixed(1)} flips ${mean(R.map((r) => Object.values(r.flagChanges).reduce((x, y) => x + y, 0))).toFixed(0)} own ${Object.keys(R[0].own).map((f) => f + ' ' + mean(R.map((r) => r.own[f].t)).toFixed(2) + '/' + mean(R.map((r) => r.own[f].ct)).toFixed(2)).join(' ')}`; };
for (const N of sizes) {
  const all = [];
  for (const fwd of [0, 0.5]) for (const flip of [0, 1]) {
    const raw = path.join(os.tmpdir(), `grid_${process.pid}.jsonl`), o = spawnSync(process.execPath, [path.join(here, 'sim_balance.mjs'), seeds, N, 'set=mixed', 'humans=' + N, 'jobs=all', 'plugin=1', 'fwd=' + fwd, 'flip=' + flip, 'seed0=' + seed0, 'workers=' + os.cpus().length, 'raw=' + raw, ...kv], { encoding: 'utf8' });
    const L = fs.readFileSync(raw, 'utf8').trim().split('\n').map((x) => JSON.parse(x)), R = L.filter((r) => !r.crash); fs.unlinkSync(raw);
    if (L.length !== R.length) console.log('CRASH', L.length - R.length, L.find((r) => r.crash).crash.slice(0, 200));
    const E = R.filter((r) => r.errors); if (E.length) console.log('CRASH script errors in', E.length, 'of', R.length, (E[0].fails || []).join('; ').slice(0, 200));
    if (E.length || L.length !== R.length) process.exitCode = 1;
    if (R.length) { console.log(row(`${N} fwd ${fwd} flip ${flip}`, R), 'D', R.map((r) => r.tickets.t - r.tickets.ct).join(',')); all.push(...R); } else console.log('EMPTY', o.stderr.slice(-300));
  }
  console.log(row(N + ' ALL', all));
}
