// freespot_test.mjs: does create/freespot.js keep players out of each other, and does the stand-in show the fault without it? For whoever
// changes freespot.js, solid_players.mjs or the mock; it doubles as an example of a scenario with solid players.
//   node create/test/freespot_test.mjs [-v]       about 15 s, no CS2; exit code 1 when a check fails
//   FREESPOT=<file> before it: test that file instead (used to try broken copies: they must fail)
// Cases: naive (64 players at 16 points in one tick with a plain Teleport: MUST be reported as stuck), bad (into a wall, over a pit: MUST be reported), wave (the same with place(), three times),
// full (64 into a room for fewer: who fits gets a place, and the search stays small), hostile (no pawn, no place, an engine that refuses),
// events (placed in OnPlayerReset over rounds, deaths and a reconnect), rooms (thin wall, low roof, pit, closet, play area), stack (five put on one spot).
// How far checked: Simulated only. AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE).
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { solidPlayers } from './solid_players.mjs';
const self = fileURLToPath(import.meta.url), here = path.dirname(self), CASE = process.env.FREESPOT_CASE;

// a room of 640 x 640 with 16 points 100 u apart; around x 2000: rooms with their own difficulty; everybody spawns round x -3000
const POINTS = Array.from({ length: 16 }, (_, i) => ({ x: -150 + 100 * (i % 4), y: -150 + 100 * (i >> 2), z: 0 }));
const box = (x0, y0, z0, x1, y1, z1) => ({ min: [x0, y0, z0], max: [x1, y1, z1] });
const walls = (x, y, w, h, t = 8) => [box(x - w - t, y - w - t, 0, x + w + t, y - w, h), box(x - w - t, y + w, 0, x + w + t, y + w + t, h), box(x - w - t, y - w, 0, x - w, y + w, h), box(x + w, y - w, 0, x + w + t, y + w, h)];
const PIT = { x: 3000, y: 0 }, LOW = { x: 2000, y: 0 }, THIN = { x: 2000, y: 1000 }, CLOSET = { x: 2000, y: 2000 }, EDGE = { x: 2000, y: 3000 };
const WORLD = [
  box(-8000, -8000, -64, 2900, 8000, 0), box(3100, -8000, -64, 8000, 8000, 0), box(2900, -8000, -64, 3100, -200, 0), box(2900, 200, -64, 3100, 8000, 0),      // the floor, with a hole x 2900 .. 3100, y -200 .. 200
  box(2900, -16, -64, 3100, 40, 0), box(2800, -300, -900, 3200, 300, -800),                                                                                   // a ledge over it: y -16 .. 40; its bottom 800 down
  ...walls(0, 0, 320, 160), ...walls(LOW.x, LOW.y, 120, 80), box(LOW.x - 128, LOW.y - 128, 80, LOW.x + 128, LOW.y + 128, 88),
  ...walls(THIN.x, THIN.y, 80, 160, 4), ...walls(CLOSET.x, CLOSET.y, 36, 160, 40),
];

