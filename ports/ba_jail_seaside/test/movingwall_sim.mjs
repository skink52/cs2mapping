// movingwall_sim.mjs - deterministic test of ba_jail_seaside's scripted hole-in-the-wall (scripts/movingwall.js).
//
// Loads the REAL scripts/movingwall.js unchanged (only its `from "cs_script/point_script"` import is pointed at a stand-in
// module, the way create/test/mock_point_script.mjs does it) and runs it against a small stand-in engine: wall func_brushes
// spawned by a fake point_template ForceSpawn, RunScriptInput dispatch, SetThink/SetNextThink at 64 tick, and kinematic
// player pawns (gravity 800, jump 301.99, walk 250 with Source-style friction/accelerate, 32x32x72 hull, 54 ducked).
// The arena is a box: floor z 320, side fences y -1576 / -1144, the closed end door at x -1510, the broken pit at x -1568..-1512
// (no floor over it; its trigger_teleport at z < 324 sends players to movingwall_teletarget). TracePlayer({start, player})
// reports startedInSolid when the hull at `start` leaves that box. Walls are never solid: only the script collides them.
// Every call the script makes is checked against create/test/point_script.d.ts.
//
// usage: node ports/ba_jail_seaside/test/movingwall_sim.mjs [seed=N] [verbose]
// Prints one PASS/FAIL line per check, exits 1 on any FAIL. Deterministic for a given seed.
//
// What it cannot tell you: anything CS2 does differently from this stand-in (Entity.Move smoothness on a func_brush, how
// pawn.Teleport feels every tick, the real TracePlayer, real player movement on edges/stairs, ducking in the air raising feet).
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL, fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(here, '..', '..', '..');
const SCRIPT = path.join(here, '..', 'scripts', 'movingwall.js');
const DTS = path.join(REPO, 'create', 'test', 'point_script.d.ts');
const ARGS = process.argv.slice(2);
const SEED = +((ARGS.find((a) => a.startsWith('seed=')) || 'seed=1').slice(5));
const VERBOSE = ARGS.includes('verbose');

// ---------------------------------------------------------------- world constants
const TICK = 1 / 64, G = 800, JUMP = 301.99, WALK = 250, ACCEL = 5.5, FRICTION = 5.2, STOPSPEED = 80;
const HALF = 16, STAND = 72, DUCK = 54;
const FLOOR = 320, PIT = [-1568, -1512], TELE_Z = 324, TELE_DEST = { x: -1631.89, y: -1360, z: 392 };
const Y_MIN = -1576, Y_MAX = -1144, DOOR_X = -1510, X_MIN = -2440;
const TEMPLATE_ORIGIN = { x: -2372.01, y: -1364, z: 424 };   // where the templates spawn the walls (the script moves them)
const PATH1 = { x: -2375.68, y: -1360, z: 416 }, PATH2 = { x: -1560, y: -1360, z: 416 };

// the wall table, read from the script itself (same data the script uses)
const SRC = fs.readFileSync(SCRIPT, 'utf8');
const MOVER = JSON.parse(SRC.slice(SRC.indexOf('@scriptmover-begin'), SRC.indexOf('// @scriptmover-end')).match(/const MOVER = ([\s\S]*);\s*$/)[1]);
const PIECES = MOVER.pieces;

// ---------------------------------------------------------------- point_script.d.ts: declared methods per class/interface
const DECL = {};
{
  const dts = fs.readFileSync(DTS, 'utf8');
  let cur = null;
  for (const line of dts.split('\n')) {
    let m = line.match(/^\s{4}(?:export )?(?:class|interface) (\w+)(?: extends (\w+))?/);
    if (m) { cur = DECL[m[1]] = { parent: m[2], methods: new Set() }; continue; }
    if (cur && /^\s{4}\}/.test(line)) { cur = null; continue; }
    if (cur && (m = line.match(/^\s{8}([A-Z]\w*)(?:<[^>]*>)?\(/))) cur.methods.add(m[1]);
  }
}
function declared(cls) { const s = new Set(); for (let c = cls; c && DECL[c]; c = DECL[c].parent) for (const k of DECL[c].methods) s.add(k); return s; }

// ---------------------------------------------------------------- helpers
const V = (x = 0, y = 0, z = 0) => ({ x, y, z });
let rs = SEED >>> 0;
function rand() { rs = (rs + 0x6D2B79F5) >>> 0; let t = rs; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }
const pick = (a) => a[Math.floor(rand() * a.length)];
const overPit = (x) => x >= PIT[0] && x <= PIT[1];
const hullH = (p) => (p._ducked ? DUCK : STAND);

// how deep the pawn's box is inside one of the wall's pieces (0 = clear)
function penetration(pos, h, wpos, pieces) {
  let worst = 0, which = -1;
  pieces.forEach((pc, i) => {
    const lo = [pos.x - HALF - wpos.x, pos.y - HALF - wpos.y, pos.z - wpos.z], hi = [pos.x + HALF - wpos.x, pos.y + HALF - wpos.y, pos.z + h - wpos.z];
    let d = Infinity;
    for (let a = 0; a < 3; a++) d = Math.min(d, Math.min(hi[a], pc.maxs[a]) - Math.max(lo[a], pc.mins[a]));
    if (d > worst) { worst = d; which = i; }
  });
  return { depth: worst, piece: which };
}

// ---------------------------------------------------------------- the stand-in engine
let simCount = 0;
class Sim {
  constructor(opt = {}) {
    this.id = ++simCount;
    this.tick = 0; this.time = 0;
    this.doorClosed = opt.doorClosed !== false;
    this.ping = opt.ping || 0;
    this.pitBroken = opt.pitBroken !== false;
    this.ents = []; this.players = []; this.events = [];
    this.inputs = new Map(); this.roundStart = []; this.reload = [];
    this.think = null; this.nextThink = null;
    this.problems = []; this.errors = []; this.logs = []; this.invalidCalls = [];
    this.notInApi = new Set(); this.missing = new Set();
    this.thinkNs = []; this.skipTick = new Map(); this.moves = 0; this.movesThisTick = 0;
    this.wallLog = new Map();   // ent -> [{tick, x, y, z, how}]
    this.hooks = [];            // functions(sim) run after each tick's think
    const p1 = opt.path1 || PATH1, p2 = opt.path2 || PATH2;
    this.addEnt('movingwall_path1', 'path_track', p1);
    this.addEnt('movingwall_path2', 'path_track', p2);
    this.addEnt('movingwall_teletarget', 'info_target', TELE_DEST);
    this.world = this.addEnt('', 'worldent', V());
    const sim = this;
    this.Instance = this.guard({
      SetThink(cb) { sim.think = cb; },
      SetNextThink(t) { sim.nextThink = t; },
      GetGameTime() { return sim.time; },
      OnScriptInput(name, cb) { sim.inputs.set(name, cb); },
      OnRoundStart(cb) { sim.roundStart.push(cb); },
      OnScriptReload(cfg) { sim.reload.push(cfg); },
      OnPlayerReset(cb) { sim.playerReset = cb; },
      OnPlayerDisconnect(cb) { sim.playerDisconnect = cb; },
      TraceBox(tr) { const s = tr.start; const solid = sim.solidAt(s, tr.maxs.z - tr.mins.z); return { fraction: 1, end: { ...s }, didHit: solid, startedInSolid: solid, normal: V() }; },
      GetAllPlayerControllers() { return sim.players.map((p) => p._ctlEnt); },
      TracePlayer(tr) {
        const pawn = tr.player, s = tr.start;
        const h = (tr.isDucked ?? pawn.IsDucked()) ? DUCK : STAND;
        const solid = sim.solidAt(s, h);
        if (solid) sim.skipTick.set(pawn._slot, sim.tick);
        return { fraction: 1, end: { ...s }, didHit: solid, startedInSolid: solid, normal: V() };
      },
      DebugBox() {},
    }, 'IPointScript');
    this.Entities = this.guard({ FindByName(n) { return sim.findByName(n); } }, 'IEntities');
    this.Console = this.guard({ Log(t) { sim.logs.push(String(t)); if (/error/i.test(String(t))) sim.errors.push(String(t)); if (VERBOSE) console.log('   [t=' + sim.time.toFixed(3) + '] ' + t); } }, 'IConsole');
  }

