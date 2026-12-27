// hud64.mjs: does a map's HUD hold for 64 players (skink52, 27 Dec 2026: a rule for every map with a HUD)? Runs create/test/hudsize.mjs with a full server: 64 humans, names of 31 letters, the dead
// watching the living, coming and going, for as long as asked. Fails when the script left out a single HUD write for want of room, or a layout copy gets too full. AI-generated (Claude) for skink52.
//   node create/test/hud64.mjs <project folder> [seconds=600, for a release 10800] [script=<file>] [only=<word>] [letters=lat,cyr,cjk]        e.g. node create/test/hud64.mjs projects/cs21.6 seconds=3600
// Three times: with Latin, Cyrillic and Chinese names (2 and 3 bytes a letter). In the first run also what each client draws (create/test/hudclient.mjs): his own copy and nothing of the others.
// The project says how in test/hud64.json: { "runs": [ { "name", "script": default script, "env": the variable the mock reads the script's path from, "cmd": [mock command, "{seconds}", "{script}"],
//   "copies": HUD copies the map has (left out: the mock has them itself), "refused": what the script tells about itself, e.g. "hudPack.held", "press": buttons everybody holds,
//   "xml", "css": the layout and its styles, for what a client draws; "ignore": panels meant to stand on every copy;
//   "panels": 8000 (panels of all copies together, at most) and "moving": 0 (animations that run in a copy which serves somebody else): what the copies cost every client, frame for frame;
//   "cut": the name of the script's budget of HUD changes a tick ("HUD_BUDGET"): the same game with and without it, does every row catch up (create/test/hudcut.mjs; 1500 s at the most, cut=0 leaves it out);
//   "count": "ever" (the ceiling: ids, names and every entry that was ever set; the aim) or "now" (what is on; for a HUD whose letters are classes), "limit": 13000, "environment": {},
//   "ever": 60000 and "all": 400000: always checked too, whatever "count" says: bytes one layout holds, and all of them together, with everything that was ever set (create/hudpack.js says why) } ] }
// Simulated. CS2's own limits are measured (27 Dec 2026, Windows server): 98,304 bytes a layout, or the server crashes; above about 480 KB in all layouts together a joining player's HUD may stay empty.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url'; import { idle, inject, verdict } from './hudclient.mjs'; import { cutRun } from './hudcut.mjs';
const A = process.argv.slice(2), dir = path.resolve(A[0] || '.'), O = Object.fromEntries(A.slice(1).map((a) => [a.slice(0, a.indexOf('=')), a.slice(a.indexOf('=') + 1)])), size = path.join(path.dirname(fileURLToPath(import.meta.url)), 'hudsize.mjs');
const C = JSON.parse(fs.readFileSync(path.join(dir, 'test/hud64.json'), 'utf8')); let bad = 0;
for (const r of C.runs) {
  if (O.only && !r.name.includes(O.only)) continue;
  const copies = r.copies || +(/(\d+) copies/.exec(r.name) || [])[1];
  if (r.xml && copies) {
    const n = idle(fs.readFileSync(path.resolve(dir, r.xml), 'utf8'), [].concat(r.css).map((x) => fs.readFileSync(path.resolve(dir, x), 'utf8')).join('\n')), all = n.panels * copies, no = all > (r.panels || 8000) || n.moving > (r.moving || 0); if (no) bad++;
    console.log(`${r.name}: ${no ? 'FAIL' : 'pass'}: ${n.panels} panels a copy, ${all} on every client; a copy that serves somebody else still lays out ${n.laid} and runs ${n.moving} animations${n.moving ? ' (' + n.which.join(', ') + ')' : ''}`);
  }
  for (const letters of (O.letters || 'lat,cyr,cjk').split(',')) {
  const opt = ['humans', 'watch', 'names=31', 'letters=' + letters, 'limit=' + (r.limit || 13000), 'cap=' + (r.ever || 60000), 'all=' + (r.all || 400000)]; for (const k of ['env', 'copies', 'refused', 'press', 'count']) if (r[k]) opt.push(k + '=' + r[k]);
  let file = path.resolve(dir, O.script || r.script), tmp = '';
  if (r.xml && letters === 'lat') { tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'hud64')); const f = path.join(tmp, path.basename(file)); fs.writeFileSync(f, inject(fs.readFileSync(file, 'utf8'), { xml: path.resolve(dir, r.xml), css: [].concat(r.css).map((x) => path.resolve(dir, x)), humans: true, every: 5, ignore: r.ignore })); file = f; opt.push('show'); }
  const p = spawnSync(process.execPath, [size, file, ...opt, '--', ...r.cmd.map((x) => x.replace('{seconds}', O.seconds || '600'))], { cwd: dir, encoding: 'utf8', maxBuffer: 1 << 28, env: { ...process.env, ...(r.environment || {}) } });
  if (tmp) fs.rmSync(tmp, { recursive: true, force: true });
  const out = (p.stdout || '') + (p.stderr || ''); const died = /the mock says: .*Error/.test(out); if (p.status || died) bad++;      // a mock that fell over has not held an hour, whatever was measured until then
  if (died) console.log(r.name + ': FAIL: the mock stopped with an error, see below');
  console.log(r.name + ', ' + { lat: 'Latin', cyr: 'Cyrillic', cjk: 'Chinese' }[letters] + ' names: ' + (tmp ? out.slice(Math.max(0, out.search(/^(pass|FAIL): fullest/m))) : out).trim());
  if (tmp) { const [ok, t] = verdict(out); if (!ok) bad++; console.log('  ' + t); }
  }
  if (r.cut && O.cut !== '0') { const [ok, t] = cutRun(r, dir, { ...O, seconds: Math.min(1500, +(O.seconds || 600)) }); if (!ok) bad++; console.log(r.name + ', the budget of ' + r.cut + ': ' + t); }
}
console.log(bad ? bad + ' failed' : 'all hold for 64'); process.exit(bad ? 1 : 0);
