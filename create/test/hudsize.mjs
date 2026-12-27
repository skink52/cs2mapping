// hudsize.mjs: how full does a script make its custom_hud_layout? CS2 packs one layout entity with all its players into 98,304 bytes, past that the server crashes. AI-generated (Claude) for skink52.
//   node create/test/hudsize.mjs <script.js> [option=value ...] -- <mock command, {script} stands for the script to run>
// It runs any mock engine unchanged (a few lines are put in front of the script, as create/test/hudstuck.mjs does) and counts itself, not with the script's own numbers:
//   ever   every panel id and class name once (letters + 2), 4.1 bytes for each (player, panel, class) that was ever set, also off again, and 6 + its letters for each text. THIS is what CS2 packs (measured on a
//          Windows server, 27 Dec 2026: 23,200 entries hold, 24,000 crash, whether they are on or off again: 3.93 to 4.06 bytes each; an emptied text costs next to nothing). create/hudpack.js counts 5, on the safe side
//   now    what is on: 4 bytes a class, 2 + its letters a text. The budgets of older scripts count so; it does not see the danger
//   all    "ever" of all layout entities that exist at one time, together (the most in the run): 480 KB was fine for somebody who joins, at 960 KB his screen stayed empty, at 1,920 KB he was thrown out
// options: env=NAME      the environment variable the mock reads the script's path from (otherwise {script} in the command)
//          humans        nobody is a bot (IsBot is false for all)
//          names=31      every player's name filled up to so many letters
//          letters=cyr   filled with Cyrillic letters (2 bytes each), cjk: Chinese (3 bytes): CS2 packs bytes
//          press=2048    everybody holds these buttons (2048 = Tab, the scoreboard)
//          watch         who has no living pawn watches a living player (the script is told so: create/hudguard.js then sends more)
//          copies=16     the map has so many copies of the layout (<name>2 ...)
//          limit=12500   exit 1 when the fullest layout is above this in "ever" (count=now: in "now")
//          replace=A=>B  changes the script's text first (several: join with ;;)
//          refused=EXPR  a number the script can tell about itself at the end (hudPack.held): what it did not send for want of room; more than 0 is a failure
//          parts         what the bytes of the fullest layout are, by panel
//          rows=600      also how it grows: a line every so many seconds of the game
//          cap=60000     exit 1 when the fullest layout is above this in "ever", whatever count= says
//          all=400000    exit 1 when all layouts together are above this in "ever"
//          show          prints the mock's own output too
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawnSync } from 'node:child_process';

