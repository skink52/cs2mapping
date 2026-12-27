// hudstuck.mjs: no panel of a watched player stays on a screen (src/15_hudguard.js), against the client written after client.dll in test/hudstuck_hook.mjs. AI-generated (Claude) for skink52.
// Also the answers in chat to !class and !air (test/chatans_hook.mjs).
//   node test/hudstuck.mjs [old=<built script before mv-2.7>: all but observable=0 must fail]
import { spawn } from 'node:child_process'; import path from 'node:path'; import { fileURLToPath } from 'node:url'; import fs from 'node:fs'; import os from 'node:os'; import { build } from '../tools/build_script.mjs';
const here = path.dirname(fileURLToPath(import.meta.url)), opt = Object.fromEntries(process.argv.slice(2).map((a) => { const i = a.indexOf('='); return [a.slice(0, i), a.slice(i + 1)]; }));
const S = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'mvhud')), 'new.js'); build(S);
const O8 = ' hudcopies=8 cfg.HUD_COPIES=8', J = '0 60 humans=0 case=join' + O8, L = [J, J + ' none=0', '4 120 humans=3 hook=test/chatans_hook.mjs', '4 120 humans=3 plugin=1 hook=test/chatans_hook.mjs', '32 300 humans=20 scenario=churn' + O8, '32 300 humans=20 scenario=churn none=0' + O8, '64 300 humans=48' + O8, '32 450 scenario=restart humans=20' + O8, '32 300 scenario=churn humans=20 observable=0', '32 300 scenario=churn humans=20 observable=0 cfg.HUD_COPIES=12', '32 450 scenario=restart humans=20 hudremake=1' + O8];
let i = 0, bad = 0;
await Promise.all([0, 1].map(async () => { while (i < L.length) { const k = i++, line = L[k]; await new Promise((res) => {
  const ch = spawn(process.execPath, [path.join(here, 'mock.mjs'), ...line.split(' '), ...(line.includes('hook=') ? [] : ['hook=test/hudstuck_hook.mjs']), 'script=' + path.resolve(opt.old || S), 'tag=_hud' + process.pid + '_' + k]); let o = ''; ch.stdout.on('data', (d) => { o += d; }); ch.stderr.on('data', (d) => { o += d; });
  ch.on('close', (c) => { const f = o.indexOf('FAIL ('), l = f < 0 ? [] : o.slice(f).split('\n').slice(1).filter((x) => /^ +- /.test(x) && !/tickets never moved/.test(x)), no = c && (f < 0 || l.length); if (no) bad++;      // (two men in a minute: no ticket falls)
    console.log((no ? 'FAIL ' : 'pass ') + line + '\n     ' + ((/(HUD on the clients|chat answers): .*/.exec(o) || [''])[0]).slice(0, 330) + (no ? '\n' + (f < 0 ? o.slice(-700) : l.slice(0, 3).map((x) => x.slice(0, 300)).join('\n')) : '')); res(); }); }); } }));
console.log(bad ? bad + ' of ' + L.length + ' runs failed' : 'all ' + L.length + ' runs pass'); process.exitCode = bad ? 1 : 0;
