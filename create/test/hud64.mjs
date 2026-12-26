// hud64.mjs: does a map's HUD hold for 64 players (skink52, 27 Dec 2026: a rule for every map with a HUD)? Runs create/test/hudsize.mjs with a full server: 64 humans, names of 31 letters, the dead
// watching the living, coming and going, for as long as asked. Fails when the script left out a single HUD write for want of room, or a layout copy gets too full. AI-generated (Claude) for skink52.
//   node create/test/hud64.mjs <project folder> [seconds=600] [script=<file>] [only=<word>]        e.g. node create/test/hud64.mjs projects/cs21.6 seconds=3600
// The project says how in test/hud64.json: { "runs": [ { "name", "script": default script, "env": the variable the mock reads the script's path from, "cmd": [mock command, "{seconds}", "{script}"],
//   "copies": HUD copies the map has (left out: the mock has them itself), "refused": what the script tells about itself, e.g. "hudPack.held", "press": buttons everybody holds,
//   "count": "ever" (the ceiling: ids, names and every entry that was ever set; the aim) or "now" (what is on; for a HUD whose letters are classes), "limit": 13000, "environment": {} } ] }
// Simulated: it says nothing about CS2's own limit, which is known from three crashes only (about 16 KB a layout).
import fs from 'node:fs'; import path from 'node:path'; import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
const A = process.argv.slice(2), dir = path.resolve(A[0] || '.'), O = Object.fromEntries(A.slice(1).map((a) => [a.slice(0, a.indexOf('=')), a.slice(a.indexOf('=') + 1)])), size = path.join(path.dirname(fileURLToPath(import.meta.url)), 'hudsize.mjs');
const C = JSON.parse(fs.readFileSync(path.join(dir, 'test/hud64.json'), 'utf8')); let bad = 0;
for (const r of C.runs) {
  if (O.only && !r.name.includes(O.only)) continue;
  const opt = ['humans', 'watch', 'names=31', 'limit=' + (r.limit || 13000)]; for (const k of ['env', 'copies', 'refused', 'press', 'count']) if (r[k]) opt.push(k + '=' + r[k]);
  const p = spawnSync(process.execPath, [size, path.resolve(dir, O.script || r.script), ...opt, '--', ...r.cmd.map((x) => x.replace('{seconds}', O.seconds || '600'))], { cwd: dir, encoding: 'utf8', maxBuffer: 1 << 28, env: { ...process.env, ...(r.environment || {}) } });
  if (p.status) bad++; console.log(r.name + ': ' + ((p.stdout || '') + (p.stderr || '')).trim());
}
console.log(bad ? bad + ' failed' : 'all hold for 64'); process.exit(bad ? 1 : 0);