function inside(OPT) {
  const lay = new Map(), done = new Set(), extra = new Map(); let tick = 0, proto = null;
  const peak = { ever: 0, everAt: 0, now: 0, nowAt: 0, who: '', parts: {}, calls: 0 };
  const bytes = (s) => { let n = 0; for (const ch of String(s)) { const c = ch.codePointAt(0); n += c < 0x80 ? 1 : c < 0x800 ? 2 : c < 0x10000 ? 3 : 4; } return n; };
  const L = (e) => { let l = lay.get(e); if (!l) lay.set(e, l = { name: e.GetEntityName ? e.GetEntityName() : 'layout', ids: new Set(), names: new Set(), cls: new Set(), on: new Set(), txt: new Map(), ever: 0, now: 0 }); return l; };
  const id = (l, p) => { if (!l.ids.has(p)) { l.ids.add(p); l.ever += p.length + 2; l.now += p.length + 2; } };
  const look = (l) => { l.ever = Math.round(l.ever * 10) / 10; const t = tick / 64; if (l.ever > peak.ever) { peak.ever = l.ever; peak.everAt = t; peak.who = l.name; peak.lay = l; } if (l.now > peak.now) { peak.now = l.now; peak.nowAt = t; } };
  function cls(l, who, p, k, on) { peak.calls++; id(l, p); if (!l.names.has(k)) { l.names.add(k); l.ever += k.length + 2; l.now += k.length + 2; } const q = who + '|' + p + '|' + k; if (!l.cls.has(q)) { l.cls.add(q); l.ever += 4.1; } if (on && !l.on.has(q)) { l.on.add(q); l.now += 4; } else if (!on && l.on.delete(q)) l.now -= 4; look(l); }
  function txt(l, who, p, v, t) { peak.calls++; id(l, p); const q = who + '|' + p + '|' + v, n = bytes(t || ''), had = l.txt.get(q); l.ever += had === undefined ? 6 + n : n - had; l.now += had === undefined ? 2 + n : n - had; l.txt.set(q, n); look(l); }
  function layout(e) {
    const P = Object.getPrototypeOf(e); proto = P; if (done.has(P)) return; done.add(P);
    const wrap = (f, g) => { const o = P[f]; P[f] = function (...a) { const r = o ? o.apply(this, a) : undefined; g(L(this), ...a); return r; }; };
    wrap('SetHasClassForPlayer', (l, s, p, k, on) => cls(l, s, p, k, on === true)); wrap('SetHasClass', (l, p, k, on) => cls(l, 'all', p, k, on === true));
    wrap('SetDialogVariableStringForPlayer', (l, s, p, v, t) => txt(l, s, p, v, t)); wrap('SetDialogVariableString', (l, p, v, t) => txt(l, 'all', p, v, t));
    wrap('ResetForPlayer', (l, s) => { for (const q of [...l.on]) if (q.startsWith(s + '|')) { l.on.delete(q); l.now -= 4; } for (const [q, n] of l.txt) if (n && q.startsWith(s + '|')) { l.txt.set(q, 0); l.ever -= n; l.now -= n; } });
  }
  let base = '';
  const find = (o, names) => { for (const f of names) if (o && f in o && typeof o[f] === 'function') {
    const g = o[f]; o[f] = function (...a) { let r = g.apply(this, a); const list = Array.isArray(r) ? r : [r]; for (const e of list) if (e && typeof e.SetHasClassForPlayer === 'function') { layout(e); if (!base) base = a[0]; }
      const m = base && /Name/.test(f) && typeof a[0] === 'string' && a[0].startsWith(base) && /^\d+$/.test(a[0].slice(base.length)) ? +a[0].slice(base.length) : 0;
      if (m >= 2 && m <= OPT.copies && proto && !list.some(Boolean)) { let e = extra.get(a[0]); if (!e) { e = Object.create(proto); for (const x of list) if (x) Object.assign(e, x); Object.assign(e, { name: a[0], valid: true, _n: a[0], _ok: true, by: new Map(), n: 0 }); e.IsValid = () => true; e.GetEntityName = () => a[0]; extra.set(a[0], e); } r = Array.isArray(r) ? [e] : e; }
      return r; }; } };
  // @ts-ignore
  find(Instance, ['FindEntityByName', 'FindEntitiesByName', 'FindEntitiesByClass']); if (typeof Entities !== 'undefined') find(Entities, ['FindByName', 'FindByClass']);
  const seen = new Set();
  function player(c) {
    const P = Object.getPrototypeOf(c); if (!seen.has(P)) { seen.add(P);
      if (OPT.humans) P.IsBot = () => false;
      if (OPT.watch) P.GetObserverPawn = function () { const p = this.GetPlayerPawn(); if (p && p.IsValid() && p.IsAlive()) return undefined; const l = G.call(Instance).filter((x) => { if (!x || x === this || x.IsConnected && !x.IsConnected()) return false; const q = x.GetPlayerPawn(); return q && q.IsValid() && q.IsAlive(); });
        const t = l.length ? l[(this.GetPlayerSlot() * 7 + Math.floor(tick / 512)) % l.length] : undefined; return t ? { IsValid: () => true, GetObserverMode: () => 2, GetObserverTarget: () => ({ IsValid: () => true, GetPlayerController: () => t }) } : undefined; };
      if (OPT.names) { const o = P.GetPlayerName; P.GetPlayerName = function () { const n = String(o.call(this)); return (n + (OPT.letters === 'cyr' ? ' ЖдиМеняПожалуйстаИгрокСервераЖдиМеня' : OPT.letters === 'cjk' ? ' 漢字名前服務器最長的玩家名稱漢字名前服務器最長的玩家名稱漢字名前' : ' the Longest Name on this Server')).slice(0, Math.max(n.length, OPT.names)); }; } }
    if (OPT.press) { const w = c.GetPlayerPawn(), Q = w && Object.getPrototypeOf(w); if (Q && !seen.has(Q)) { seen.add(Q); const o = Q.IsInputPressed; Q.IsInputPressed = function (b) { return !!(b & OPT.press) || o.call(this, b); }; } }
  }
  // (a mock may lack a name its script does not use, and throw when it is read)
  const G = 'GetAllPlayerControllers' in Instance ? Instance.GetAllPlayerControllers : () => []; if ('GetAllPlayerControllers' in Instance) Instance.GetAllPlayerControllers = function () { const r = G.call(this); for (const c of r) if (c) player(c); return r; };
  const G1 = Instance.GetPlayerController; Instance.GetPlayerController = function (s) { const c = G1.call(this, s); if (c) player(c); return c; };
  const row = () => { const L = [...lay.values()], sum = (k) => Math.round(L.reduce((a, l) => a + l[k], 0)); return [Math.round(tick / 64), Math.max(0, ...L.map((l) => l.ever)), Math.max(0, ...L.map((l) => l.now)), sum('ever'), sum('now')]; }; peak.rows = [];
  // a new round makes the layouts anew: what a joining player gets is only what is there at that moment
  const there = () => { let n = 0; for (const [e, l] of lay) if (e.valid !== undefined ? e.valid : !e.IsValid || e.IsValid()) n += l.ever; if (n > allMax) allMax = n; }; let allMax = 0;
  const st = Instance.SetThink; Instance.SetThink = function (f) { return st.call(this, () => { if (!(tick & 255)) there(); if (OPT.rows && tick && tick % (OPT.rows * 64) === 0) peak.rows.push(row()); if (!(tick++ & 31)) for (const c of G.call(Instance)) if (c) player(c); return f(); }); };
  const proc = Instance.GetGameTime.constructor('return globalThis.process')();
  proc.on('exit', () => { const l = peak.lay; if (l) { const by = {}, add = (p, n) => { p = p.replace(/\d+$/, '#'); by[p] = (by[p] || 0) + n; }; for (const q of l.cls) add(q.split('|')[1], 4.1); for (const [q, n] of l.txt) add(q.split('|')[1], 6 + n); let t = 0; for (const x of [...l.ids, ...l.names]) t += x.length + 2; by['ids and names'] = t; peak.parts = by; }
    there(); peak.all = Math.round(allMax); if (OPT.rows) peak.rows.push(row()); delete peak.lay; proc.stdout.write('\nHUDSIZE ' + JSON.stringify({ ...peak, layouts: lay.size, refused: globalThis.__hudRefused ? globalThis.__hudRefused() : undefined, ticks: tick, end: [...lay.values()].map((x) => x.ever).sort((a, b) => b - a).slice(0, 3) }) + '\n'); });
}

