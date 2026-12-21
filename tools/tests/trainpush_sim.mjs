// trainpush_sim.mjs: a stand-in engine for tools/trainpush.js. Loads the REAL script (its table replaced per scenario, its
// cs_script/point_script import pointed at a stub), moves solid trains the way the engine does, and moves players with simple
// friction. A player the train's box overlaps after the train moved counts as CAUGHT (what CS2 does on the leading face); the script
// must keep that at zero, never push into the world, and leave players on top, behind and beside the trains alone.
// Every engine call the script makes must be declared in create/test/point_script.d.ts.
//
//   node tools/tests/trainpush_sim.mjs [verbose]
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL, fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(here, '..', '..');
const SRC = fs.readFileSync(path.join(REPO, 'tools', 'trainpush.js'), 'utf8');
const DTS = fs.readFileSync(path.join(REPO, 'create', 'test', 'point_script.d.ts'), 'utf8');
const VERBOSE = process.argv.includes('verbose');
const TICK = 1 / 64, HALF = 16, STAND = 72;

const DECL = {};
{
  let cur = null;
  for (const line of DTS.split('\n')) {
    let m = line.match(/^\s{4}(?:export )?(?:class|interface) (\w+)(?: extends (\w+))?/);
    if (m) { cur = DECL[m[1]] = { parent: m[2], methods: new Set() }; continue; }
    if (cur && /^\s{4}\}/.test(line)) { cur = null; continue; }
    if (cur && (m = line.match(/^\s{8}([A-Z]\w*)(?:<[^>]*>)?\(/))) cur.methods.add(m[1]);
  }
}
function declared(cls) { const s = new Set(); for (let c = cls; c && DECL[c]; c = DECL[c].parent) for (const k of DECL[c].methods) s.add(k); return s; }
const apiProblems = new Set();
function checked(obj, cls) {
  const ok = declared(cls);
  return new Proxy(obj, { get(t, k) { if (typeof k === 'string' && /^[A-Z]/.test(k) && typeof t[k] === 'function' && !ok.has(k)) apiProblems.add(cls + '.' + k); return t[k]; } });
}

const V = (x = 0, y = 0, z = 0) => ({ x, y, z });
const overlap = (amin, amax, bmin, bmax, e = 0.01) => [0, 1, 2].every((k) => amin[k] < bmax[k] - e && amax[k] > bmin[k] + e);
const BOX = (mins, maxs) => ({ mins, maxs });

