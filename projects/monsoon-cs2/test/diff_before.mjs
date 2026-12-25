// diff_before.mjs: the same mock run on two builds of the script, every engine call compared (test/mock.mjs trace=): a change that should
// change nothing (tidying, making it faster) must leave every pair the same. AI-generated (Claude) for skink52. Simulated only.
//   node test/diff_before.mjs [before.js | rev=HEAD] [seeds=3,17,41] [jobs=2] [only=<text>] [-- extra mock arguments]
// before: a built script, or the src/ of a git revision (default HEAD: the working tree against the last commit). Only the version text is
// made the same first. A build before mv-1.6 differs by design: it sold upgrades by itself where no plugin was.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawn, execFileSync } from 'node:child_process'; import { fileURLToPath, pathToFileURL } from 'node:url';
import { build } from '../tools/build_script.mjs';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'), argv = process.argv.slice(2), cut = argv.indexOf('--');
const mine = cut < 0 ? argv : argv.slice(0, cut), extra = cut < 0 ? [] : argv.slice(cut + 1), opt = Object.fromEntries(mine.filter((a) => a.includes('=')).map((a) => a.split('=')));
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'mvdiff-')), now = path.join(tmp, 'now.js'), old = path.join(tmp, 'before.js');
build(now);
let src = mine.find((a) => !a.includes('='));
if (!src) {
  const tree = path.join(tmp, 'tree'), tar = path.join(tmp, 'tree.tar'); fs.mkdirSync(tree); src = path.join(tmp, 'rev.js');
  fs.writeFileSync(tar, execFileSync('git', ['archive', opt.rev || 'HEAD'], { cwd: root, maxBuffer: 1 << 28 })); execFileSync('tar', ['-xf', tar, '-C', tree]);
  (await import(pathToFileURL(path.join(tree, 'tools/build_script.mjs')).href)).build(src);
}
const VER = /const VERSION = .*/, ver = VER.exec(fs.readFileSync(now, 'utf8'))[0], before = fs.readFileSync(src, 'utf8');
if (!VER.test(before)) throw new Error('diff_before: no VERSION in ' + src);
fs.writeFileSync(old, before.replace(VER, () => ver));
const RUNS = ['16 300', '24 300', '32 300', '48 300', '64 300 humans=32', '64 300 humans=64', '4 300', '32 300 scenario=churn', '64 300 scenario=churn humans=40', '32 450 scenario=restart',
  '32 300 scenario=reload', '32 300 scenario=edge', '32 450 scenario=review2 humans=4', '32 450 scenario=review3 humans=4', '20 300 scenario=classes humans=12', '14 300 scenario=weapons humans=6',
  '14 300 scenario=spawnsafe humans=6', '20 240 scenario=pt9 humans=12', '32 420 scenario=overhaul2 humans=20', '32 300 mode=balance', '32 300 plugin=1', '64 300 humans=40 plugin=1 shopown=1',
  '20 300 scenario=classes humans=12 plugin=1', '14 480 scenario=armory humans=6', '14 260 scenario=shop humans=6', '14 380 scenario=events humans=8', '14 200 scenario=server humans=6', '32 300 scenario=chaos plugin=1'].filter((r) => !opt.only || r.includes(opt.only));
const jobs = []; for (const r of RUNS) for (const s of (opt.seeds || '3,17,41').split(',')) jobs.push(r + ' seed=' + s);
let bad = 0, calls = 0, n = 0;
const run = (args, file, tag, script) => new Promise((done) => { const p = spawn(process.execPath, [path.join(root, 'test/mock.mjs'), ...args.split(' '), ...extra, 'trace=' + file, 'tag=' + tag, 'script=' + script], { stdio: 'ignore' }); p.on('exit', done); });
async function worker(w) {
  for (;;) {
    const j = jobs.shift(); if (!j) return;
    const a = path.join(tmp, 'a' + w), b = path.join(tmp, 'b' + w); for (const f of [a, b]) fs.rmSync(f, { force: true });
    await run(j, a, 'da' + w, old); await run(j, b, 'db' + w, now);
    const A = fs.existsSync(a) ? fs.readFileSync(a, 'utf8').split('\n') : [], B = fs.existsSync(b) ? fs.readFileSync(b, 'utf8').split('\n') : []; n++; calls += B.length;
    let i = 0; while (i < A.length && i < B.length && A[i] === B[i]) i++;
    const same = A.length > 1000 && i === A.length && i === B.length; if (!same) bad++;
    console.log((same ? 'same  ' : 'DIFFER') + ' ' + j + ': ' + B.length + ' calls' + (same ? '' : ', first at call ' + i + '\n   before: ' + String(A[i]).slice(0, 300) + '\n   now:    ' + String(B[i]).slice(0, 300)));
  }
}
await Promise.all(Array.from({ length: +(opt.jobs || 2) }, (_, w) => worker(w)));
fs.rmSync(tmp, { recursive: true, force: true });
console.log((bad ? 'FAIL: ' + bad : 'PASS: 0') + ' of ' + n + ' pairs differ, ' + calls + ' engine calls compared');
process.exit(bad ? 1 : 0);