const A = process.argv.slice(2), cut = A.indexOf('--'); if (cut < 1) { console.log('usage: node hudsize.mjs <script.js> [option=value ...] -- <mock command>'); process.exit(2); }
const file = path.resolve(A[0]), O = {}, cmd = A.slice(cut + 1); for (const a of A.slice(1, cut)) { const i = a.indexOf('='); if (i < 0) O[a] = '1'; else O[a.slice(0, i)] = a.slice(i + 1); }
let src = fs.readFileSync(file, 'utf8'); for (const r of (O.replace || '').split(';;').filter(Boolean)) { const [a, b] = r.split('=>'); if (!src.includes(a)) { console.log('FAIL replace: the script has no "' + a + '"'); process.exit(1); } src = src.replace(a, b); }
const im = /^import [^;]*from "cs_script\/point_script";?[^\n]*\n/m.exec(src); if (!im) { console.log('FAIL no import line of cs_script/point_script in ' + file); process.exit(1); }
const at = im.index + im[0].length; src = src.slice(0, at) + ';(' + inside.toString() + ')(' + JSON.stringify({ humans: !!O.humans, watch: !!O.watch, names: +(O.names || 0), letters: O.letters || '', press: +(O.press || 0), copies: +(O.copies || 1), rows: +(O.rows || 0) }) + ');\n' + src.slice(at);
if (O.refused) src += '\n;globalThis.__hudRefused = () => (' + O.refused + ');\n';
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'hudsize')), tmp = path.join(dir, path.basename(file)); fs.writeFileSync(tmp, src);
const r = spawnSync(cmd[0] === 'node' ? process.execPath : cmd[0], cmd.slice(1).map((a) => a.replace('{script}', tmp)), { encoding: 'utf8', maxBuffer: 1 << 28, env: { ...process.env, ...(O.env ? { [O.env]: tmp } : {}) } });
fs.rmSync(dir, { recursive: true, force: true }); const out = (r.stdout || '') + (r.stderr || ''); if (O.show) console.log(out);
const j = /HUDSIZE (\{.*\})/.exec(out); if (!j) { console.log('FAIL the mock gave no result:\n' + out.slice(-1500)); process.exit(1); }
const n = JSON.parse(j[1]), LIM = +(O.limit || 0), bad = !n.ever || LIM && (O.count === 'now' ? n.now : n.ever) > LIM || O.refused && n.refused !== 0 || O.all && n.all > +O.all || O.cap && n.ever > +O.cap, own = (out.match(/^.*(error in|THROW|TypeError|PROBLEMS|ERRORS).*$/gm) || []).slice(0, 4);
console.log((bad ? 'FAIL: ' : LIM ? 'pass: ' : '') + 'fullest layout ' + Math.round(n.ever) + ' bytes ever (at ' + n.everAt.toFixed(0) + ' s, ' + n.who + '), ' + n.now + ' now-count; ' + n.layouts + ' layouts, all together ' + n.all + '; ' + (n.calls / Math.max(1, n.ticks)).toFixed(1) + ' HUD calls a tick' + (O.refused ? '; refused: ' + n.refused : '') + (own.length ? '\n  the mock says: ' + own.join('\n    ') : ''));
if (O.rows) console.log('  second: fullest ever / now, all ever / now\n' + n.rows.map((x) => '  ' + x[0] + ': ' + Math.round(x[1]) + ' / ' + x[2] + ', ' + Math.round(x[3]) + ' / ' + x[4]).join('\n'));
if (O.parts) console.log('  ' + Object.entries(n.parts).sort((a, b) => b[1] - a[1]).slice(0, 14).map(([k, v]) => k + ' ' + Math.round(v)).join(', '));
process.exit(bad ? 1 : 0);
