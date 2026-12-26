// hudclient.mjs: what does ONE client draw? CS2 draws every copy of a custom_hud_layout for every client, each with the client's own values, else everybody's, else the layout file's own. A test that
// merges the copies can't see a panel that stands on all of them: TTT 1.2.0 would have shown 16 scoreboards on top of each other (27 Dec 2026). AI-generated (Claude) for skink52. Simulated.
//   node create/test/hudclient.mjs <script.js> xml=<layout> css=<styles> [option=value ...] -- <mock command, {script} stands for the script to run>
// It reads the layout and the styles, plays the clients in front of any mock engine, and works out from the css (visibility, opacity, classes, ids, descendants) which panels are painted.
//   Fails when a client sees something of a copy that is not his, of two copies at once, or when the script puts a value of his on two copies.
// options: env=NAME    the environment variable the mock reads the script's path from
//          every=2     s between two looks       humans   nobody is a bot       copies=N   the map has so many copies (<name>2 ...), for a mock that has only one
//          engine=A,B  classes CS2 itself puts above the layout; looked at with none and with each (default HUD_SCOREBOARD_VISIBLE: Tab is held)
//          show=5      prints what the player in slot 5 sees at the end       ignore=<regex>   painted panels (by id) that are meant to stand on every copy
// hud64.mjs uses inject() for every map whose test/hud64.json names xml and css. The css here is a small part of Panorama's: no :hover, no positions, no animation; opacity under 0.05 counts as unseen.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';