if (process.argv[1] !== self) { /* loaded by the mock as a scenario: the default export below */ } else {
  const src = path.resolve(process.env.FREESPOT || path.join(here, '..', 'freespot.js')), tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'freespot')), verbose = process.argv.includes('-v');
  const js = path.join(tmp, 'fs_case.js'), ents = path.join(tmp, 'ents.json');
  // the script under test: the module and the few lines a game would have
  fs.writeFileSync(js, 'import { Instance, Console, Entities } from "cs_script/point_script";\n' + fs.readFileSync(src, 'utf8') + `
const MODE = Entities.FindByName("mode_*")[0].GetEntityName().slice(5), P = ${JSON.stringify(POINTS)};
const R = ${JSON.stringify({ PIT, LOW, THIN, CLOSET, EDGE })};
const spots = makeFreeSpot({ solid: (a, b) => MODE !== "stack" || !G.FS_FRIENDS || !(G.FS_FRIENDS(a) && G.FS_FRIENDS(b)), allowed: (x, y) => !(y > 2500) || x <= R.EDGE.x + 1 || x > R.EDGE.x + 500, fixed: (pawn, slot) => MODE === "stack" && slot === 2, ignore: (pawn, slot) => MODE === "stack" && slot === 5 });
const G = /** @type {any} */ (globalThis), waves = [2, 9, 16]; let done = 0;
const men = () => Instance.GetAllPlayerControllers().filter((c) => c.IsConnected()).map((c) => ({ slot: c.GetPlayerSlot(), pawn: c.GetPlayerPawn() })).filter((m) => m.pawn && m.pawn.IsAlive());
const at = (q, dx = 0, dy = 0) => ({ x: q.x + dx, y: q.y + dy, z: 0 });
if (MODE === "events") Instance.OnPlayerReset(({ player }) => { const c = player.GetPlayerController(); if (c) spots.place(c.GetPlayerSlot(), player, P[c.GetPlayerSlot() % 16], { others: P }); });
Instance.OnActivate(() => { Console.SetConvar("mp_respawn_on_death_t", 1); Console.SetConvar("mp_respawn_on_death_ct", 1); });
Instance.SetThink(() => {
  Instance.SetNextThink(Instance.GetGameTime());
  const t = Instance.GetGameTime();
  if (MODE !== "events" && done < waves.length && t >= waves[done]) {
    done++;
    for (const { slot, pawn } of men()) {
      if (MODE === "bad") { if (slot < 3) pawn.Teleport({ position: [at({ x: 330, y: 0 }), at(R.PIT, 0, -100), { x: -1000, y: 0, z: 100 }][slot] }); }
      else if (MODE === "naive") pawn.Teleport({ position: P[slot % 16] });
      else if (MODE === "wave") { const q = spots.place(slot, pawn, P[slot % 16], { angles: { pitch: 0, yaw: slot, roll: 0 }, others: P }); if (!q) throw new Error("place gave nothing"); }
      else if (MODE === "full") spots.place(slot, pawn, at(R.THIN, 30 * (slot % 4) - 45, 60 * ((slot >> 2) % 2) - 30), { others: [0, 1, 2, 3, 4, 5, 6, 7].map((i) => at(R.THIN, 30 * (i % 4) - 45, 60 * (i >> 2) - 30)) });
      else if (MODE === "hostile") {
        const p = at({ x: -1000, y: 300 * done }), want = (ok, m) => { if (!ok) throw new Error("hostile: " + m); };
        if (slot === 0) { want(spots.place(0, undefined, p) === null, "no pawn"); want(spots.place(0, pawn, { x: NaN, y: 0, z: 0 }) === null && spots.place(0, pawn, undefined) === null, "no place"); want(spots.freeSpot(0, pawn, { x: 0, y: Infinity, z: 0 }) === null, "freeSpot: no place"); spots.note(0, { x: NaN, y: 0, z: 0 }); }
        G.FS_THROW = ["GetAllPlayerControllers", "GetGameTime", "TraceBox"][done - 1]; const q = slot === 1 ? spots.place(1, pawn, { x: NaN, y: 0, z: 0 }, { others: [p] }) : spots.place(slot, pawn, p); G.FS_THROW = ""; want(!!q, "not put down");
      }
      else if (MODE === "rooms") {
        if (slot < 4) spots.place(slot, pawn, at(R.LOW)); else if (slot < 9) spots.place(slot, pawn, at(R.THIN)); else if (slot < 15) spots.place(slot, pawn, at(R.PIT, 0, 12));
        else if (slot < 18) { if (spots.freeSpot(slot, pawn, at(R.CLOSET, -18)) === null && slot === 15) throw new Error("an empty closet is refused"); if (slot >= 16) spots.place(slot, pawn, at(R.CLOSET, -18), { others: [at(R.CLOSET, 400)] }); }
        else if (slot < 24) spots.place(slot, pawn, at(R.EDGE)); else if (slot === 24) { spots.note(slot, at(R.EDGE, 700)); pawn.Teleport({ position: at(R.EDGE, 700) }); } else if (slot === 25) spots.place(slot, pawn, at(R.EDGE, 700));
      }
    }
  }
  if (MODE !== "naive" && MODE !== "bad") spots.tickUnstick();
});
Instance.SetNextThink(0);
`);
  const spawns = Array.from({ length: 64 }, (_, i) => ({ name: '', cls: i % 2 ? 'info_player_counterterrorist' : 'info_player_terrorist', origin: [-3000 + 80 * (i % 8), 80 * (i >> 3), 0] }));
  let failed = 0; const t0 = Date.now();
  const run = (name, players, secs, extra = []) => {
    fs.writeFileSync(ents, JSON.stringify([...spawns, { name: 'mode_' + name, cls: 'info_target' }]));
    const r = spawnSync(process.execPath, [path.join(here, 'mock_point_script.mjs'), js, ents, 'players=' + players, 'seconds=' + secs, 'scenario=' + self, ...extra], { encoding: 'utf8', env: { ...process.env, FREESPOT_CASE: name } });
    if (verbose) console.log(r.stdout + r.stderr); return r;
  };
  const ok = (name, good, r) => { if (!good) failed++; console.log((good ? 'pass  ' : 'FAIL  ') + name); if (r && (!good || verbose)) console.log(r.stdout.split('\n').filter((l) => /solid:|scenario|ERROR|PROBLEM|Error|failed/.test(l)).slice(0, 12).join('\n') + r.stderr.slice(0, 500)); else if (r) console.log('      ' + (/solid players: .*/.exec(r.stdout) || [''])[0]); };
  let r = run('naive', 64, 24, ['round=1000']);
  ok('naive: the stand-in reports 64 players at 16 points as put into each other', r.status === 1 && /solid: the script put slot \d+ and slot \d+ into each other/.test(r.stdout) && !/ERRORS|can walk/.test(r.stdout), r);
  ok('naive: and as stuck afterwards', /solid: slot \d+ and slot \d+ have been stuck/.test(r.stdout));
  r = run('bad', 4, 4, ['round=1000']); ok('bad: and reports a player put into a wall and one put over nothing; one put in the air falls to the ground', r.status === 1 && /slot 0 into a solid/.test(r.stdout) && /slot 1 over nothing/.test(r.stdout) && /scenario [^\n]*: 2 failed/.test(r.stdout), r);
  r = run('wave', 64, 24, ['round=1000']); ok('wave: 64 players at 16 points in one tick, three times: nobody in another', r.status === 0, r);
  r = run('events', 64, 60, ['round=12']); ok('events: placed at every spawn, over rounds and deaths: nobody in another', r.status === 0, r);
  r = run('rooms', 26, 8, ['round=1000', 'norespawn']); ok('rooms: not through a thin wall, under a low roof, not over a pit, not out of the play area; a full closet sends him on', r.status === 0, r);
  process.env.FREESPOT_NOTP = '1'; r = run('rooms', 26, 8, ['round=1000', 'norespawn']); ok('rooms: the same when CS2 refuses TracePlayer', r.status === 0, r); delete process.env.FREESPOT_NOTP;
  process.env.FREESPOT_NOTB = '1'; r = run('rooms', 26, 8, ['round=1000', 'norespawn']); ok('rooms: the same when CS2 refuses TraceBox', r.status === 0, r); delete process.env.FREESPOT_NOTB;
  r = run('hostile', 5, 24, ['round=1000']); ok('hostile: no pawn, no place, an engine that refuses the players, the clock or the box trace: nothing thrown, all put down apart', r.status === 0, r);
  r = run('full', 64, 4, ['round=1000', 'norespawn']); ok('full: 64 into a room for fewer: the room is filled, the search stays small', r.status === 1 && /scenario [^\n]*: 1 failed/.test(r.stdout) && /into each other/.test(r.stdout), r);
  r = run('stack', 12, 12, ['round=1000']); ok('stack: five on one spot are parted; who is fixed or ignored, and two who are not solid to each other, are not moved', r.status === 0, r);
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log((failed ? failed + ' failed' : 'all pass') + ', ' + ((Date.now() - t0) / 1000).toFixed(1) + ' s'); process.exitCode = failed ? 1 : 0;
}

