// fxpool_test.mjs: does create/fxpool.js borrow, start, stop, limit and clear as its header says, and does a match play the same with effects
// on and off? For whoever changes fxpool.js; it is also an example of using the pool.
//   node create/test/fxpool_test.mjs [-v]       a few seconds, no CS2; exit code 1 when a check fails
//   FXPOOL=<file> before it: test that file instead (used to try broken copies: they must fail)
// How far checked: Simulated only. AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE).
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
const self = fileURLToPath(import.meta.url), here = path.dirname(self), CASE = process.env.FXPOOL_CASE;
const HAVE = { dust: ['info_particle_system', 3], fire: ['info_particle_system', 2], flash: ['prop_dynamic', 2], mark: ['prop_dynamic', 3], boom: ['point_soundevent', 4], jolt: ['env_shake', 2], many: ['info_particle_system', 24] };
const POOLS = { dust: { kind: 'particle', secs: 0.5, fade: 0.5 }, fire: { kind: 'particle', secs: 20 }, flash: { kind: 'prop', secs: 0.1, full: 'refuse' }, mark: { kind: 'prop', secs: Infinity }, boom: { kind: 'sound', secs: 2 }, jolt: { kind: 'shake', secs: 0.7 },
  many: { kind: 'particle', secs: 0.4 }, ghost: { kind: 'sound', secs: 1 }, odd: { kind: 'laser' } };

if (process.argv[1] !== self) { /* loaded by the mock as a scenario: the default export below */ } else {
  const src = path.resolve(process.env.FXPOOL || path.join(here, '..', 'fxpool.js')), tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'fxpool')), verbose = process.argv.includes('-v'), t0 = Date.now();
  const js = path.join(tmp, 'fx_case.js'), ents = path.join(tmp, 'ents.json');
  fs.writeFileSync(js, 'import { Instance, Console, Entities } from "cs_script/point_script";\n' + fs.readFileSync(src, 'utf8') + `
const G = /** @type {any} */ (globalThis), pools = ${JSON.stringify(POOLS)}; pools.mark.secs = Infinity;
const fx = makeFxPool({ PREFIX: "tt_", BUDGET: 128, BURST: 40, PARK: { x: 0, y: 0, z: -3000 }, ON: G.process.env.FXPOOL_CASE !== "game_off", POOLS: pools }); G.FX = fx;
Instance.OnBeginRoundRestart(() => fx.clear()); Instance.OnRoundStart(() => fx.clear()); Instance.OnScriptReload({ before: () => { fx.clear(); return null; } });
let ball = null;
Instance.SetThink(() => {
  Instance.SetNextThink(Instance.GetGameTime());
  if (G.FX_GAME) {      // a little game that lives on random numbers, with effects all over it
    if (!ball || !ball.IsValid()) ball = Entities.FindByName("ball")[0];
    const p = { x: Math.random() * 1000, y: Math.random() * 1000, z: 0 }; ball.Move({ position: p });
    for (const c of Instance.GetAllPlayerControllers()) { const q = c.GetPlayerPawn(); if (q && q.IsAlive() && Math.random() < 0.002) q.TakeDamage({ damage: 5 + Math.floor(Math.random() * 40) }); }
    if (Math.random() < 0.3 && fx.on()) { fx.play("dust", p); fx.play("mark", p, { scale: 0.5 + fx.rnd() }); fx.play("boom", p); fx.play("ghost", p); fx.play("flash", p, { angles: { pitch: 0, yaw: 360 * fx.rnd(), roll: 0 } }); }
  }
  fx.tick(); if (G.FX_NONE) G.FX_NONE.tick();
});
G.FX_MAKE = (cfg) => G.FX_NONE = makeFxPool({ PREFIX: "tt_", TAG: "none", POOLS: pools, ...cfg });
Instance.SetNextThink(0);
`);
  const list = [{ name: 'ball', cls: 'prop_dynamic' }]; for (const [k, [cls, n]] of Object.entries(HAVE)) for (let i = 1; i <= n; i++) list.push({ name: 'tt_' + k + '_' + i, cls, origin: [0, 0, -3000] });
  fs.writeFileSync(ents, JSON.stringify(list));
  let failed = 0; const run = (name, extra) => { const r = spawnSync(process.execPath, [path.join(here, 'mock_point_script.mjs'), js, ents, 'scenario=' + self, ...extra], { encoding: 'utf8', env: { ...process.env, FXPOOL_CASE: name } }); if (verbose) console.log(r.stdout + r.stderr); return r; };
  const ok = (name, good, r) => { if (!good) failed++; console.log((good ? 'pass  ' : 'FAIL  ') + name); if (r && !good) console.log(r.stdout.split('\n').filter((l) => /scenario|ERROR|PROBLEM|Error|^ {2}/.test(l)).slice(0, 24).join('\n') + r.stderr.slice(0, 500)); };
  let r = run('steps', ['players=2', 'seconds=90', 'round=1000']); if (r.status === 0) console.log(r.stdout.split('\n').filter((l) => /^\[scenario\]/.test(l)).join('\n')); ok('steps: every rule of the header, one after the other', r.status === 0, r);
  const traces = ['on', 'off'].map((m) => { const f = path.join(tmp, m + '.txt'), q = run('game_' + m, ['players=12', 'seconds=90', 'round=25', 'seed=5', 'trace=' + f]); ok('a match with effects ' + m, q.status === 0, q); return { text: fs.existsSync(f) ? fs.readFileSync(f, 'utf8') : '', out: q.stdout }; });
  const game = (t) => t.split('\n').filter((l) => !/^((e|! fire) tt_|! log \[fx\])/.test(l)).filter((l, i, a) => !/^t\d+$/.test(l) || (a[i + 1] && !/^t\d+$/.test(a[i + 1]))).join('\n'), A = game(traces[0].text), B = game(traces[1].text);
  const uses = (t) => t.split('\n').filter((l) => /^! fire tt_/.test(l)).length;
  ok('the match is the same with effects on and off (' + A.split('\n').length + ' lines of it; inputs to effects ' + uses(traces[0].text) + ' / ' + uses(traces[1].text) + ')', A.length > 10000 && A === B && uses(traces[0].text) > 500 && uses(traces[1].text) === 0);
  fs.rmSync(tmp, { recursive: true, force: true }); console.log((failed ? failed + ' failed' : 'all pass') + ', ' + ((Date.now() - t0) / 1000).toFixed(1) + ' s'); process.exitCode = failed ? 1 : 0;
}

