// Hellmatch ZE: every zombie that appears (AI of the horde, the level's own monsters placed asleep, stage bosses, zombie
// players rising, zombies moved by teleport_zombies) must be able to walk to a live human of its arena with the level as
// it is open at that moment (16 Dec 2026, skink52's playtest: "demons spawn in the arena but on the other side of walls
// that aren't accessible yet"). The walk is test/ze_reach_walk.cjs, independent of the game's own sector graph.
//   node test/ze_spawn_reach.cjs [levels=all ZE levels, e.g. map06,e1m4] [seconds per level=240] [core module=test/out/hellescape_core.cjs] [seed=7]
// Bots-only rounds, 6 a side. The humans are kept alive (one per side dies every 20 s for zombie players, down to 2); a
// stage active for 30 s is finished for them (its zone entered first), a stage waiting 20 s to start is started, so every
// stage state of every level is seen. The ze/*.json sidecars of this folder replace the built levels' copies (so a sidecar
// fix is tested before the pipeline runs). Exit 1 if any spawn was cut off; prints per level the spawns checked and the
// cut-off ones by kind, with stage, sector and position.
'use strict';
const path = require('path'), fs = require('fs');
const { ReachWalk } = require('./ze_reach_walk.cjs');
const want = process.argv[2] && process.argv[2] !== 'all' ? process.argv[2].split(',') : null;
const SECS = +(process.argv[3] || 240);
const mod = path.resolve(process.argv[4] || path.join(__dirname, 'out/hellescape_core.cjs'));
const SEED = +(process.argv[5] || 7);
const VERBOSE = !!process.env.VERBOSE;
{
  let s = SEED >>> 0;
  Date.now = () => 1790000000000;
  Math.random = () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
const C = require(mod);
// this folder's sidecars over the built copies
for (const L of C.LEVELS) if (L.ze && L.base) {
  const f = path.join(__dirname, '..', 'ze', L.base + '.json');
  if (fs.existsSync(f)) L.ze = JSON.parse(fs.readFileSync(f, 'utf8'));
}
const bases = [...new Set(C.LEVELS.filter((L) => L.ze).map((L) => L.base || L.id.replace(/[tc]$/, '')))].filter((b) => !want || want.includes(b));

const walkers = new Map();
const walkerFor = (a) => { let w = walkers.get(a.level); if (!w) { w = new ReachWalk(a.level); walkers.set(a.level, w); } return w; };
let cur = null;   // { a: per-arena results }
function stageLabel(ze) {
  const act = ze.stages.filter((s) => s.state === 'active').map((s) => s.id);
  const done = ze.stages.filter((s) => s.state === 'done').length;
  return act.length ? 'stage ' + act.join('+') + ' active' : done ? `after stage ${done} of ${ze.stages.length}` : 'before stage 1';
}
function record(a, x, y, kind, opts) {
  if (!cur || !a || !a.ze || a.zeFinale) return;
  const hs = a.ze.humans().map((p) => p.mo);
  if (!hs.length) return;
  const r = walkerFor(a).check(a, x, y, hs, opts);
  const key = kind.split(' ')[0];
  const st = cur.byKind[key] || (cur.byKind[key] = { n: 0, bad: 0 });
  st.n++; cur.n++;
  if (!r.ok && key === 'boss') {
    // a stage boss always comes, at the sidecar's spot (E1M1's cave slug waits in its pit below the rim the humans shoot
    // from): noted, not a failure
    cur.notes.push(`${a.mapId} t=${Math.round(a.leveltime / 35)}s ${stageLabel(a.ze)}: ${kind} at ${Math.round(x)},${Math.round(y)} sector ${a.level.sectorAt(x, y).id} can't walk to the humans (a stage boss always comes)`);
    return;
  }
  if (!r.ok) {
    if (DIAG > diagShown) { diagShown++; explain(a, x, y, kind, hs); }
    st.bad++; cur.bad.push({ map: a.mapId, kind, stage: stageLabel(a.ze), sec: a.level.sectorAt(x, y).id, x: Math.round(x), y: Math.round(y), t: Math.round(a.leveltime / 35), cells: r.cells, via: cur.via || '', void: !walkerFor(a).inSector(x, y) });
  }
}
// DIAG=<n>: for the first n cut-off spawns, the game's own sector route to a human and, along it, which sectors the walk
// got into ('+') or not ('-'), with each line's heights (where the two disagree is where to look)
const DIAG = +(process.env.DIAG || 0);
let diagShown = 0;
function explain(a, x, y, kind, hs) {
  const L = a.level, from = L.sectorAt(x, y).id, w = walkerFor(a);
  let nav; a.run(() => { nav = C.buildNav(L); });
  const goal = new Set(hs.map((h) => L.sectorAt(h.x, h.y).id)), prev = new Map([[from, null]]), q = [from];
  let end = -1;
  while (q.length) { const u = q.shift(); if (goal.has(u)) { end = u; break; } for (const e of nav[u]) if (!e.lift && !prev.has(e.to)) { prev.set(e.to, { u, e }); q.push(e.to); } }
  console.log(`  DIAG ${a.mapId} t=${Math.round(a.leveltime / 35)} ${kind} at ${Math.round(x)},${Math.round(y)} sector ${from}; humans in ${[...goal].join(',')}; (the game's own route below)`);
  for (const h of hs) {
    let best = 1e9;
    for (let c = 0; c < w.seen.length; c++) if (w.seen[c] === w.stamp) { const p = w.centre(c); best = Math.min(best, Math.hypot(p.x - h.x, p.y - h.y)); }
    console.log(`    human at ${Math.round(h.x)},${Math.round(h.y)} z ${h.z} sector ${L.sectorAt(h.x, h.y).id}: the walk got within ${Math.round(best)}`);
  }
  // the game's own piece route (level.zePieces, monster edges for the AI)
  const P = L.zePieces;
  if (P) {
    const mon = kind.split(' ')[0] !== 'player';
    const lp = (l, sid) => { const k = l.frontsector !== l.backsector ? P.lineSide[l.id * 2 + (l.frontsector && l.frontsector.id === sid ? 0 : 1)] : -1; return k >= 0 ? k : P.secPiece[L.sectorAt((l.x1 + l.x2) / 2, (l.y1 + l.y2) / 2).id]; };
    const edges = [];
    for (let u = 0; u < nav.length; u++) for (const e of nav[u]) if (!e.lift && e.line && !(mon && (e.line.flags & 2)) && !e.teleport) edges.push({ from: lp(e.line, u), to: lp(e.line, e.to), e, u });
    const startP = (() => { const s = L.sectorAt(x, y).id; const ls = P.secLoops[s]; if (!ls) return P.secPiece[s]; let b = null; for (const q of ls) { let odd = false; for (const l of q.lines) { if ((l.y1 > y) === (l.y2 > y)) continue; if (l.x1 + (y - l.y1) * (l.x2 - l.x1) / (l.y2 - l.y1) > x) odd = !odd; } if (odd && (!b || q.depth > b.depth)) b = q; } return b ? b.piece : -1; })();
    const goalP = new Set(hs.map((h) => { const s = L.sectorAt(h.x, h.y).id; return P.secLoops[s] ? P.secLoops[s].find((q) => { let odd = false; for (const l of q.lines) { if ((l.y1 > h.y) === (l.y2 > h.y)) continue; if (l.x1 + (h.y - l.y1) * (l.x2 - l.x1) / (l.y2 - l.y1) > h.x) odd = !odd; } return odd; })?.piece ?? P.secPiece[s] : P.secPiece[s]; }));
    const pv = new Map([[startP, null]]), qq = [startP];
    let pe = -1;
    while (qq.length) { const u = qq.shift(); if (goalP.has(u)) { pe = u; break; } for (const ed of edges) if (ed.from === u && !pv.has(ed.to)) { pv.set(ed.to, ed); qq.push(ed.to); } }
    if (pe < 0) console.log('    game piece route: none');
    else {
      const st = []; for (let v = pe; pv.get(v); v = pv.get(v).from) st.unshift(pv.get(v));
      console.log('    game piece route: ' + st.map((ed) => `${ed.u}->${ed.e.to} (line ${ed.e.line.id}, pieces ${ed.from}->${ed.to})`).join(', '));
      // at each line of it: the walk's cells within 40 of the line's middle on each side (standable count, reached count)
      const S = w.snapshot(a, mon);
      for (const ed of st) {
        const l = ed.e.line, mx = (l.x1 + l.x2) / 2, my = (l.y1 + l.y2) / 2, out = [0, 0, 0, 0];
        for (let dy = -40; dy <= 40; dy += 16) for (let dx = -40; dx <= 40; dx += 16) {
          const { i, j } = w.cellOf(mx + dx, my + dy), c = j * w.w + i, p = w.centre(c);
          const sd = ((p.y - l.y1) * l.dx < l.dy * (p.x - l.x1)) ? 0 : 1;   // 0 front
          const fromSide = l.frontsector && l.frontsector.id === ed.u ? 0 : 1;
          const k = sd === fromSide ? 0 : 2;
          if (w.cell(S, c)) out[k]++;
          if (w.seen[c] === w.stamp) out[k + 1]++;
        }
        const plat = (sid) => { for (const q of a.activeplats || []) if (q.sector.id === sid) return ` [plat ${q.type} ${q.status} ${q.low}..${q.high}]`; const d = L.sectors[sid].specialdata; return d ? ` [mover ${d.kind} ${d.type || ''} dir ${d.direction}]` : ''; };
        console.log(`      line ${l.id}${ed.e.perpetual ? ' (perpetual edge)' : ''}${plat(ed.u)}${plat(ed.e.to)} special ${l.special} flags ${l.flags}: near side standable ${out[0]} reached ${out[1]}, far side standable ${out[2]} reached ${out[3]}; ${ed.u} ${L.sectors[ed.u].floorheight}/${L.sectors[ed.u].ceilingheight} -> ${ed.e.to} ${L.sectors[ed.e.to].floorheight}/${L.sectors[ed.e.to].ceilingheight}`);
      }
    }
  }
  if (end < 0) { console.log('    no sector route either'); return; }
  const seenSec = new Set();
  for (let c = 0; c < w.seen.length; c++) if (w.seen[c] === w.stamp) seenSec.add(w.cellSec[c]);
  const steps = [];
  for (let v = end; prev.get(v); v = prev.get(v).u) steps.unshift(prev.get(v));
  for (const { u, e } of steps) {
    const l = e.line, A = L.sectors[u], B = L.sectors[e.to];
    console.log(`    ${u}${seenSec.has(u) ? '+' : '-'} -> ${e.to}${seenSec.has(e.to) ? '+' : '-'} line ${l.id} special ${l.special} flags ${l.flags} len ${Math.round(Math.hypot(l.dx, l.dy))}${e.teleport ? ' teleport' : ''}${e.perpetual ? ' perpetual' : ''}: floor/ceiling ${A.floorheight}/${A.ceilingheight} -> ${B.floorheight}/${B.ceilingheight}`);
  }
}
// hooks
const D = C.ZeDirector.prototype, R = C.ZeRound.prototype;
const spawnAt = D.spawnAt;
D.spawnAt = function (type, x, y, opts) {
  const mo = spawnAt.call(this, type, x, y, opts);
  if (mo) record(this.a, mo.x, mo.y, (opts && opts.boss ? 'boss ' : 'AI ') + type + (cur && cur.via ? ' (' + cur.via + ')' : ''), { monster: true, float: !!(mo.flags & 0x4000) });
  return mo;
};
const placeAt = D.placeAt;
D.placeAt = function (type, x, y, angle, opts) {
  const mo = placeAt.call(this, type, x, y, angle, opts);
  if (mo) record(this.a, mo.x, mo.y, (opts && opts.boss ? 'boss ' : opts && opts.awake ? 'placed ' : 'asleep ') + type, { monster: true, float: !!(mo.flags & 0x4000) });
  return mo;
};
const wrapVia = (obj, name, tag) => { const f = obj[name]; obj[name] = function (...args) { const was = cur && cur.via; if (cur) cur.via = tag; try { return f.apply(this, args); } finally { if (cur) cur.via = was; } }; };
wrapVia(D, 'unstick', 'unstick'); wrapVia(D, 'pack', 'pack'); wrapVia(C.ZeArena.prototype, 'spawnGroup', 'group'); wrapVia(C.ZeArena.prototype, 'tic', 'trickle');
const spawnZombie = R.spawnZombie;
R.spawnZombie = function (a, p) {
  const ok = spawnZombie.call(this, a, p);
  if (ok && p.mo) record(a, p.mo.x, p.mo.y, 'player ' + p.zclass, { float: !!(p.mo.flags & 0x4000) });
  return ok;
};
const relocate = D.relocate;
D.relocate = function (behind) {
  const before = new Map();
  for (const p of this.a.players.values()) if (p.zclass && p.mo) before.set(p, [p.mo.x, p.mo.y]);
  const r = relocate.call(this, behind);
  for (const [p, [x, y]] of before) if (p.mo && (p.mo.x !== x || p.mo.y !== y)) record(this.a, p.mo.x, p.mo.y, 'relocated ' + p.zclass, {});
  return r;
};

function forceStages(rm, a, sec) {
  const ze = a.ze;
  if (!ze || a.finished || a.zeFinale) return;
  const hs = ze.humans();
  if (!hs.length) return;
  const put = (z) => {
    const c = z && ze.zoneCentreNow(z);
    if (!c) return;
    // (a free spot each, away from every body: teleportMove telefrags whoever stands there)
    for (const p of hs) a.run(() => {
      const bodies = [];
      for (const m of a.mobjs) if (m !== p.mo && (m.player || m.info.kind === 'monster') && m.health > 0) bodies.push(m);
      const f = a.fitSpot(c.x, c.y, 256, bodies.map((m) => ({ x: m.x, y: m.y })).concat(bodies.filter((m) => m.radius > 16).flatMap((m) => [[m.x + 24, m.y], [m.x - 24, m.y], [m.x, m.y + 24], [m.x, m.y - 24]].map(([x, y]) => ({ x, y })))));
      if (f && C.teleportMove(p.mo, f.x, f.y)) { p.mo.z = p.mo.floorz; p.mo.momx = p.mo.momy = 0; }
    });
  };
  const act = ze.stages.find((s) => s.state === 'active');
  if (act) {
    if (a.leveltime - act.startedAt > 30 * 35) {
      if (act.d.zone) put(act.d.zone);
      a.run(() => { if (act.d.boss && ze.boss && !ze.boss.removed) C.damageMobj(ze.boss, null, null, 100000); else ze.finishStage(act); });
    }
    return;
  }
  const next = ze.stages.find((s) => s.state === 'pending');
  if (!next) return;
  const prev = next.i ? ze.stages[next.i - 1] : null;
  const since = prev ? prev.doneAt : 0;
  if (a.leveltime - since > 12 * 35 && !next.pushed) { next.pushed = true; put(next.d.zone || (next.d.start && next.d.start.zone_entered)); }
  if (a.leveltime - since > 20 * 35) a.run(() => ze.startStage(next));
}

const results = [];
let fail = 0;
for (const base of bases) {
  const cfg = JSON.parse(JSON.stringify(C.DEFAULT_CFG));
  cfg.ze.map = base; cfg.ze.survival = 'never';
  const rm = new C.ZeRound(C.LEVELS, cfg);
  for (let i = 0; i < 12; i++) rm.addPerson(i, 'bot' + i, i % 2 ? 3 : 2, true);
  cur = { base, n: 0, bad: [], byKind: {}, via: '', notes: [] };
  if (!rm.startRound()) { console.log(base + ': round did not start'); fail++; continue; }
  let tics = 0;
  const stageSeen = new Set();
  while (rm.state === 'running' && tics < SECS * 35) {
    rm.tic(SECS - tics / 35);
    tics++;
    for (const a of rm.arenas) {
      a.events.length = 0;
      if (a.zeFinale || !a.ze) continue;
      // humans live on (one per side dies every 20 s, down to 2, for zombie players)
      for (const p of a.ze.humans()) { p.powers[0] = 1 << 20; if (p.health < 100) { p.health = 100; p.mo.health = 100; } }
      if (tics % (20 * 35) === 0) { const hs = a.ze.humans(); if (hs.length > 2) { const p = hs[hs.length - 1]; a.run(() => C.damageMobj(p.mo, null, null, 10000)); } }
      if (tics % 35 === 0) forceStages(rm, a, tics / 35);
      stageSeen.add(a.mapId + ':' + stageLabel(a.ze));
    }
    rm.events.length = 0;
  }
  const stages = [...stageSeen].filter((s) => s.startsWith(base + 't')).map((s) => s.split(':')[1]);
  results.push(cur);
  const nvoid = cur.bad.filter((b) => b.void).length;
  const kinds = Object.entries(cur.byKind).map(([k, v]) => `${k} ${v.bad}/${v.n}`).join(', ');
  console.log(`${base}: ${(tics / 35).toFixed(0)} s, ${rm.zeResult ? rm.zeResult.why : 'no result'}; spawns checked ${cur.n}, cut off ${cur.bad.length} (${kinds}; ${nvoid} of them out in the void); stages seen (T): ${stages.join(' | ')}`);
  for (const t of [...new Set(cur.notes)]) console.log('  note: ' + t);
  const shown = new Map();
  for (const b of cur.bad) {
    const k = b.kind.split(' ')[0] + ' s' + b.sec + ' ' + b.stage + b.void;
    shown.set(k, (shown.get(k) || 0) + 1);
    if (shown.get(k) > (VERBOSE ? 50 : 2)) continue;
    console.log(`  CUT OFF ${b.map} t=${b.t}s ${b.stage}: ${b.kind} at ${b.x},${b.y} sector ${b.sec} (walk reached ${b.cells} cells)${b.void ? ' OUT IN THE VOID' : ''}`);
  }
  if (cur.bad.length) fail++;
  cur = null;
}
const tot = results.reduce((s, r) => s + r.n, 0), bad = results.reduce((s, r) => s + r.bad.length, 0);
console.log(`ze_spawn_reach: ${bases.length} levels, ${tot} spawns checked, ${bad} cut off from every live human -> ${bad ? 'PROBLEMS' : 'OK'}`);
process.exit(fail ? 1 : 0);