export function parseXml(s) {
  s = s.replace(/<!--[^]*?-->/g, ''); const root = { t: 'root', id: '', c: [], kids: [], text: '' }, st = [root];
  for (const m of s.matchAll(/<(\/?)([\w]+)((?:\s+[\w:.-]+\s*=\s*"[^"]*")*)\s*(\/?)>/g)) {
    if (m[1]) { st.pop(); continue; } const at = {}; for (const a of m[3].matchAll(/([\w:.-]+)\s*=\s*"([^"]*)"/g)) at[a[1]] = a[2];
    const n = { t: m[2], id: at.id || '', c: (at.class || '').split(/\s+/).filter(Boolean), kids: [], text: at.text || '', src: at.src || '' }; st[st.length - 1].kids.push(n); if (!m[4]) st.push(n); }
  const strip = (n) => { n.kids = n.kids.filter((k) => !['styles', 'scripts', 'include', 'snippets'].includes(k.t)); n.kids.forEach(strip); }; strip(root); return root;
}
export function parseCss(s) {
  s = s.replace(/\/\*[^]*?\*\//g, '').replace(/url\([^)]*\)/g, 'url(x)').replace(/"[^"]*"/g, '""'); s = s.replace(/@(keyframes|define)[^{;]*(\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}|;)/g, ''); const rules = []; let order = 0;
  for (const m of s.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const p = {}; for (const d of m[2].split(';')) { const i = d.indexOf(':'); if (i > 0) p[d.slice(0, i).trim()] = d.slice(i + 1).trim(); }
    const o = {}; if (p.visibility) o.v = p.visibility === 'visible' ? 1 : 0; if (p.opacity !== undefined) o.o = parseFloat(p.opacity);
    if (Object.keys(p).some((k) => /^(background|border(?!-radius)|box-shadow)/.test(k) && !/^(none|0px)/.test(p[k]) && !/#[0-9a-f]{6}00\b/i.test(p[k]) && !/^background-(size|position|repeat)$/.test(k))) o.b = 1;
    if (p['animation-name']) o.a = /^none\b/.test(p['animation-name']) ? 0 : 1; else if (p.animation) o.a = /^none\b/.test(p.animation) ? 0 : 1;
    order++; if (!Object.keys(o).length) continue;
    for (const sel of m[1].split(',')) { if (/:/.test(sel)) continue; const parts = sel.trim().replace(/\s*>\s*/g, ' > ').split(/\s+/), q = []; let child = false, w = 0;
      for (const x of parts) { if (x === '>') { child = true; continue; } const c = { child, t: (/^[A-Za-z]\w*/.exec(x) || [''])[0], id: (/#([\w-]+)/.exec(x) || ['', ''])[1], c: [...x.matchAll(/\.([\w-]+)/g)].map((y) => y[1]) }; child = false; w += (c.id ? 10000 : 0) + c.c.length * 100 + (c.t ? 1 : 0); q.push(c); }
      if (q.length) rules.push({ q, o, w: w * 100000 + order }); } }
  return rules.sort((a, b) => a.w - b.w);
}

/** what the copies cost a client whatever is on them: a copy that serves another player has none of its classes here. Panels, how many of them it still lays out (visibility, not opacity: an unseen
 *  panel with opacity 0 is laid out like any other) and how many of its panels run an animation all the same. @param {string} xml @param {string} css (texts) */
export function idle(xml, css) {
  const tree = parseXml(xml), rules = parseCss(css), n = { panels: 0, laid: 0, moving: 0, which: [] };
  const hit = (x, h) => (!h.t || h.t === x.t) && (!h.id || h.id === x.id) && h.c.every((c) => x.c.includes(c));
  const match = (r, x) => { let i = r.q.length - 1, y = x; if (!hit(y, r.q[i])) return false; while (i > 0) { const c = r.q[i].child; i--; y = y.up; if (c) { if (!y || !hit(y, r.q[i])) return false; } else { while (y && !hit(y, r.q[i])) y = y.up; if (!y) return false; } } return true; };
  (function walk(x, up, on) { x.up = up; const o = { v: 1, a: 0 }; for (const r of rules) if (match(r, x)) Object.assign(o, r.o);
    if (up) { n.panels++; if (o.v && on) n.laid++; if (o.a) { n.moving++; if (n.which.length < 6) n.which.push(x.id || x.c.join('.')); } } for (const k of x.kids) walk(k, x, on && !!o.v); })(tree, null, true);
  return n;
}

function inside(OPT) {
  // runs in the script's own scope, straight after its import line (Instance and Entities are the mock's); also looks at copies another wrapper (hudsize.mjs) made up
  const NOT = -1, lays = new Map(), clients = new Map(), done = new Set(); let tick = 0; const n = { looks: 0, foreign: 0, two: 0, empty: 0, own: 0, sample: [], most: 0 };
  const L = (e) => { let l = lays.get(e); if (!l) lays.set(e, l = { name: e.GetEntityName ? e.GetEntityName() : 'layout', all: new Map(), by: new Map(), tall: new Map(), tby: new Map(), rest: '', restKey: null }); return l; };
  const sub = (m, s) => { let q = m.get(s); if (!q) m.set(s, q = new Map()); return q; }, val = (on) => (on === undefined ? NOT : on ? 1 : 0);
  function layout(e) { const P = Object.getPrototypeOf(e); if (done.has(P)) return; done.add(P);
    const wrap = (f, g) => { const o = P[f]; P[f] = function (...a) { const r = o ? o.apply(this, a) : undefined; g(L(this), ...a); return r; }; };
    wrap('SetHasClassForPlayer', (l, s, p, k, on) => sub(l.by, s).set(p + '#' + k, val(on))); wrap('SetHasClass', (l, p, k, on) => { l.all.set(p + '#' + k, val(on)); l.restKey = null; });
    wrap('SetDialogVariableStringForPlayer', (l, s, p, v, t) => sub(l.tby, s).set(p + '$' + v, t === undefined ? NOT : t)); wrap('SetDialogVariableString', (l, p, v, t) => { l.tall.set(p + '$' + v, t || ''); l.restKey = null; });
    wrap('ResetForPlayer', (l, s) => { l.by.delete(s); l.tby.delete(s); }); wrap('Reset', (l) => { l.by.clear(); l.tby.clear(); l.all.clear(); l.tall.clear(); l.restKey = null; }); }
  const find = (o, names) => { for (const f of names) if (o && f in o && typeof o[f] === 'function') { const g = o[f]; o[f] = function (...a) { const r = g.apply(this, a); for (const e of Array.isArray(r) ? r : [r]) if (e && typeof e.SetHasClassForPlayer === 'function') { layout(e); L(e); } return r; }; } };
  // @ts-ignore
  find(Instance, ['FindEntityByName', 'FindEntitiesByName', 'FindEntitiesByClass']); if (typeof Entities !== 'undefined') find(Entities, ['FindByName', 'FindByClass']);
  const byId = new Map(); (function walk(x, up) { x.up = up; if (x.id) byId.set(x.id, x); for (const k of x.kids) walk(k, x); })(OPT.tree, null);
  const RULES = OPT.rules, heads = new Map(); for (const r of RULES) { const h = r.q[r.q.length - 1], k = h.id ? '#' + h.id : h.c.length ? '.' + h.c[0] : h.t || '*'; let a = heads.get(k); if (!a) heads.set(k, a = []); a.push(r); }
  // the panels painted on layout l for this player (undefined: somebody who has no value of his own on it), under the engine's class `eng`
  function painted(l, slot, eng) {
    const mine = slot === undefined ? undefined : l.by.get(slot), tm = slot === undefined ? undefined : l.tby.get(slot), add = new Map();
    const put = (key, v) => { const i = key.indexOf('#'), id = key.slice(0, i); let c = add.get(id); if (!c) add.set(id, c = new Map()); c.set(key.slice(i + 1), v); };
    for (const [k, v] of l.all) if (v !== NOT) put(k, v); if (mine) for (const [k, v] of mine) if (v !== NOT) put(k, v);
    const text = (x) => !!x.text && (!/\{s:/.test(x.text) || [...x.text.matchAll(/\{s:([\w-]+)\}/g)].some((m) => { const k = x.id + '$' + m[1], v = tm && tm.has(k) && tm.get(k) !== NOT ? tm.get(k) : l.tall.get(k); return !!v; }) || !!x.text.replace(/\{s:[\w-]+\}/g, '').trim());
    const has = (x, c) => (x.cs.has(c)), hit = (x, h) => (!h.t || h.t === x.t) && (!h.id || h.id === x.id) && h.c.every((c) => has(x, c)), out = [];
    const match = (r, x) => { let i = r.q.length - 1, y = x; if (!hit(y, r.q[i])) return false; while (i > 0) { const c = r.q[i].child; i--; y = y.up; if (c) { if (!y || !hit(y, r.q[i])) return false; } else { while (y && !hit(y, r.q[i])) y = y.up; if (!y) return false; } } return true; };
    (function walk(x, op) {
      x.cs = new Set(x.c); if (!x.up && eng) x.cs.add(eng); const a = add.get(x.id); if (x.id && a) for (const [c, v] of a) if (v) x.cs.add(c); else x.cs.delete(c);
      const o = { v: 1, o: 1, b: 0 }, L1 = []; for (const k of ['*', x.t, '#' + x.id, ...[...x.cs].map((c) => '.' + c)]) { const h = heads.get(k); if (h) for (const r of h) if (match(r, x)) L1.push(r); }
      for (const r of L1.sort((p, q) => p.w - q.w)) Object.assign(o, r.o); if (!o.v || op * o.o < 0.05) return; op *= o.o;
      if ((o.b || x.t === 'Image' || (x.t === 'Label' && text(x))) && !(OPT.ignore && new RegExp(OPT.ignore).test(x.id))) out.push(x.id || x.t + '.' + x.c.join('.'));
      for (const k of x.kids) walk(k, op); })(OPT.tree, 1); return out;
  }
  const seenRest = new Map(), rest = (l) => { if (l.restKey === null) { const k = [...l.all].filter((x) => x[1] !== NOT).sort().join() + '|' + [...l.tall].map((x) => x[0] + (x[1] ? 1 : 0)).sort().join(); let v = seenRest.get(k); if (!v) seenRest.set(k, v = OPT.engine.map((e) => painted(l, undefined, e))); l.rest = v; l.restKey = 1; } return l.rest; };      // (copies with the same values look the same)
  function look(only) {
    const all = [...lays.entries()].filter(([e]) => !e.IsValid || e.IsValid()).map((x) => x[1]); if (!all.length) return '';
    let txt = '';
    for (const c of everybody()) {
      if (!c || !c.IsValid() || (c.IsConnected && !c.IsConnected()) || (!OPT.humans && c.IsBot())) continue; const s = c.GetPlayerSlot(); if (only !== undefined && s !== only) continue;
      const own = all.filter((l) => { const m = l.by.get(s), t = l.tby.get(s); return (m && [...m.values()].some((v) => v === 1)) || (t && [...t.values()].some((v) => v !== NOT && v !== '')); });
      // a full look at a few players each time; at the others only the copies that are not theirs (these look the same for everybody)
      const full = only !== undefined || (s + Math.round(tick / OPT.every)) % 16 === 0; n.looks++;
      OPT.engine.forEach((eng, i) => {
        const seen = []; for (const l of all) { const p = own.includes(l) ? (full ? painted(l, s, eng) : null) : rest(l)[i]; if (p && p.length) seen.push([l, p]); }
        const foreign = seen.filter(([l]) => !own.includes(l)); n.most = Math.max(n.most, seen.length);
        const say = (what, x) => { if (n.sample.length < 5) n.sample.push(`slot ${s} at ${(tick / 64).toFixed(0)} s${eng ? ', ' + eng : ''}: ${what} (${x.slice(0, 3).map(([l, p]) => l.name + ': ' + p.slice(0, 5).join(' ')).join('; ')})`); };
        // with one layout in the map everybody's values on it are his too
        if (foreign.length && all.length > 1) { n.foreign++; say('sees ' + foreign.length + ' of ' + all.length + ' copies that are not his', foreign); }
        if (own.length > 1 && !i) { n.two++; say('has values on two copies', own.map((l) => [l, ['-']])); }
        if (full && own.length && seen.some(([l]) => own.includes(l))) n.own++;
        if (only !== undefined) txt += `${eng || 'plain'}: ` + seen.map(([l, p]) => l.name + (own.includes(l) ? ' (his): ' : ' (NOT his): ') + p.slice(0, 40).join(' ') + (p.length > 40 ? ' ... ' + p.length : '')).join('\n   ') + '\n'; });
    }
    return txt;
  }
  // (some mocks throw at a name the script does not use: ask with `in`)
  function everybody() { if ('GetAllPlayerControllers' in Instance) return Instance.GetAllPlayerControllers(); const o = []; for (let s = 0; s < 64; s++) { const c = Instance.GetPlayerController(s); if (c) o.push(c); } return o; }
  if (OPT.humans && 'GetAllPlayerControllers' in Instance) { const seenP = new Set(), G = Instance.GetAllPlayerControllers; Instance.GetAllPlayerControllers = function () { const r = G.call(this); for (const c of r) if (c) { const P = Object.getPrototypeOf(c); if (!seenP.has(P)) { seenP.add(P); P.IsBot = () => false; } } return r; }; }
  const st = Instance.SetThink; Instance.SetThink = function (f) { return st.call(this, () => { const r = f(); if (++tick % OPT.every === 0) look(); return r; }); };
  const proc = Instance.GetGameTime.constructor('return globalThis.process')();
  proc.on('exit', () => { const t = OPT.show === undefined ? '' : look(OPT.show); proc.stdout.write('\nHUDCLIENT ' + JSON.stringify({ ...n, copies: lays.size, text: t }) + '\n'); });
}

/** the script's text with the clients in front @param {string} src @param {any} o xml, css (files), every, humans, engine, show, ignore */
export function inject(src, o) {
  const im = /^import [^;]*from "cs_script\/point_script";?[^\n]*\n/m.exec(src); if (!im) throw new Error('no import line of cs_script/point_script'); const at = im.index + im[0].length;
  const opt = { tree: parseXml(fs.readFileSync(o.xml, 'utf8')), rules: parseCss([].concat(o.css).map((f) => fs.readFileSync(f, 'utf8')).join('\n')), every: Math.round(+(o.every || 2) * 64), humans: !!o.humans, engine: ['', ...(o.engine === undefined ? 'HUD_SCOREBOARD_VISIBLE' : o.engine).split(',').filter(Boolean)], show: o.show === undefined ? undefined : +o.show, ignore: o.ignore };
  return src.slice(0, at) + ';(' + inside.toString() + ')(' + JSON.stringify(opt) + ');\n' + src.slice(at);
}
/** the verdict from a run's output: [ok, text] */
export function verdict(out) {
  const j = /HUDCLIENT (\{.*\})/.exec(out); if (!j) return [false, 'FAIL: the clients gave no result']; const n = JSON.parse(j[1]), bad = n.foreign || n.two || !n.own;
  return [!bad, (bad ? 'FAIL: ' : 'pass: ') + `${n.looks} looks at a client's screen with ${n.copies} copies: ${n.foreign} saw a copy that is not theirs, ${n.two} had values on two, ${n.own} saw their own; at most ${n.most} copies drawn at once` + (n.sample.length && bad ? '\n  ' + n.sample.join('\n  ') : '') + (n.text ? '\n' + n.text : '')];
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const A = process.argv.slice(2), cut = A.indexOf('--'); if (cut < 1) { console.log('usage: node hudclient.mjs <script.js> xml=<file> css=<file> [option=value ...] -- <mock command>'); process.exit(2); }
  const O = {}; for (const a of A.slice(1, cut)) { const i = a.indexOf('='); if (i < 0) O[a] = '1'; else O[a.slice(0, i)] = a.slice(i + 1); }
  const cmd = A.slice(cut + 1), dir = fs.mkdtempSync(path.join(os.tmpdir(), 'hudclient')), tmp = path.join(dir, path.basename(A[0])); fs.writeFileSync(tmp, inject(fs.readFileSync(A[0], 'utf8'), { ...O, css: O.css.split(',') }));
  const r = spawnSync(cmd[0] === 'node' ? process.execPath : cmd[0], cmd.slice(1).map((a) => a.replace('{script}', tmp)), { encoding: 'utf8', maxBuffer: 1 << 28, env: { ...process.env, ...(O.env ? { [O.env]: tmp } : {}) } }); fs.rmSync(dir, { recursive: true, force: true });
  const out = (r.stdout || '') + (r.stderr || ''), [ok, t] = verdict(out); console.log(t + (ok || /HUDCLIENT/.test(out) ? '' : '\n' + out.slice(-1500))); process.exit(ok ? 0 : 1);
}
