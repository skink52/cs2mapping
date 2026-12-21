// scriptmover_sim.mjs - deterministic test of the generic scripted mover (tools/scriptmover.js): reversing, dead ends, loops with
// corners, the train inputs and outputs, path speeds, several paths in one script, block damage, round restart and reload.
//
// Loads the REAL tools/scriptmover.js (its table replaced by each scenario's, its `cs_script/point_script` import pointed at a
// stand-in module) and runs it against a small stand-in engine: path_tracks, never-solid func_brush movers, RunScriptInput dispatch,
// SetThink/SetNextThink at 64 tick, Entities.FireInput / Entity.FireInput / TakeDamage recorded, and kinematic player pawns (gravity
// 800, walk 250 with Source-style friction, 32x32x72 hull). The world: a floor at z 0, an arena box, and optional solid boxes.
// Every call the script makes is checked against create/test/point_script.d.ts.
// The one-way case is covered by ports/ba_jail_seaside/test/movingwall_sim.mjs (run it with script=tools/scriptmover.js).
//
// usage: node tools/tests/scriptmover_sim.mjs [seed=N] [verbose] [table=<file.json>]
// table=: only a smoke run of that table (as scriptmover.py writes it): every input, template spawn, 20 s, no script errors.
// Prints one PASS/FAIL line per check, exits 1 on any FAIL. Deterministic for a given seed.
// What it cannot tell you: how CS2 itself moves a func_brush every tick, how a pushed player feels at real ping (worst at a reversal),
// the real TracePlayer, and whatever CS:GO's own trains did that Source SDK 2013's code doesn't show.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL, fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(here, '..', '..');
const SCRIPT = path.join(REPO, 'tools', 'scriptmover.js');
const DTS = path.join(REPO, 'create', 'test', 'point_script.d.ts');
const ARGS = process.argv.slice(2);
const SEED = +((ARGS.find((a) => a.startsWith('seed=')) || 'seed=1').slice(5));
const VERBOSE = ARGS.includes('verbose');
const SRC = fs.readFileSync(SCRIPT, 'utf8');

const TICK = 1 / 64, G = 800, JUMP = 301.99, WALK = 250, ACCEL = 5.5, FRICTION = 5.2, STOPSPEED = 80;
const HALF = 16, STAND = 72, DUCK = 54;

// ---------------------------------------------------------------- point_script.d.ts: declared methods per class/interface
const DECL = {};
{
  let cur = null;
  for (const line of fs.readFileSync(DTS, 'utf8').split('\n')) {
    let m = line.match(/^\s{4}(?:export )?(?:class|interface) (\w+)(?: extends (\w+))?/);
    if (m) { cur = DECL[m[1]] = { parent: m[2], methods: new Set() }; continue; }
    if (cur && /^\s{4}\}/.test(line)) { cur = null; continue; }
    if (cur && (m = line.match(/^\s{8}([A-Z]\w*)(?:<[^>]*>)?\(/))) cur.methods.add(m[1]);
  }
}
function declared(cls) { const s = new Set(); for (let c = cls; c && DECL[c]; c = DECL[c].parent) for (const k of DECL[c].methods) s.add(k); return s; }

const V = (x = 0, y = 0, z = 0) => ({ x, y, z });
let rs = SEED >>> 0;
function rand() { rs = (rs + 0x6D2B79F5) >>> 0; let t = rs; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }
const f1 = (x) => (Math.round(x * 10) / 10).toFixed(1);
const f2 = (x) => (Math.round(x * 100) / 100).toFixed(2);

// ---------------------------------------------------------------- tables
const SLAB = [{ mins: [-4, -64, 0], maxs: [4, 64, 96] }];          // a wall across the x axis
const BLOCK = [{ mins: [-24, -24, 0], maxs: [24, 24, 64] }];       // a pusher block, for paths that turn
function node(name, pos, o = {}) { return { name, pos, speed: o.speed || 0, teleport: !!o.teleport, disableTrain: !!o.disableTrain, out: o.out || {} }; }
function train(o = {}) {
  return { speed: o.speed ?? 200, maxSpeed: o.maxSpeed ?? 200, spawnflags: o.spawnflags ?? 16, velocityType: o.velocityType || 0, accel: o.accel || 0,
    decel: o.decel || 0, dmg: o.dmg || 0, out: o.out || {} };
}
function group({ names, pieces, nodes, loop = false, killAt = null, templated = [], trains = {} }) {
  const P = nodes.map((n) => n.pos);
  let L = 0; for (let i = 0; i < P.length - (loop ? 0 : 1); i++) { const a = P[i], b = P[(i + 1) % P.length]; L += Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]); }
  return { names, templated, nodes, loop, height: 0, killAt, tableLength: L, pieces: Object.fromEntries(names.map((n) => [n, pieces])),
    train: Object.fromEntries(names.map((n) => [n, trains[n] || train()])) };
}
const reverseAt = () => ({ OnPass: [{ target: '!activator', cmd: 'Reverse', value: '', delay: 0, times: -1 }] });

// ---------------------------------------------------------------- the stand-in engine
let simCount = 0;
const TEMP = [];
class Sim {
  constructor(table, opt = {}) {
    this.id = ++simCount; this.table = table; this.src = opt.src || SRC;
    this.tick = 0; this.time = 0;
    this.arena = opt.arena || { x0: -2000, x1: 2000, y0: -2000, y1: 2000 };
    this.boxes = opt.boxes || [];     // extra world solids { mins: [..], maxs: [..] }
    this.ents = []; this.players = []; this.events = [];
    this.inputs = new Map(); this.roundStart = []; this.reload = [];
    this.think = null; this.nextThink = null;
    this.errors = []; this.problems = []; this.logs = []; this.invalidCalls = []; this.notInApi = new Set(); this.missing = new Set();
    this.fired = []; this.damage = []; this.thinkNs = []; this.skipTick = new Map();
    this.wallLog = new Map(); this.hooks = [];
    for (const g of table.groups) for (const n of g.nodes) if (!this.findByName(n.name).length) this.addEnt(n.name, 'path_track', V(...n.pos));
    for (const g of table.groups) for (const n of g.names) if (!g.templated.includes(n)) this.addEnt(n, 'func_brush', V(-9999, -9999, -9999), { _base: n });
    const sim = this;
    this.Instance = this.guard({
      SetThink(cb) { sim.think = cb; },
      SetNextThink(t) { sim.nextThink = t; },
      GetGameTime() { return sim.time; },
      OnScriptInput(name, cb) { if (sim.inputs.has(name)) sim.problems.push('input ' + name + ' registered twice'); sim.inputs.set(name, cb); },
      OnRoundStart(cb) { sim.roundStart.push(cb); },
      OnScriptReload(cfg) { sim.reload.push(cfg); },
      OnPlayerReset(cb) { sim.playerReset = cb; },
      OnPlayerDisconnect(cb) { sim.playerDisconnect = cb; },
      TraceBox(tr) { const solid = sim.solidAt(tr.start, tr.maxs.z - tr.mins.z); return { fraction: 1, end: { ...tr.start }, didHit: solid, startedInSolid: solid, normal: V() }; },
      TracePlayer(tr) {
        const solid = sim.solidAt(tr.start, tr.player.IsDucked() ? DUCK : STAND);
        if (solid) sim.skipTick.set(tr.player._slot, sim.tick);
        return { fraction: 1, end: { ...tr.start }, didHit: solid, startedInSolid: solid, normal: V() };
      },
      GetAllPlayerControllers() { return sim.players.map((p) => p._ctlEnt); },
      DebugBox() {},
    }, 'IPointScript');
    this.Entities = this.guard({
      FindByName(n) { return sim.findByName(n); },
      FireInput(c) { sim.fired.push({ to: c.name, input: c.input, value: c.value, activator: c.activator, caller: c.caller, delay: c.delay, t: sim.time }); },
    }, 'IEntities');
    this.Console = this.guard({ Log(t) { sim.logs.push(String(t)); if (/error/i.test(String(t))) sim.errors.push(String(t)); if (VERBOSE) console.log('   [t=' + sim.time.toFixed(3) + '] ' + t); } }, 'IConsole');
  }