const S = CASE ? solidPlayers({ world: WORLD, strict: CASE === 'stack', solid: (a, b) => CASE !== 'stack' || (a.ctl.slot !== 5 && b.ctl.slot !== 5 && !(a.ctl.slot >= 10 && b.ctl.slot >= 10)) }) : null, bad = []; let stackAt = null; const STILL = ['rooms', 'stack', 'bad', 'full', 'hostile'];
if (CASE && process.env.FREESPOT_NOTP) globalThis.__mock_cs2.Instance.TracePlayer = () => { throw new Error('refused'); };
if (CASE && process.env.FREESPOT_NOTB) globalThis.__mock_cs2.Instance.TraceBox = () => { throw new Error('refused'); };
let boxes = 0, boxTick = -1, boxMost = 0; if (CASE) for (const k of ['GetAllPlayerControllers', 'GetGameTime', 'TraceBox']) { const I = globalThis.__mock_cs2.Instance, f = I[k]; I[k] = (...a) => { if (globalThis.FS_THROW === k) throw new Error('refused'); if (k === 'TraceBox') boxes++; return f(...a); }; }
if (CASE) globalThis.FS_FRIENDS = (p) => p.ctl.slot >= 10;
const no = (m) => { if (!bad.includes(m)) bad.push(m); }, near = (p, q, r) => Math.abs(p.x - q.x) < r && Math.abs(p.y - q.y) < r;
export default {
  setup(api) {
    if (STILL.includes(CASE)) for (let i = 0; i < 64; i++) api.manual.add(i);      // they stand still, so that where they stand is where they were put
  },
  tick(api) {
    const pos = (i) => api.pawn(i)._p, step = api.tick;
    boxMost = Math.max(boxMost, boxes); boxes = 0;
    if (STILL.includes(CASE)) for (const c of api.players) if (c) { c.pawn._hp = 100; c.pawn.keys = 0; }
    S.tick();
    if (CASE === 'wave' && [3, 10, 17].includes(api.time)) for (const c of api.players) {      // one second after a wave: all 64 in the room, near their point, looking where told
      if (!c.pawn._alive) continue; const q = POINTS[c.slot % 16];
      if (!near(c.pawn._p, { x: 0, y: 0 }, 321)) { if (!near(c.pawn._p, { x: -2700, y: 300 }, 700)) no('slot ' + c.slot + ' left the room'); }      // (spawned by the engine since)
      else if (!near(c.pawn._p, q, 330)) no('slot ' + c.slot + ' is far from the point asked for');
    }
    if (CASE === 'rooms' && step === 64 * 3) {
      for (let i = 0; i < 4; i++) if (!near(pos(i), LOW, 120)) no('slot ' + i + ' is not in the low room');
      for (let i = 4; i < 9; i++) if (!near(pos(i), THIN, 80)) no('slot ' + i + ' went through the thin wall: ' + JSON.stringify(pos(i)));
      for (let i = 9; i < 15; i++) if (pos(i).z < -5) no('slot ' + i + ' fell into the pit');
      if (!near(pos(16), CLOSET, 36)) no('the second did not fit in the closet'); if (near(pos(17), CLOSET, 100) || !near(pos(17), { x: CLOSET.x + 400, y: CLOSET.y }, 40)) no('the third was not sent on from the closet: ' + JSON.stringify(pos(17)));
      for (let i = 18; i < 24; i++) if (pos(i).x > EDGE.x + 2) no('slot ' + i + ' is outside the play area');
      if (Math.hypot(pos(24).x - pos(25).x, pos(24).y - pos(25).y) > 60) no('put far away from a free place'); const e = pos(18); if (e.x !== EDGE.x || e.y !== EDGE.y) no('the first at a free point was not put on it');
    }
    if (CASE === 'full' && step === 64 * 2 + 10) { const l = [...Array(64).keys()].map(pos), own = l.filter((p, i) => near(p, THIN, 80) && !l.some((q, j) => j !== i && near(p, q, 31))).length, spots = new Set(l.map((p) => Math.round(p.x) + ' ' + Math.round(p.y))).size; console.log('full: ' + own + ' stand alone, ' + spots + ' places used, at most ' + boxMost + ' box traces in a tick'); if (spots < 12) no('the room was not filled: ' + spots); if (boxMost > 1500) no('the search ran away: ' + boxMost + ' box traces in a tick'); }
    if (CASE === 'bad' && step === 64 * 3 && Math.abs(pos(2).z) > 0.1) no('no gravity: ' + pos(2).z);
    if (CASE === 'stack' && step === 64 * 3) { stackAt = { x: -1000, y: 0, z: 0 }; for (const i of [0, 1, 2, 3, 4]) api.pawn(i)._p = { ...stackAt }; api.pawn(5)._p = { x: -1000, y: 500, z: 0 }; api.pawn(6)._p = { x: -1000, y: 500, z: 0 }; api.pawn(7)._p = { x: -1000, y: 1000, z: 0 }; for (const i of [8, 9]) api.pawn(i)._p = { x: -1000, y: 1500, z: 0 }; for (const i of [10, 11]) api.pawn(i)._p = { x: -1000, y: 2000, z: 0 }; }
    if (CASE === 'stack' && step === 64 * 6) {
      if (!near(pos(2), stackAt, 1)) no('the fixed one was moved'); if (!near(pos(5), { x: -1000, y: 500 }, 1) || !near(pos(6), { x: -1000, y: 500 }, 1)) no('an ignored one was moved, or got in the way'); if (!near(pos(7), { x: -1000, y: 1000 }, 1)) no('one who was free was moved');
      if ([8, 9].filter((i) => near(pos(i), { x: -1000, y: 1500 }, 1)).length !== 1) no('of a pair, not just one was moved'); if ([10, 11].some((i) => !near(pos(i), { x: -1000, y: 2000 }, 1))) no('two who are not solid to each other were parted');
      for (const i of [0, 1, 3, 4]) if (!near(pos(i), stackAt, 160)) no('slot ' + i + ' was put far away');
    }
  },
  check(api) {
    console.log('solid players: ' + JSON.stringify(S.n)); const n = S.n;
    if (['naive', 'wave'].includes(CASE) && n.mostInTick < 60) no('only ' + n.mostInTick + ' were put in one tick'); if (CASE === 'events' && (api.stats.restarts < 3 || n.put < 150)) no('too little happened: ' + api.stats.restarts + ' restarts, ' + n.put + ' put');
    if (CASE === 'naive' && n.stuckSteps < 10000) no('stuck players can walk'); else if (CASE === 'wave' && n.stuckSteps > 3000) no('players could not walk: ' + n.stuckSteps);
    return bad.concat(S.fails());
  },
};
