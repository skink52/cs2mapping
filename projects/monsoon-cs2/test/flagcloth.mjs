// flagcloth.mjs: the flags on their poles (src/60_conquest.js tickCloths, CONFIG.CONQUEST.CLOTH). AI-generated (Claude) for skink52.
//   node test/flagcloth.mjs        1 the follower alone, against the 4 Hz bar   2 whole mock runs: a map with the cloths, with CLOTH.ON false, and today's map without them
import { spawnSync } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
import { build } from '../tools/build_script.mjs';
const here = path.dirname(fileURLToPath(import.meta.url)), root = path.join(here, '..'), tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'mvflag')), S = path.join(tmp, 'new.js'); build(S); let bad = 0;
const ok = (c, m) => { if (!c) bad++; console.log((c ? 'pass ' : 'FAIL ') + m); };
// 1 -------- the functions as they are in the source, nothing else round them
const src = fs.readFileSync(path.join(root, 'src/60_conquest.js'), 'utf8'), cut = (n) => { const i = src.indexOf('function ' + n + '('); return src.slice(i, src.indexOf('\n}\n', i) + 2); }, one = (n) => /.*/.exec(src.slice(src.indexOf('function ' + n + '(')))[0];
const cfg = fs.readFileSync(path.join(root, 'src/00_config.js'), 'utf8'), CL = new Function('return ' + /CLOTH: (\{.*\}),/.exec(cfg)[1])();
const mk = () => new Function('CONFIG', 'flags', 'log', `const T = 2, CT = 3; const clampN = (x, a, b) => Math.max(a, Math.min(b, x)), v3 = (x, y, z) => ({ x, y, z }), logErr = (w, e) => { throw e; }, fire = () => { throw new Error('pose'); }, fireEnt = (e, i, v) => log.push([i, v]);
  ${cut('poleTarget')}\n${one('clothSkin')}\n${cut('clothPut')}\n${cut('tickCloths')}\n${cut('drawPole')}\nreturn { drawPole, tickCloths };`);