class Sim {
  constructor(world = []) {
    this.t = 0; this.world = world; this.pawns = []; this.think = null; this.next = 0; this.log = []; this.errors = [];
    this.caught = 0; this.inWorld = 0; this.teleports = new Map();
    this.ents = [];
  }
  addTrain(name, pieces, path, speed, o = {}) {   // ping-pong between path[0] and path[1] at speed
    const e = { name, pieces, path, speed, u: o.u || 0, dir: 1, valid: true, pos: V(...path[0]), stopAt: o.stopAt ?? Infinity };
    e.api = checked({ GetAbsOrigin: () => ({ ...e.pos }), IsValid: () => e.valid, GetEntityName: () => name }, 'Entity');
    this.ents.push(e); return e;
  }
  addPawn(pos, o = {}) {
    const p = { pos: V(...pos), vel: V(), alive: true, id: this.pawns.length, onTrain: o.onTrain || null };
    p.api = checked({
      GetAbsOrigin: () => ({ ...p.pos }), GetAbsVelocity: () => ({ ...p.vel }), IsValid: () => true, IsAlive: () => p.alive,
      IsNoclipping: () => false, IsDucked: () => false, IsDucking: () => false,
      Teleport: (nv) => { if (nv.position) p.pos = { ...nv.position }; if (nv.velocity) p.vel = { ...nv.velocity }; this.teleports.set(p.id, (this.teleports.get(p.id) || 0) + 1); },
    }, 'CSPlayerPawn');
    p.ctrl = checked({ GetPlayerPawn: () => p.api, GetPlayerSlot: () => p.id }, 'CSPlayerController');
    this.pawns.push(p); return p;
  }
  boxesOf(e) { return e.pieces.map((pc) => [[0, 1, 2].map((k) => [e.pos.x, e.pos.y, e.pos.z][k] + pc.mins[k]), [0, 1, 2].map((k) => [e.pos.x, e.pos.y, e.pos.z][k] + pc.maxs[k])]); }
  hull(p, at = p.pos) { return [[at.x - HALF, at.y - HALF, at.z], [at.x + HALF, at.y + HALF, at.z + STAND]]; }
  async load(table) {
    const sim = this;
    globalThis.__tpsim = {
      Instance: checked({
        SetThink: (f) => { sim.think = f; }, SetNextThink: (t) => { sim.next = t; }, GetGameTime: () => sim.t,
        GetAllPlayerControllers: () => sim.pawns.map((p) => p.ctrl),
        TraceBox: (tr) => {   // swept box against the world boxes, sampled every 0.5 u
          const at = (f) => [tr.start.x + (tr.end.x - tr.start.x) * f, tr.start.y + (tr.end.y - tr.start.y) * f, tr.start.z + (tr.end.z - tr.start.z) * f];
          const hits = (q) => sim.world.some((x) => overlap([q[0] + tr.mins.x, q[1] + tr.mins.y, q[2] + tr.mins.z], [q[0] + tr.maxs.x, q[1] + tr.maxs.y, q[2] + tr.maxs.z], x.mins, x.maxs));
          if (hits(at(0))) return { startedInSolid: true, didHit: true, fraction: 0 };
          const L = Math.hypot(tr.end.x - tr.start.x, tr.end.y - tr.start.y, tr.end.z - tr.start.z), n = Math.max(1, Math.ceil(L / 0.5));
          for (let i = 1; i <= n; i++) if (hits(at(i / n))) return { startedInSolid: false, didHit: true, fraction: (i - 1) / n };
          return { startedInSolid: false, didHit: false, fraction: 1 };
        },
        DebugScreenText: () => {},
      }, 'IPointScript'),
      Entities: checked({ FindByName: (n) => sim.ents.filter((e) => e.valid && e.name.toLowerCase() === n.toLowerCase()).map((e) => e.api) }, 'IEntities'),
      Console: checked({ Log: (s) => sim.log.push(String(s)) }, 'IConsole'),
    };
    const tmp = os.tmpdir(), id = process.pid + '_' + Math.random().toString(36).slice(2);
    const stub = path.join(tmp, `tpsim_stub_${id}.mjs`), file = path.join(tmp, `tpsim_${id}.mjs`);
    fs.writeFileSync(stub, 'const s = globalThis.__tpsim;\nexport const Instance = s.Instance, Entities = s.Entities, Console = s.Console;\n');
    const i = SRC.indexOf('// @trainpush-begin'), j = SRC.indexOf('// @trainpush-end');
    let src = SRC.slice(0, i) + '// @trainpush-begin\nconst TABLE = ' + JSON.stringify(table) + ';\n' + SRC.slice(j);
    src = src.replace(/from\s+["']cs_script\/point_script["']/g, 'from ' + JSON.stringify(pathToFileURL(stub).href));
    fs.writeFileSync(file, src);
    try { await import(pathToFileURL(file).href); } catch (e) { this.errors.push('load: ' + e); }
    fs.unlinkSync(stub); fs.unlinkSync(file);
    return this;
  }
  step() {
    if (this.think && this.t >= this.next - 1e-9) { try { this.think(); } catch (e) { this.errors.push(String(e)); } }
    // the engine moves the trains; a rider moves with his train
    for (const e of this.ents) {
      if (!e.valid || this.t >= e.stopAt) continue;
      const a = e.path[0], b = e.path[1], L = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
      const old = { ...e.pos };
      e.u += e.dir * e.speed * TICK;
      if (e.u >= L) { e.u = L; e.dir = -1; } else if (e.u <= 0) { e.u = 0; e.dir = 1; }
      e.pos = V(a[0] + (b[0] - a[0]) * e.u / L, a[1] + (b[1] - a[1]) * e.u / L, a[2] + (b[2] - a[2]) * e.u / L);
      for (const p of this.pawns) if (p.onTrain === e) { p.pos.x += e.pos.x - old.x; p.pos.y += e.pos.y - old.y; p.pos.z += e.pos.z - old.z; }
    }
    // a train box overlapping a player after the train moved: CS2 catches him (on the leading face)
    for (const p of this.pawns) {
      const [a, b] = this.hull(p);
      p.caughtNow = this.ents.some((e) => e.valid && this.boxesOf(e).some(([m, M]) => overlap(a, b, m, M)));
      if (p.caughtNow) this.caught++;
      if (this.world.some((x) => overlap(a, b, x.mins, x.maxs))) this.inWorld++;
    }
    // the player's own movement (friction), blocked by the world and by train boxes on every face, as the engine does
    for (const p of this.pawns) {
      if (p.caughtNow || p.onTrain) { p.vel = V(); continue; }
      const sp = Math.hypot(p.vel.x, p.vel.y); const k = sp > 0 ? Math.max(0, sp - Math.max(sp, 80) * 5.2 * TICK) / sp : 0;
      p.vel.x *= k; p.vel.y *= k; p.vel.z = 0;
      const np = V(p.pos.x + p.vel.x * TICK, p.pos.y + p.vel.y * TICK, p.pos.z);
      const [a, b] = this.hull(p, np);
      const solid = this.world.map((x) => [x.mins, x.maxs]).concat(...this.ents.filter((e) => e.valid).map((e) => this.boxesOf(e)));
      if (!solid.some(([m, M]) => overlap(a, b, m, M))) p.pos = np; else p.vel = V();
    }
    this.t += TICK;
  }
  run(s) { const n = Math.round(s / TICK); for (let i = 0; i < n; i++) this.step(); return this; }
}

const results = [];
function check(name, ok, detail = '') { results.push(ok); console.log((ok ? 'PASS ' : 'FAIL ') + name + (detail ? '  -- ' + detail : '')); }
const tableOf = (...trains) => ({ version: 1, trains: trains.map(([name, pieces]) => ({ name, pieces })) });
function apiOk(sim) { return !sim.errors.length && !apiProblems.size; }
function api(sim) { return (sim.errors.length ? ' errors: ' + sim.errors.slice(0, 2).join('; ') : '') + (apiProblems.size ? ' undeclared: ' + [...apiProblems].join(', ') : ''); }

const WALL = [BOX([-16, -96, 0], [16, 96, 48])];
const LEDGE = [BOX([-48, -32, 0], [48, 32, 16])];

// 1. a solid wall ping-pongs along x at 80 u/s over a player standing in its way: pushed, never caught
{
  const sim = new Sim(); sim.addTrain('wall', WALL, [[0, 0, 0], [400, 0, 0]], 80); const p = sim.addPawn([100, 0, 0]);
  await sim.load(tableOf(['wall', WALL])); sim.run(12);
  check('(1) wall at 80 u/s: a player in its way is pushed, never caught', sim.caught === 0 && (sim.teleports.get(0) || 0) > 10 && apiOk(sim),
    `caught ticks ${sim.caught}, teleports ${sim.teleports.get(0) || 0}, player x ${p.pos.x.toFixed(0)}` + api(sim));
}
// 2. fast: 500 u/s
{
  const sim = new Sim(); sim.addTrain('wall', WALL, [[0, 0, 0], [800, 0, 0]], 500); sim.addPawn([200, 0, 0]); sim.addPawn([600, 40, 0]);
  await sim.load(tableOf(['wall', WALL])); sim.run(10);
  check('(2) wall at 500 u/s, two players: never caught', sim.caught === 0 && apiOk(sim), `caught ticks ${sim.caught}` + api(sim));
}
// 3. players on top, behind and beside are left alone
{
  const sim = new Sim(); const w = sim.addTrain('wall', WALL, [[0, 0, 0], [400, 0, 0]], 80);
  const top = sim.addPawn([0, 0, 48], { onTrain: w }); const side = sim.addPawn([200, 130, 0]); const behind = sim.addPawn([-60, 0, 0]);
  await sim.load(tableOf(['wall', WALL])); sim.run(2.5);   // first leg only: going away from "behind"
  check('(3) on top, beside, behind: never pushed', !sim.teleports.get(top.id) && !sim.teleports.get(side.id) && !sim.teleports.get(behind.id) && apiOk(sim),
    `teleports top ${sim.teleports.get(top.id) || 0}, side ${sim.teleports.get(side.id) || 0}, behind ${sim.teleports.get(behind.id) || 0}` + api(sim));
}
// 4. a wall behind the player: the push stops at the wall, never into it (he is then caught, as by a plain train)
{
  const world = [BOX([300, -200, 0], [332, 200, 200])];
  const sim = new Sim(world); sim.addTrain('wall', WALL, [[0, 0, 0], [400, 0, 0]], 80); const p = sim.addPawn([100, 0, 0]);
  await sim.load(tableOf(['wall', WALL])); sim.run(4);
  check('(4) pinned against the world: never pushed into it', sim.inWorld === 0 && p.pos.x + HALF <= 300.01 && apiOk(sim),
    `ticks inside the world ${sim.inWorld}, player front ${(p.pos.x + HALF).toFixed(1)} (wall at 300), caught ticks ${sim.caught}` + api(sim));
}
// 5. ledges sliding out along +y (one piece each), a player standing in front of each; one stops half way
{
  const sim = new Sim();
  sim.addTrain('ledge1', LEDGE, [[0, 0, 32], [0, 64, 32]], 32); sim.addTrain('ledge2', LEDGE, [[200, 0, 64], [200, 64, 64]], 48, { stopAt: 0.7 });
  sim.addPawn([0, 60, 0]); sim.addPawn([200, 60, 20]);
  await sim.load(tableOf(['ledge1', LEDGE], ['ledge2', LEDGE])); sim.run(6);
  check('(5) ledges along y (one stops): never caught', sim.caught === 0 && apiOk(sim), `caught ticks ${sim.caught}` + api(sim));
}
// 6. two copies with one name (template), and a round restart that replaces the entity
{
  const sim = new Sim(); const a = sim.addTrain('blk', WALL, [[0, 0, 0], [400, 0, 0]], 120); sim.addTrain('blk', WALL, [[0, 400, 0], [400, 400, 0]], 120);
  sim.addPawn([150, 0, 0]); sim.addPawn([150, 400, 0]);
  await sim.load(tableOf(['blk', WALL])); sim.run(3);
  a.valid = false; const b = sim.addTrain('blk', WALL, [[0, 0, 0], [400, 0, 0]], 120);   // round restart: a new entity at the start
  const tp0 = sim.teleports.get(0) || 0; sim.run(0.05);
  const jump = (sim.teleports.get(0) || 0) - tp0;
  sim.run(4);
  check('(6) template copies both handled; a replaced entity starts fresh', sim.caught === 0 && jump <= 1 && apiOk(sim),
    `caught ticks ${sim.caught}, teleports right after the restart ${jump}` + api(sim));
}
// 7. the table the tool writes: two pieces on one train (a wall with a doorway), player in the doorway is left alone
{
  const PCS = [BOX([-16, -96, 0], [16, -24, 96]), BOX([-16, 24, 0], [16, 96, 96])];
  const sim = new Sim(); sim.addTrain('door', PCS, [[0, 0, 0], [400, 0, 0]], 80); const inDoor = sim.addPawn([150, 0, 0]); sim.addPawn([150, 60, 0]);
  await sim.load(tableOf(['door', PCS])); sim.run(5);
  check('(7) wall with a doorway: the player in the doorway passes, the other is pushed', !sim.teleports.get(inDoor.id) && sim.caught === 0 && apiOk(sim),
    `teleports in the doorway ${sim.teleports.get(inDoor.id) || 0}, caught ticks ${sim.caught}` + api(sim));
}
const n = results.filter(Boolean).length;
console.log(`${n}/${results.length} checks passed`);
if (VERBOSE) console.log(apiProblems);
process.exit(n === results.length ? 0 : 1);