  // every method the script reaches is checked against the .d.ts; calls on removed entities are recorded
  guard(obj, cls) {
    const decl = declared(cls), sim = this;
    for (const k of Object.keys(obj)) if (/^[A-Z]/.test(k) && !decl.has(k)) throw new Error('stand-in defines ' + cls + '.' + k + ', not in point_script.d.ts');
    return new Proxy(obj, {
      get(t, k, r) {
        if (typeof k === 'string' && /^[A-Z]/.test(k)) {
          if (!decl.has(k)) sim.notInApi.add(cls + '.' + k);
          if (typeof t[k] !== 'function') { sim.missing.add(cls + '.' + k); return undefined; }
          if (t._ok === false && k !== 'IsValid') sim.invalidCalls.push(cls + '.' + k + ' on removed ' + (t._name || '?') + ' at t=' + sim.time.toFixed(3));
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
      SetEntityName(n) { this._name = n; this._adopted = true; },
      Teleport(nv) { sim.entMoved(this, nv, 'teleport'); },
      Move(nv) { sim.entMoved(this, nv, 'move'); },
      Remove() { this._ok = false; this._removedAt = sim.time; },
    };
    const g = this.guard(e, cls === 'func_brush' ? 'BaseModelEntity' : 'Entity');
    e._proxy = g;
    this.ents.push(g);
    return g;
  }

  entMoved(e, nv, how) {
    if (!e._ok) return;
    if (nv.position) e._pos = { ...nv.position };
    if (nv.velocity) e._vel = { ...nv.velocity };
    if (e._cls === 'func_brush') {
      this.moves++; this.movesThisTick++;
      if (!this.wallLog.has(e._proxy)) this.wallLog.set(e._proxy, []);
      this.wallLog.get(e._proxy).push({ tick: this.tick, time: this.time, ...e._pos, how });
    }
  }

  findByName(n) {
    if (n.includes('*')) { const re = new RegExp('^' + n.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*') + '$'); return this.ents.filter((e) => e._ok && re.test(e._name)); }
    return this.ents.filter((e) => e._ok && e._name === n);
  }

  // point_template movingwall_tempK ForceSpawn: a never-solid func_brush named movingwall_wallK
  forceSpawn(k) {
    const name = 'movingwall_wall' + k;
    return this.addEnt(name, 'func_brush', TEMPLATE_ORIGIN, { _base: name, _spawned: true, _spawnedAt: this.time });
  }
  walls() { return this.ents.filter((e) => e._ok && e._cls === 'func_brush'); }
  liveWalls() { return this.walls().filter((e) => e._adopted); }

  addPlayer(pos, brain = null, opt = {}) {
    const sim = this, slot = this.players.length;
    const p = {
      _name: 'player' + slot, _cls: 'player', _slot: slot, _pos: { ...pos }, _vel: opt.vel ? { ...opt.vel } : V(), _ok: true, _alive: true, _noclip: false,
      _ducked: !!opt.duck, _ctl: { wx: 0, wy: 0, jump: false, duck: !!opt.duck }, _brain: brain, _scriptTp: 0, _trigTp: 0, _scriptTpTicks: [],
      IsValid() { return this._ok; },
      GetAbsOrigin() { return { ...this._pos }; },
      GetAbsVelocity() { return { ...this._vel }; },
      GetEntityName() { return ''; },
      GetClassName() { return 'player'; },
      IsDucked() { return this._ducked; },
      IsDucking() { return false; },
      IsAlive() { return this._alive; },
      IsNoclipping() { return this._noclip; },
      GetGroundEntity() { return (!(sim.pitBroken && overPit(this._pos.x)) && this._pos.z <= FLOOR + 0.01) ? sim.world : undefined; },
      IsInputPressed(b) { return (b & 64) ? !!this._ctl.jumpDown : false; },
      GetPlayerController() { return this._ctlEnt; },
      // a velocity-only Teleport (the script taking a stopped wall's carry back off) is not a push
      Teleport(nv) { if (nv.velocity) this._vel = { ...nv.velocity }; if (nv.position) { this._pos = { ...nv.position }; this._scriptTp++; this._scriptTpTicks.push(sim.tick); } },
      Move(nv) { if (nv.velocity) this._vel = { ...nv.velocity }; if (nv.position) { this._pos = { ...nv.position }; this._scriptTp++; this._scriptTpTicks.push(sim.tick); } },
    };
    const pawn = this.guard(p, 'CSPlayerPawn');
    const ctl = this.guard({ _ok: true, IsValid() { return true; }, GetPlayerPawn() { return pawn; }, GetPlayerSlot() { return slot; } }, 'CSPlayerController');
    p._ctlEnt = ctl;
    this.players.push(pawn);
    return pawn;
  }

  // the hull with its feet at s is outside the arena box (the only world there is here)
  solidAt(s, h) {
    const e = 1e-4;
    if (s.y - HALF < Y_MIN - e || s.y + HALF > Y_MAX + e) return true;
    if (s.x - HALF < X_MIN - e) return true;
    if (this.doorClosed && s.x + HALF > DOOR_X + e) return true;
    if (!(this.pitBroken && overPit(s.x)) && s.z < FLOOR - 1e-3) return true;
    return false;
  }

  movePlayer(p) {
    if (!p._alive || p._noclip) return;
    if (p._brain) p._brain(this, p);
    const c = p._ctl, dt = TICK, v = p._vel;
    p._ducked = !!c.duck;
    const noFloor = this.pitBroken && overPit(p._pos.x);
    let ground = !noFloor && p._pos.z <= FLOOR + 0.01 && v.z <= 0;
    if (ground) {
      p._pos.z = FLOOR; v.z = 0;
      const sp = Math.hypot(v.x, v.y);
      if (sp > 0) { const ns = Math.max(0, sp - FRICTION * Math.max(sp, STOPSPEED) * dt); v.x *= ns / sp; v.y *= ns / sp; }
      const wl = Math.hypot(c.wx, c.wy);
      if (wl > 0) {
        const dx = c.wx / wl, dy = c.wy / wl, cur = v.x * dx + v.y * dy, add = WALK - cur;
        if (add > 0) { const a = Math.min(ACCEL * WALK * dt, add); v.x += a * dx; v.y += a * dy; }
      }
      if (c.jump) { v.z = JUMP; ground = false; }
    }
    c.jump = false;
    if (!ground) { p._pos.z += v.z * dt - 0.5 * G * dt * dt; v.z -= G * dt; }
    p._pos.x += v.x * dt; p._pos.y += v.y * dt;
    // the world
    if (p._pos.y < Y_MIN + HALF) { p._pos.y = Y_MIN + HALF; v.y = Math.max(0, v.y); }
    if (p._pos.y > Y_MAX - HALF) { p._pos.y = Y_MAX - HALF; v.y = Math.min(0, v.y); }
    if (p._pos.x < X_MIN + HALF) { p._pos.x = X_MIN + HALF; v.x = Math.max(0, v.x); }
    if (this.doorClosed && p._pos.x > DOOR_X - HALF) { p._pos.x = DOOR_X - HALF; v.x = Math.min(0, v.x); }
    const noFloor2 = this.pitBroken && overPit(p._pos.x);
    if (noFloor2 && p._pos.z < TELE_Z) { p._pos = { ...TELE_DEST }; p._vel = V(); p._trigTp++; p._trigTpAt = this.time; }
    else if (!noFloor2 && p._pos.z < FLOOR) { p._pos.z = FLOOR; v.z = Math.max(0, v.z); }
  }

  at(t, fn) { this.events.push({ t, fn, n: this.events.length }); }
  input(name) {
    const cb = this.inputs.get(name);
    if (!cb) { this.problems.push('RunScriptInput ' + name + ': the script has no handler'); return; }
    try { cb({}); } catch (e) { this.errors.push('input ' + name + ': ' + (e.stack || e)); }
  }
  spawnWall(k) { const e = this.forceSpawn(k); this.input('WallSpawned'); return e; }   // OnEntitySpawned -> RunScriptInput WallSpawned
  killWalls() { this.input('KillWalls'); for (const e of this.findByName('movingwall_wall*')) e.Remove(); }   // relay: script input, Kill movingwall_wall*
  roundRestart() {
    for (const e of this.ents) if (e._spawned && e._ok) { e._ok = false; e._removedAt = this.time; }   // spawned entities go with the round
    for (const cb of this.roundStart) { try { cb(); } catch (e) { this.errors.push('OnRoundStart: ' + (e.stack || e)); } }
  }
  // the map's random spawner: every `period` s PickRandom -> one template ForceSpawn + WallSpawned; WallSpeed_<speed> 0.5 s later
  driver({ first = 1, period = 3, speeds = [200, 400, 500], until = Infinity } = {}) {
    const go = (t) => {
      if (t > until) return;
      this.at(t, () => { const k = 1 + Math.floor(rand() * 6); this.spawnWall(k); });
      this.at(t + 0.5, () => this.input('WallSpeed_' + pick(speeds)));
      this.at(t + period - 1e-9, () => go(t + period));
    };
    go(first);
  }

  async load() {
    const tmp = os.tmpdir();
    globalThis.__mwsim = { Instance: this.Instance, Entities: this.Entities, Console: this.Console };
    this.mw = globalThis.__mwsim;
    const stub = path.join(tmp, `mwsim_stub_${process.pid}_${this.id}.mjs`);
    fs.writeFileSync(stub, 'const s = globalThis.__mwsim;\nexport const Instance = s.Instance, Entities = s.Entities, Console = s.Console;\nexport class CSPlayerPawn {}\nexport const CSInputs = { JUMP: 1 << 6 };\n');
    let src = SRC.replace(/from\s+["']cs_script\/point_script["']/g, 'from ' + JSON.stringify(pathToFileURL(stub).href));
    if (src === SRC) throw new Error('import line of movingwall.js not found');
    // simulated ping: checks (1)-(8) and (T) run the script with it off (as released); (9) sets it
    const pinged = src.replace(/^let SIM_PING = [\d.]+;/m, 'let SIM_PING = ' + (this.ping || 0) + ';');
    if (!/^let SIM_PING = [\d.]+;/m.test(src)) throw new Error('SIM_PING line of movingwall.js not found');
    src = pinged;
    if (this.ping) {
      const probe = src.replace('    walls = alive;\n', '    walls = alive; globalThis.__mwsim.probe = { walls, pending };\n');
      if (probe === src) throw new Error('probe point "walls = alive;" of movingwall.js not found');
      src = probe;
    }
    const file = path.join(tmp, `mwsim_script_${process.pid}_${this.id}.mjs`);
    fs.writeFileSync(file, src);
    TEMP.push(stub, file);
    try { await import(pathToFileURL(file).href); } catch (e) { this.errors.push('load: ' + (e.stack || e)); }
    return this;
  }

  step() {
    this.tick++; this.time = this.tick * TICK; this.movesThisTick = 0;
    // map I/O due this tick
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
  runUntil(pred, maxSeconds) { const n = Math.round(maxSeconds / TICK); for (let i = 0; i < n; i++) { this.step(); if (pred(this)) return true; } return false; }

  // deepest wall overlap of a pawn right now
  overlap(p) {
    let worst = { depth: 0 };
    for (const w of this.liveWalls()) {
      const r = penetration(p._pos, hullH(p), w._pos, PIECES[w._base]);
      if (r.depth > worst.depth) worst = { ...r, wall: w._base };
    }
    return worst;
  }
  // where the script collides a wall (ping runs draw it behind that): null if not tracked or past its end
  truth(ent) { const w = (this.mw.probe?.walls || []).find((x) => x.ent === ent); return w && !w.dead ? w.pos : null; }
  serverPos(p) {
    const q = this.mw.probe?.pending?.get(p._slot);
    const o = { ...p._pos };
    if (q) for (const c of q) { const age = this.time - c.t0; o.x += c.dp.x + c.dv.x * age; o.y += c.dp.y + c.dv.y * age; o.z += c.dp.z + c.dv.z * age; }
    return o;
  }
  truthOverlap(p, at = p._pos) {
    let worst = { depth: 0 };
    for (const w of this.mw.probe?.walls || []) {
      if (w.dead) continue;
      const r = penetration(at, hullH(p), w.pos, PIECES[w.name]);
      if (r.depth > worst.depth) worst = { ...r, wall: w.name, wpos: w.pos };
    }
    return worst;
  }
  apiProblems() {
    return [...[...this.notInApi].map((k) => 'call outside point_script.d.ts: ' + k), ...[...this.missing].map((k) => 'stand-in lacks ' + k),
      ...this.invalidCalls.slice(0, 5), ...this.errors.slice(0, 5), ...this.problems.slice(0, 5)];
  }
}
const TEMP = [];

// ---------------------------------------------------------------- reporting
const results = [];
function check(name, ok, detail) { results.push({ name, ok, detail }); console.log((ok ? 'PASS ' : 'FAIL ') + name + (detail ? '  -- ' + detail : '')); }
const f1 = (x) => (Math.round(x * 10) / 10).toFixed(1);
const f2 = (x) => (Math.round(x * 100) / 100).toFixed(2);
function cleanCheck(name, sim) { const pr = sim.apiProblems(); check(name + ': no script errors / calls outside the .d.ts / calls on removed entities', !pr.length, pr.join(' | ') || 'clean'); }

// hole geometry (relative to the wall origin) and the player y/z windows that fit it
function holeOf(name) {
  const ps = PIECES[name];
  // brute force: find the y,z cell not covered by any piece, inside the wall's box
  const box = { y0: Math.min(...ps.map((p) => p.mins[1])), y1: Math.max(...ps.map((p) => p.maxs[1])), z0: Math.min(...ps.map((p) => p.mins[2])), z1: Math.max(...ps.map((p) => p.maxs[2])) };
  const ys = [...new Set(ps.flatMap((p) => [p.mins[1], p.maxs[1]]))].sort((a, b) => a - b);
  const zs = [...new Set(ps.flatMap((p) => [p.mins[2], p.maxs[2]]))].sort((a, b) => a - b);
  const free = (y, z) => !ps.some((p) => y > p.mins[1] && y < p.maxs[1] && z > p.mins[2] && z < p.maxs[2]);
  let best = null;
  for (let i = 0; i < ys.length - 1; i++) for (let j = 0; j < zs.length - 1; j++) {
    const y = (ys[i] + ys[i + 1]) / 2, z = (zs[j] + zs[j + 1]) / 2;
    if (free(y, z)) {
      // grow over neighbouring free cells
      let y0 = ys[i], y1 = ys[i + 1], z0 = zs[j], z1 = zs[j + 1];
      if (!best || (y1 - y0) * (z1 - z0) > (best.y1 - best.y0) * (best.z1 - best.z0)) best = { y0, y1, z0, z1 };
    }
  }
  // the free cell may extend below the floor-level bottom of the wall (wall6's slot): clamp to the box
  if (best) { best.z0 = Math.max(best.z0, box.z0); }
  return best;
}

// ================================================================ scenarios
const WALLNAMES = [1, 2, 3, 4, 5, 6];
const SPEEDS = [200, 400, 500];
const LANE_Y = -1360;   // y rel 0: solid on every wall at standing height

async function s1() {
  console.log('\n(1) a player standing still (or running at the front face) in front of a wall is pushed into the pit');
  let worstAll = 0, fails = [];
  for (const k of WALLNAMES) for (const sp of SPEEDS) for (const mode of ['still', 'running']) {
    const sim = await new Sim().load();
    const p = sim.addPlayer(V(-2050, LANE_Y, FLOOR), mode === 'running' ? (s, pl) => { pl._ctl.wx = -1; } : null);
    let worst = 0, pushedAt = null, firstX = p._pos.x, minRel = Infinity;
    sim.hooks.push((s) => {
      if (!s.thought) return;
      const o = s.overlap(p); worst = Math.max(worst, o.depth);
      if (pushedAt === null && p._scriptTp) pushedAt = s.time;
    });
    sim.at(0.1, () => sim.spawnWall(k));
    sim.at(0.1, () => sim.input('WallSpeed_' + sp));
    sim.run(802 / sp + 1.5);
    const ok = p._scriptTp > 0 && p._trigTp >= 1 && worst <= 0.5 && !sim.apiProblems().length;
    worstAll = Math.max(worstAll, worst);
    if (!ok) fails.push(`wall${k}@${sp} ${mode}: pushes ${p._scriptTp}, pit teleports ${p._trigTp}, worst overlap ${f2(worst)}, x ${f1(p._pos.x)}; ${sim.apiProblems().join(' | ')}`);
  }
  check('(1) 6 walls x 3 speeds x (still, running into the front): pushed, reaches the pit / teleported, never overlapping > 0.5 u after a think',
    !fails.length, fails.length ? fails.slice(0, 4).join(' ;; ') : `36 runs, worst overlap after a think ${f2(worstAll)} u`);
}

async function s2() {
  console.log('\n(2) a player in the hole passes through without being pushed');
  const h1 = holeOf('movingwall_wall1'), h6 = holeOf('movingwall_wall6');
  const wz = PATH1.z;   // the wall origin rides the path at z 416 (the template had it at 424: the -8 offset)
  console.log(`   wall1 hole: y rel ${f2(h1.y0)}..${f2(h1.y1)}, z rel ${f2(h1.z0)}..${f2(h1.z1)} -> world y ${f2(PATH1.y + h1.y0)}..${f2(PATH1.y + h1.y1)}, z ${f2(wz + h1.z0)}..${f2(wz + h1.z1)} (sill ${f2(wz + h1.z0 - FLOOR)} u above the floor, ${f2(h1.z1 - h1.z0)} u tall)`);
  console.log(`   wall6 hole: y rel ${f2(h6.y0)}..${f2(h6.y1)}, z rel ${f2(h6.z0)}..${f2(h6.z1)} -> world y ${f2(PATH1.y + h6.y0)}..${f2(PATH1.y + h6.y1)}, z ${f2(wz + h6.z0)}..${f2(wz + h6.z1)} (top ${f2(wz + h6.z1 - FLOOR)} u above the floor: crouch only)`);
  const apex = JUMP / G;   // time to the top of a jump; the wall should be centred on the player then
  const cases = [];
  for (const sp of SPEEDS) {
    cases.push({ wall: 1, sp, how: 'crouch-jump', y: PATH1.y + (h1.y0 + h1.y1) / 2 });
    cases.push({ wall: 1, sp, how: 'crouch-jump, 6 u off centre', y: PATH1.y + (h1.y0 + h1.y1) / 2 + 6 });
    cases.push({ wall: 6, sp, how: 'crouch', y: PATH1.y + (h6.y0 + h6.y1) / 2 });
    cases.push({ wall: 6, sp, how: 'crouch, 8 u off centre', y: PATH1.y + (h6.y0 + h6.y1) / 2 - 8 });
  }
  const fails = [], lines = [];
  for (const c of cases) {
    const sim = await new Sim().load();
    const px = -2000;
    let jumped = false, prevWx = null, spEst = c.sp;
    const brain = (s, pl) => {
      if (c.wall === 6) { pl._ctl.duck = true; return; }
      const w = s.liveWalls()[0];
      if (!w || jumped) { if (jumped && pl._pos.z <= FLOOR + 0.01 && pl._vel.z <= 0 && s.time > jumpedAt + 0.1) pl._ctl.duck = false; return; }
      if (prevWx !== null && w._pos.x > prevWx) spEst = (w._pos.x - prevWx) / TICK;
      prevWx = w._pos.x;
      const eta = (pl._pos.x - w._pos.x) / spEst;
      if (eta <= apex + TICK / 2 && eta > 0) { pl._ctl.jump = true; pl._ctl.duck = true; jumped = true; jumpedAt = s.time; }
    };
    let jumpedAt = 0;
    const p = sim.addPlayer(V(px, c.y, FLOOR), brain, { duck: c.wall === 6 });
    let behind = false, worst = 0;
    sim.hooks.push((s) => {
      const w = s.liveWalls()[0];
      if (w && p._pos.x + HALF <= w._pos.x - 3.99 + 0.01) behind = true;
      if (s.thought) worst = Math.max(worst, s.overlap(p).depth);
    });
    sim.at(0.1, () => sim.spawnWall(c.wall));
    sim.at(0.1, () => sim.input('WallSpeed_' + c.sp));
    sim.run((px - PATH1.x) / c.sp + 1.0);
    const dx = Math.abs(p._pos.x - px);
    const ok = behind && dx < 1 && p._scriptTp === 0 && worst <= 0.5 && !sim.apiProblems().length;
    const line = `wall${c.wall}@${c.sp} ${c.how}: x change ${f2(dx)}, script pushes ${p._scriptTp}, behind the wall ${behind}, worst overlap ${f2(worst)}`;
    lines.push(line);
    if (!ok) fails.push(line + (sim.apiProblems().length ? '; ' + sim.apiProblems().join(' | ') : ''));
  }
  if (VERBOSE) lines.forEach((l) => console.log('   ' + l));
  check('(2) wall1 crouch-jump / wall6 crouch through the hole at 200/400/500 (centred and off centre): not pushed, x change < 1 u, ends behind the wall',
    !fails.length, fails.length ? fails.join(' ;; ') : `${cases.length} runs clean`);
}

async function s3() {
  console.log('\n(3) a player running (and jumping) into the back of a moving wall is held behind it');
  const fails = [], info = [];
  for (const k of [1, 4, 6]) for (const jump of [false, true]) {
    const sim = await new Sim().load();
    const p = sim.addPlayer(V(-2430, LANE_Y, FLOOR), null);
    p._alive = false;   // parked until the wall is out in front of him
    let started = false, worst = 0, ahead = false, maxGap = 0, held = 0, tStart = 0;
    sim.hooks.push((s) => {
      const w = s.liveWalls()[0];
      if (!w) return;
      if (!started && w._pos.x >= -2200) {
        started = true; tStart = s.time; p._alive = true;
        p._pos = V(w._pos.x - 3.99 - HALF - 10, LANE_Y, FLOOR); p._vel = V(250, 0, 0);   // 10 u behind: caught up in 0.2 s
        p._brain = (s2, pl) => { pl._ctl.wx = 1; if (jump && pl._pos.z <= FLOOR + 0.01) pl._ctl.jump = true; };
      }
      if (!started || !s.thought) return;
      worst = Math.max(worst, s.overlap(p).depth);
      const back = w._pos.x - 3.99;
      if (p._pos.x - HALF > back) ahead = true;            // got past the back face (through the wall)
      if (s.time - tStart > 0.6) { maxGap = Math.max(maxGap, back - (p._pos.x + HALF)); held++; }
    });
    sim.at(0.1, () => sim.spawnWall(k));
    sim.run(3.5);
    const ok = started && !ahead && worst <= 0.5 && maxGap < 1 && p._scriptTp > 0 && !sim.apiProblems().length;
    const line = `wall${k} ${jump ? 'bunny-hopping' : 'running'}: pushes back ${p._scriptTp}, got through ${ahead}, worst overlap ${f2(worst)}, max gap to the back face after 0.6 s ${f2(maxGap)} u`;
    info.push(line);
    if (!ok) fails.push(line + '; ' + sim.apiProblems().join(' | '));
  }
  if (VERBOSE) info.forEach((l) => console.log('   ' + l));
  check('(3) running / jumping into the back at 200 u/s (walls 1, 4, 6, solid part): held against the back face, never through it',
    !fails.length, fails.length ? fails.join(' ;; ') : info.join(' ;; '));
}

async function s4() {
  console.log('\n(4) a player inside a hole strafing sideways is stopped by the edge');
  const fails = [], info = [];
  const h6 = holeOf('movingwall_wall6'), h1 = holeOf('movingwall_wall1');
  const cases = [
    { wall: 6, dir: +1, y: PATH1.y + (h6.y0 + h6.y1) / 2, sp: 200, edge: h6.y1 },
    { wall: 6, dir: -1, y: PATH1.y + (h6.y0 + h6.y1) / 2, sp: 200, edge: h6.y0 },
    { wall: 1, dir: +1, y: PATH1.y + (h1.y0 + h1.y1) / 2, sp: 200, edge: h1.y1, jump: true },
    { wall: 1, dir: -1, y: PATH1.y + (h1.y0 + h1.y1) / 2, sp: 200, edge: h1.y0, jump: true },
  ];
  for (const c of cases) {
    const sim = await new Sim().load();
    const px = -2000;
    let strafing = false, jumped = false, prevWx = null;
    const p = sim.addPlayer(V(px, c.y, FLOOR), (s, pl) => {
      pl._ctl.duck = true;
      const w = s.liveWalls()[0];
      if (!w) return;
      if (c.jump && !jumped && (pl._pos.x - w._pos.x) / c.sp <= JUMP / G + TICK / 2) { pl._ctl.jump = true; jumped = true; }
      // start strafing (already at full speed, air or ground) as the wall's front face reaches him
      if (!strafing && w._pos.x + 4.01 >= pl._pos.x - HALF - 1) { strafing = true; pl._vel.y = WALK * c.dir; }
      if (strafing) pl._ctl.wy = c.dir;
    }, { duck: true });
    let beyond = 0, inside = 0, worst = 0, behind = false, ySeen = [];
    sim.hooks.push((s) => {
      const w = s.liveWalls()[0];
      if (!w || !s.thought) return;
      const relX = p._pos.x - w._pos.x, relY = p._pos.y - w._pos.y;
      worst = Math.max(worst, s.overlap(p).depth);
      if (relX - HALF < 4.01 && relX + HALF > -3.99) {   // inside the wall's thickness
        inside++;
        ySeen.push(relY);
        const past = c.dir > 0 ? relY + HALF - c.edge : c.edge - (relY - HALF);
        beyond = Math.max(beyond, past);
      }
      if (p._pos.x + HALF <= w._pos.x - 3.99 + 0.01) behind = true;
    });
    sim.at(0.1, () => sim.spawnWall(c.wall));
    sim.run((px - PATH1.x) / c.sp + 0.8);
    const reached = ySeen.length ? (c.dir > 0 ? Math.max(...ySeen) + HALF : Math.min(...ySeen) - HALF) : NaN;
    const ok = inside > 0 && beyond <= 0.5 && worst <= 0.5 && behind && Math.abs(Math.abs(reached - c.edge)) <= 1 && !sim.apiProblems().length;
    const line = `wall${c.wall} ${c.jump ? 'crouch-jump' : 'crouched'} strafing ${c.dir > 0 ? '+y' : '-y'}: ${inside} ticks inside, hull edge reached ${f2(reached)} (hole edge ${f2(c.edge)}), past it by ${f2(beyond)}, worst overlap ${f2(worst)}, x change ${f2(Math.abs(p._pos.x - px))}, came out behind ${behind}`;
    info.push(line);
    if (!ok) fails.push(line + '; ' + sim.apiProblems().join(' | '));
  }
  if (VERBOSE) info.forEach((l) => console.log('   ' + l));
  check('(4) strafing inside the hole (wall6 crouched, wall1 crouch-jumping; both directions): stopped at the edge, no overlap, comes out behind',
    !fails.length, fails.length ? fails.join(' ;; ') : info.join(' ;; '));
}

// random players for (5)
function randomBrain(seekHole) {
  let next = 0, holeWall = null;
  return (s, pl) => {
    if (s.time >= next) {
      next = s.time + 0.2 + rand() * 1.3;
      if (rand() < 0.2) { pl._ctl.wx = 0; pl._ctl.wy = 0; } else { const a = rand() * Math.PI * 2; pl._ctl.wx = Math.cos(a); pl._ctl.wy = Math.sin(a); }
      if (rand() < 0.3) pl._ctl.jump = true;
      if (rand() < 0.25) pl._ctl.duck = !pl._ctl.duck;
      if (seekHole && rand() < 0.5) { pl._ctl.wx = 0; pl._ctl.wy = 0; }
    }
    if (seekHole) {
      // stand in a running wall's hole and crouch / crouch-jump for it
      const w = s.liveWalls().filter((w) => w._pos.x < pl._pos.x).sort((a, b) => b._pos.x - a._pos.x)[0];
      if (w) {
        const h = HOLES[w._base];
        const ty = w._pos.y + (h.y0 + h.y1) / 2;
        pl._ctl.wy = Math.max(-1, Math.min(1, (ty - pl._pos.y) / 20));
        if (h.z0 - (FLOOR - w._pos.z) > 1) {   // raised hole: crouch-jump with the right timing (speed from its last move)
          const log = s.wallLog.get(w); const sp = log && log.length > 1 ? (log[log.length - 1].x - log[log.length - 2].x) / TICK : 200;
          if (sp > 0 && Math.abs((pl._pos.x - w._pos.x) / sp - JUMP / G) < TICK / 2) { pl._ctl.jump = true; pl._ctl.duck = true; }
        } else pl._ctl.duck = true;
      }
    }
  };
}
const HOLES = Object.fromEntries(Object.keys(PIECES).map((n) => [n, holeOf(n)]));

async function s5() {
  console.log('\n(5) 64 random players, 120 s: nobody ends a think overlapping a wall piece by more than 0.5 u');
  for (const variant of [{ label: 'map driver, random speeds 200/400/500', speeds: SPEEDS }, { label: 'every wall at 500 u/s', speeds: [500] }]) {
    const sim = await new Sim().load();
    for (let i = 0; i < 64; i++) {
      const seek = i % 3 === 0;
      sim.addPlayer(V(-2340 + rand() * 760, Y_MIN + HALF + rand() * (Y_MAX - Y_MIN - 2 * HALF), FLOOR), randomBrain(seek), { duck: false });
    }
    sim.driver({ first: 1, period: 3, speeds: variant.speeds });
    let unduckLeft = 0, unduckWorst = 0;
    let worst = 0, worstAt = null, bad = 0, skipLeft = 0, skipWorst = 0, overlapsAll = 0, thinks = 0, contacts = 0, crossings = 0;
    const side = new Map();
    sim.hooks.push((s) => {
      if (!s.thought) return;
      thinks++;
      for (const p of s.players) {
        if (!p._alive) continue;
        for (const w of s.liveWalls()) {
          const r = penetration(p._pos, hullH(p), w._pos, PIECES[w._base]);
          const key = p._slot + ':' + w._name, relX = p._pos.x - w._pos.x;
          const sd = relX - HALF >= 4.01 - 0.5 ? 'front' : relX + HALF <= -3.99 + 0.5 ? 'back' : 'in';
          const was = side.get(key);
          if (was === 'front' && sd !== 'front') contacts++;
          if (sd !== 'in') { if (side.get(key + 'L') === 'front' && sd === 'back') crossings++; side.set(key + 'L', sd); }
          side.set(key, sd);
          if (r.depth <= 1e-6) { side.delete(key + 'U'); continue; }
          overlapsAll++;
          // an overlap that began on a tick the player stood up (unducked inside the wall): the script lets the wall pass him
          if (!side.has(key + 'U')) side.set(key + 'U', !!p._duckedLast && !p._ducked);
          if (side.get(key + 'U')) { unduckLeft++; unduckWorst = Math.max(unduckWorst, r.depth); continue; }
          const skipped = s.skipTick.get(p._slot) === s.tick;
          if (skipped) { skipLeft++; skipWorst = Math.max(skipWorst, r.depth); continue; }
          if (r.depth > worst) { worst = r.depth; worstAt = `t=${s.time.toFixed(3)} player${p._slot} ${w._base} piece ${r.piece} at (${f1(p._pos.x)}, ${f1(p._pos.y)}, ${f1(p._pos.z)}) ${p._ducked ? 'ducked' : 'standing'}, wall x ${f1(w._pos.x)}`; }
          if (r.depth > 0.5) bad++;
        }
      }
      for (const p of s.players) p._duckedLast = p._ducked;
    });
    sim.run(120);
    const pushes = sim.players.reduce((a, p) => a + p._scriptTp, 0), tps = sim.players.reduce((a, p) => a + p._trigTp, 0);
    const walls = [...sim.wallLog.keys()].length;
    check(`(5) ${variant.label}: no overlap > 0.5 u after a think (players the script deliberately left in place after a world-check skip counted apart)`,
      bad === 0 && !sim.apiProblems().length,
      `${walls} walls, ${thinks} thinks, ${pushes} script pushes, ${tps} pit teleports, ${crossings} front->back crossings; worst overlap ${f2(worst)} u${worstAt ? ' (' + worstAt + ')' : ''}; overlaps > 0.5 u: ${bad}; left inside by a skipped push: ${skipLeft} player-ticks (deepest ${f2(skipWorst)} u); left inside after standing up in the wall: ${unduckLeft} player-ticks (deepest ${f2(unduckWorst)} u)` + (sim.apiProblems().length ? '; ' + sim.apiProblems().join(' | ') : ''));
    if (variant.speeds.length === 3) {
      const ns = sim.thinkNs.filter((x, i) => i > 64);
      const avg = ns.reduce((a, b) => a + b, 0) / ns.length / 1000; ns.sort((a, b) => a - b);
      console.log(`   script time per think over this run (64 random players): avg ${avg.toFixed(1)} us, median ${(ns[ns.length >> 1] / 1000).toFixed(1)} us, p99 ${(ns[Math.floor(ns.length * 0.99)] / 1000).toFixed(1)} us, max ${(ns[ns.length - 1] / 1000).toFixed(0)} us (max includes GC pauses of the test itself)`);
    }
  }
}

async function s6() {
  console.log('\n(6) a push that would leave the arena is skipped, not applied');
  // (a) side fence: a player standing hard against the south fence where a wall's end overlaps him; no push history (he
  //     arrives inside the wall), so the shortest way out is -y, into the fence
  {
    const sim = await new Sim().load();
    const yFence = Y_MIN + HALF;   // -1560: hull touches the fence
    const p = sim.addPlayer(V(-2430, yFence, FLOOR));
    p._alive = false;
    let placed = false, outside = 0, skips = 0, tpInSolid = 0, worstDuring = 0;
    sim.hooks.push((s) => {
      const w = s.liveWalls()[0];
      if (!w) return;
      if (!placed && w._pos.x >= -2000) { placed = true; p._alive = true; p._pos = V(w._pos.x, yFence, FLOOR); p._vel = V(); }
      if (!placed || !s.thought) return;
      if (s.solidAt(p._pos, hullH(p))) outside++;
      if (s.skipTick.get(p._slot) === s.tick) { skips++; if (p._scriptTpTicks.includes(s.tick)) tpInSolid++; worstDuring = Math.max(worstDuring, s.overlap(p).depth); }
    });
    sim.at(0.1, () => sim.spawnWall(1));
    sim.run(4);
    check('(6a) player inside the wall\'s end against the side fence: the -y push into the fence is skipped (TracePlayer startedInSolid), never applied',
      skips > 0 && outside === 0 && tpInSolid === 0 && !sim.apiProblems().length,
      `skipped ${skips} ticks, applied into solid ${tpInSolid}, ticks outside the arena ${outside}, other pushes ${p._scriptTp}, player left inside the wall by up to ${f2(worstDuring)} u while skipped; end y ${f1(p._pos.y)}`);
  }
  // (a2) same fence, but the player is there before the wall arrives: pushed along x (allowed), never into the fence
  {
    const sim = await new Sim().load();
    const p = sim.addPlayer(V(-2000, Y_MIN + HALF, FLOOR));
    let outside = 0, worst = 0;
    sim.hooks.push((s) => { if (!s.thought) return; if (s.solidAt(p._pos, hullH(p))) outside++; worst = Math.max(worst, s.overlap(p).depth); });
    sim.at(0.1, () => sim.spawnWall(2));
    sim.run(5.5);
    check('(6b) player against the side fence in front of the wall\'s end: pushed along x into the pit, never into the fence',
      p._scriptTp > 0 && outside === 0 && worst <= 0.5 && p._trigTp >= 1 && !sim.apiProblems().length,
      `pushes ${p._scriptTp}, outside ${outside}, worst overlap ${f2(worst)}, pit teleports ${p._trigTp}`);
  }
  // (b) the closed door: path_track 2 moved 900 u out (the script takes the path_tracks over its table, and scales killAt), the
  //     pit floor intact so a player can stand against the door; the wall reaches him and every push would go into the door
  {
    const sim = await new Sim({ pitBroken: false, path2: { x: PATH1.x + 900, y: -1360, z: 416 } }).load();
    const p = sim.addPlayer(V(DOOR_X - HALF, LANE_Y, FLOOR));
    let outside = 0, skips = 0, tpInSolid = 0, reached = false, worstSkip = 0, worstOther = 0;
    sim.hooks.push((s) => {
      if (!s.thought) return;
      const w = s.liveWalls()[0];
      if (w && w._pos.x + 4.01 > p._pos.x - HALF) reached = true;
      if (s.solidAt(p._pos, hullH(p))) outside++;
      const o = s.overlap(p).depth;
      if (s.skipTick.get(p._slot) === s.tick) { skips++; if (p._scriptTpTicks.includes(s.tick)) tpInSolid++; worstSkip = Math.max(worstSkip, o); } else worstOther = Math.max(worstOther, o);
    });
    sim.at(0.1, () => sim.spawnWall(1));
    sim.run(900 / 200 + 1);
    check('(6c) player against the closed door, wall path stretched to reach him: every push into the door skipped, he never leaves the arena',
      reached && skips > 0 && outside === 0 && tpInSolid === 0 && !sim.apiProblems().length,
      `wall reached him ${reached}, skipped ${skips} ticks, applied into solid ${tpInSolid}, outside ${outside}, other pushes ${p._scriptTp} (end x ${f1(p._pos.x)}), left inside the wall by up to ${f2(worstSkip)} u while skipped, worst overlap on non-skip thinks ${f2(worstOther)} u`);
  }
}

async function s7() {
  console.log('\n(7) KillWalls and a round restart leave no tracked wall and no errors');
  // (a) KillWalls with two walls running and players about
  {
    const sim = await new Sim().load();
    for (let i = 0; i < 8; i++) sim.addPlayer(V(-2300 + i * 90, -1500 + i * 40, FLOOR), randomBrain(false));
    sim.driver({ first: 0.5, period: 1.5, speeds: [200], until: 3 });
    sim.run(3.2);
    const before = sim.liveWalls().length;
    let movesAfter = 0, pushesAfter = 0, thinksAfter = 0;
    const pushes0 = sim.players.reduce((a, p) => a + p._scriptTp, 0);
    sim.killWalls();
    const unadopted = sim.forceSpawn(3);   // a template fired the same tick (not adopted yet)
    sim.killWalls();
    sim.run(1, (s) => { movesAfter += s.movesThisTick; if (s.thought) thinksAfter++; });
    pushesAfter = sim.players.reduce((a, p) => a + p._scriptTp, 0) - pushes0;
    const left = sim.findByName('movingwall_wall*').length;
        check('(7a) KillWalls with walls running: all removed, none moved or colliding afterwards, think back to the idle poll',
      before >= 2 && left === 0 && !unadopted.IsValid() && movesAfter === 0 && pushesAfter === 0 && thinksAfter <= 6 && !sim.apiProblems().length,
      `walls before ${before}, after ${left}, unadopted spawn removed ${!unadopted.IsValid()}, wall moves in the next second ${movesAfter}, pushes ${pushesAfter}, thinks in that second ${thinksAfter} (idle poll 0.25 s)` + (sim.apiProblems().length ? '; ' + sim.apiProblems().join(' | ') : ''));
    // and a new wall after that still works
    const e = sim.spawnWall(5);
    sim.run(1);
    check('(7b) a wall spawned after KillWalls is adopted and moves', e._adopted && e.IsValid() && sim.wallLog.get(e)?.length > 50, `moves ${sim.wallLog.get(e)?.length || 0}`);
  }
  // (c) round restart while walls run and players are in contact (CS2 removes spawned entities, then OnRoundStart)
  {
    const sim = await new Sim().load();
    const ps = [];
    for (let i = 0; i < 6; i++) ps.push(sim.addPlayer(V(-2200 + i * 20, -1500 + i * 60, FLOOR)));
    sim.driver({ first: 0.2, period: 0.8, speeds: [400], until: 1.1 });
    sim.run(1.5);
    const before = sim.liveWalls().length, contacted = ps.filter((p) => p._scriptTp > 0).length;
    sim.roundRestart();
    let movesAfter = 0; const pushes0 = sim.players.reduce((a, p) => a + p._scriptTp, 0);
    sim.run(1, (s) => { movesAfter += s.movesThisTick; });
    const pushesAfter = sim.players.reduce((a, p) => a + p._scriptTp, 0) - pushes0;
    const e = sim.spawnWall(2);
    sim.input('WallSpeed_200');
    sim.run(1);
    const first = sim.wallLog.get(e)?.[0];
    check('(7c) round restart mid-run: no calls on the removed walls, no pushes from them, a new round\'s wall starts at path1 and runs',
      before >= 1 && movesAfter === 0 && pushesAfter === 0 && e._adopted && first && Math.abs(first.x - PATH1.x) < 1e-6 && sim.wallLog.get(e).length > 50 && !sim.apiProblems().length,
      `walls at restart ${before} (players pushed ${contacted}), moves after ${movesAfter}, pushes after ${pushesAfter}, new wall first at x ${first ? f2(first.x) : '-'} and moved ${sim.wallLog.get(e)?.length || 0} times` + (sim.apiProblems().length ? '; ' + sim.apiProblems().join(' | ') : ''));
  }
  // (d) script reload in tools mode (before/after)
  {
    const sim = await new Sim().load();
    sim.spawnWall(4); sim.run(0.5);
    let err = null;
    try { const mem = sim.reload.map((c) => c.before && c.before()); sim.reload.forEach((c, i) => c.after && c.after(mem[i])); } catch (e) { err = e; }
    sim.run(0.5);
    check('(7d) OnScriptReload before/after: walls removed, no errors', !err && sim.findByName('movingwall_wall*').length === 0 && !sim.apiProblems().length, err ? String(err) : 'clean');
  }
}

async function s8() {
  console.log('\n(8) the wall follows path1 -> path2 and is removed at killAt');
  const fails = [];
  for (const plan of [[200], [200, 400], [500], [400, 200, 500]]) {
    const sim = await new Sim().load();
    sim.at(0.1, () => sim.spawnWall(2));
    plan.forEach((sp, i) => { if (i || sp !== 200) sim.at(0.1 + i * 0.5 + (i ? 0 : 0), () => sim.input('WallSpeed_' + sp)); });
    let e = null;
    sim.run(6, (s) => { if (!e) e = s.walls()[0] || null; });
    const log = sim.wallLog.get(e) || [];
    const dir = { x: PATH2.x - PATH1.x, y: PATH2.y - PATH1.y, z: PATH2.z - PATH1.z }, L = Math.hypot(dir.x, dir.y, dir.z);
    let offLine = 0, back = 0, sErr = 0, s = 0, lastT = null;
    for (let i = 0; i < log.length; i++) {
      const q = log[i];
      offLine = Math.max(offLine, Math.abs(q.y - PATH1.y), Math.abs(q.z - PATH1.z));
      if (i && q.x < log[i - 1].x - 1e-9) back++;
      // expected distance: integrate the speed plan tick by tick (the script steps by game time)
      if (lastT !== null) { const sp = plan[Math.max(0, Math.min(plan.length - 1, Math.floor((q.time - 0.1 + 1e-9) / 0.5)))]; s += sp * (q.time - lastT); }
      lastT = q.time;
      sErr = Math.max(sErr, Math.abs((q.x - PATH1.x) - s));
    }
    const last = log[log.length - 1];
    const finalSp = plan[plan.length - 1];
    const sLast = last ? last.x - PATH1.x : NaN;
    const removedOk = e && !e.IsValid() && sLast < MOVER.killAt && sLast + finalSp * TICK * 1.01 >= MOVER.killAt;
    const startOk = log[0] && log[0].how === 'teleport' && Math.abs(log[0].x - PATH1.x) < 1e-6;
    const ok = startOk && offLine < 1e-6 && back === 0 && sErr < 0.01 && removedOk && !sim.apiProblems().length;
    const line = `speeds ${plan.join('->')}: ${log.length} placements, start ${startOk}, off the line ${offLine.toExponential(1)}, backwards ${back}, distance error ${f2(sErr)} u, last s ${f2(sLast)} (killAt ${MOVER.killAt}), removed ${e && !e.IsValid()} at t=${e?._removedAt?.toFixed(3)}`;
    if (VERBOSE || !ok) console.log('   ' + line);
    if (!ok) fails.push(line);
  }
  check('(8) wall position = path1 + s along the path (s integrated from the speed inputs), removed the tick s reaches killAt',
    !fails.length, fails.length ? fails.join(' ;; ') : '4 speed plans clean');
}

// ---------------------------------------------------------------- (9) simulated ping (SIM_PING): corrections a round trip late,
// walls drawn a round trip behind. Overlaps here are measured against where the script COLLIDES the wall (the probe), not where
// it draws it.
const PING = 0.05;
async function s9() {
  console.log(`\n(9) simulated ping ${PING * 1000} ms: corrections arrive a round trip late, walls are drawn a round trip behind`);
  const lagTicks = Math.round(PING / TICK);
  // (9a) pushed into the pit: the first push lands >= one round trip after first contact; nobody is left behind the wall
  {
    const fails = [], info = [];
    for (const k of [1, 4, 6]) for (const sp of SPEEDS) for (const mode of ['still', 'running']) {
      const sim = await new Sim({ ping: PING }).load();
      const p = sim.addPlayer(V(-2050, LANE_Y, FLOOR), mode === 'running' ? (s2, pl) => { pl._ctl.wx = -1; } : null);
      let contact = null, firstPush = null, deepest = 0, behind = false, deepAfter = 0, behindRun = 0, behindMax = 0;
      sim.hooks.push((s2) => {
        if (!s2.thought || p._trigTp) return;
        const o = s2.truthOverlap(p);
        if (o.depth > 0 && contact === null) contact = s2.tick;
        if (firstPush === null && p._scriptTp) firstPush = s2.tick;
        deepest = Math.max(deepest, o.depth);
        if (contact !== null && s2.tick - contact > lagTicks + 2) deepAfter = Math.max(deepAfter, o.depth);
        const w = s2.liveWalls()[0], t = w && s2.truth(w);
        if (t && contact !== null && p._pos.x + HALF <= t.x - 3.99) { behindRun++; behindMax = Math.max(behindMax, behindRun); if (behindRun > lagTicks + 2) behind = true; } else behindRun = 0;
      });
      sim.at(0.1, () => sim.spawnWall(k));
      sim.at(0.1, () => sim.input('WallSpeed_' + sp));
      sim.run(802 / sp + 1.5);
      const delay = firstPush !== null && contact !== null ? firstPush - contact : null;
      // while in contact, the server keeps correcting what he gained in the last round trip: bounded by the relative speed x the lag
      const bound = (sp + (mode === 'running' ? WALK : 0)) * (PING + 2 * TICK) + 1;
      const line = `wall${k}@${sp} ${mode}: first push ${delay} ticks after contact, deepest ${f2(deepest)} u (bound ${f2(bound)}), pit ${p._trigTp}, behind it for up to ${behindMax} ticks (left behind: ${behind})`;
      info.push(line);
      if (!(delay !== null && delay >= lagTicks && delay <= lagTicks + 1 && p._trigTp >= 1 && !behind && deepest <= bound && !sim.apiProblems().length))
        fails.push(line + '; ' + sim.apiProblems().join(' | '));
    }
    if (VERBOSE) info.forEach((l) => console.log('   ' + l));
    const worst = info.map((l) => +l.match(/deepest ([\d.]+)/)[1]).reduce((a, b) => Math.max(a, b), 0);
    check(`(9a) ping: walls 1/4/6 x 3 speeds x (still, running): first push ${lagTicks}-${lagTicks + 1} ticks after contact, sinks in <= (speed x lag), pushed into the pit, never left behind longer than a round trip + 2 ticks`,
      !fails.length, fails.length ? fails.slice(0, 4).join(' ;; ') : `18 runs; deepest sink into a face ${f2(worst)} u (the snap a 50 ms player sees)`);
  }
  // (9b) running into the back: held behind it (never through), the sink bounded
  {
    const fails = [], info = [];
    for (const k of [1, 4, 6]) {
      const sim = await new Sim({ ping: PING }).load();
      const p = sim.addPlayer(V(-2430, LANE_Y, FLOOR), null);
      p._alive = false;
      let started = false, ahead = false, deepest = 0;
      sim.hooks.push((s2) => {
        const w = s2.liveWalls()[0], t = w && s2.truth(w);
        if (!t) return;
        if (!started && t.x >= -2200) { started = true; p._alive = true; p._pos = V(t.x - 3.99 - HALF - 10, LANE_Y, FLOOR); p._vel = V(250, 0, 0); p._brain = (s3, pl) => { pl._ctl.wx = 1; }; }
        if (!started || !s2.thought) return;
        deepest = Math.max(deepest, s2.truthOverlap(p).depth);
        if (p._pos.x - HALF > t.x + 4.01) ahead = true;
      });
      sim.at(0.1, () => sim.spawnWall(k));
      sim.run(3.5);
      const bound = (WALK - 200) * (PING + 2 * TICK) + 8;   // he gains 50 u/s on the wall; the lagged velocity stop adds a little
      const line = `wall${k}: deepest ${f2(deepest)} u (bound ${f2(bound)}), through ${ahead}, pushes ${p._scriptTp}`;
      info.push(line);
      if (!(started && !ahead && deepest <= bound && p._scriptTp > 0 && !sim.apiProblems().length)) fails.push(line + '; ' + sim.apiProblems().join(' | '));
    }
    check('(9b) ping: running into the back at 200 u/s (walls 1, 4, 6): never through, sink bounded', !fails.length, (fails.length ? fails : info).join(' ;; '));
  }
  // (9c) the holes: wall6 crouched is untouched; wall1's crouch-jump timed on the DRAWN wall (what a 50 ms player sees)
  {
    const info = [], fails = [];
    const h1 = holeOf('movingwall_wall1'), h6 = holeOf('movingwall_wall6');
    for (const sp of SPEEDS) for (const c of [{ wall: 6, y: PATH1.y + (h6.y0 + h6.y1) / 2 }, { wall: 1, y: PATH1.y + (h1.y0 + h1.y1) / 2 }]) {
      const sim = await new Sim({ ping: PING }).load();
      let jumped = false, prevWx = null, spEst = sp;
      const p = sim.addPlayer(V(-2000, c.y, FLOOR), (s2, pl) => {
        if (c.wall === 6) { pl._ctl.duck = true; return; }
        const w = s2.liveWalls()[0];
        if (!w || jumped) return;
        if (prevWx !== null && w._pos.x > prevWx) spEst = (w._pos.x - prevWx) / TICK;
        prevWx = w._pos.x;
        const eta = (pl._pos.x - w._pos.x) / spEst;
        if (eta <= JUMP / G + TICK / 2 && eta > 0) { pl._ctl.jump = true; pl._ctl.duck = true; jumped = true; }
      }, { duck: c.wall === 6 });
      let behind = false;
      sim.hooks.push((s2) => { const w = s2.liveWalls()[0], t = w && s2.truth(w); if (t && p._pos.x + HALF <= t.x - 3.99 + 0.01) behind = true; });
      sim.at(0.1, () => sim.spawnWall(c.wall));
      sim.at(0.1, () => sim.input('WallSpeed_' + sp));
      sim.run((2000 - 2375.68 + 375.68 * 2) / sp + 1.0);
      const line = `wall${c.wall}@${sp}: pushes ${p._scriptTp}, got through ${behind}, pit ${p._trigTp}`;
      info.push(line);
      if (c.wall === 6 && !(behind && p._scriptTp === 0)) fails.push(line);
      if (sim.apiProblems().length) fails.push(line + '; ' + sim.apiProblems().join(' | '));
    }
    check('(9c) ping: wall6 crouched still passes untouched at every speed (wall1 jumps timed on the drawn wall reported, not judged)',
      !fails.length, (fails.length ? fails : info).join(' ;; '));
  }
  // (9d) 64 random players, 60 s, map driver: every overlap is corrected within a round trip (+2 ticks); no errors
  for (const variant of [{ label: 'random speeds', speeds: SPEEDS }, { label: 'all at 500', speeds: [500] }]) {
    const sim = await new Sim({ ping: PING }).load();
    for (let i = 0; i < 64; i++) sim.addPlayer(V(-2340 + rand() * 760, Y_MIN + HALF + rand() * (Y_MAX - Y_MIN - 2 * HALF), FLOOR), randomBrain(i % 3 === 0));
    sim.driver({ first: 1, period: 3, speeds: variant.speeds });
    const streak = new Map(); let longest = 0, longestAt = '', deepest = 0, overTicks = 0, exempt = 0, srvBad = 0, srvWorst = 0, srvAt = '';
    sim.hooks.push((s2) => {
      if (!s2.thought) return;
      for (const p of s2.players) {
        if (!p._alive) continue;
        for (const w of s2.mw.probe?.walls || []) {
          if (w.dead) continue;
          const key = p._slot + ':' + w.id;
          const r = penetration(p._pos, hullH(p), w.pos, PIECES[w.name]);
          const sr = penetration(s2.serverPos(p), hullH(p), w.pos, PIECES[w.name]);
          if (r.depth <= 0.5 && sr.depth <= 0.5) { streak.delete(key); streak.delete(key + 'U'); continue; }
          if (!streak.has(key + 'U')) streak.set(key + 'U', !!p._duckedLast && !p._ducked);   // stood up inside: let through, as (5)
          if (streak.get(key + 'U') || s2.skipTick.get(p._slot) === s2.tick) { exempt++; continue; }
          if (sr.depth > 0.5) { srvBad++; if (sr.depth > srvWorst) { srvWorst = sr.depth; srvAt = `t=${s2.time.toFixed(2)} player${p._slot} ${w.name} piece ${sr.piece}`; } }
          if (r.depth <= 0.5) continue;
          const n = (streak.get(key) || 0) + 1; streak.set(key, n);
          deepest = Math.max(deepest, r.depth);
          if (n > longest) { longest = n; longestAt = `t=${s2.time.toFixed(2)} player${p._slot} ${w.name} depth ${f2(r.depth)}`; }
          if (n > lagTicks + 2) overTicks++;
        }
      }
      for (const p of s2.players) p._duckedLast = p._ducked;
    });
    sim.run(60);
    const pushes = sim.players.reduce((a, p) => a + p._scriptTp, 0);
    check(`(9d) ping, 64 random players 60 s, ${variant.label}: the server's view of every player (where he is + corrections in flight) never overlaps a wall > 0.5 u`,
      srvBad === 0 && pushes > 0 && !sim.apiProblems().length,
      `${pushes} delivered pushes; server view: overlaps ${srvBad}${srvAt ? ' (worst ' + f2(srvWorst) + ' u ' + srvAt + ')' : ''}; the players' own view (what they see): deepest ${f2(deepest)} u, longest ${longest} ticks (${longestAt}), player-ticks inside past a round trip + 2 ${overTicks} (players pressing into a face sit a round trip inside it); exempt (stood up inside / skipped) ${exempt}` + (sim.apiProblems().length ? '; ' + sim.apiProblems().join(' | ') : ''));
  }
  // (9e) drawing: drawn = collision position one round trip ago (across a speed change), never backwards, drawn on to the end
  {
    const sim = await new Sim({ ping: PING }).load();
    const e = sim.spawnWall(3);
    sim.at(0.6, () => sim.input('WallSpeed_500'));
    const hist = []; let worstErr = 0, back = 0, lastDrawn = -Infinity, goneAt = null, endAt = null;
    sim.run(4, (s2) => {
      const t = s2.truth(e);
      if (t) hist.push([s2.time, t.x]);
      else if (endAt === null && hist.length) endAt = s2.time;
      if (e.IsValid()) {
        if (e._pos.x < lastDrawn - 1e-9) back++;
        lastDrawn = e._pos.x;
        const tt = s2.time - PING;
        let i = hist.length - 1; while (i >= 0 && hist[i][0] > tt + 1e-9) i--;
        if (i >= 0 && i < hist.length - 1 && t) {
          const [t0, x0] = hist[i], [t1, x1] = hist[i + 1];
          worstErr = Math.max(worstErr, Math.abs(e._pos.x - (x0 + (x1 - x0) * (tt - t0) / (t1 - t0))));
        }
      } else if (goneAt === null) goneAt = s2.time;
    });
    const lagOk = endAt !== null && goneAt !== null && goneAt - endAt >= PING - TICK - 1e-9 && goneAt - endAt <= PING + 2 * TICK;
    check('(9e) ping: the wall is drawn where it collided a round trip ago (also across 200 -> 500), never backwards, drawn on for a round trip past its end',
      worstErr < 0.01 && back === 0 && lagOk && !sim.apiProblems().length,
      `worst draw error ${f2(worstErr)} u, backward steps ${back}, collision ended t=${endAt?.toFixed(3)}, entity removed t=${goneAt?.toFixed(3)}`);
  }
  // (9f) SimPing_0 mid-push: what is in flight is delivered at once, then pushes are immediate and the drawing catches up
  {
    const sim = await new Sim({ ping: PING }).load();
    const p = sim.addPlayer(V(-2200, LANE_Y, FLOOR), (s2, pl) => { pl._ctl.wx = -1; });
    const e = sim.spawnWall(4);
    sim.input('WallSpeed_400');
    let flipped = false, pendAfter = -1, drawErr = 0, deepAfter = 0;
    sim.run(2, (s2) => {
      if (!flipped && p._scriptTp > 3) { flipped = true; s2.input('SimPing_0'); pendAfter = s2.mw.probe.pending.size; return; }
      if (flipped && s2.thought && e.IsValid()) { const t = s2.truth(e); if (t) drawErr = Math.max(drawErr, Math.abs(e._pos.x - t.x)); deepAfter = Math.max(deepAfter, s2.truthOverlap(p).depth); }
    });
    check('(9f) SimPing_0 input mid-push: corrections in flight delivered at once, then no lag (overlap 0, drawn = collided)',
      flipped && pendAfter === 0 && drawErr < 1e-6 && deepAfter <= 0.5 && sim.logs.some((l) => /simulated ping off/.test(l)) && !sim.apiProblems().length,
      `in flight after the input ${pendAfter}, draw error after ${f2(drawErr)} u, deepest overlap after ${f2(deepAfter)} u`);
  }
  // (9g) the pit's trigger_teleport while pushes are in flight: none of them lands on him after the teleport
  {
    const fails = [];
    for (const sp of SPEEDS) {
      const sim = await new Sim({ ping: PING }).load();
      const p = sim.addPlayer(V(-1700, LANE_Y, FLOOR));
      sim.at(0.1, () => sim.spawnWall(4));
      sim.at(0.1, () => sim.input('WallSpeed_' + sp));
      let tpTick = null;
      sim.run(802 / sp + 1, (s2) => { if (tpTick === null && p._trigTp) tpTick = s2.tick; });
      const after = p._scriptTpTicks.filter((t) => tpTick !== null && t >= tpTick && t <= tpTick + lagTicks + 2);
      const dx = Math.abs(p._pos.x - TELE_DEST.x);
      if (!(tpTick !== null && !after.length && !sim.apiProblems().length)) fails.push(`@${sp}: teleported ${tpTick !== null}, script moves within a round trip after it ${after.length}, end x off the target by ${f1(dx)}; ${sim.apiProblems().join(' | ')}`);
    }
    check('(9g) ping: corrections in flight when the pit teleports a player are dropped (none lands after the teleport)', !fails.length, fails.join(' ;; ') || '3 speeds clean');
  }
}

async function timing() {
  console.log('\n(T) script time per think, 64 players and 2 walls');
  const sim = await new Sim().load();
  // worst case: every player near a wall (32 in front of each lane spot, being pushed), two walls running
  for (let i = 0; i < 64; i++) sim.addPlayer(V(-2100 + (i % 8) * 40, -1540 + Math.floor(i / 8) * 46, FLOOR), (s, pl) => { pl._ctl.wx = -1; });
  sim.at(0.05, () => { sim.spawnWall(1); });
  sim.at(0.6, () => { sim.spawnWall(4); });
  const ns = [];
  sim.run(3.5, (s) => { if (s.thought && s.liveWalls().length === 2) ns.push(s.thinkNs[s.thinkNs.length - 1]); });
  const slow = ns.map((x, i) => [x, i]).filter(([x]) => x > 10e6).map(([x, i]) => `#${i} ${(x / 1e6).toFixed(0)} ms`);
  ns.sort((a, b) => a - b);
  const avg = ns.reduce((a, b) => a + b, 0) / (ns.length || 1) / 1000;
  const p50 = ns[Math.floor(ns.length / 2)] / 1000, p99 = ns[Math.floor(ns.length * 0.99)] / 1000;
  const pushes = sim.players.reduce((a, p) => a + p._scriptTp, 0);
  console.log(`   ${ns.length} thinks with 2 walls, 64 players running into them (${pushes} pushes): avg ${avg.toFixed(1)} us, median ${p50.toFixed(1)} us, p99 ${p99.toFixed(1)} us per think (Node ${process.version}; CS2's V8 and its API calls will be slower)`);
  console.log(`   thinks over 10 ms: ${slow.length ? slow.join(', ') : 'none'} (GC / JIT pauses of this process show up here; the median is the steady cost)`);
  check('(T) timing measured, no errors', ns.length > 100 && !sim.apiProblems().length, `avg ${avg.toFixed(1)} us/think` + (sim.apiProblems().length ? '; ' + sim.apiProblems().join(' | ') : ''));
}

// ================================================================ run
try {
  console.log(`movingwall_sim: ${path.relative(REPO, SCRIPT)} against the stand-in engine, seed ${SEED}`);
  await s1(); await s2(); await s3(); await s4(); await s5(); await s6(); await s7(); await s8(); await s9(); await timing();
} catch (e) {
  check('test harness', false, e.stack || String(e));
} finally {
  for (const f of TEMP) { try { fs.unlinkSync(f); } catch { /* ignore */ } }
}
const failed = results.filter((r) => !r.ok);
console.log(`\n${results.length - failed.length}/${results.length} checks passed` + (failed.length ? '; FAILED: ' + failed.map((r) => r.name.slice(0, 5)).join(', ') : ''));
process.exit(failed.length ? 1 : 0);