function climb(secs, men, hz = 64) {      // a flag of T taken by CT in secs, the bar moving 4 times a second as in tickFlags; then 4 s more
  const log = [], z = [], f = { id: 'a', owner: 2, prog: 0, capTeam: 0, skin: -1, pose: -1, h: 0, v: 0, sentH: 0, goal: null, still: true, pole: { GetAbsOrigin: () => ({ x: 0, y: 0, z: 0 }) } };
  let calls = 0; f.cloth = { Teleport: (o) => { f.at = o.position.z; }, Move: (o) => { calls++; f.at = o.position.z; } };
  const X = mk()({ CONQUEST: { POSES: 21, CLOTH: CL } }, [f], log); X.drawPole(f, true); let next = 0, t = 0, flip = 0, top = 0;
  for (; t < secs / men + 12; t += 1 / hz) {
    if (t >= next) { next += 0.25; if (t > 2 && f.owner === 2) { f.capTeam = 3; f.prog += 0.25 * men / secs; if (f.prog >= 1) { f.owner = 3; f.prog = 0; f.capTeam = 0; flip = t; } } X.drawPole(f, false, 0.25); }
    X.tickCloths(1 / hz); z.push(f.at - (CL.TOP - CL.TRAVEL)); if (flip && !top && f.still) top = t;
  }
  const v = z.slice(1).map((q, i) => (q - z[i]) * hz), a = v.slice(1).map((q, i) => (q - v[i]) * hz), mid = v.slice(Math.round((2 + secs / men * 0.15) * hz), Math.round((2 + secs / men * 0.4) * hz)).map(Math.abs);
  return { z, log, calls, flip, top, vmax: Math.max(...v.map(Math.abs)), amax: Math.max(...a.map(Math.abs)), ripple: (Math.max(...mid) - Math.min(...mid)) / (mid.reduce((x, y) => x + y, 0) / mid.length), low: Math.min(...z), end: z[z.length - 1], still: f.still };
}
for (const [men, hz] of [[1, 64], [2, 64], [3, 64], [3, 128], [1, 30]]) {
  const r = climb(15, men, hz); console.log('     ' + men + ' men, ' + hz + ' ticks: ' + JSON.stringify({ flip: +r.flip.toFixed(1), restsAfter: +(r.top - r.flip).toFixed(1), vmax: Math.round(r.vmax), amax: Math.round(r.amax), ripple: +r.ripple.toFixed(2), low: +r.low.toFixed(1), calls: r.calls }));
  ok(r.log.map((x) => x.join()).join(' ') === 'Skin,1 Skin,2', 'one change of colours, no other input'); ok(r.low <= CL.FOOT + 1, 'down to the foot before the new colours'); ok(Math.abs(r.end - CL.TRAVEL) < 0.1 && r.still, 'at the top, at rest');
  ok(r.vmax <= CL.MAX * 1.01, 'never faster than MAX'); ok(r.top - r.flip < 5, 'up within 5 s of the flip');
}
// 2 -------- whole runs
const W = path.join(tmp, 'world'); fs.mkdirSync(W); for (const f of ['layout.json', 'hud.json', 'mounts.json', 'perimeter.json', 'apache.json']) fs.copyFileSync(path.join(root, 'out', f), path.join(W, f));
const E = JSON.parse(fs.readFileSync(path.join(root, 'out/entities.json'), 'utf8')), OLD = path.join(tmp, 'old'); fs.cpSync(W, OLD, { recursive: true });
const cloth = (e) => /^mv_flagcloth_/.test(e.name || ''), pole = (e) => /^mv_flagpole_/.test(e.name || ''), M = 'models/mv/flag_pole/flag_pole';
const bare = E.filter((e) => !cloth(e)), all = bare.map((e) => (pole(e) ? { ...e, model: M + '_mast.vmdl' } : e)).concat(bare.filter(pole).map((e) => ({ ...e, name: e.name.replace('pole', 'cloth'), model: M + '_cloth.vmdl', origin: [e.origin[0], e.origin[1], e.origin[2] + CL.TOP - CL.TRAVEL] })));
fs.writeFileSync(path.join(OLD, 'entities.json'), JSON.stringify(bare.map((e) => (pole(e) ? { ...e, model: M + '.vmdl' } : e)))); fs.writeFileSync(path.join(W, 'entities.json'), JSON.stringify(all));
for (const [name, a] of [['map with the cloths, 32 players', ['32', '300', 'want=cloth', 'world=' + W]], ['64 players, 44 human', ['64', '240', 'humans=44', 'want=cloth', 'world=' + W]], ['rounds start anew', ['32', '450', 'scenario=restart', 'want=cloth', 'world=' + W]],
  ['script reloaded', ['32', '300', 'scenario=reload', 'want=cloth', 'world=' + W]], ['the same map, CLOTH.ON false', ['32', '300', 'want=poses', 'cfg.CONQUEST.CLOTH.ON=false', 'world=' + W]], ['map without the cloths', ['32', '300', 'want=poses', 'world=' + OLD]],
  ['one man at the pole, real capture time', ['12', '240', 'scenario=pt1', 'humans=4', 'want=cloth', 'world=' + W]]]) {
  const r = spawnSync(process.execPath, [path.join(here, 'mock.mjs'), ...a, 'script=' + S, 'hook=' + path.join(here, 'flagcloth_hook.mjs'), 'tag=_flag' + process.pid], { encoding: 'utf8', maxBuffer: 1e8 }), o = r.stdout + r.stderr, i = o.indexOf('FAIL (');
  ok(!r.status, name + '  ' + ((/flag cloth \(.*/.exec(o) || ['(no line)'])[0]) + (r.status ? '\n' + (i >= 0 ? o.slice(i) : o.slice(-900)).slice(0, 900) : ''));
}
fs.rmSync(tmp, { recursive: true, force: true }); console.log(bad ? bad + ' FAILED' : 'all pass'); process.exitCode = bad ? 1 : 0;
