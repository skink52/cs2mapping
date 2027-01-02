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
const KEYS = { FORWARD: 1, BACK: 2, LEFT: 4, RIGHT: 8, WALK: 16, DUCK: 32, JUMP: 64 };
const ONLY = (ARGS.find((a) => a.startsWith('only=')) || '').slice(5);     // only=9: just that scenario
const TRACE = ARGS.includes('trace');                                      // print the trajectories of the sloped scenarios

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

// ---------------------------------------------------------------- overlap of a convex piece and a player, found without the script's planes
// Separating axes, from the corners alone: every direction square to a corner triple, every corner pair x axis, and the axes themselves.
// That is more directions than the hull has, which can't hurt (each one only gives an upper bound of the depth, and the true ones are
// among them). Returns how deep the box is inside, <= 0 when apart. pc.verts from the table; anything the script derives is not used.
const SATDIRS = new WeakMap();
function hullOverlap(pc, r, h) {
  let dirs = SATDIRS.get(pc);
  if (!dirs) {
    const P = pc.verts, seen = new Set(), list = [], X = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], S = (a, b) => a.map((q, i) => q - b[i]);
    const add = (d) => {
      const l = Math.hypot(...d); if (l < 1e-2) return;
      let n = d.map((q) => q / l); if (n[0] < -1e-9 || (Math.abs(n[0]) < 1e-9 && (n[1] < -1e-9 || (Math.abs(n[1]) < 1e-9 && n[2] < 0)))) n = n.map((q) => -q);
      const k = n.map((q) => q.toFixed(6)).join(); if (seen.has(k)) return; seen.add(k);
      let lo = Infinity, hi = -Infinity; for (const q of P) { const m = n[0] * q[0] + n[1] * q[1] + n[2] * q[2]; lo = Math.min(lo, m); hi = Math.max(hi, m); }
      list.push([...n, lo, hi]);
    };
    const E = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
    E.forEach(add);
    for (let i = 0; i < P.length; i++) for (let j = i + 1; j < P.length; j++) {
      for (const e of E) add(X(S(P[j], P[i]), e));
      for (let k = j + 1; k < P.length; k++) add(X(S(P[j], P[i]), S(P[k], P[i])));
    }
    SATDIRS.set(pc, dirs = list);
  }
  let deep = Infinity;
  for (const [x, y, z, lo, hi] of dirs) {
    const c = x * r.x + y * r.y + z * (r.z + h / 2), e = HALF * (Math.abs(x) + Math.abs(y)) + Math.abs(z) * h / 2;
    deep = Math.min(deep, c + e - lo, hi - c + e);
    if (deep <= 0) return deep;
  }
  return deep;
}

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
    this.source = !!opt.source; this.traces = 0;      // source: movePlayerSource (ground snap, keys, ceilings) for the sloped scenarios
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
        // the last spot tried this tick decides: a sloped mover tries another place when the first one is in the world
        if (solid) sim.skipTick.set(tr.player._slot, sim.tick); else if (sim.skipTick.get(tr.player._slot) === sim.tick) sim.skipTick.delete(tr.player._slot);
        sim.traces++;
        return { fraction: 1, end: { ...tr.start }, didHit: solid, startedInSolid: solid, normal: V() };
      },
      GetAllPlayerControllers() { return sim.players.map((p) => p._ctlEnt); },
      DebugBox() {},
      DebugLine() {},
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
      _keys: 0, _yaw: opt.yaw || 0, _ground: pos.z <= 2, _jumped: false,          // _keys, _yaw: movePlayerSource only
      IsValid() { return this._ok; },
      GetAbsOrigin() { return { ...this._pos }; },
      GetAbsVelocity() { return { ...this._vel }; },
      GetEntityName() { return ''; },
      GetClassName() { return 'player'; },
      IsDucked() { return this._ducked; },
      IsDucking() { return false; },
      IsAlive() { return this._alive; },
      IsNoclipping() { return this._noclip; },
      GetGroundEntity() { return (sim.source ? this._ground : this._pos.z <= 0.01) ? sim.ents[0] : undefined; },
      IsInputPressed(b) { return !!(this._keys & b); },
      GetEyeAngles() { return { pitch: 0, yaw: this._yaw, roll: 0 }; },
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
    if (this.source) return this.movePlayerSource(p);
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

  // the highest world surface under the hull, no higher than z + 0.1
  floorUnder(q) {
    let z = 0;
    for (const b of this.boxes) if (q.x + HALF > b.mins[0] && q.x - HALF < b.maxs[0] && q.y + HALF > b.mins[1] && q.y - HALF < b.maxs[1] && b.maxs[2] <= q.z + 0.1) z = Math.max(z, b.maxs[2]);
    return z;
  }
  // Source SDK 2013's CGameMovement for the sloped scenarios: on the ground when the floor is within 2 u below and he rises slower than
  // 140 u/s (then no vertical speed, friction, accelerate, and StayOnGround puts him on the floor while he moves), else gravity and the
  // 30 u/s air accelerate. Keys and eye yaw as the script sees them. World boxes and the arena stop him axis by axis.
  movePlayerSource(p) {
    const c = p._ctl, dt = TICK, v = p._vel, q = p._pos, K = KEYS;
    p._ducked = !!c.duck;
    const f = (p._keys & K.FORWARD ? 1 : 0) - (p._keys & K.BACK ? 1 : 0), l = (p._keys & K.LEFT ? 1 : 0) - (p._keys & K.RIGHT ? 1 : 0), a = p._yaw * Math.PI / 180;
    let wx = Math.cos(a) * f - Math.sin(a) * l, wy = Math.sin(a) * f + Math.cos(a) * l; const wl = Math.hypot(wx, wy); if (wl) { wx /= wl; wy /= wl; }
    const max = WALK * (p._ducked ? 0.34 : p._keys & K.WALK ? 0.52 : 1);
    let ground = v.z <= 140 && q.z - this.floorUnder(q) <= 2;
    const jump = !!(p._keys & K.JUMP);
    if (ground && jump && !p._jumped) { v.z = JUMP; ground = false; }
    p._jumped = jump;
    if (ground) {
      v.z = 0;
      const sp = Math.hypot(v.x, v.y);
      if (sp > 0) { const ns = Math.max(0, sp - FRICTION * Math.max(sp, STOPSPEED) * dt); v.x *= ns / sp; v.y *= ns / sp; }
      if (wl) { const add = max - (v.x * wx + v.y * wy); if (add > 0) { const k = Math.min(ACCEL * max * dt, add); v.x += k * wx; v.y += k * wy; } }
    } else if (wl) { const add = Math.min(max, 30) - (v.x * wx + v.y * wy); if (add > 0) { const k = Math.min(12 * max * dt, add); v.x += k * wx; v.y += k * wy; } }
    const dz = ground ? 0 : v.z * dt - 0.5 * G * dt * dt; if (!ground) v.z -= G * dt;
    const h = p._ducked ? DUCK : STAND, A = this.arena, stuck = this.solidAt(q, h);
    for (const [ax, d] of [['x', v.x * dt], ['y', v.y * dt], ['z', dz]]) {
      if (!d) continue;
      const old = q[ax]; q[ax] += d;
      if (stuck || !this.solidAt(q, h)) continue;
      const b = this.boxHit(q, h), i = 'xyz'.indexOf(ax), lo = i === 2 ? 0 : HALF, hi = i === 2 ? h : HALF;
      q[ax] = b ? (d > 0 ? b.mins[i] - hi : b.maxs[i] + lo) : ax === 'z' ? 0 : d > 0 ? A[ax + '1'] - HALF : A[ax + '0'] + HALF;
      if ((q[ax] - old) * d < -1e-3) q[ax] = old;
      v[ax] = 0;
    }
    const fz = this.floorUnder(q);
    if (ground && Math.hypot(v.x, v.y) >= 1 && q.z - fz <= 18) q.z = fz;
    p._ground = v.z <= 140 && q.z - fz <= 2;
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
    const stubSrc = 'const s = globalThis.__smsim;\nexport const Instance = s.Instance, Entities = s.Entities, Console = s.Console;\nexport class CSPlayerPawn {}\nexport const CSInputs = ' + JSON.stringify(KEYS) + ';\nexport const CSDamageTypes = { CRUSH: 1 };\n';
    // the sloped scenarios are hundreds of short runs: their modules stay in memory
    const inMemory = (code) => 'data:text/javascript;base64,' + Buffer.from(code + '\n//' + this.id).toString('base64');
    const S = this.src, i = S.indexOf('// @scriptmover-begin'), j = S.indexOf('// @scriptmover-end');
    let src = S.slice(0, i) + '// @scriptmover-begin\nconst MOVER = ' + JSON.stringify(this.table) + ';\n' + S.slice(j);
    src = src.replace(/from\s+["']cs_script\/point_script["']/g, 'from ' + JSON.stringify(this.source ? inMemory(stubSrc) : pathToFileURL(stub).href));
    if (this.source) { try { await import(inMemory(src)); } catch (e) { this.errors.push('load: ' + (e.stack || e)); } return this; }
    fs.writeFileSync(stub, stubSrc);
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
      if (pc.mins && (p._pos.x - HALF - w._pos.x > pc.maxs[0] || p._pos.x + HALF - w._pos.x < pc.mins[0] || p._pos.y - HALF - w._pos.y > pc.maxs[1] || p._pos.y + HALF - w._pos.y < pc.mins[1])) continue;
      if (pc.verts && pc.verts.length >= 4 && pc.verts.every(Array.isArray)) { worst = Math.max(worst, hullOverlap(pc, V(p._pos.x - w._pos.x, p._pos.y - w._pos.y, p._pos.z - w._pos.z), h)); continue; }
      if (!pc.mins) continue;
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

// ================================================================ sloped pieces: ramps and holes of any shape
const RAD = Math.PI / 180;
const FAR = { x0: -6000, x1: 12000, y0: -2000, y1: 2000 };
const LONG = (speed, o = {}) => ({ version: 2, inputs: o.inputs || {}, groups: [group({ names: ['mv'], pieces: o.pieces, trains: { mv: train({ speed, maxSpeed: Math.max(speed, 1), dmg: o.dmg || 0 }) },
  nodes: o.nodes || [node('rA', [0, 0, 0]), node('rB', [o.length || 11000, 0, 0])] })] });
// a ramp whose toe is at x 0 (it drives toward +x) and whose crest is `height` over the floor. lip: a blunt upright toe; bury: toe below the floor
function wedge(deg, height, o = {}) {
  const z0 = -(o.bury || 0), zl = z0 + (o.lip || 0), back = -(height - zl) / Math.tan(deg * RAD), w = o.half || 96, x0 = o.x || 0, r = (q) => Math.round(q * 1000) / 1000;
  const prof = [[0, z0], ...(o.lip ? [[0, zl]] : []), [back, height], [back, z0]];
  const verts = prof.flatMap(([x, z]) => [[r(x + x0), -w, r(z)], [r(x + x0), w, r(z)]]);
  return { mins: [0, 1, 2].map((i) => Math.min(...verts.map((q) => q[i]))), maxs: [0, 1, 2].map((i) => Math.max(...verts.map((q) => q[i]))), verts };
}
const crestX = (pc) => Math.min(...pc.verts.map((q) => q[0]));
async function mover(speed, o) { return new Sim(LONG(speed, o), { arena: o.arena || FAR, boxes: o.boxes || [], source: true, src: o.src }).load(); }
// follow one player: his speeds at first contact and take-off, apex, worst overlap, and where he is against the mover
function follow(sim, p, base = 'mv') {
  const r = { contact: null, apex: 0, worst: 0, last: null, rows: [], skips: 0, solid: 0 };
  sim.hooks.push((s) => {
    if (!s.thought) return;
    const w = s.wall(base); if (!w) return;
    const o = s.overlap(p), skipped = s.skipTick.get(p._slot) === s.tick;
    const row = { t: s.time, x: p._pos.x, y: p._pos.y, z: p._pos.z, vx: p._vel.x, vy: p._vel.y, vz: p._vel.z, rx: p._pos.x - w._pos.x, ry: p._pos.y - w._pos.y, tp: p._scriptTp, o, skipped };
    if (skipped) r.skips++; else r.worst = Math.max(r.worst, o);
    if (s.solidAt(p._pos, p._ducked ? DUCK : STAND)) r.solid++;
    if (!r.contact && row.vx > 1 && (row.z > 2.1 || row.vz > 140)) r.contact = row;      // the tick a ramp has him off the floor (closer than 2 u the engine holds him on it)
    r.apex = Math.max(r.apex, row.z);
    r.rows.push(row);
  });
  return r;
}
function dump(label, r, every = 4, from = 0, n = 40) {
  if (!TRACE) return;
  console.log('   --- ' + label);
  const i0 = Math.max(0, r.rows.findIndex((q) => q.tp > 0) - 1);
  r.rows.slice(i0 + from).filter((_, i) => i % every === 0).slice(0, n).forEach((q) => console.log(`   t ${q.t.toFixed(3)} rel ${f1(q.rx)},${f1(q.ry)} z ${f2(q.z)} v ${f1(q.vx)},${f1(q.vy)},${f1(q.vz)} o ${f2(q.o)}${q.skipped ? ' SKIP' : ''}`));
}

async function s9() {
  console.log('\n(9) a ramp driven into a standing player: speed at contact and at the crest, apex, against the frictionless sum');
  const H = 48, toes = [['sharp toe', {}], ['toe buried 4 u', { bury: 4 }], ['4 u blunt lip', { lip: 4 }]];
  for (const [toe, o] of toes) {
    const bad = [], lines = []; let worst = 0;
    for (const deg of [15, 30, 45, 60]) {
      let lastApex = -1;
      for (const W of [100, 300, 600, 1000, 1500]) {
        const pc = wedge(deg, H, o), sim = await mover(W, { pieces: [pc] }), p = sim.addPlayer(V(200, 0, 0)), r = follow(sim, p);
        const s = Math.sin(deg * RAD), c = Math.cos(deg * RAD), want = { vx: W * s * s, vz: W * s * c }, uu = (W * c) ** 2 - 2 * G * H;
        const crest = crestX(pc) + HALF;
        let off = null;
        sim.hooks.push(() => { const q = r.rows[r.rows.length - 1]; if (!off && q && q.z > 1 && q.rx < crest && r.contact) off = q; });
        sim.run(200 / W + 3.5);
        dump(`${deg} deg ${W} u/s ${toe}`, r);
        const k = r.contact, end = r.rows[r.rows.length - 1];
        const label = `${deg}deg/${W}`;
        worst = Math.max(worst, r.worst);
        const tol = 0.05 * W + 15;
        if (o.lip && deg === 60 && W === 100) {       // can only be thrown 1.6 u: the blunt toe is a wall there, and pushes him along the floor
          if (r.apex > 2.5 || Math.abs(end.vx - W) > 12) bad.push(`${label} not pushed along the floor: z ${f1(r.apex)}, vx ${f1(end.vx)}`);
          lastApex = r.apex; lines.push(`${label}: pushed along`); continue;
        }
        if (!k || Math.abs(k.vx - want.vx) > tol || Math.abs(k.vz - want.vz) > tol) bad.push(`${label} contact v ${f1(k?.vx)},${f1(k?.vz)} want ${f1(want.vx)},${f1(want.vz)}`);
        if (uu > 0) {
          const u = Math.sqrt(uu), vz = u * s, vx = W - u * c, apex = H + vz * vz / (2 * G);
          if (!off || Math.abs(off.vz - vz) > tol + 10 || Math.abs(off.vx - vx) > tol + 10) bad.push(`${label} take-off v ${f1(off?.vx)},${f1(off?.vz)} want ${f1(vx)},${f1(vz)}`);
          if (Math.abs(r.apex - apex) > 0.12 * apex + 4) bad.push(`${label} apex ${f1(r.apex)} want ${f1(apex)}`);
          lines.push(`${label}: apex ${f1(r.apex)} (${f1(apex)})`);
        } else {
          const top = (W * c) ** 2 / (2 * G);
          if (r.apex > top + 6) bad.push(`${label} rose ${f1(r.apex)}, energy for ${f1(top)}`);
          lines.push(`${label}: rose ${f1(r.apex)} (${f1(top)}), then z ${f1(end.z)}`);
        }
        if (r.apex <= lastApex - 0.5) bad.push(`${label} apex ${f1(r.apex)} not above the slower ramp's ${f1(lastApex)}`);
        lastApex = r.apex;
        if (r.worst > 0.5 || r.solid || r.skips) bad.push(`${label} overlap ${f2(r.worst)} in world ${r.solid} skipped ${r.skips}`);
        if (sim.apiProblems().length) bad.push(sim.apiProblems().join(' | '));
      }
    }
    check(`(9${'abc'[toes.findIndex((q) => q[0] === toe)]}) ${toe}: 15/30/45/60 degrees at 100..1500 u/s, contact and take-off speed within 5 % + 15..25 u/s, apex within 12 % + 4 u, faster is higher, never inside`,
      !bad.length, bad.length ? bad.join(' ;; ') : `${lines.filter((_, i) => i % 5 > 0).join(', ')}; worst overlap ${f2(worst)}`);
  }
}

// where a player at relative x stands on the slope of wedge(deg, height): his lower front corner touches it
const onSlope = (deg, rx, o = {}) => -(rx - HALF) * Math.tan(deg * RAD) + (o.lip || 0) - (o.bury || 0);
const bounded = (verts) => ({ mins: [0, 1, 2].map((i) => Math.min(...verts.map((q) => q[i]))), maxs: [0, 1, 2].map((i) => Math.max(...verts.map((q) => q[i]))), verts });
// a quarter turn k times about z
const turnPc = (pc, k) => bounded(pc.verts.map((q) => { let [x, y] = q; for (let i = 0; i < k; i++) [x, y] = [-y, x]; return [x + 0, y + 0, q[2]]; }));
// a profile in x z, drawn out over y0..y1
const prism = (prof, y0, y1) => bounded(prof.flatMap(([x, z]) => [[x, y0, z], [x, y1, z]]));
const boxPc = (x0, y0, z0, x1, y1, z1) => ({ mins: [x0, y0, z0], maxs: [x1, y1, z1] });
const press = (p, k) => { p._keys = k; };
const lastRow = (r) => r.rows[r.rows.length - 1];
// one mover, one player, both followed for `seconds`
async function duo(W, o, at, seconds, po = {}, keys = 0) {
  const sim = await mover(W, o), p = sim.addPlayer(at, null, po), r = follow(sim, p);
  press(p, keys); sim.run(seconds);
  return { sim, p, r, e: lastRow(r) };
}
const report = (name, bad, lines) => check(name, !bad.length, (bad.length ? [bad.length + ' bad', ...bad.slice(0, 8)] : lines).join(' ;; '));
const broken = (sim, r) => r.worst > 0.5 || r.solid > 0 || r.skips > 0 || sim.apiProblems().length > 0;
const why = (sim, r) => `overlap ${f2(r.worst)}, in the world ${r.solid}, skipped ${r.skips} ${sim.apiProblems().join('|')}`;

async function s10() {
  console.log('\n(10) the launch is his: kept when the ramp stops, reverses or its path ends; LAUNCH = 2');
  const bad = [], lines = [];
  for (const how of ['Stop', 'Reverse', 'path end']) for (const [deg, W] of [[30, 700], [45, 600], [15, 1000]]) {
    const sim = await mover(W, { pieces: [wedge(deg, 96)], length: how === 'path end' ? 184 + W * 0.08 : 11000, inputs: { Stop: [{ target: 'mv', cmd: 'Stop' }], Reverse: [{ target: 'mv', cmd: 'Reverse' }] } });
    const p = sim.addPlayer(V(200, 0, 0)), r = follow(sim, p);
    let at = null, minVx = Infinity, prevX = null;
    sim.hooks.push((s) => {
      const q = lastRow(r), w = s.wall('mv'); if (!q) return;
      if (!at && how !== 'path end' && q.z > 12) { at = q; s.at(s.time, () => s.input(how)); }
      if (!at && how === 'path end' && prevX !== null && q.tp && w._pos.x === prevX) at = q;
      prevX = w._pos.x;
      if (at && q.t > at.t && q.vz > 0) minVx = Math.min(minVx, q.vx);
    });
    sim.run(3);
    dump(`${how} ${deg}/${W}`, r, 4);
    const apex = at ? at.z + at.vz ** 2 / (2 * G) : NaN;
    if (!at || minVx < at.vx - 6 || r.apex < apex - 3 || broken(sim, r)) bad.push(`${how} ${deg}/${W}: v ${f1(at?.vx)},${f1(at?.vz)} at z ${f1(at?.z)}, lowest vx after ${f1(minVx)}, apex ${f1(r.apex)} of ${f1(apex)}, ${why(sim, r)}`);
    lines.push(`${how} ${deg}/${W}: vx ${f1(at?.vx)} -> ${f1(minVx)}, apex ${f1(r.apex)} (${f1(apex)})`);
  }
  report('(10a) mover stopped dead / reversed / at its path end under a climbing player: he keeps his speed and flies on to the height it gives', bad, lines);
  const src = SRC.replace(/const LAUNCH = [\d.]+;/, 'const LAUNCH = 2;'), b2 = [], l2 = [];
  for (const [deg, W, H] of [[30, 700, 48], [45, 600, 48], [45, 250, 48], [30, 300, 48], [15, 800, 48], [30, 500, 300], [45, 500, 300], [15, 600, 200]]) {
    const run = async (sr) => { const o = await duo(W, { pieces: [wedge(deg, H)], src: sr }, V(200, 0, 0), 9); dump(`LAUNCH ${sr === SRC ? 1 : 2} ${deg}/${W}/${H}`, o.r, 8); return o; };
    const one = await run(SRC), two = await run(src), want = W * Math.sin(deg * RAD) * Math.cos(deg * RAD), top = Math.max(...two.r.rows.map((q) => q.vz));
    if (src === SRC || top > 2 * want + 15 || top < 2 * want - 40 || two.r.apex <= one.r.apex || broken(two.sim, two.r)) b2.push(`${deg}/${W} h ${H}: top vz ${f1(top)} want ${f1(2 * want)}, apex ${f1(two.r.apex)} against ${f1(one.r.apex)}, ${why(two.sim, two.r)}`);
    l2.push(`${deg}/${W} h ${H}: top vz ${f1(top)} (2 x ${f1(want)}), apex ${f1(one.r.apex)} -> ${f1(two.r.apex)}`);
  }
  report('(10b) LAUNCH = 2 gives twice the upward speed once, never more on a long ramp he comes down on again', b2, l2);
}

async function s11() {
  console.log('\n(11) slow and shallow ramps against the engine\'s ground snap');
  const bad = [], lines = []; let n = 0;
  for (const deg of [5, 10, 15, 30, 45]) for (const W of [10, 20, 50, 100, 200]) {
    n++;
    const { sim, r, e } = await duo(W, { pieces: [wedge(deg, 64)] }, V(60, 0, 0), 44 / W + 5);
    dump(`slow ${deg}/${W}`, r, 6);
    const rows = r.rows.filter((q) => q.t > 44 / W + 4), lo = Math.min(...rows.map((q) => q.z)), hi = Math.max(...rows.map((q) => q.z));
    let drops = 0; for (let i = 1; i < r.rows.length; i++) if (r.rows[i].z < r.rows[i - 1].z - 0.5) drops++;
    const off = Math.abs(e.z - Math.min(64, Math.max(0, onSlope(deg, e.rx))));
    if (off > 0.3 || e.z < 2 || hi - lo > 0.05 || Math.abs(e.vx - W) > 1 || drops > 1 || broken(sim, r)) bad.push(`${deg}/${W}: z ${f2(e.z)} (surface ${f2(onSlope(deg, e.rx))}), last second ${f2(lo)}..${f2(hi)}, vx ${f1(e.vx)}, drops ${drops}, ${why(sim, r)}`);
    lines.push(`${deg}/${W} z ${f1(e.z)}`);
  }
  report(`(11) ${n} ramps of 5..45 degrees at 10..200 u/s: he gets on, comes to rest on the slope and rides it (still for the last second, no hammering)`, bad, lines);
}

async function s12() {
  console.log('\n(12) ramps into players with the world in the way');
  const wall = { mins: [300, -400, 0], maxs: [420, 400, 3000] };
  const bad = [], lines = [];
  for (const deg of [15, 30, 45, 60]) for (const W of [100, 300, 600, 1500]) {
    const { sim, r, e } = await duo(W, { pieces: [wedge(deg, 96)], boxes: [wall], length: 300 }, V(270, 0, 0), 300 / W + 4);
    dump(`scoop ${deg}/${W}`, r, 3);
    const need = onSlope(deg, 284 - 300);
    if (r.apex < need - 1 || r.rows.some((q) => q.x > 284.01) || broken(sim, r)) bad.push(`${deg}/${W}: apex ${f1(r.apex)} (surface at the wall ${f1(need)}), end ${f1(e.x)},${f1(e.z)}, ${why(sim, r)}`);
    lines.push(`${deg}/${W} up ${f1(r.apex)}`);
  }
  report('(12a) back to a wall: scooped up it by 15..60 degree ramps at 100..1500 u/s, no push skipped, never in the wall', bad, lines);
  const b2 = [], l2 = [];
  for (const deg of [15, 30, 45, 60]) for (const W of [100, 300, 600, 1000]) {
    const { sim, r, e } = await duo(W, { pieces: [wedge(deg, 96)], boxes: [{ mins: [-2000, -400, 80], maxs: [9000, 400, 400] }] }, V(270, 0, 0), 270 / W + 2);
    dump(`ceiling ${deg}/${W}`, r, 5);
    if (e.rx < -40 || Math.abs(e.vx - W) > 0.1 * W + 10 || r.apex > 8.01 || broken(sim, r)) b2.push(`${deg}/${W}: rel x ${f1(e.rx)}, vx ${f1(e.vx)}, z up to ${f1(r.apex)}, ${why(sim, r)}`);
    l2.push(`${deg}/${W} rel x ${f1(e.rx)}`);
  }
  report('(12b) under an 80 u ceiling: pushed along ahead of the slope at its speed, never into the ceiling', b2, l2);
  const b3 = [], l3 = [];
  const cell = [wall, { mins: [100, -400, 76], maxs: [300, 400, 400] }, { mins: [100, 17, 0], maxs: [300, 200, 76] }, { mins: [100, -200, 0], maxs: [300, -17, 76] }];
  for (const [deg, W] of [[30, 200], [45, 600], [60, 300], [45, 1500]]) for (const dmg of [0, 10]) {
    const { sim, r, e } = await duo(W, { pieces: [wedge(deg, 96)], dmg, boxes: cell }, V(283, 0, 0), 700 / W + 3);
    dump(`walled in ${deg}/${W} dmg ${dmg}`, r, 4);
    const dm = sim.damage.length;
    if (!r.skips || r.solid || r.worst > 0.5 || (dmg ? !dm : dm) || e.o > 0.5 || sim.apiProblems().length) b3.push(`${deg}/${W} dmg ${dmg}: damage ${dm}, at the end ${f2(e.o)}, ${why(sim, r)}`);
    l3.push(`${deg}/${W} dmg ${dmg}: skipped ${r.skips}, damage x${dm}`);
  }
  report('(12c) walled in on every side: the push is skipped, crush damage if the train had any, never in the world, free once it has passed', b3, l3);
  const b4 = [];
  for (const deg of [30, 60]) {       // the script misses 6 ticks: the ramp then moves 0.1 s at once
    const sim = await mover(1500, { pieces: [wedge(deg, 96)], boxes: [{ mins: [300, -400, 0], maxs: [304, 400, 3000] }] }), p = sim.addPlayer(V(270, 0, 0)), r = follow(sim, p);
    sim.run(0.14); const think = sim.think; sim.think = null; sim.run(0.1); sim.think = think; sim.nextThink = sim.time; sim.run(1);
    if (r.rows.some((q) => q.x > 285) || r.solid) b4.push(`${deg}: got to x ${f1(Math.max(...r.rows.map((q) => q.x)))}, in the world ${r.solid}`);
  }
  report('(12d) a 0.1 s hitch at 1500 u/s does not push him through a 4 u wall', b4, ['stayed on his side']);
}

async function s13() {
  console.log('\n(13) joints between pieces');
  // the ramp of wedge(deg, H) cut in two across the slope (at f of its length), or along it
  const cut = (deg, H, f) => { const L = -H / Math.tan(deg * RAD); return [prism([[0, 0], [L * f, 0], [L * f, H * f]], -96, 96), prism([[L * f, 0], [L * f, H * f], [L, H], [L, 0]], -96, 96)]; };
  const halves = (deg, H) => { const L = -H / Math.tan(deg * RAD); return [prism([[0, 0], [L, H], [L, 0]], -96, 0), prism([[0, 0], [L, H], [L, 0]], 0, 96)]; };
  const bad = [], lines = [];
  for (const deg of [15, 30, 45, 60]) for (const W of [100, 300, 700, 1500]) {
    const a = await duo(W, { pieces: [wedge(deg, 64)] }, V(200, 0, 0), 200 / W + 2.5);
    for (const [nm, ps] of [['cut across', cut(deg, 64, 0.37)], ['cut along', halves(deg, 64)], ['short toe piece', cut(deg, 64, 0.05)]]) {
      const b = await duo(W, { pieces: ps }, V(200, 0, 0), 200 / W + 2.5);
      let dx = 0, dv = 0; a.r.rows.forEach((q, i) => { const o = b.r.rows[i]; dx = Math.max(dx, Math.abs(q.x - o.x), Math.abs(q.z - o.z)); dv = Math.max(dv, Math.abs(q.vx - o.vx)); });
      if (dx > 2.5 || broken(b.sim, b.r)) { bad.push(`${nm} ${deg}/${W}: up to ${f1(dx)} u, ${f1(dv)} u/s apart, ${why(b.sim, b.r)}`); dump(`${nm} ${deg}/${W} whole`, a.r, 2); dump(`${nm} ${deg}/${W} cut`, b.r, 2); }
      lines.push(dx);
    }
  }
  report('(13a) a ramp cut in two pieces throws him as the whole one does (15..60 degrees, 100..1500 u/s; cut across, along, and a sliver of a toe)', bad, [`${lines.length} runs, trajectories at most ${f2(Math.max(...lines))} u apart`]);
  const b2 = [], l2 = [];
  for (const [deg, W] of [[15, 150], [15, 330], [15, 400], [30, 400], [30, 600]]) {
    const L = 48 / Math.tan(deg * RAD), sim = await mover(W, { pieces: [wedge(deg, 48), boxPc(-L - 600, -96, 0, -L, 96, 48)] }), p = sim.addPlayer(V(200, 0, 0)), r = follow(sim, p);
    // too slow to be thrown up it: he walks up
    if (W === 150) p._brain = (s, q) => { q._yaw = 180; q._keys = q._pos.z > 4 && q._pos.x - (s.wall('mv')?._pos.x || 0) > -L - 300 ? KEYS.FORWARD : 0; };
    sim.run(200 / W + 3);
    dump(`deck ${deg}/${W}`, r, 6);
    const e = lastRow(r); let shove = 0;
    for (let i = 1; i < r.rows.length; i++) if (r.rows[i - 1].z > 20) shove = Math.max(shove, Math.abs(r.rows[i].vx - r.rows[i - 1].vx));
    if (Math.abs(e.z - 48) > 0.3 || e.rx > -L - 1 || Math.abs(e.vx - W) > 2 || shove > 60 || broken(sim, r)) b2.push(`${deg}/${W}: end rel ${f1(e.rx)} z ${f2(e.z)} vx ${f1(e.vx)}, largest speed step ${f1(shove)}, ${why(sim, r)}`);
    l2.push(`${deg}/${W} at rel ${f1(e.rx)}, largest speed step ${f1(shove)}`);
  }
  report('(13b) wedge followed by a box deck: up the slope, over the joint without a shove, and to rest on the deck', b2, l2);
}

async function s14() {
  console.log('\n(14) standing and walking on slopes');
  { // standing still
    const bad = [], lines = [];
    for (const [what, k, W] of [['parked', 0, 0], ['driving at him', 0, 200], ['moving away', 2, 200], ['moving sideways', 1, 200], ['moving away fast', 2, 700], ['moving sideways fast', 3, 700]]) for (const deg of [10, 30, 45]) {
      const d = -48 / Math.tan(deg * RAD) + HALF, a = k * 90 * RAD;
      const { sim, r, e } = await duo(W, { pieces: [turnPc(wedge(deg, 96, { half: 200 }), k)] }, V(d * Math.cos(a), d * Math.sin(a), 48.3), 3, { vel: V(W, 0, 0) });
      dump(`stand ${what} ${deg}`, r, 6, 0, 8);
      const s = r.rows[20], slid = Math.hypot(e.rx - s.rx, e.ry - s.ry);
      if (slid > 0.5 || Math.abs(e.z - s.z) > 0.2 || Math.abs(e.z - 48) > 3 || broken(sim, r)) bad.push(`${what} ${deg}: moved ${f1(e.rx - s.rx)},${f1(e.ry - s.ry)}, z ${f1(s.z)} -> ${f1(e.z)}, ${why(sim, r)}`);
      lines.push(`${what} ${deg}: ${f2(slid)}`);
    }
    report('(14a) standing on a walkable slope, parked or moving any way: no sliding, he rides it (u moved in 2.7 s)', bad, lines);
  }
  { // walking over a roof: up one side, 64 u of flat top, down the other
    const bad = [], lines = [];
    for (const deg of [10, 20, 30, 45]) {
      const H = 64, t = Math.tan(deg * RAD), L = H / t, pc = prism([[0, 0], [-L, H], [-L - 64, H], [-2 * L - 64, 0]], -400, 400);
      const surf = (rx) => Math.max(0, Math.min(H, -(rx - HALF) * t, (rx + HALF + 2 * L + 64) * t));
      for (const dir of [1, -1]) {
        const { sim, r, e } = await duo(0, { pieces: [pc] }, V(dir > 0 ? -2 * L - 264 : 200, 0, 0), (2 * L + 364) / 250 + 1, { yaw: dir > 0 ? 0 : 180 }, KEYS.FORWARD);
        const over = r.rows.filter((q) => q.rx < HALF - 8 && q.rx > -2 * L - 64 - HALF + 8);
        const slow = Math.min(...over.map((q) => Math.abs(q.vx))), fast = Math.max(...over.map((q) => Math.abs(q.vx))), hop = Math.max(...over.map((q) => q.z - surf(q.rx)));
        dump(`walk ${deg} dir ${dir}`, r, 4, 0, 60);
        if (slow < 225 || fast > 265 || hop > 1 || e.z > 0.1 || (dir > 0 ? e.rx < 80 : e.rx > -2 * L - 120) || broken(sim, r)) bad.push(`${deg} dir ${dir}: ${f1(slow)}..${f1(fast)} u/s, up to ${f2(hop)} u off the surface, end ${f1(e.rx)},${f1(e.z)}, ${why(sim, r)}`);
        lines.push(`${deg}: ${f1(slow)}..${f1(fast)} u/s, off the surface ${f2(hop)}`);
      }
      const x = -L / 2 + HALF, { sim, r, e } = await duo(0, { pieces: [pc] }, V(x, -350, onSlope(deg, x) + 0.2), 2.6, { yaw: 90 }, KEYS.FORWARD);
      const v = Math.max(...r.rows.map((q) => q.vy));
      if (Math.abs(e.rx - x) > 1 || v < 235 || v > 265 || Math.abs(e.ry + 350 - 650) > 60 || broken(sim, r)) bad.push(`across ${deg}: drifted ${f2(e.rx - x)}, ${f1(v)} u/s, went ${f1(e.ry + 350)}, ${why(sim, r)}`);
    }
    report('(14b) walking up, over the top, down and across a parked slope of 10..45 degrees at about 250 u/s, no hop, no catch at the toe', bad, lines);
  }
  { // walk key, duck, strafe, jump, parked and on a moving ramp
    const bad = [], lines = [], pc = wedge(30, 96, { half: 400 }), x = -60, z0 = onSlope(30, x);
    for (const [what, k, want, o] of [['walk key', KEYS.WALK | KEYS.FORWARD, 130, {}], ['ducked', KEYS.FORWARD, 85, { duck: true }], ['strafing right', KEYS.RIGHT, 250, { yaw: 180 }]]) for (const W of [0, 300]) {
      const { sim, r, e } = await duo(W, { pieces: [pc] }, V(x, -300, z0 + 0.2), 1.5, { yaw: 90, vel: V(W, 0, 0), ...o }, k);
      if (Math.abs(e.vy - want) > 0.06 * want || Math.abs(e.rx - x) > 1.5 || broken(sim, r)) bad.push(`${what} at ${W}: ${f1(e.vy)} want ${want}, drift ${f1(e.rx - x)}, ${why(sim, r)}`);
      lines.push(`${what} at ${W}: ${f1(e.vy)}`);
    }
    for (const W of [0, 300]) {
      const { sim, p, r } = await duo(W, { pieces: [pc] }, V(x, 0, z0 + 0.2), 0.5, { vel: V(W, 0, 0) }); press(p, KEYS.JUMP); sim.run(1.6);
      dump(`jump at ${W}`, r, 6);
      const e = lastRow(r), landed = r.rows.some((q) => q.t > 1.2 && Math.abs(q.z - z0) < 1), again = r.rows.some((q) => q.t > 1.5 && q.z - z0 > 2);
      if (r.apex - z0 < 50 || r.apex - z0 > 62 || !landed || again || Math.abs(e.rx - x) > 40 || broken(sim, r)) bad.push(`jump at ${W}: rose ${f1(r.apex - z0)}, landed ${landed}, again ${again}, moved ${f1(e.rx - x)}, ${why(sim, r)}`);
      lines.push(`jump at ${W}: rose ${f1(r.apex - z0)}, slid ${f1(e.rx - x)} u down on landing, no second hop while JUMP is held`);
    }
    report('(14c) walk key, ducked, strafing and jumping on a slope, parked and at 300 u/s', bad, lines);
  }
  { // too steep
    const bad = [], lines = [];
    for (const W of [0, 200]) {
      const z = onSlope(60, -70), { sim, r, e } = await duo(W, { pieces: [turnPc(wedge(60, 200, { half: 200 }), W ? 1 : 0)] }, W ? V(0, -70, z + 0.3) : V(-70, 0, z + 0.3), 1.5, { vel: V(W, 0, 0) });
      dump(`slide 60 at ${W}`, r, 6);
      const top = Math.max(...r.rows.map((q) => Math.hypot(W ? 0 : q.vx, q.vy, q.vz))), u = Math.sqrt(2 * G * z);
      if (e.z > 0.5 || Math.abs(top - u) > 0.08 * u || broken(sim, r)) bad.push(`at ${W}: z ${f1(e.z)}, reached ${f1(top)} u/s, without friction ${f1(u)}, ${why(sim, r)}`);
      lines.push(`at ${W}: slid to the floor, ${f1(top)} u/s (${f1(u)})`);
    }
    report('(14d) a 60 degree slope is no ground: he slides off it at the speed gravity gives', bad, lines);
  }
  { // a sloped piece with a low upright edge and a flat top, and one too high
    const bad = [], lines = [];
    for (const h of [8, 17, 24]) {
      const { sim, r, e } = await duo(0, { pieces: [prism([[0, 0], [0, h], [-200, h], [-240, 0]], -96, 96)] }, V(100, 0, 0), 1, { yaw: 180 }, KEYS.FORWARD), up = r.apex;
      if ((h <= 18 ? up < h || e.rx > -30 : up > 1 || e.rx < 15) || broken(sim, r)) bad.push(`ledge ${h}: z up to ${f1(up)}, x ${f1(e.rx)}, ${why(sim, r)}`);
      lines.push(`ledge ${h}: ${up > 1 ? 'stepped on' : 'stopped'}`);
    }
    report('(14e) low ledges of a sloped piece are stepped onto when walked into, a 24 u one is a wall', bad, lines);
  }
}

// a wall [-t/2, t/2] x [-96, 96] x [0, 176] minus a convex hole ((y, z) corners), as convex pieces: what is outside one of its edges after another
function holed(hole, t = 16, half = 96, top = 176) {
  const area = (P) => P.reduce((a, q, i) => { const n = P[(i + 1) % P.length]; return a + q[0] * n[1] - n[0] * q[1]; }, 0) / 2, r = (q) => Math.round(q * 1000) / 1000;
  const clip = (P, a, b, side) => {
    const d = (q) => side * ((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])), out = [];
    P.forEach((q, i) => { const n = P[(i + 1) % P.length], dq = d(q), dn = d(n); if (dq >= 0) out.push(q); if (dq * dn < 0) { const f = dq / (dq - dn); out.push([q[0] + (n[0] - q[0]) * f, q[1] + (n[1] - q[1]) * f]); } });
    return out;
  };
  const H = area(hole) > 0 ? hole : [...hole].reverse(), out = [];
  let rest = [[-half, 0], [half, 0], [half, top], [-half, top]];
  H.forEach((a, i) => {
    const b = H[(i + 1) % H.length], off = clip(rest, a, b, -1); rest = clip(rest, a, b, 1);
    if (off.length >= 3 && Math.abs(area(off)) > 0.5) out.push(bounded(off.flatMap(([y, z]) => [[-t / 2, r(y), r(z)], [t / 2, r(y), r(z)]])));
  });
  return out;
}
// how much room the player's outline has inside the hole at (y, z); < 0: he doesn't fit
function room(hole, y, z, h) {
  const turn = hole.reduce((s, q, i) => { const n = hole[(i + 1) % hole.length]; return s + q[0] * n[1] - n[0] * q[1]; }, 0) > 0 ? 1 : -1; let m = Infinity;
  hole.forEach((q, i) => { const n = hole[(i + 1) % hole.length], l = Math.hypot(n[0] - q[0], n[1] - q[1]); for (const cy of [y - HALF, y + HALF]) for (const cz of [z, z + h]) m = Math.min(m, turn * ((n[0] - q[0]) * (cz - q[1]) - (n[1] - q[1]) * (cy - q[0])) / l); });
  return m;
}
const HOLES = {
  'triangle, point up': { hole: [[-90, -20], [90, -20], [0, 170]], floor: 0 },
  'triangle, point down': { hole: [[0, 4], [90, 170], [-90, 170]], floor: 50 },
  diamond: { hole: [[0, 4], [88, 88], [0, 172], [-88, 88]], floor: 52 },
  'round (16 sides)': { hole: Array.from({ length: 16 }, (_, i) => [78 * Math.cos((i + 0.5) * Math.PI / 8), 84 + 78 * Math.sin((i + 0.5) * Math.PI / 8)]), floor: 50 },
};

async function s15() {
  console.log('\n(15) holes of any shape in a moving wall');
  const bad = [], lines = [];
  for (const [nm, { hole, floor }] of Object.entries(HOLES)) {
    let fit = 0, no = 0;
    for (const W of [150, 600, 1500]) for (const duck of [false, true]) for (let y = -72; y <= 72; y += 6) {
      const m = room(hole, y, floor, duck ? DUCK : STAND);
      if (Math.abs(m) < 0.4) continue;
      // on a floor at his own height all the way, so that only the wall acts on him
      const { sim, r, e } = await duo(W, { pieces: holed(hole), boxes: floor ? [{ mins: [-500, -300, 0], maxs: [11500, 300, floor] }] : [] }, V(200, y, floor), 260 / W + 0.3, { duck });
      const dx = Math.max(...r.rows.map((q) => Math.abs(q.x - 200))), who = `${nm} y ${y}${duck ? ' ducked' : ''} at ${W}`;
      if (m > 0) fit++; else no++;
      if ((m > 0 ? dx > 1 || Math.abs(e.y - y) > 1 : e.rx < 8) || broken(sim, r)) { bad.push(`${who}: ${m > 0 ? 'fits' : 'misses'} by ${f1(Math.abs(m))}, moved x ${f2(dx)} y ${f2(e.y - y)}, ended at rel x ${f1(e.rx)} z ${f1(e.z)}, ${why(sim, r)}`); dump(who, r, 1); }
    }
    lines.push(`${nm}: ${fit} fitted and passed, ${no} pushed (${holed(hole).length} pieces)`);
  }
  report('(15a) triangle up / down, diamond, round: players who fit pass with x changed < 1 u, the others are pushed along', bad, lines);
  const b2 = [], l2 = [];
  for (const [nm, { hole }] of Object.entries(HOLES)) for (const W of [0, 60, 300]) {
    const sim = await mover(W, { pieces: holed(hole, 1600) });
    const ps = [0, 1, 2, 3, 4, 5].map((i) => { let next = 0; return sim.addPlayer(V(-300 + i * 100, 0, 70), (s, q) => {
      if (s.time < next) return;
      next = s.time + 0.1 + rand() * 0.5; q._yaw = rand() * 360 - 180; q._keys = [1, 2, 4, 8, 5, 9, 0][Math.floor(rand() * 7)] | (rand() < 0.4 ? KEYS.JUMP : 0);
    }, { vel: V(W, 0, 0) }); });
    const rs = ps.map((q) => follow(sim, q)); let fast = 0, out = 0;
    sim.hooks.push((s) => { for (const q of ps) {
      const w = s.wall('mv'); if (!w) continue;
      if (Math.abs(q._pos.x - w._pos.x) > 750) { q._pos.x = w._pos.x; q._vel.x = W; continue; }        // back to the middle before he walks out of the end
      fast = Math.max(fast, Math.hypot(q._vel.x - W, q._vel.y)); if (room(hole, q._pos.y, q._pos.z, STAND) < -0.5) out++;
    } });
    sim.run(12);
    const worst = Math.max(...rs.map((r) => r.worst)), top = Math.max(...rs.map((r) => Math.max(...r.rows.slice(30).map((q) => q.vz)))), sk = rs.reduce((a, r) => a + r.skips, 0);
    if (worst > 0.5 || out || sk || fast > 420 + W || top > 310 || sim.apiProblems().length) b2.push(`${nm} at ${W}: overlap ${f2(worst)}, outside the hole ${out}, skips ${sk}, fastest ${f1(fast)} level ${f1(top)} up ${sim.apiProblems().join('|')}`);
    l2.push(`${nm} at ${W}: fastest ${f1(fast)} level, ${f1(top)} up`);
  }
  report('(15b) 6 players strafing and jumping inside each hole (a 1600 u long one, 0 / 60 / 300 u/s, 12 s): never outside its edges, never thrown', b2, l2);
  const b3 = [], l3 = [];
  for (const y of [-36, -20, 20, 36]) for (const W of [0, 200]) {
    const { sim, r, e } = await duo(W, { pieces: holed(HOLES['triangle, point down'].hole, 1200) }, V(0, y, 102), 2.5, { vel: V(W, 0, 0) });
    dump(`V from y ${y} at ${W}`, r, 4);
    if (Math.abs(e.y) > 2 || Math.abs(e.rx) > 3 || broken(sim, r)) b3.push(`from y ${y} at ${W}: ended y ${f1(e.y)} z ${f1(e.z)} rel x ${f1(e.rx)}, ${why(sim, r)}`);
    l3.push(`${y} at ${W} -> y ${f1(e.y)} z ${f1(e.z)}`);
  }
  report('(15c) landing on the steep edge of a V hole he slides to the middle and stays there', b3, l3);
  // ducked through a hole he can't stand in, and up inside it: CS:GO would have kept him ducked; here the never-solid wall passes him
  const b4 = [], l4 = [], small = [[0, 40], [70, 80], [0, 120], [-70, 80]];
  for (const W of [100, 300]) {
    const sim = await mover(W, { pieces: holed(small, 80), boxes: [{ mins: [-500, -300, 0], maxs: [11500, 300, 53] }] }), p = sim.addPlayer(V(200, 0, 53), null, { duck: true }), r = follow(sim, p);
    let up = false; sim.hooks.push((s) => { if (!up && s.wall('mv') && Math.abs(p._pos.x - s.wall('mv')._pos.x) < 6) { up = true; p._ctl.duck = false; } });
    sim.run(300 / W + 0.5);
    const e = lastRow(r), dx = Math.max(...r.rows.map((q) => Math.abs(q.x - 200))), v = Math.max(...r.rows.map((q) => Math.hypot(q.vx, q.vy, q.vz)));
    if (!up || dx > 1 || v > 20 || e.o > 0.5 || r.solid || sim.apiProblems().length) b4.push(`at ${W}: stood up ${up}, moved ${f1(dx)}, ${f1(v)} u/s, at the end overlap ${f2(e.o)}`);
    l4.push(`at ${W}: moved ${f2(dx)} u`);
  }
  report('(15d) standing up inside a diamond hole too low for it: not thrown out, the wall passes him', b4, l4);
}

async function s16() {
  console.log('\n(16) boxes and sloped pieces in one mover, and a crowd');
  { // a mixed mover's boxes behave as a box mover's do
    const bad = [], lines = [];
    const slab = boxPc(-4, -64, 0, 4, 64, 96), spare = bounded([[0, 300, 0], [30, 300, 0], [0, 330, 0], [0, 300, 30]]);       // a sloped piece out of the way
    for (const W of [0, 200, 900]) for (const [what, keys, yaw, y] of [['standing', 0, 0, 0], ['walking at it', KEYS.FORWARD, 180, 0], ['walking along it', KEYS.FORWARD, 90, -40], ['at its edge', 0, 0, 78]]) {
      const run = (pieces) => duo(W, { pieces }, V(150, y, 0), W ? 150 / W + 1.5 : 2, { yaw }, keys);
      const a = await run([slab]), b = await run([slab, spare]);
      let d = 0; a.r.rows.forEach((q, i) => { const o = b.r.rows[i]; d = Math.max(d, Math.hypot(q.x - o.x, q.y - o.y, q.z - o.z)); });
      if (d > 0.5 || broken(b.sim, b.r)) { bad.push(`${what} at ${W}: ${f2(d)} u apart, ${why(b.sim, b.r)}`); dump(`${what} ${W} box`, a.r, 3); dump(`${what} ${W} mixed`, b.r, 3); }
      lines.push(d);
    }
    report('(16a) a box in a mover that also has a sloped piece pushes and blocks as in a mover of boxes only', bad, [`${lines.length} runs, at most ${f2(Math.max(...lines))} u apart`]);
  }
  const LANES = [-1100, -750, -300, 100, 400, 750, 1100];
  const lane = (n, i, pieces, speed) => group({ names: [n], pieces, trains: { [n]: train({ speed, maxSpeed: speed }) }, nodes: [node(n + 'A', [-900, LANES[i], 0], { out: reverseAt() }), node(n + 'B', [900, LANES[i], 0], { out: reverseAt() })] });
  const shift = (pc, x, y) => bounded(pc.verts.map((q) => [q[0] + x, q[1] + y, q[2]]));
  const crowd = async (boxOnly) => {
    const L = 48 / Math.tan(30 * RAD), up = wedge(30, 48, { half: 90 }), steep = wedge(45, 64);
    const groups = [lane('ramp', 0, [steep, shift(turnPc(steep, 2), -128, 0)], 500), lane('roof', 1, [up, boxPc(-L - 100, -90, 0, -L, 90, 48), shift(turnPc(up, 2), -2 * L - 100, 0)], 250),
      lane('holes', 2, [...holed(HOLES['triangle, point down'].hole).map((q) => shift(q, 0, -97)), ...holed(HOLES['round (16 sides)'].hole).map((q) => shift(q, 0, 97))], 220),
      lane('slab', 3, SLAB, 300), lane('tri', 4, holed(HOLES['triangle, point up'].hole), 350), lane('plough', 5, [bounded([[60, 0], [-20, -90], [-20, 90]].flatMap(([x, y]) => [[x, y, 0], [x, y, 80]]))], 400), lane('steep', 6, [wedge(60, 90, { lip: 4 })], 450)];
    if (boxOnly) for (const g of groups) for (const n of g.names) g.pieces[n] = g.pieces[n].map((q) => ({ mins: q.mins, maxs: q.maxs }));
    const sim = await new Sim({ version: 2, inputs: {}, groups }, { arena: { x0: -1300, x1: 1300, y0: -1300, y1: 1300 }, source: true, boxes: [{ mins: [200, -760, 0], maxs: [260, -700, 200] }, { mins: [-600, -1120, 0], maxs: [-560, -1060, 200] }] }).load();
    for (let i = 0; i < 64; i++) {
      const y = LANES[i % 7]; let next = 0;
      const p = sim.addPlayer(V(-1200 + rand() * 2400, y - 80 + rand() * 160, 0), (s, q) => {
        if (Math.abs(q._pos.y - y) > 170) q._yaw = q._pos.y > y ? -90 : 90; else if (s.time >= next) q._yaw = rand() * 360 - 180;
        if (s.time < next) return;
        next = s.time + 0.2 + rand() * 1.2; q._ctl.duck = rand() < 0.15;
        q._keys = (rand() < 0.25 ? 0 : KEYS.FORWARD) | (rand() < 0.2 ? KEYS.JUMP : 0) | (rand() < 0.1 ? KEYS.LEFT : 0);
      });
      if (sim.solidAt(p._pos, STAND)) p._pos.x += 120;
    }
    const c = { sim, worst: 0, bad: 0, skipped: 0, solid: 0, apex: 0, where: {} };
    sim.hooks.push((s) => { if (s.thought) for (const p of s.players) {
      c.apex = Math.max(c.apex, p._pos.z); if (s.solidAt(p._pos, p._ducked ? DUCK : STAND)) c.solid++;
      const o = boxOnly ? 0 : s.overlap(p); if (o <= 0.5) continue;
      if (s.skipTick.get(p._slot) === s.tick) { c.skipped++; continue; }
      c.bad++; c.worst = Math.max(c.worst, o);
      const w = s.walls().sort((a, b) => Math.abs(a._pos.y - p._pos.y) - Math.abs(b._pos.y - p._pos.y))[0]; c.where[w._base] = (c.where[w._base] || 0) + 1;
      if (TRACE && c.bad < 16) console.log(`   overlap ${f2(o)} slot ${p._slot} t ${s.time.toFixed(3)} near ${w._base} rel ${f2(p._pos.x - w._pos.x)},${f2(p._pos.y - w._pos.y)},${f2(p._pos.z)} v ${f1(p._vel.x)},${f1(p._vel.y)},${f1(p._vel.z)} duck ${p._ducked} tp ${p._scriptTp}`);
    } });
    sim.run(boxOnly ? 30 : 75);
    const ns = sim.thinkNs.slice(128).sort((a, b) => a - b);
    c.med = (ns[ns.length >> 1] / 1000).toFixed(0); c.p99 = (ns[Math.floor(ns.length * 0.99)] / 1000).toFixed(0); c.pushes = sim.players.reduce((a, p) => a + p._scriptTp, 0);
    return c;
  };
  const a = await crowd(false), b = await crowd(true);
  check('(16b) 64 random players among ramps, a roof with a box deck, holed walls, a plough and a box wall for 75 s: no overlap > 0.5 u, never in the world',
    a.bad === 0 && a.solid === 0 && a.pushes > 1000 && !a.sim.apiProblems().length,
    withApi(a.sim, `${a.pushes} pushes, highest ${f1(a.apex)} u, overlaps > 0.5 u: ${a.bad} (worst ${f2(a.worst)}${a.bad ? ' ' + JSON.stringify(a.where) : ''}), in the world ${a.solid}, left inside by a skipped push: ${a.skipped} player-ticks; `
      + `script time per think median ${a.med} us, p99 ${a.p99} us; the same movers as bounding boxes (30 s, ${b.pushes} pushes): median ${b.med} us, p99 ${b.p99} us`));
}

async function s17() {
  console.log('\n(17) hand-written and malformed pieces');
  const v = wedge(30, 48).verts, run = (pieces) => duo(600, { pieces }, V(200, 0, 0), 1.5);
  const whole = await run([wedge(30, 48)]), bare = await run([{ verts: [...v].reverse() }]), extra = await run([{ verts: [...v, v[0], [-20, 0, 5], [-20, 96, 0]] }]);
  const far = (o) => Math.max(...whole.r.rows.map((q, i) => Math.hypot(q.x - o.r.rows[i].x, q.z - o.r.rows[i].z)));
  check('(17a) corners only (no mins / maxs), in any order, with doubled and inner points: the same ramp', far(bare) < 0.1 && far(extra) < 0.1 && whole.r.apex > 70 && !broken(bare.sim, bare.r) && !broken(extra.sim, extra.r), withApi(bare.sim, `apart by ${f2(far(bare))} and ${f2(far(extra))} u, apex ${f1(bare.r.apex)}`));
  const bad = [], lines = [], box = { mins: [-4, -64, 0], maxs: [4, 64, 96] };
  for (const [what, pc, push] of [['flat', { ...box, verts: [[-4, -64, 0], [4, -64, 0], [4, 64, 0], [-4, 64, 0], [0, 0, 0]] }, true], ['three corners', { ...box, verts: [[-4, -64, 0], [4, 64, 0], [4, 64, 96]] }, true],
    ['three corners, no bounds', { verts: [[-4, -64, 0], [4, 64, 0], [4, 64, 96]] }, true], ['no corners, no bounds', { verts: [] }, false], ['rubbish', { verts: [null, 'x', [1, NaN, 2]] }, false]]) {
    const { sim, r, e } = await run([pc]), said = sim.logs.filter((l) => /not a solid shape/.test(l)).length, moved = !!e && e.x > 300;
    if (said !== 1 || moved !== push || sim.apiProblems().length) bad.push(`${what}: ${said} log lines, pushed ${moved} ${sim.apiProblems().join('|')}`);
    lines.push(`${what}: ${push ? 'its bounds push' : 'left out'}`);
  }
  report('(17b) a malformed piece falls back to its bounds as a box (left out when it has none), with one log line', bad, lines);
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
  const all = { 1: s1, 2: s2, 3: s3, 4: s4, 5: s5, 6: s6, 7: s7, 8: s8, 9: s9, 10: s10, 11: s11, 12: s12, 13: s13, 14: s14, 15: s15, 16: s16, 17: s17 };
  for (const k of Object.keys(all)) if (!ONLY || ONLY === k) await all[k]();
  }
} catch (e) {
  check('test harness', false, e.stack || String(e));
} finally {
  for (const f of TEMP) { try { fs.unlinkSync(f); } catch { /* ignore */ } }
}
const failed = results.filter((r) => !r.ok);
console.log(`\n${results.length - failed.length}/${results.length} checks passed` + (failed.length ? '; FAILED: ' + failed.map((r) => r.name.slice(0, 5)).join(', ') : ''));
process.exit(failed.length ? 1 : 0);