  guard(obj, cls) {
    const decl = declared(cls), sim = this;
    for (const k of Object.keys(obj)) if (/^[A-Z]/.test(k) && !decl.has(k)) throw new Error('stand-in defines ' + cls + '.' + k + ', not in point_script.d.ts');
    return new Proxy(obj, {
      get(t, k, r) {
        if (typeof k === 'string' && /^[A-Z]/.test(k)) {
          if (!decl.has(k)) sim.notInApi.add(cls + '.' + k);
          if (typeof t[k] !== 'function') { sim.missing.add(cls + '.' + k); return undefined; }
          if (t._ok === false && k !== 'IsValid') sim.invalidCalls.push(cls + '.' + k + ' on removed ' + (t._name || '?'));
          return t[k].bind(r);
        }
        return Reflect.get(t, k, r);
      },
    });
  }

  addEnt(name, cls, origin, extra = {}) {
    const sim = this;
    const e = {
      _name: name, _cls: cls, _pos: { ...origin }, _vel: V(), _ok: true, ...extra,
      IsValid() { return this._ok; },
      GetAbsOrigin() { return { ...this._pos }; },
      GetAbsVelocity() { return { ...this._vel }; },
      GetEntityName() { return this._name; },
      GetClassName() { return this._cls; },
      SetEntityName(n) { this._name = n; this._adopted = /_live\d+$/.test(n); },
      Teleport(nv) { sim.entMoved(this, nv, 'teleport'); },
      Move(nv) { sim.entMoved(this, nv, 'move'); },
      Remove() { this._ok = false; this._removedAt = sim.time; },
      FireInput(c) { sim.fired.push({ to: this._name, ent: this._proxy, input: c.input, value: c.value, activator: c.activator, caller: c.caller, t: sim.time }); },
    };
    const g = this.guard(e, cls === 'func_brush' ? 'BaseModelEntity' : 'Entity');
    e._proxy = g;
    this.ents.push(g);
    return g;
  }
  entMoved(e, nv, how) {
    if (!e._ok) return;
    if (nv.position) e._pos = { ...nv.position };
    if (e._cls === 'func_brush') {
      if (!this.wallLog.has(e._proxy)) this.wallLog.set(e._proxy, []);
      this.wallLog.get(e._proxy).push({ tick: this.tick, t: this.time, ...e._pos, how });
    }
  }
  findByName(n) {
    if (n.includes('*')) { const re = new RegExp('^' + n.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*') + '$', 'i'); return this.ents.filter((e) => e._ok && re.test(e._name)); }
    return this.ents.filter((e) => e._ok && e._name.toLowerCase() === n.toLowerCase());
  }
  spawn(name) { const e = this.addEnt(name, 'func_brush', V(-9999, -9999, -9999), { _base: name, _spawned: true }); this.input('WallSpawned'); return e; }
  wall(base) { return this.ents.find((e) => e._ok && e._cls === 'func_brush' && e._base === base); }
  walls() { return this.ents.filter((e) => e._ok && e._cls === 'func_brush' && e._adopted); }
  pieces(e) { for (const g of this.table.groups) if (g.pieces[e._base]) return g.pieces[e._base]; return []; }

  addPlayer(pos, brain = null, opt = {}) {
    const sim = this, slot = this.players.length;
    const p = {
      _name: 'player' + slot, _cls: 'player', _slot: slot, _pos: { ...pos }, _vel: opt.vel ? { ...opt.vel } : V(), _ok: true, _alive: opt.alive !== false, _noclip: false,
      _ducked: !!opt.duck, _ctl: { wx: 0, wy: 0, jump: false, duck: !!opt.duck }, _brain: brain, _scriptTp: 0, _hp: 100,
      IsValid() { return this._ok; },
      GetAbsOrigin() { return { ...this._pos }; },
      GetAbsVelocity() { return { ...this._vel }; },
      GetEntityName() { return ''; },
      GetClassName() { return 'player'; },
      IsDucked() { return this._ducked; },
      IsDucking() { return false; },
      IsAlive() { return this._alive; },
      IsNoclipping() { return this._noclip; },
      GetGroundEntity() { return this._pos.z <= 0.01 ? sim.ents[0] : undefined; },
      IsInputPressed() { return false; },
      GetPlayerController() { return this._ctlEnt; },
      Teleport(nv) { if (nv.velocity) this._vel = { ...nv.velocity }; if (nv.position) { this._pos = { ...nv.position }; this._scriptTp++; } },
      Move(nv) { if (nv.velocity) this._vel = { ...nv.velocity }; if (nv.position) { this._pos = { ...nv.position }; this._scriptTp++; } },
      TakeDamage(d) { sim.damage.push({ slot, ...d, t: sim.time }); this._hp -= d.damage; return d.damage; },
    };
    const pawn = this.guard(p, 'CSPlayerPawn');
    p._ctlEnt = this.guard({ _ok: true, IsValid() { return true; }, GetPlayerPawn() { return pawn; }, GetPlayerSlot() { return slot; } }, 'CSPlayerController');
    this.players.push(pawn);
    return pawn;
  }

  boxHit(s, h) {
    const e = 1e-4;
    for (const b of this.boxes) if (s.x + HALF > b.mins[0] + e && s.x - HALF < b.maxs[0] - e && s.y + HALF > b.mins[1] + e && s.y - HALF < b.maxs[1] - e && s.z + h > b.mins[2] + e && s.z < b.maxs[2] - e) return b;
    return null;
  }
  solidAt(s, h) {
    const a = this.arena, e = 1e-4;
    if (s.x - HALF < a.x0 - e || s.x + HALF > a.x1 + e || s.y - HALF < a.y0 - e || s.y + HALF > a.y1 + e || s.z < -1e-3) return true;
    return !!this.boxHit(s, h);
  }
  movePlayer(p) {
    if (!p._alive || p._noclip) return;
    if (p._brain) p._brain(this, p);
    const c = p._ctl, dt = TICK, v = p._vel, a = this.arena;
    p._ducked = !!c.duck;
    let ground = p._pos.z <= 0.01 && v.z <= 0;
    if (ground) {
      p._pos.z = 0; v.z = 0;
      const sp = Math.hypot(v.x, v.y);
      if (sp > 0) { const ns = Math.max(0, sp - FRICTION * Math.max(sp, STOPSPEED) * dt); v.x *= ns / sp; v.y *= ns / sp; }
      const wl = Math.hypot(c.wx, c.wy);
      if (wl > 0) { const dx = c.wx / wl, dy = c.wy / wl, add = WALK - (v.x * dx + v.y * dy); if (add > 0) { const k = Math.min(ACCEL * WALK * dt, add); v.x += k * dx; v.y += k * dy; } }
      if (c.jump) { v.z = JUMP; ground = false; }
    }
    c.jump = false;
    if (!ground) { p._pos.z += v.z * dt - 0.5 * G * dt * dt; v.z -= G * dt; }
    const old = { ...p._pos };
    p._pos.x += v.x * dt; p._pos.y += v.y * dt;
    if (p._pos.x < a.x0 + HALF) { p._pos.x = a.x0 + HALF; v.x = Math.max(0, v.x); }
    if (p._pos.x > a.x1 - HALF) { p._pos.x = a.x1 - HALF; v.x = Math.min(0, v.x); }
    if (p._pos.y < a.y0 + HALF) { p._pos.y = a.y0 + HALF; v.y = Math.max(0, v.y); }
    if (p._pos.y > a.y1 - HALF) { p._pos.y = a.y1 - HALF; v.y = Math.min(0, v.y); }
    if (p._pos.z < 0) { p._pos.z = 0; v.z = Math.max(0, v.z); }
    const h = p._ducked ? DUCK : STAND;
    const b = this.boxHit(p._pos, h);
    if (b) {   // slide: undo the axis that walked into the box
      const tx = { ...p._pos, x: old.x }; if (!this.boxHit(tx, h)) { p._pos = tx; v.x = 0; }
      else { const ty = { ...p._pos, y: old.y }; if (!this.boxHit(ty, h)) { p._pos = ty; v.y = 0; } else { p._pos = old; v.x = v.y = 0; } }
    }
  }

  at(t, fn) { this.events.push({ t, fn, n: this.events.length }); }
  input(name) {
    const cb = this.inputs.get(name);
    if (!cb) { this.problems.push('RunScriptInput ' + name + ': the script has no handler'); return; }
    try { cb({}); } catch (e) { this.errors.push('input ' + name + ': ' + (e.stack || e)); }
  }
  roundRestart() {
    for (const e of this.ents) if (e._spawned && e._ok) { e._ok = false; e._removedAt = this.time; }
    for (const cb of this.roundStart) { try { cb(); } catch (e) { this.errors.push('OnRoundStart: ' + (e.stack || e)); } }
  }
  scriptReload() {
    const mem = this.reload.map((c) => c.before && c.before());
    this.reload.forEach((c, i) => c.after && c.after(mem[i]));
  }
  async load() {
    const tmp = os.tmpdir();
    globalThis.__smsim = { Instance: this.Instance, Entities: this.Entities, Console: this.Console };
    const stub = path.join(tmp, `smsim_stub_${process.pid}_${this.id}.mjs`);
    fs.writeFileSync(stub, 'const s = globalThis.__smsim;\nexport const Instance = s.Instance, Entities = s.Entities, Console = s.Console;\nexport class CSPlayerPawn {}\nexport const CSInputs = { JUMP: 1 << 6 };\nexport const CSDamageTypes = { CRUSH: 1 };\n');
    const S = this.src, i = S.indexOf('// @scriptmover-begin'), j = S.indexOf('// @scriptmover-end');
    let src = S.slice(0, i) + '// @scriptmover-begin\nconst MOVER = ' + JSON.stringify(this.table) + ';\n' + S.slice(j);
    src = src.replace(/from\s+["']cs_script\/point_script["']/g, 'from ' + JSON.stringify(pathToFileURL(stub).href));
    const file = path.join(tmp, `smsim_script_${process.pid}_${this.id}.mjs`);
    fs.writeFileSync(file, src);
    TEMP.push(stub, file);
    try { await import(pathToFileURL(file).href); } catch (e) { this.errors.push('load: ' + (e.stack || e)); }
    return this;
  }
  step() {
    this.tick++; this.time = this.tick * TICK;
    for (;;) {
      const due = this.events.filter((e) => e.t <= this.time + 1e-9).sort((a, b) => a.t - b.t || a.n - b.n);
      if (!due.length) break;
      this.events = this.events.filter((e) => !due.includes(e));
      for (const e of due) e.fn();
    }
    for (const p of this.players) this.movePlayer(p);
    if (this.think && this.nextThink !== null && this.nextThink <= this.time + 1e-9) {
      this.nextThink = null;
      const t0 = process.hrtime.bigint();
      try { this.think(); } catch (e) { this.errors.push('think: ' + (e.stack || e)); }
      this.thinkNs.push(Number(process.hrtime.bigint() - t0));
      this.thought = true;
    } else this.thought = false;
    for (const h of this.hooks) h(this);
  }
  run(seconds, each) { const n = Math.round(seconds / TICK); for (let i = 0; i < n; i++) { this.step(); if (each && each(this) === false) break; } }

  overlap(p) {
    let worst = 0;
    const h = p._ducked ? DUCK : STAND;
    for (const w of this.walls()) for (const pc of this.pieces(w)) {
      const lo = [p._pos.x - HALF - w._pos.x, p._pos.y - HALF - w._pos.y, p._pos.z - w._pos.z], hi = [p._pos.x + HALF - w._pos.x, p._pos.y + HALF - w._pos.y, p._pos.z + h - w._pos.z];
      let d = Infinity;
      for (let a = 0; a < 3; a++) d = Math.min(d, Math.min(hi[a], pc.maxs[a]) - Math.max(lo[a], pc.mins[a]));
      worst = Math.max(worst, d);
    }
    return worst;
  }
  apiProblems() {
    return [...[...this.notInApi].map((k) => 'call outside point_script.d.ts: ' + k), ...[...this.missing].map((k) => 'stand-in lacks ' + k),
      ...this.invalidCalls.slice(0, 5), ...this.errors.slice(0, 5), ...this.problems.slice(0, 5)];
  }
  passes(nodeName) { return this.fired.filter((f) => f.to === 'relay_' + nodeName).length; }
}

const results = [];
function check(name, ok, detail) { results.push({ name, ok }); console.log((ok ? 'PASS ' : 'FAIL ') + name + (detail ? '  -- ' + detail : '')); }
function withApi(sim, detail) { const pr = sim.apiProblems(); return detail + (pr.length ? '; ' + pr.join(' | ') : ''); }
// every node's OnPass also fires relay_<node> Trigger, so passes can be counted
const relayed = (name, out = {}) => ({ ...out, OnPass: [...(out.OnPass || []), { target: 'relay_' + name, input: 'Trigger', value: '', delay: 0, times: -1 }] });
// the speed a wall moved at, per think, from its placements
function speeds(log) { const s = []; for (let i = 1; i < log.length; i++) { const a = log[i - 1], b = log[i]; const dt = b.t - a.t; if (dt > 0) s.push({ t: b.t, x: b.x, y: b.y, v: Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z) / dt, vx: (b.x - a.x) / dt, how: b.how }); } return s; }

// ================================================================ scenarios
const PP = () => ({ version: 2, inputs: {}, groups: [group({ names: ['pp'], pieces: SLAB, nodes: [node('ppA', [0, 0, 0], { out: relayed('ppA', reverseAt()) }), node('ppB', [600, 0, 0], { out: relayed('ppB', reverseAt()) })] })] });

async function s1() {
  console.log('\n(1) ping-pong: both end path_tracks OnPass -> !activator Reverse');
  const sim = await new Sim(PP()).load();
  sim.run(15);
  const w = sim.wall('pp'), log = sim.wallLog.get(w) || [];
  let minX = Infinity, maxX = -Infinity, turns = [], dir = 0;
  for (let i = 1; i < log.length; i++) {
    const d = Math.sign(log[i].x - log[i - 1].x);
    if (d && dir && d !== dir) turns.push(log[i - 1].x);
    if (d) dir = d;
    minX = Math.min(minX, log[i].x); maxX = Math.max(maxX, log[i].x);
  }
  const hiTurns = turns.filter((x) => x > 300), loTurns = turns.filter((x) => x < 300);
  const okTurns = hiTurns.every((x) => x >= 600 - 200 * 0.1 - 4 && x <= 600) && loTurns.every((x) => x >= 0 && x <= 200 * 0.1 + 4);
  const sp = speeds(log).filter((s) => s.t > 0.5).map((s) => s.v);
  const steady = sp.filter((v) => Math.abs(v - 200) < 1e-6).length / sp.length;
  check('(1a) wall goes back and forth between the end path_tracks, turning 0.1 s of travel early (Source look-ahead), at 200 u/s',
    turns.length >= 4 && okTurns && minX >= 0 && maxX <= 600 && steady > 0.98 && !sim.apiProblems().length,
    withApi(sim, `${turns.length} turns in 15 s (high ${hiTurns.map(f1).slice(0, 3).join(', ')}..., low ${loTurns.map(f1).slice(0, 3).join(', ')}...), x range ${f1(minX)}..${f1(maxX)}, ${f2(steady * 100)}% of thinks at 200 u/s, first placement ${log[0]?.how}`));
  check('(1b) each pass fires the path_track\'s other outputs (relay) with the mover as !activator; the spawn pass did not reverse the train',
    sim.passes('ppB') >= 2 && sim.passes('ppA') >= 3 && sim.fired.every((f) => f.to !== 'relay_ppB' || (f.activator && f.activator._base === 'pp')),
    `ppA passes ${sim.passes('ppA')} (incl. spawn), ppB passes ${sim.passes('ppB')}`);
  // PASS_LOOKAHEAD = 0: the Reverse arrives on the tick the wall reaches the end node, which must not count as a dead end
  const src0 = SRC.replace(/const PASS_LOOKAHEAD = [\d.]+;/, 'const PASS_LOOKAHEAD = 0;');
  const sim0 = await new Sim(PP(), { src: src0 }).load();
  sim0.run(15);
  const l0 = sim0.wallLog.get(sim0.wall('pp')) || [];
  const xs = l0.map((q) => q.x), stuck = speeds(l0).filter((q) => q.t > 1 && q.v < 1).length;
  check('(1c) PASS_LOOKAHEAD 0: turns exactly at the end path_tracks (x 0 and 600) and keeps going',
    src0 !== SRC && Math.max(...xs) === 600 && Math.min(...xs.slice(5)) === 0 && stuck === 0 && !sim0.apiProblems().length,
    withApi(sim0, `x range ${f1(Math.min(...xs))}..${f1(Math.max(...xs))}, ticks standing still ${stuck}`));
}

async function s2() {
  console.log('\n(2) a player pushed up to the turn keeps none of the wall\'s speed; after the turn the back face pushes');
  {
    const sim = await new Sim(PP()).load();
    const p = sim.addPlayer(V(300, 0, 0));
    let worst = 0, turnT = null, maxVxAfter = -Infinity, xAtTurn = null;
    const log = () => sim.wallLog.get(sim.wall('pp')) || [];
    sim.hooks.push((s) => {
      if (!s.thought) return;
      worst = Math.max(worst, s.overlap(p));
      const l = log(); if (l.length < 3) return;
      if (turnT === null && l[l.length - 1].x < l[l.length - 2].x) { turnT = s.time; xAtTurn = p._pos.x; }
      if (turnT !== null && s.time > turnT + 2 * TICK && s.time < turnT + 1) maxVxAfter = Math.max(maxVxAfter, p._vel.x);
    });
    sim.run(4.5);
    check('(2a) carried to the far end: pushed, then at the reversal his +x speed is taken off (no drift on), never overlapping',
      p._scriptTp > 0 && turnT !== null && maxVxAfter < 20 && p._pos.x - xAtTurn < 30 && worst <= 0.5 && !sim.apiProblems().length,
      withApi(sim, `pushes ${p._scriptTp}, turn at t=${turnT?.toFixed(2)} with him at x ${f1(xAtTurn)}, his max +x speed after it ${f1(maxVxAfter)} u/s, drift after ${f1(p._pos.x - xAtTurn)} u, worst overlap ${f2(worst)}`));
  }
  {
    const sim = await new Sim(PP()).load();
    const p = sim.addPlayer(V(100, 0, 0), null, { alive: false });
    let placed = false, worst = 0, minX = Infinity, through = false;
    sim.hooks.push((s) => {
      const w = s.wall('pp'); if (!w) return;
      if (!placed && w._pos.x > 300) { placed = true; p._alive = true; }
      if (!placed || !s.thought) return;
      worst = Math.max(worst, s.overlap(p)); minX = Math.min(minX, p._pos.x);
      if (p._pos.x + HALF > w._pos.x + 4 + 1 && w._pos.x < 300) through = true;   // ended up on the far side of the face pushing him
    });
    sim.run(7);
    check('(2b) a player behind the wall is pushed back toward the start by its back face once it reverses, never through it',
      placed && p._scriptTp > 0 && minX < 0 && !through && worst <= 0.5 && !sim.apiProblems().length,
      withApi(sim, `pushes ${p._scriptTp}, pushed to x ${f1(minX)} (the wall turns near x 20), got through ${through}, worst overlap ${f2(worst)}`));
  }
}

async function s3() {
  console.log('\n(3) pinned against the world at the end of the path');
  for (const dmg of [0, 10]) {
    const t = PP(); t.groups[0].train.pp.dmg = dmg;
    const sim = await new Sim(t, { arena: { x0: -2000, x1: 600, y0: -2000, y1: 2000 } }).load();   // the world ends at x 600: the wall's face turns at ~585, no room for a hull
    const p = sim.addPlayer(V(600 - HALF, 0, 0));
    let outside = 0, skips = 0, worstAfter = 0, leftAt = null;
    sim.hooks.push((s) => {
      if (!s.thought) return;
      if (s.solidAt(p._pos, STAND)) outside++;
      if (s.skipTick.get(p._slot) === s.tick) skips++;
      const w = s.wall('pp');
      if (w && leftAt === null && skips && w._pos.x + 4 < p._pos.x - HALF) leftAt = s.time;
      if (leftAt !== null && s.time > leftAt + 0.1) worstAfter = Math.max(worstAfter, s.overlap(p));
    });
    sim.run(5);
    const dmgs = sim.damage.filter((d) => d.slot === 0);
    const okDmg = dmg ? dmgs.length > 0 && dmgs.every((d) => d.damage === dmg && d.damageTypes === 1) : dmgs.length === 0;
    check(`(3${dmg ? 'b' : 'a'}) dmg ${dmg}: every push into the world skipped, never outside the arena, free once the wall goes back` + (dmg ? '; crush damage while blocked' : '; no damage'),
      skips > 0 && outside === 0 && leftAt !== null && worstAfter <= 0.5 && okDmg && !sim.apiProblems().length,
      withApi(sim, `skipped ${skips} ticks, outside ${outside}, wall clear of him at t=${leftAt?.toFixed(2)}, overlap afterwards ${f2(worstAfter)}, damage events ${dmgs.length}${dmgs.length ? ' of ' + dmgs[0].damage : ''}, hp ${p._hp}`));
  }
}

// an open path A - M - B, inputs aimed at the train; returns the sim and its wall's log
const OPEN = (o = {}) => {
  const t = { version: 2, groups: [group({ names: ['tr'], pieces: SLAB, trains: { tr: train({ speed: o.speed ?? 200, maxSpeed: o.max ?? 300, ...(o.train || {}) }) },
    nodes: [node('oA', [0, 0, 0], { out: relayed('oA') }), node('oM', [300, 0, 0], { speed: o.mSpeed || 0, out: relayed('oM') }), node('oB', [600, 0, 0], { out: relayed('oB') })] })], inputs: {} };
  for (const [name, cmd, value] of o.inputs || []) t.inputs[name] = [{ target: 'tr', cmd, value }];
  return t;
};
function xAt(sim, base, t) { const l = sim.wallLog.get(sim.wall(base)) || []; let best = null; for (const q of l) if (q.t <= t + 1e-9) best = q; return best; }
function vAt(sim, base, t0, t1) { const a = xAt(sim, base, t0), b = xAt(sim, base, t1); return a && b && b.t > a.t ? (b.x - a.x) / (b.t - a.t) : NaN; }

async function s4() {
  console.log('\n(4) dead ends and the train inputs (Source SDK 2013 behaviour)');
  const ins = [['Stop', 'Stop'], ['Resume', 'Resume'], ['StartBackward', 'StartBackward'], ['StartForward', 'StartForward'], ['Toggle', 'Toggle'],
    ['Reverse', 'Reverse'], ['SetSpeed_0p5', 'SetSpeed', 0.5], ['SetSpeedDir_m1', 'SetSpeedDir', -1], ['SetSpeedReal_1000', 'SetSpeedReal', 1000],
    ['SetSpeedForwardModifier_0p5', 'SetSpeedForwardModifier', 0.5], ['SetMaxSpeed_100', 'SetMaxSpeed', 100], ['TeleportToPathTrack_oM', 'TeleportToPathTrack', 'oM'],
    ['MoveToPathNode_oM', 'MoveToPathNode', 'oM'], ['SetSpeedDirAccel_1', 'SetSpeedDirAccel', 1]];
  const out = { OnStart: [{ target: 'relay_start', input: 'Trigger', value: '', delay: 0, times: -1 }], OnNextPoint: [{ target: 'relay_next', input: 'Trigger', value: '', delay: 0, times: -1 }],
    OnArrivedAtDestinationNode: [{ target: 'relay_dest', input: 'Trigger', value: '', delay: 0, times: -1 }] };
  const mk = async (o = {}) => sim0(OPEN({ inputs: ins, train: { out }, ...o }));
  async function sim0(t) { return new Sim(t).load(); }
  const fails = [], lines = [];
  const expect = (label, ok, detail) => { lines.push(`${ok ? 'ok ' : 'BAD'} ${label}: ${detail}`); if (!ok) fails.push(label + ': ' + detail); };
  { // dead end, then StartBackward to the other dead end
    const sim = await mk();
    sim.run(4);
    const end = xAt(sim, 'tr', sim.time);
    const bPasses = sim.passes('oB');
    sim.input('StartBackward'); sim.run(3);
    const back = xAt(sim, 'tr', sim.time), vb = vAt(sim, 'tr', 4.2, 4.6);
    expect('dead end', end && Math.abs(end.x - 600) < 1e-6 && bPasses === 2, `stopped at x ${f2(end?.x)}, oB OnPass ${bPasses}x (arrival + DeadEnd)`);
    expect('StartBackward', Math.abs(vb + 300) < 1e-6 && Math.abs(back.x) < 1e-6 && sim.fired.filter((f) => f.to === 'relay_start').length === 1, `speed ${f1(vb)} (max 300), stopped at x ${f2(back.x)}, OnStart ${sim.fired.filter((f) => f.to === 'relay_start').length}x`);
    expect('OnNextPoint', sim.fired.filter((f) => f.to === 'relay_next').length === 4, `${sim.fired.filter((f) => f.to === 'relay_next').length}x (oM, oB, then oM, oA)`);
    expect('no errors', !sim.apiProblems().length, sim.apiProblems().join(' | ') || 'clean');
  }
  { // Stop / Resume / Toggle / Reverse
    const sim = await mk();
    sim.at(0.5, () => sim.input('Stop')); sim.at(1.0, () => sim.input('Resume'));
    sim.at(1.5, () => sim.input('Toggle')); sim.at(2.0, () => sim.input('Toggle'));
    sim.at(2.5, () => sim.input('Reverse'));
    sim.run(3);
    expect('Stop', Math.abs(vAt(sim, 'tr', 0.6, 0.9)) < 1e-9, `speed ${f1(vAt(sim, 'tr', 0.6, 0.9))}`);
    expect('Resume', Math.abs(vAt(sim, 'tr', 1.1, 1.4) - 200) < 1e-6, `speed ${f1(vAt(sim, 'tr', 1.1, 1.4))} (the old 200)`);
    expect('Toggle off', Math.abs(vAt(sim, 'tr', 1.6, 1.9)) < 1e-9, `speed ${f1(vAt(sim, 'tr', 1.6, 1.9))}`);
    expect('Toggle on (max)', Math.abs(vAt(sim, 'tr', 2.1, 2.4) - 300) < 1e-6, `speed ${f1(vAt(sim, 'tr', 2.1, 2.4))}`);
    expect('Reverse (keeps speed)', Math.abs(vAt(sim, 'tr', 2.6, 2.9) + 300) < 1e-6, `speed ${f1(vAt(sim, 'tr', 2.6, 2.9))}`);
  }
  { // speed inputs
    const sim = await mk();
    sim.at(0.2, () => sim.input('SetSpeed_0p5')); sim.at(0.6, () => sim.input('SetSpeedReal_1000'));
    sim.at(0.8, () => sim.input('SetSpeedDir_m1')); sim.at(1.2, () => sim.input('StartForward'));
    sim.at(1.25, () => sim.input('SetSpeedForwardModifier_0p5')); sim.at(1.6, () => sim.input('SetMaxSpeed_100')); sim.at(1.62, () => sim.input('StartForward'));
    sim.run(2);
    expect('SetSpeed 0.5', Math.abs(vAt(sim, 'tr', 0.3, 0.5) - 150) < 1e-6, `speed ${f1(vAt(sim, 'tr', 0.3, 0.5))} (0.5 x max 300)`);
    expect('SetSpeedReal 1000', Math.abs(vAt(sim, 'tr', 0.65, 0.78) - 300) < 1e-6, `speed ${f1(vAt(sim, 'tr', 0.65, 0.78))} (clamped to max)`);
    expect('SetSpeedDir -1', Math.abs(vAt(sim, 'tr', 0.85, 1.15) + 300) < 1e-6, `speed ${f1(vAt(sim, 'tr', 0.85, 1.15))}`);
    expect('SetSpeedForwardModifier 0.5', Math.abs(vAt(sim, 'tr', 1.3, 1.55) - 150) < 1e-6, `speed ${f1(vAt(sim, 'tr', 1.3, 1.55))} (forward x 0.5)`);
    expect('SetMaxSpeed 100', Math.abs(vAt(sim, 'tr', 1.7, 1.95) - 50) < 1e-6, `speed ${f1(vAt(sim, 'tr', 1.7, 1.95))} (StartForward to max 100, x 0.5)`);
  }
  { // TeleportToPathTrack, MoveToPathNode
    const sim = await mk({ speed: 0 });
    sim.at(0.2, () => sim.input('TeleportToPathTrack_oM'));
    sim.run(0.5);
    const tp = (sim.wallLog.get(sim.wall('tr')) || []).find((q) => q.t > 0.19 && q.how === 'teleport');
    expect('TeleportToPathTrack', tp && Math.abs(tp.x - 300) < 1e-6, `teleported to x ${f2(tp?.x)}`);
    sim.input('StartBackward'); sim.run(0.5); sim.input('MoveToPathNode_oM');
    sim.run(2);
    const end = xAt(sim, 'tr', sim.time);
    expect('MoveToPathNode', Math.abs(end.x - 300) < 1e-6 && sim.fired.filter((f) => f.to === 'relay_dest').length === 1, `stopped at x ${f2(end.x)}, OnArrivedAtDestinationNode ${sim.fired.filter((f) => f.to === 'relay_dest').length}x`);
  }
  { // SetSpeedDirAccel ramps at Manual Accel Speed when Change Velocity is linear
    const sim = await mk({ speed: 0, train: { out, velocityType: 1, accel: 100, decel: 100 } });
    sim.at(0.2, () => sim.input('SetSpeedDirAccel_1'));
    sim.run(3.5);
    const v1 = vAt(sim, 'tr', 1.0, 1.1), v3 = vAt(sim, 'tr', 3.3, 3.4);
    expect('SetSpeedDirAccel', v1 > 70 && v1 < 100 && Math.abs(v3 - 300) < 1, `speed ${f1(v1)} at 1 s, ${f1(v3)} at 3.3 s (ramp 100 u/s^2 to 300)`);
  }
  { // New Train Speed on a path_track: only with No User Control; instant / linear blend
    for (const [vt, flags, label] of [[0, 16, 'user control: ignored'], [0, 18, 'No User Control, instant'], [1, 18, 'No User Control, linear blend']]) {
      const sim = await new Sim(OPEN({ mSpeed: 400, max: 500, train: { spawnflags: flags, velocityType: vt } })).load();
      sim.run(2.4);
      const before = vAt(sim, 'tr', 0.3, 0.5), after = vAt(sim, 'tr', 1.55, 1.65);
      const want = flags & 2 ? 400 : 200;
      const blendOk = vt !== 1 || (before > 200 + 1 && before < 400);
      expect('path speed, ' + label, Math.abs(after - want) < 1 && blendOk, `before oM ${f1(before)}, after ${f1(after)} (want ${want})`);
    }
  }
  if (VERBOSE || fails.length) lines.forEach((l) => console.log('   ' + l));
  check('(4) dead end stop + OnPass again, StartForward/Backward/Toggle to max, Stop/Resume, Reverse, SetSpeed/Real/Dir/DirAccel/ForwardModifier, SetMaxSpeed, TeleportToPathTrack, MoveToPathNode, path_track speeds, OnStart/OnNextPoint/OnArrivedAtDestinationNode',
    !fails.length, fails.length ? fails.join(' ;; ') : `${lines.length} checks clean`);
}

const LOOP = () => ({ version: 2, inputs: {}, groups: [group({ names: ['blk'], pieces: BLOCK, loop: true, trains: { blk: train({ speed: 250, maxSpeed: 250 }) },
  nodes: [node('L0', [0, 0, 0], { out: relayed('L0') }), node('L1', [800, 0, 0]), node('L2', [800, 800, 0]), node('L3', [0, 800, 0])] })] });

async function s5() {
  console.log('\n(5) a closed loop with corners');
  const sim = await new Sim(LOOP()).load();
  sim.run(30);
  const log = sim.wallLog.get(sim.wall('blk')) || [];
  const onPath = (q) => Math.min(Math.abs(q.y) + (q.x < -1e-6 || q.x > 800 + 1e-6 ? 1 : 0), Math.abs(q.x - 800) + (q.y < -1e-6 || q.y > 800 + 1e-6 ? 1 : 0), Math.abs(q.y - 800), Math.abs(q.x));
  const off = Math.max(...log.map(onPath));
  const laps = sim.passes('L0') - 1;
  const sp = speeds(log).filter((s) => s.t > 0.2).map((s) => s.v);
  const chord = sp.filter((v) => v < 250 - 1e-6).length;   // ticks that cut a corner move a little less (a chord)
  check('(5a) the mover follows the square loop (on the path every tick), laps continuously at 250 u/s, OnPass at the start node each lap',
    off < 1e-6 && laps >= 2 && Math.max(...sp) < 250 + 1e-6 && chord <= laps * 4 + 4 && !sim.apiProblems().length,
    withApi(sim, `${log.length} placements, max distance off the path ${off.toExponential(1)}, ${laps} laps in 30 s (3200 u a lap), ${chord} corner ticks below 250 u/s`));
  // a player in the way on the second side: pushed along +y, let go at the corner (its +y speed taken off), never overlapping
  {
    const sim2 = await new Sim(LOOP()).load();
    const p = sim2.addPlayer(V(800, 300, 0));
    let worst = 0, cornerT = null, vyAfter = -Infinity;
    sim2.hooks.push((s) => {
      if (!s.thought) return;
      worst = Math.max(worst, s.overlap(p));
      const w = s.wall('blk');
      if (cornerT === null && w && w._pos.y >= 800 - 1e-6 && w._pos.x < 800) cornerT = s.time;
      if (cornerT !== null && s.time > cornerT + 2 * TICK && s.time < cornerT + 0.5) vyAfter = Math.max(vyAfter, p._vel.y);
    });
    sim2.run(7);
    check('(5b) a player pushed along a side is let go at the corner (his speed along that side taken off), never overlapping',
      p._scriptTp > 0 && cornerT !== null && vyAfter < 20 && worst <= 0.5 && !sim2.apiProblems().length,
      withApi(sim2, `pushes ${p._scriptTp}, corner at t=${cornerT?.toFixed(2)}, his +y speed after it ${f1(vyAfter)}, ended at (${f1(p._pos.x)}, ${f1(p._pos.y)}), worst overlap ${f2(worst)}`));
  }
}

async function s6() {
  console.log('\n(6) Teleport path_track: arriving at the one before it jumps there');
  const t = { version: 2, inputs: {}, groups: [group({ names: ['tp'], pieces: SLAB, nodes: [node('tA', [0, 0, 0]), node('tB', [300, 0, 0], { out: relayed('tB') }),
    node('tC', [300, 600, 0], { teleport: true, out: { OnTeleport: [{ target: 'relay_tele', input: 'Trigger', value: '', delay: 0, times: -1 }] } }), node('tD', [600, 600, 0])] })] };
  const sim = await new Sim(t).load();
  sim.run(3.5);
  const log = sim.wallLog.get(sim.wall('tp')) || [];
  const jump = log.find((q) => q.y > 1);
  const slid = log.some((q) => q.y > 1 && q.y < 599);
  const end = log[log.length - 1];
  check('(6) jumps from tB to tC by Teleport (no slide across), OnTeleport fires, then runs on to tD and stops',
    jump && jump.how === 'teleport' && !slid && sim.fired.some((f) => f.to === 'relay_tele') && Math.abs(end.x - 600) < 1e-6 && Math.abs(end.y - 600) < 1e-6 && !sim.apiProblems().length,
    withApi(sim, `first placement off the first side at (${f1(jump?.x)}, ${f1(jump?.y)}) by ${jump?.how}, slid across ${slid}, OnTeleport ${sim.fired.filter((f) => f.to === 'relay_tele').length}x, end (${f1(end.x)}, ${f1(end.y)})`));
}

async function s7() {
  console.log('\n(7) three paths in one script; inputs reach only their own movers; 64 random players, 90 s');
  const t = PP();
  t.groups.push(LOOP().groups[0]);
  t.groups[1].nodes = t.groups[1].nodes.map((n) => ({ ...n, pos: [n.pos[0] - 1200, n.pos[1] - 1000, 0] }));
  t.groups[1].tableLength = 3200;
  t.groups.push(group({ names: ['hw_wall1', 'hw_wall2'], pieces: SLAB, templated: ['hw_wall1', 'hw_wall2'], killAt: 700, trains: { hw_wall1: train({ speed: 300, maxSpeed: 300 }), hw_wall2: train({ speed: 300, maxSpeed: 300 }) },
    nodes: [node('hA', [-1000, 1000, 0]), node('hB', [-200, 1000, 0])] }));
  t.inputs = { Reverse_pp: [{ target: 'pp', cmd: 'Reverse' }], Stop_blk: [{ target: 'blk', cmd: 'Stop' }], Resume_blk: [{ target: 'blk', cmd: 'Resume' }], KillWalls: [], Kill_hw_wall2: [{ target: 'hw_wall2', cmd: 'Kill' }] };
  const sim = await new Sim(t).load();
  for (let i = 0; i < 64; i++) {
    let next = 0;
    sim.addPlayer(V(-1500 + rand() * 2200, -1300 + rand() * 2500, 0), (s, pl) => {
      if (s.time < next) return;
      next = s.time + 0.2 + rand() * 1.2;
      if (rand() < 0.2) { pl._ctl.wx = pl._ctl.wy = 0; } else { const a = rand() * Math.PI * 2; pl._ctl.wx = Math.cos(a); pl._ctl.wy = Math.sin(a); }
      if (rand() < 0.2) pl._ctl.jump = true;
    });
  }
  for (let k = 0; k < 58; k++) sim.at(1 + k * 1.5, () => sim.spawn(k % 2 ? 'hw_wall2' : 'hw_wall1'));
  let stopOk = true, ppMovedWhileBlkStopped = false, kill2 = null;
  sim.at(20, () => sim.input('Stop_blk'));
  sim.at(22, () => { const a = xAt(sim, 'blk', 20.5), b = xAt(sim, 'blk', 21.9); stopOk = a && b && a.x === b.x && a.y === b.y; const p1 = xAt(sim, 'pp', 20.5), p2 = xAt(sim, 'pp', 21.9); ppMovedWhileBlkStopped = p1 && p2 && p1.x !== p2.x; sim.input('Resume_blk'); });
  sim.at(29.9, () => { sim.input('Kill_hw_wall2'); kill2 = { w1: sim.walls().filter((e) => e._base === 'hw_wall1').length, w2: sim.walls().filter((e) => e._base === 'hw_wall2').length }; });
  let worst = 0, bad = 0, skipped = 0;
  sim.hooks.push((s) => {
    if (!s.thought) return;
    for (const p of s.players) {
      const o = s.overlap(p);
      if (o <= 0.5) continue;
      if (s.skipTick.get(p._slot) === s.tick) { skipped++; continue; }
      bad++; worst = Math.max(worst, o);
    }
  });
  sim.run(90);
  const ns = sim.thinkNs.slice(64).sort((a, b) => a - b);
  const med = ns[ns.length >> 1] / 1000;
  const pushes = sim.players.reduce((a, p) => a + p._scriptTp, 0);
  check('(7a) Stop_blk stops only the loop mover; Resume_blk restarts it; Kill_hw_wall2 removes only hw_wall2 copies',
    stopOk && ppMovedWhileBlkStopped && kill2 && kill2.w2 === 0 && kill2.w1 >= 1 && !sim.apiProblems().length,
    withApi(sim, `loop mover held still ${stopOk}, ping-pong kept moving ${ppMovedWhileBlkStopped}, after Kill_hw_wall2: hw_wall1 copies ${kill2?.w1}, hw_wall2 copies ${kill2?.w2}`));
  check('(7b) 64 random players among a ping-pong wall, a looping block and template walls: no overlap > 0.5 u after a think',
    bad === 0 && pushes > 0 && !sim.apiProblems().length,
    withApi(sim, `${pushes} pushes, overlaps > 0.5 u: ${bad} (worst ${f2(worst)}), left inside by a skipped push: ${skipped} player-ticks; script time per think median ${med.toFixed(0)} us`));
}

async function s8() {
  console.log('\n(8) round restart and script reload');
  const t = PP();
  t.groups.push(group({ names: ['hw'], pieces: SLAB, templated: ['hw'], killAt: 500, nodes: [node('hA', [0, 500, 0]), node('hB', [800, 500, 0])] }));
  const sim = await new Sim(t).load();
  sim.at(0.5, () => sim.spawn('hw'));
  sim.run(2);
  const ppEnt = sim.wall('pp');
  sim.roundRestart();
  sim.run(0.05);
  const afterRestart = xAt(sim, 'pp', sim.time), hwLeft = sim.walls().filter((e) => e._base === 'hw').length;
  sim.run(1);
  const moving = Math.abs(vAt(sim, 'pp', sim.time - 0.5, sim.time)) > 100;
  check('(8a) round restart: a placed mover keeps its entity and starts again at its path start; template copies are removed',
    ppEnt.IsValid() && sim.wall('pp') === ppEnt && afterRestart && Math.abs(afterRestart.x) < 15 && moving && hwLeft === 0 && !sim.apiProblems().length,
    withApi(sim, `placed mover still valid ${ppEnt.IsValid()}, x after restart ${f1(afterRestart?.x)}, moving ${moving}, template copies left ${hwLeft}`));
  sim.spawn('hw'); sim.run(0.5);
  let err = null;
  try { sim.scriptReload(); } catch (e) { err = e; }
  sim.run(1);
  check('(8b) script reload: the placed mover is kept and adopted again, the template copy removed, no errors',
    !err && ppEnt.IsValid() && ppEnt._adopted && sim.walls().filter((e) => e._base === 'hw').length === 0 && !sim.apiProblems().length,
    withApi(sim, err ? String(err) : `placed mover valid ${ppEnt.IsValid()} and adopted ${ppEnt._adopted}`));
}

async function smoke(file) {
  const t = JSON.parse(fs.readFileSync(file, 'utf8'));
  console.log('\n(smoke) ' + file + ': ' + t.groups.length + ' paths, ' + Object.keys(t.inputs).length + ' inputs');
  const sim = await new Sim(t).load();
  for (let i = 0; i < 8; i++) sim.addPlayer(V(rand() * 800, rand() * 1800, 0));
  for (const g of t.groups) g.templated.forEach((n, k) => sim.at(0.5 + k, () => sim.spawn(n)));
  Object.keys(t.inputs).forEach((n, k) => sim.at(2 + k * 0.7, () => sim.input(n)));
  sim.at(19, () => sim.input('KillWalls'));
  sim.run(20);
  const placed = t.groups.flatMap((g) => g.names.filter((n) => !g.templated.includes(n)));
  const adopted = placed.filter((n) => sim.ents.some((e) => e._base === n && e._adopted));
  const moved = [...sim.wallLog.values()].filter((l) => l.length > 10).length;
  check('(smoke) the tool\'s table runs: placed movers adopted, movers move, every input handled, no errors',
    adopted.length === placed.length && moved > 0 && !sim.apiProblems().length,
    withApi(sim, `placed ${placed.length}, adopted ${adopted.length}, movers that moved ${moved}`));
}

// ================================================================ run
const TABLE = (ARGS.find((a) => a.startsWith('table=')) || '').slice(6);
try {
  console.log(`scriptmover_sim: tools/scriptmover.js against the stand-in engine, seed ${SEED}`);
  if (TABLE) await smoke(TABLE);
  else {
  await s1(); await s2(); await s3(); await s4(); await s5(); await s6(); await s7(); await s8();
  }
} catch (e) {
  check('test harness', false, e.stack || String(e));
} finally {
  for (const f of TEMP) { try { fs.unlinkSync(f); } catch { /* ignore */ } }
}
const failed = results.filter((r) => !r.ok);
console.log(`\n${results.length - failed.length}/${results.length} checks passed` + (failed.length ? '; FAILED: ' + failed.map((r) => r.name.slice(0, 5)).join(', ') : ''));
process.exit(failed.length ? 1 : 0);