const E = globalThis.__mock_cs2, G = globalThis, bad = [], logs = [], ev = []; let gen = null, wait = 0, steps = 0, finished = false;
if (E && CASE) {
  G.FX_GAME = CASE !== 'steps';
  const msg = E.Console.Log; E.Console.Log = (t) => { logs.push(String(t)); return msg(t); };
}
function* rules(api) {
  const fx = G.FX, P = (x, y = 0, z = 0) => ({ x, y, z }), of = (n) => E.Entities.FindByName('tt_' + n)[0], calls = (n, from = 0) => ev.slice(from).filter((v) => v.n.startsWith(n)), at = (n) => of(n).GetAbsOrigin(), t0 = () => api.time;
  const is = (c, m) => { if (!c) bad.push(m); }, park = (n) => at(n).z === -3000, show = (l) => l.map((v) => v.n + '.' + v.m + '@' + v.t.toFixed(2)).join(' ');
  // found before anything is played: what runs already (an earlier life of the script) is stopped and parked
  yield 1; for (const n of Object.keys(HAVE)) for (let i = 1; i <= HAVE[n][1]; i++) { const l = calls(n + '_' + i).filter((v) => v.n === n + '_' + i); is(l.length === 1 && /^(Stop|StopSound|StopShake|Teleport)$/.test(l[0].m), 'lookup did not stop ' + n + '_' + i + ': ' + show(l)); }
  is(park('mark_2'), 'lookup did not park a prop that an earlier life had left out'); is(new Set(calls('').map((v) => v.t)).size >= 7, 'the lookup is not spread over ticks');

  // one of each kind
  let m = ev.length, t = t0(), h = fx.play('dust', P(100, 200, 5)); is(h && calls('dust', m).length === 1 && at('dust_1').x === 100, 'a play moves one entity at once, starts it later: ' + show(calls('dust', m))); yield 0.05;
  let l = calls('dust', m); is(l.length === 2 && l[1].m === 'Start' && l[1].t > l[0].t && l[1].n === l[0].n, 'Start in a later tick: ' + show(l)); yield 0.35; is(calls('dust', m).length === 2, 'stopped too early'); is(fx.live().dust === 1, 'live() ' + JSON.stringify(fx.live()));
  yield 0.2; l = calls('dust', m); is(l.length === 3 && l[2].m === 'Stop' && Math.abs(l[2].t - t - 0.5) < 0.05, 'Stop after secs: ' + show(l)); is(!fx.live().dust, 'over, but live'); is(!fx.move(h, P(1)), 'a handle still moves an effect that is over');
  m = ev.length; fx.play('boom', P(1)); fx.play('jolt', P(2)); fx.play('flash', P(3), { angles: { pitch: 10, yaw: 20, roll: 30 }, scale: 2 }); yield 0.05; is(calls('boom', m)[1]?.m === 'StartSound' && calls('jolt', m)[1]?.m === 'StartShake', 'sound and shake start: ' + show(calls('', m)));
  is(at('flash_1').x === 3 && of('flash_1').GetModelScale() === 2 && of('flash_1').GetAbsAngles().yaw === 20, 'a prop: place, scale, angles'); yield 0.1; is(park('flash_1'), 'the prop is parked after secs'); yield 1; is(calls('jolt', m).pop().m === 'StopShake', 'the shake is ended');
  fx.play('flash', P(4)); fx.play('flash', P(4)); is(of('flash_1').GetModelScale() === 1 && of('flash_1').GetAbsAngles().yaw === 0, 'scale or angles of the one before are left over'); m = fx.count.refused; is(fx.play('flash', P(5)) === null && fx.count.refused === m + 1 && at('flash_1').x === 4, 'full: "refuse" cuts a running one short'); yield 2;

  // all in use: the oldest is borrowed; the stop of the one before does not end the new one
  m = ev.length; const a = fx.play('dust', P(10), { secs: 1 }); yield 0.1; fx.play('dust', P(20), { secs: 3 }); yield 0.1; fx.play('dust', P(30), { secs: 3 }); yield 0.5; t = t0(); const mb = ev.length, d = fx.play('dust', P(40), { secs: 2 });
  is(at(a.s.pool.name + '_' + a.s.i).x === 40, 'the oldest was not the one borrowed'); is(fx.count.borrowed === 1, 'borrowed ' + fx.count.borrowed); is(!fx.stop(a) && !fx.move(a, P(99)), 'the old handle still works on a borrowed effect'); yield 1.5; l = calls('dust_' + d.s.i, mb);
  is(l.length === 3 && l[0].m === 'Stop' && l[1].m === 'Teleport' && l[2].m === 'Start', 'borrowed: Stop, move, Start, and no stop of the old one: ' + show(l)); yield 0.7; l = calls('dust_' + d.s.i, mb); is(l.length === 4 && l[3].m === 'Stop' && Math.abs(l[3].t - t - 2) < 0.05, 'borrowed: its own stop: ' + show(l)); yield 2;
  // free ones: the longest idle first, and not one that still hangs in the air
  const s1 = fx.play('dust', P(1)); yield 0.6; const s2 = fx.play('dust', P(2)); yield 0.1; const s3 = fx.play('dust', P(3)); is(new Set([s1.s.i, s2.s.i, s3.s.i]).size === 3, 'an effect that is fading was taken while others were idle'); yield 2;
  const turn = []; for (let k = 0; k < 3; k++) { turn.push(fx.play('dust', P(k)).s.i); yield 1.2; } is(new Set(turn).size === 3, 'not the longest idle first: ' + turn);
  fx.play('dust', P(1), { secs: 2 }); fx.play('dust', P(2), { secs: 2 }); fx.play('dust', P(3)); yield 0.7; is(fx.play('dust', P(4), { full: 'refuse' }) === null, 'one that still hangs in the air counts as free'); yield 0.5; is(!!fx.play('dust', P(4), { full: 'refuse' }), 'faded out, but not free'); yield 3;
  // lasting marks: the fourth replaces the first; delay; stop by hand
  for (let k = 1; k <= 4; k++) { fx.play('mark', P(k)); yield 0.05; } is([1, 2, 3].map((i) => at('mark_' + i).x).sort().join() === '2,3,4', 'lasting marks: ' + [1, 2, 3].map((i) => at('mark_' + i).x)); yield 1; is(fx.live().mark === 3, 'marks do not last');
  m = ev.length; t = t0(); h = fx.play('fire', P(7), { delay: 0.5 }); yield 0.4; is(calls('fire', m).length === 1, 'delay is not kept'); yield 0.2; is(calls('fire', m)[1]?.m === 'Start', 'delay: never started'); m = ev.length; is(fx.move(h, P(8)) && at('fire_' + h.s.i).x === 8 && fx.stop(h) && calls('fire', m).pop().m === 'Stop', 'move and stop by hand'); is(!fx.stop(h), 'stopped twice');
  h = fx.play('flash', P(1), { secs: 1 }); for (let k = 0; k < 12; k++) { yield 1 / 64; is(fx.move(h, P(k)), 'a prop does not follow'); } is(calls('flash').pop().m === 'Move', 'a following prop must use Move'); yield 2;

  // the budget: a storm of 10 s
  yield 1; m = ev.length; t = t0(); const c0 = { ...fx.count }; for (let k = 0; k < 640; k++) { fx.play('many', P(k)); yield 1 / 64; } l = calls('many', m); const secs = t0() - t, drops = fx.count.dropped - c0.dropped;
  is(l.length <= 40 + 128 * secs + 3 && l.length > 0.8 * 128 * secs, 'budget 128 a second: ' + l.length + ' calls in ' + secs.toFixed(1) + ' s'); is(drops > 150, 'nothing was dropped: ' + drops); let most = 0; for (const v of l) most = Math.max(most, l.filter((x) => x.t >= v.t && x.t < v.t + 1).length); is(most <= 128 + 2 * 40, 'most calls in one second ' + most);
  yield 1; l = calls('many', m); is(l.filter((v) => v.m === 'Start').length === l.filter((v) => v.m === 'Stop').length, 'an effect was not stopped'); is(!fx.live().many, 'left running after the storm'); api.log('storm: ' + l.length + ' engine calls in 10 s, budget 128 a second; most in one second ' + most + '; dropped ' + drops + ' of 640');

  // nothing here, wrong names, wrong places: skipped, one line each
  for (let k = 0; k < 50; k++) { is(fx.play('ghost', P(1)) === null, 'ghost'); fx.play('nonsense', P(1)); fx.play('toString', P(1)); fx.play('odd', P(1)); yield 1 / 64; } for (const [n, k] of [['tt_ghost_1', 1], ['"nonsense"', 1], ['"toString"', 1], ['"odd"', 1]]) is(logs.filter((x) => x.includes(n)).length === k, n + ': ' + logs.filter((x) => x.includes(n)).length + ' log lines');
  m = ev.length; for (const q of [undefined, null, {}, P(NaN), P(1, Infinity)]) is(fx.play('dust', q) === null && fx.move(null, q) === false, 'a bad position is not skipped'); is(ev.length === m, 'a bad position reaches the engine'); fx.stop(null); fx.stop(undefined);

  // an engine that throws; an entity that goes away
  let threw = 0; const sure = (fn) => { try { return fn(); } catch (e) { threw++; return undefined; } }; G.FX_THROW = 'boom'; m = logs.length; for (let k = 0; k < 6; k++) { sure(() => fx.play('boom', P(1))); yield 0.1; } yield 2.2; G.FX_THROW = ''; is(!threw, 'a throwing engine call reached the caller'); is(logs.slice(m).length === 1, 'errors logged ' + logs.slice(m).length + ' times'); is(fx.count.errors >= 6, 'errors are not counted'); m = ev.length; yield 2; fx.play('boom', P(2)); yield 0.1; is(calls('boom', m).pop()?.m === 'StartSound', 'the pool is dead after the engine threw');
  m = ev.length; is(fx.play('dust', P(8), { angles: { pitch: 0, yaw: NaN, roll: 0 } }) === null, 'not moved, but a handle'); yield 0.2; is(!calls('dust', m).some((v) => v.m === 'Start'), 'an effect that could not be moved starts at the place of the one before');
  fx.play('flash', P(1), { secs: 9 }); fx.play('flash', P(2), { secs: 9 }); is(fx.play('flash', P(3), { full: 'borrow', angles: { pitch: NaN, yaw: 0, roll: 0 } }) === null, 'not moved, but a handle (prop)'); yield 0.1; is([1, 2].filter((i) => park('flash_' + i)).length === 1 && fx.live().flash === 1, 'a borrowed prop that could not be moved stays out for good'); yield 9;
  h = fx.play('fire', P(1), { secs: 0.2 }); yield 0.1; m = ev.length; G.FX_THROW = 'fire'; yield 0.3; G.FX_THROW = ''; yield 1.2; is(calls('fire', m).filter((v) => v.m === 'Stop').length === 2 && !fx.live().fire, 'a stop that failed is not tried again: ' + show(calls('fire', m))); m = ev.length; yield 1.5; is(!calls('fire', m).length, 'a stop is sent again after it worked');
  h = fx.play('fire', P(1), { fade: 4 }); yield 0.1; fx.stop(h); yield 0.1; const g = fx.play('fire', P(2)); is(g && g.s.i !== h.s.i && fx.play('fire', P(3), { full: 'refuse' }) === null, 'the fade given to one play is forgotten when it is stopped by hand'); fx.stop(g); yield 4.2;
  fx.play('fire', P(1), { secs: NaN, fade: NaN, delay: NaN }); is(fx.live().fire === 1, 'NaN times: not played'); yield 0.1; fx.clear(); yield 0.3; fx.play('dust', P(1), { secs: NaN }); yield 1; is(!fx.live().dust, 'secs NaN never ends');
  let none = G.FX_MAKE({ BUDGET: 0 }); yield 0.3; is(none.play('dust', P(1)) === null, 'budget 0 still plays'); G.FX_NONE = null;
  G.FX_LOOKUP = true; none = G.FX_MAKE({}); yield 0.3; G.FX_LOOKUP = false; yield 1.2; is(!!none.play('jolt', P(1)), 'one lookup that threw ends the pool for good'); none.clear(); G.FX_NONE = null;
  G.FX_LOOKUP = true; fx.clear(); is(sure(() => fx.play('jolt', P(1))) === null && !threw, 'a throwing lookup reached the caller'); G.FX_LOOKUP = false; fx.clear(); yield 0.5;
  // (an engine that only logs a call on an entity that is gone)
  G.FX_QUIET = true; yield 0.5; of('dust_3').Kill(); for (let k = 0; k < 4; k++) { const q = fx.play('dust', P(60 + k)); is(q && q.s.e.IsValid(), 'an entity that is gone is played on'); yield 0.1; } G.FX_QUIET = false; is(fx.live().dust === 2, 'one gone, two left: ' + fx.live().dust); yield 2;
  of('fire_1').Kill(); for (let k = 0; k < 3; k++) { sure(() => fx.play('fire', P(50 + k))); yield 0.1; } is(!threw && at('fire_2').x === 52, 'a pool with one entity gone does not go on with the other'); of('fire_2').Kill(); sure(() => fx.play('fire', P(1))); yield 0.1; is(!threw && fx.play('fire', P(1)) === null, 'all gone: skipped');

  // round restart and script reload: all stopped, parked, nothing still to come, the new entities are used
  yield 1; fx.play('mark', P(1)); fx.play('dust', P(1), { secs: 30 }); yield 0.1; fx.play('dust', P(2), { delay: 1 }); fx.play('boom', P(1)); m = ev.length; G.FX_RELOAD();
  is(calls('dust', m).filter((v) => v.m === 'Stop').length === 2 && calls('boom', m).some((v) => v.m === 'StopSound') && [1, 2, 3].every((i) => park('mark_' + i)), 'reload: not everything was stopped: ' + show(calls('', m))); m = ev.length; yield 2; is(!calls('', m).some((v) => /^Start/.test(v.m)), 'something started after clear()'); is(!Object.keys(fx.live()).length, 'live after clear()');
  const old = of('dust_1'); fx.play('dust', P(5), { secs: 30 }); fx.play('mark', P(9)); yield 0.1; m = ev.length; api.endRound(0, api.RR.DRAW); yield 5; is(api.stats.restarts === 1 && !old.IsValid(), 'the round did not restart: ' + api.stats.restarts + ' ' + old.IsValid()); is(calls('dust', m)[0]?.m === 'Stop' && calls('mark', m)[0]?.m === 'Teleport', 'round restart: not stopped: ' + show(calls('dust', m)));
  is(!Object.keys(fx.live()).length, 'live after the restart'); h = fx.play('fire', P(77)); yield 0.1; is(h && at('fire_' + h.s.i).x === 77 && h.s.e.IsValid(), 'the entities of the new round are not used'); is(logs.filter((x) => x.startsWith('[fx]') && x.includes('tt_ghost_1')).length === 1, 'missing pool: a line every round');
  fx.play('fire', P(1)); m = ev.length; fx.set(false); is(calls('fire', m).filter((v) => v.m === 'Stop').length === 2, 'off: what runs is not stopped'); is(fx.play('dust', P(1)) === null && ev.slice(m).every((v) => v.m !== 'Start'), 'off: still plays'); fx.set(true); is(!!fx.play('dust', P(1)), 'on again: does not play');
  const R = Array.from({ length: 1000 }, () => fx.rnd()); is(R.every((x) => x >= 0 && x < 1) && Math.abs(R.reduce((x, y) => x + y) / 1000 - 0.5) < 0.05, 'rnd()');
}
export default {
  setup(api) {
    if (CASE !== 'steps') return; api.cvars.mp_ignore_round_win_conditions = '1';      // (the rounds end when the test says so)
    for (const [C, l] of [['Entity', ['FireInput', 'Teleport', 'Move']], ['BaseModelEntity', ['SetModelScale']]]) for (const m of l) { const P = E[C].prototype, f = P[m]; P[m] = function (o) {
      const n = this._n || ''; if (n.startsWith('tt_')) { ev.push({ n: n.slice(3), m: m === 'FireInput' ? o.input : m, t: api.time }); if (G.FX_THROW && n.startsWith('tt_' + G.FX_THROW)) throw new Error('the engine says no'); if (G.FX_QUIET && !this._ok) return undefined; } return f.apply(this, arguments); }; }
    const find = E.Entities.FindByName; E.Entities.FindByName = (n) => { if (G.FX_LOOKUP) throw new Error('no lookup'); return find(n); };
    G.FX_RELOAD = () => api.hooks.OnScriptReload[0].before();
    find('tt_mark_2')[0]._p = { x: 5, y: 5, z: 5 }; gen = rules(api);
  },
  tick(api) { if (!gen || api.time < wait - 1e-6) return; const r = gen.next(); steps++; if (r.done) { gen = null; finished = true; } else wait = api.time + r.value; },
  check() { if (CASE === 'steps' && !finished) bad.push('did not finish: ' + steps + ' steps'); return bad; },
};
