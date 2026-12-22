// lab.test.mjs: the BUILT lab script against mock_lab.mjs. Run node tools/build.mjs first.   node test/lab.test.mjs [--full]
//   --full also runs the unshortened !auto once and holds each experiment to its budget (about 20 s more)
// It proves the script's logic and the lab's verdicts in made-up engines. It says nothing about how CS2 behaves.
// AI-generated (Claude) for skink52. Simulated only.
import { makeEngine, Keys, Move } from './mock_lab.mjs';

let fails = 0;
const ok = (c, name, more) => { console.log((c ? 'ok    ' : 'FAIL  ') + name + (c || more === undefined ? '' : '  ' + more)); if (!c) fails++; return !!c; };
const clean = (E, name) => ok(!E.problems.length && !E.exceptions().length, name + ': no exception, no bad call', JSON.stringify(E.problems.concat(E.exceptions()).slice(0, 4)));
const ended = (E) => /LABRESULT \{/.test(E.log[E.log.length - 1] || '');          // the last line of every run
const verdict = (E) => { const l = E.log.filter((x) => /LABRESULT /.test(x)); try { return l.length ? JSON.parse(l[l.length - 1].split('LABRESULT ')[1]) : {}; } catch (e) { return {}; } };
const table = (E) => { const i = E.log.map((l) => /=== TABLE/.test(l)).lastIndexOf(true), T = {}; for (const l of E.log.slice(i)) { const m = /^\[tlt\] (\S+) (\S+) (PASS|FAIL|INVALID|HUMAN|INFO|XFAIL) ?(.*)$/.exec(l); if (m) T[m[1] + ' ' + m[2]] = { st: m[3], kv: m[4] }; } return T; };
const st = (T, k) => (T[k] ? T[k].st : 'missing');
const flush = (E) => E.log.push('-');
const CAM = { OFF: 0, OWN: 2, FOLLOW: 3 };
/** nothing of a seat or an experiment is left on anybody */
function whole(E, name, men) {
    const bad = [];
    for (const c of men || E.players) {
        if (!c._on || !(c._pawn._hp > 0)) continue; const p = c._pawn;
        if (p.GetModelScale() !== 1) bad.push(c._slot + ' scale ' + p.GetModelScale()); if (p.GetMoveType() !== Move.WALK) bad.push(c._slot + ' movetype ' + p.GetMoveType()); if (p._cam && p._cam._mode !== 0) bad.push(c._slot + ' camera ' + p._cam._mode);
        if (p._glow) bad.push(c._slot + ' glow');
    }
    if (E.api.Seats.crew.size) bad.push('crew ' + E.api.Seats.crew.size); if (E.conns.size) bad.push('outputs ' + E.conns.size);
    ok(!bad.length, name + ': every pawn whole', bad.slice(0, 5).join(', '));
}

// ---------------------------------------------------------------- the experiments in each made-up engine
{
    const E = makeEngine({ profile: 'ideal' }); E.run(1); flush(E); E.chat('!auto quick');
    ok(E.run(700, () => ended(E)), 'ideal: !auto quick reaches the END line', E.log.slice(-1)[0]); const T = table(E); console.log('      game time ' + Math.round(E.time) + ' s');
    for (const f of ['solidpush', 'excl', 'exclmove', 'nocol', 'pair', 'phys']) ok(st(T, 'E2 ' + f) === 'PASS' && /provisional=1/.test(T['E2 ' + f].kv), 'ideal: E2 ' + f + ' PASS, provisional', JSON.stringify(T['E2 ' + f]));
    ok(st(T, 'E2 solid') === 'XFAIL', 'ideal: E2 solid XFAIL (crushed at the wall, as expected)'); ok(st(T, 'E2 mixed') === 'INFO' && /would=PASS/.test(T['E2 mixed'].kv), 'ideal: E2 mixed is a reference, not ranked'); ok(/form=excl arch=A/.test((T['E2 VERDICT'] || {}).kv), 'ideal: verdict form=excl');
    for (const f of ['solid', 'solidpush', 'excl', 'exclmove', 'pair', 'phys']) for (const k of ['', '_live']) ok(st(T, 'E3 ' + f + k) === 'PASS', 'ideal: E3 ' + f + k + ' PASS', JSON.stringify(T['E3 ' + f + k]));
    ok(st(T, 'E3 nocol') === 'XFAIL' && st(T, 'E3 nocol_live') === 'XFAIL', 'ideal: E3 nocol XFAIL (bullets go through, as expected)');
    ok(E.log.filter((l) => /E3 \S+_live /.test(l)).every((l) => / others=0 /.test(l)), 'ideal: nobody but the four shooters fires in the live phase');
    for (const k of ['RUN bots_held', 'E4 world', 'E4 parent', 'E5 crew', 'E5 restart', 'E6 grid', 'E10 A', 'E10 E', 'G6 shells']) ok(st(T, k) === 'PASS', 'ideal: ' + k + ' PASS', JSON.stringify(T[k]));
    { const i = (x) => E.log.findIndex((l) => x.test(l)); ok(i(/start E5 quick restart/) > i(/end G6/), 'the round restart comes after every other result'); }
    for (const c of ['front60', 'wall', 'deck']) ok(E.log.some((l) => new RegExp('E2 excl_' + c + ' .* jump=\\S+ setdown=\\S+ .*ondeck=\\S+ .*setups=2').test(l)), 'ideal: E2 ' + c + ' prints jump, setdown, ondeck and setups'); ok(/ met=([5-9]|1\d|20) /.test(T['E10 A'].kv + ' '), 'ideal: E10 says how many men it met', T['E10 A'].kv);
    for (const k of ['E1 smooth', 'E7 zoom', 'E8 gear', 'E9 sound', 'G1 view', 'G2 crowd', 'G3 look', 'G4 fog', 'G5 dolly', 'G7 glow', 'E2 feel', 'E4 look', 'E5 eyes']) ok(st(T, k) === 'HUMAN', 'ideal: ' + k + ' HUMAN');
    ok(E.log.every((l) => l.length <= (/LABRESULT/.test(l) ? 900 : 220)), 'every line at most 220 characters, LABRESULT at most 900'); { const J = verdict(E); console.log('      ' + JSON.stringify(J)); ok(J.status === 'done' && J.run === 'auto_quick' && J.form === 'excl' && J.arch === 'both' && J.arch_e2 === 'A' && J.decision === 'clear' && J.provisional === 1 && J.fail === 0 && J.xfail === 3 && J.invalid === 0 && J.bullets === 'impact' && J.restart === 'PASS' && J.bots === 20, 'LABRESULT names form, architecture and decision; what was meant to fail is no FAIL'); } ok(E.log.filter((l) => /^\[tlr\]/.test(l)).every((l) => /^\[tlr\] \S+ \S+( \S+=\S*)* -> (PASS|FAIL|INVALID|HUMAN|INFO|XFAIL)$/.test(l)), 'every [tlr] line has the contract form');
    const w = E.ent('tk_D1_hull')._writes; E.chat('!tour D1 laneA'); E.run(0.5); const m0 = w.Move, t0 = w.Teleport; E.run(2); ok(w.Move - m0 === 128 && w.Teleport === t0, 'A: one Move a tick, no Teleport while driving', JSON.stringify(w));
    E.chat('!stop'); E.run(1); whole(E, 'ideal'); clean(E, 'ideal');
}
{
    const run = (profile, cmd, s) => { const E = makeEngine({ profile }); E.run(1); flush(E); E.chat('!' + cmd); ok(E.run(s, () => ended(E)), profile + ': !' + cmd + ' ends'); clean(E, profile); whole(E, profile); return table(E); };
    const all = (T, exp, L, want) => { for (const [f, w] of Object.entries(L)) ok(st(T, exp + ' ' + f) === w, want + ': ' + exp + ' ' + f + ' ' + w, JSON.stringify(T[exp + ' ' + f])); };
    let T = run('sticky', 'e2 quick', 400); all(T, 'E2', { solid: 'XFAIL', solidpush: 'FAIL', excl: 'PASS', exclmove: 'PASS', pair: 'PASS', nocol: 'PASS', phys: 'PASS' }, 'sticky'); ok(/form=excl/.test(T['E2 VERDICT'].kv), 'sticky: verdict excl');
    T = run('noexcl', 'e2 quick', 400); all(T, 'E2', { solidpush: 'FAIL', excl: 'INVALID', exclmove: 'INVALID', pair: 'INVALID', nocol: 'PASS' }, 'noexcl'); ok(/reason=same_as_solid/.test(T['E2 excl'].kv) && /form=nocol/.test(T['E2 VERDICT'].kv), 'noexcl: verdict nocol');
    // the engine is kind to everybody and ignores the key: every case passes, and only the probe knows that "excl" was plain solid
    T = run('keyignored', 'e2 quick', 400); all(T, 'E2', { solidpush: 'PASS', excl: 'INVALID', exclmove: 'INVALID', pair: 'INVALID' }, 'keyignored'); ok(/would=PASS reason=same_as_solid/.test(T['E2 excl'].kv) && /form=solidpush/.test(T['E2 VERDICT'].kv), 'keyignored: an exclusion that does nothing is not chosen', JSON.stringify(T));
    T = run('deaf', 'e3 quick', 200); ok(['solid', 'solidpush', 'excl', 'exclmove', 'pair', 'phys'].every((f) => ['', '_live'].every((k) => { const q = T['E3 ' + f + k]; return q.st === 'FAIL' && /fallback=OnGunFire\+hitTank/.test(q.kv); })), 'deaf: E3 FAIL with the fallback, traces and live', JSON.stringify(T));
    T = run('localframe', 'e4', 60); ok(st(T, 'E4 parent') === 'PASS' && /frame=local/.test(T['E4 parent'].kv), 'localframe: E4 finds the local frame', JSON.stringify(T));
    T = run('turretlag', 'e4', 60); ok(st(T, 'E4 world') === 'FAIL' && st(T, 'E4 parent') === 'FAIL', 'turretlag: a turret one tick behind its hull FAILS E4', JSON.stringify(T));
    T = run('deadballs', 'g6', 60); ok(st(T, 'G6 shells') === 'FAIL', 'deadballs: shells nobody sees fly FAIL G6', JSON.stringify(T));
    T = run('onebad', 'e2 quick front60', 100); ok(st(T, 'E2 excl') === 'PASS', 'onebad: one bot that obeys nothing is left out');
    T = run('stopdeaf', 'e2 quick front60', 100); ok(st(T, 'E2 excl') === 'PASS', 'stopdeaf: the control finds bot_zombie'); T = run('stopdeaf', 'e5 quick', 100); ok(st(T, 'E5 crew') === 'PASS' && !/crossed=0/.test(T['E5 crew'].kv), 'stopdeaf: zombies are woken for the live fire and put back', JSON.stringify(T));
    T = run('frozenbots', 'auto quick', 300); ok(st(T, 'E2 all') === 'INVALID' && st(T, 'E10 all') === 'INVALID' && st(T, 'E3 all') === 'INVALID', 'frozenbots: E2, E3 and E10 INVALID, not FAIL');
    { // bots that never fire: the ride proves nothing, the traces still do
        const E = makeEngine({ profile: 'ideal', patch: (t) => t.replace('labCmd("bot_stop 0; bot_zombie 0")', 'labCmd("bot_stop 1")') }); E.run(1); flush(E); E.chat('!e3 quick excl'); E.run(100, () => ended(E)); T = table(E); ok(st(T, 'E3 excl') === 'PASS' && st(T, 'E3 excl_live') === 'INVALID' && /bots_did_not_fire/.test(T['E3 excl_live'].kv), 'no shots: the live row is INVALID, the traces decide', JSON.stringify(T));
        flush(E); E.chat('!e5 quick'); E.run(100, () => ended(E)); T = table(E); ok(st(T, 'E5 crew') === 'INVALID' && /reason=ride/.test(T['E5 crew'].kv) && st(T, 'E5 restart') === 'INVALID' && /not_run/.test(T['E5 restart'].kv), 'no shots: E5 INVALID, and an untried restart says so', JSON.stringify(T));
    }
    { // few bots: a PASS needs a minimum of men
        const E = makeEngine({ profile: 'ideal' }); E.run(1); E.chat('!bots 5'); E.run(1); flush(E); E.chat('!e2 quick front60'); E.run(100, () => ended(E)); T = table(E); ok(st(T, 'E2 excl') === 'INVALID' && /few=front60/.test(T['E2 excl'].kv), 'five bots: too few men per form is INVALID', JSON.stringify(T['E2 excl']));
    }
    { // a listen server must not decide the cost
        const E = makeEngine({ profile: 'ideal', dedicated: false }); E.run(1); flush(E); E.chat('!e6 quick'); E.run(100, () => ended(E)); T = table(E); ok(st(T, 'E6 grid') === 'INFO' && /us0=\S+ us1=\S+ us2=\S+ us4=/.test(T['E6 grid'].kv) && st(T, 'E6 crowd') === 'INFO', 'listen server: E6 is INFO only', JSON.stringify(T)); ok(E.ent('tk_X1_hull')._motion === true, 'the physics tanks are awake again');
    }
}

// ---------------------------------------------------------------- the frame round it: men between two tanks, places in the pen, chat lines
{
    const E = makeEngine({ profile: 'ideal' }); E.run(2); const { labTank, lab } = E.api, B = E.players.filter((c) => c._bot), A = labTank('D3'), Z = labTank('D4'), put = (t, x, y, yaw) => t.ap.reset(t, { pos: { x, y, z: 0 }, yaw });
    // two hulls close in on four men standing between them
    put(A, 1900, 2300, 0); put(Z, 2700, 2300, 180); for (const t of [A, Z]) { t.noCrush = true; t.ctl = () => ({ throttle: 0.5, steer: 0, brake: false, slow: false, aimPoint: null }); }
    B.slice(0, 4).forEach((c, i) => { c._pawn._p = { x: 2300, y: 2246 + 36 * i, z: 2 }; c._pawn._v = { x: 0, y: 0, z: 0 }; }); let deep = 0;
    const inside = (t, p) => { const q = E.api.TankCore.toLocal(t.out.pose.pos, t.out.pose.basis, p), H = t.cfg.hull; return Math.min(q.x + 16 - H.x0, H.x1 - q.x + 16, q.y + 16 + H.y, H.y - q.y + 16); };
    for (let i = 0; i < 64 * 6; i++) { E.step(); for (const c of B.slice(0, 4)) for (const t of [A, Z]) deep = Math.max(deep, inside(t, c._pawn._p)); }
    ok(deep < 6, 'two tanks closing on four men: nobody ends up inside a hull', deep); ok(A.pos.x < Z.pos.x - 250, 'and the hulls stay apart', A.pos.x + ' ' + Z.pos.x); ok(B.slice(0, 4).every((c) => c._pawn._hp > 0), 'nobody is crushed with crushing off');
    E.chat('!home'); E.run(0.2); E.api.lab.toPark.clear(); E.chat('!reset'); E.run(1);
    const spot = new Map(B.map((c) => [c._slot, [Math.round(c._pawn._p.x), Math.round(c._pawn._p.y)].join()])); ok(new Set(spot.values()).size === B.length, 'every bot has its own place in the pen');
    E.leave(B[2]); E.chat('!reset'); E.run(1); ok(B.every((c, i) => i === 2 || [Math.round(c._pawn._p.x), Math.round(c._pawn._p.y)].join() === spot.get(c._slot)), 'and keeps it when another one has gone');
    const n = E.said; for (const c of ['help', 'help', 'tune show', 'dbg 1', 'dbg 0', 'world grid', 'world trace']) E.chat('!' + c); E.run(10); ok(E.said - n >= 3 && E.said - n <= 4, 'seven answers at once: at most four chat lines, one a second', E.said - n); ok(lab.says.length === 0, 'and the queue is empty'); clean(E, 'frame');
    ok(E.cvars.mp_timelimit === '180' && E.cvars.mp_maxrounds === '999', 'the match has a time limit and rounds'); ok(E.log.some((l) => /game type 3 mode 0/.test(l)), 'game type and mode are in the log');
}

// ---------------------------------------------------------------- seats, with people
{
    const E = makeEngine({ profile: 'ideal', dedicated: false }); E.run(1); const a = E.join(false, 2), b = E.join(false, 3); E.run(0.5); const { Seats, labTank, ApplyA } = E.api, D1 = labTank('D1'), pos = (n) => E.ent(n)._p;
    const guns = a._pawn._guns.map((w) => w._c).join(), at0 = { ...a._pawn._p }; a._pawn._p = { x: -1536, y: 120, z: 2 }; E.run(0.1);
    E.chat('!drive', a); E.run(0.2); ok(Seats.rec(a._slot) && Seats.rec(a._slot).tank === D1, '!drive with no id takes the nearest tank');
    ok(a._pawn.GetModelScale() === 0.02 && a._pawn.GetMoveType() === Move.NONE && !a._pawn._guns.length, 'driver is small, frozen and bare'); ok(a._pawn._cam._mode === CAM.FOLLOW && a._pawn._cam._cfg.followEntity === E.ent('tk_D1_cam'), 'chase camera follows the anchor');
    const sets = a._pawn._eyeSets, x0 = pos('tk_D1_hull').x; E.keys(a, Keys.FORWARD); E.run(2); const x1 = pos('tk_D1_hull').x; ok(x1 - x0 > 150, 'W drives forward', x1 - x0);
    E.keys(a, Keys.FORWARD | Keys.LEFT); E.run(1); ok(E.ent('tk_D1_hull')._a.yaw > 15, 'A turns left', E.ent('tk_D1_hull')._a.yaw); ok(a._pawn._eyeSets === sets, 'eye angles are never written while driving');
    ok(Math.hypot(a._pawn._p.x - pos('tk_D1_hull').x, a._pawn._p.y - pos('tk_D1_hull').y) < 6, 'the driver rides along'); const v = E.ent('tk_D1_vis')._p; ok(Math.hypot(v.x - pos('tk_D1_hull').x, v.y - pos('tk_D1_hull').y) < 0.1, 'the drawn hull sits on the solid one');
    E.keys(a, Keys.JUMP); E.run(1.5); ok(Math.abs(D1.v) < 1, 'SPACE brakes');
    E.chat('!gun D1', b); E.run(0.1); ok(b._pawn._cam._mode === CAM.OWN && !b._pawn._cam._parent, 'gunner: a camera the script places, off its parent');
    b._pawn._eye = { pitch: 0, yaw: D1.yaw + 90, roll: 0 }; const y0 = D1.tyaw; E.keys(a, 0); E.run(1.5); ok(D1.tyaw - y0 > 30, 'the turret follows the gunner', D1.tyaw - y0); ok(Math.hypot(b._pawn._cam._p.x - pos('tk_D1_turret').x, b._pawn._cam._p.y - pos('tk_D1_turret').y) < 60, 'sight camera stays at the turret');
    // fire: D3 parked abeam gets hit in its side
    const h0 = Seats.stats.hits; E.chat('!stop'); E.run(0.2); E.chat('!solo D3', a); E.run(0.1); a._pawn._eye = { pitch: 2, yaw: 0, roll: 0 }; E.run(3); E.keys(a, Keys.ATTACK); E.run(0.1); E.keys(a, 0); E.run(1.5);
    ok(Seats.stats.shots >= 1 && Seats.stats.hits === h0 + 1, 'solo: the shell hits the next tank', JSON.stringify(Seats.stats)); ok(E.log.some((l) => /shell -> D4 (hull|turret) rear x1.6/.test(l)), 'and names tank, part and face', E.log.filter((l) => /shell/.test(l)).join()); ok(Seats.shellCount() === 0 && Math.abs(pos('shell_1').y - 2600) < 1, 'the shell prop is back in its place');
    const view = (k) => { E.keys(a, k); E.run(1 / 64); E.keys(a, 0); E.run(0.1); }; view(Keys.LOOK_AT_WEAPON); ok(a._pawn._cam._mode === CAM.OWN, 'F: sight'); view(Keys.LOOK_AT_WEAPON); ok(a._pawn._cam._mode === CAM.FOLLOW, 'F again: chase');
    for (const c of ['hull', 'self', 'dolly 900', 'anchor']) { E.chat('!cam ' + c, a); E.run(0.2); ok(a._pawn._cam._mode === (c === 'self' ? CAM.OWN : CAM.FOLLOW), '!cam ' + c); }
    const hp = a._pawn._hp; E.hurt(a._pawn, { damage: 80, damageTypes: 2, attacker: b._pawn }); ok(a._pawn._hp === hp, 'no damage reaches the crew');
    E.keys(a, Keys.USE); E.run(0.2); ok(Seats.isCrew(a._slot), 'a tap on E does not throw him out'); E.run(0.3); E.keys(a, 0); E.run(0.3); ok(!Seats.isCrew(a._slot) && Seats.last().exit === 'left', 'E held: out on the left', JSON.stringify(Seats.last())); ok(a._pawn._guns.map((w) => w._c).join() === guns, 'his weapons are back'); whole(E, 'after E', [a]);
    // the alley, too narrow at the sides; then nowhere to go
    const put = (id, x, y, yaw) => { const t = labTank(id); t.ap.reset(t, { pos: { x, y, z: 0 }, yaw }); }; put('D3', -3072, 1856, 0); E.chat('!drive D3', a); E.run(0.2); E.chat('!out', a); E.run(0.2); ok(Seats.last().exit === 'rear', 'alley: out at the rear', Seats.last().exit); whole(E, 'alley', [a]);
    E.chat('!home'); E.run(0.1); E.chat('!drive D3', a); E.run(0.1); const fits = E.api.lab; const find = E.api.TankCore.findExit; E.api.TankCore.findExit = () => null; E.chat('!out', a); E.run(0.1); ok(Seats.isCrew(a._slot) && Seats.stats.refused === 1, 'no room: he stays'); E.api.TankCore.findExit = find; void fits; void at0; void ApplyA;
    // dying, a new round, leaving the server, a script reload: all aboard
    E.hurt(a._pawn, { damage: 1, damageTypes: 0 }); E.api.lab.killing = true; E.hurt(a._pawn, { damage: 1e4 }); E.api.lab.killing = false; E.run(0.2); ok(!Seats.isCrew(a._slot), 'killed aboard: seat free'); E.run(3); ok(a._pawn._hp > 0, 'alive again'); whole(E, 'next life', [a]);
    E.chat('!drive D3', a); E.run(0.1); E.command('mp_restartgame 1'); E.run(2); ok(!Seats.isCrew(a._slot) && E.api.lab.on.length === 15, 'new round: seat free, 15 tanks found again'); whole(E, 'new round');
    E.chat('!solo D2', a); E.run(0.5); E.reloadScript(); E.run(0.5); ok(E.api.lab.on.length === 15, 'script reload: 15 tanks'); whole(E, 'reload');
    const bot = E.players.find((c) => c._bot); E.api.Seats.enter(bot._slot, E.api.labTank('D1'), 'driver'); E.chat('!drive D1', a); E.run(0.2); ok(E.api.Seats.isCrew(a._slot) && !E.api.Seats.isCrew(bot._slot), 'a bot gives its seat to a player'); ok(bot._pawn.GetModelScale() === 1 && bot._pawn.GetMoveType() === Move.WALK && (!bot._pawn._cam || bot._pawn._cam._mode === 0), 'the bot is whole');
    E.leave(a); E.run(0.3); ok(!E.api.Seats.crew.size && !E.api.labTank('D1').driven, 'gone from the server: seat free');
    // over a man of the other side
    E.chat('!drive D4', b); E.run(0.2); const foe = E.players.find((c) => c._bot && c._team === 2); let died = 0; foe._pawn._p = { x: 420, y: -32, z: 2 }; E.keys(b, Keys.FORWARD); for (let i = 0; i < 64 * 4; i++) { E.step(); if (!(foe._pawn._hp > 0) || foe._pawn._hp < 100) died = 1; } E.keys(b, 0); ok(died, 'a tank at speed hurts an enemy in its way');
    E.chat('!stop'); E.run(0.5); whole(E, 'seats'); clean(E, 'seats');
}

// ---------------------------------------------------------------- the gunship and the probes for the eyes
{
    const E = makeEngine({ profile: 'ideal' }); E.run(1); const a = E.join(false, 3); E.run(0.5); const { Seats, Gunship } = E.api, gs = E.ent('gs_hull'), ang = [];
    for (let i = 0; i < 640; i++) { E.step(); ang.push(Math.hypot(gs._p.x, gs._p.y)); } ok(Math.max(...ang) - Math.min(...ang) < 0.1, 'the gunship keeps its circle'); const p0 = { ...gs._p }; E.run(1); const cr = p0.x * gs._p.y - p0.y * gs._p.x; ok(cr > 0 && gs._a.roll < 0, 'left-hand circle, left wing down');
    E.chat('!g1', a); E.run(0.5); ok(a._pawn._cam._mode === CAM.OWN && Math.abs(a._pawn._cam._p.z - 3420) < 5, '!g1: camera under the hull', a._pawn._cam._p.z); ok(a._pawn._p.x > 3800 && a._pawn._p.y > 3900, 'his pawn waits in the booth');
    a._pawn._eye = { pitch: 80, yaw: 0, roll: 0 }; for (let g = 0; g < 3; g++) { const n = Gunship.log.length; E.keys(a, Keys.ATTACK); E.run(0.1); E.keys(a, 0); E.run(4.5); ok(Gunship.log.length > n, 'gun ' + Gunship.GUNS[g].name + ' fires and lands'); E.keys(a, Keys.LOOK_AT_WEAPON); E.run(1 / 64); E.keys(a, 0); E.run(0.05); }
    E.chat('!g1 alt', a); E.run(1); ok(Math.abs(Math.hypot(gs._p.x, gs._p.y) - 4300) < 1, '!g1 alt: the larger circle');
    for (const c of ['', ' home', ' below']) { E.chat('!g2' + c, a); E.run(0.3); } E.chat('!g3 thermal', a); E.run(0.2); ok(Math.abs(a._pawn._p.x - 4000) < 1, '!g3 thermal: the pawn stands in the heat half'); E.chat('!g3 plain', a); E.run(0.2); ok(Math.abs(a._pawn._p.x - 3856) < 1, '!g3 plain: and back');
    E.chat('!g4', a); E.run(0.1); ok(a._pawn._in && a._pawn._in.SetFogController === 'fog_gun', '!g4 sends SetFogController'); E.chat('!g5 3000', a); E.run(0.2); ok(a._pawn._cam._mode === CAM.FOLLOW && a._pawn._cam._cfg.cameraOffset.x === 3000 && a._pawn._cam._cfg.followEntity === E.ent('gs_dolly'), '!g5: dolly camera'); E.chat('!g5 off', a); E.run(0.1); ok(a._pawn._cam._mode === CAM.OWN, '!g5 off');
    E.chat('!g7', a); E.run(0.1); ok(E.players.some((c) => c._pawn._glow), '!g7 glows'); E.chat('!g7 off', a); E.run(0.1); E.chat('!out', a); E.run(0.3); ok(a._pawn._in.SetFogController === 'fog_main' && !Seats.isCrew(a._slot), 'out: his own fog again'); whole(E, 'gunship'); clean(E, 'gunship');
}

// ---------------------------------------------------------------- every command, !stop in the middle of every experiment
{
    const E = makeEngine({ profile: 'ideal' }); E.run(1); const a = E.join(false, 2); E.run(0.5); const run = (c, s, who = a) => { E.chat('!' + c, who); E.run(s); }, LX = () => E.api.LabExp.busy();
    for (const c of ['e1 hull', 'e1 side', 'e1 kerb street', 'e2', 'e2 me', 'e2 me pair', 'e3', 'e3 human', 'e3 human awp', 'e3 human shotgun', 'e4', 'e5', 'e6', 'e7', 'e7 1', 'e7 2', 'e7 3', 'e7 4', 'e7 5 1200', 'e7 6', 'e8', 'e9', 'e10', 'g6']) for (const s of c === 'e5' || c === 'e2' ? [3.3, 14] : [6]) {
        run(c, s); const was = LX(); run('stop', 0.4); if (!ok(was === c.split(' ')[0], '!' + c + ' runs, stopped after ' + s + ' s', was)) continue; whole(E, '!' + c);
    }
    ok(E.api.labTank('D1').cfg.vmaxRoad === 330, 'the borrowed profile was given back'); ok(E.cvars.fov_cs_debug === '0', '!stop takes the zoom cheat back'); for (const i of ['Skin', 'SetPlaybackRate', 'StartSound', 'StopSound', 'SetMessage']) ok(E.inputs[i] > 0, 'input ' + i + ' was sent');
    flush(E); run('e2 deck excl one', 0); ok(E.run(30, () => ended(E)), '!e2 <case> <form> one'); ok(st(table(E), 'E2 excl') === 'PASS', 'and gives one row'); flush(E); run('e5 quick restart', 0); ok(E.run(80, () => ended(E)), '!e5 restart: goes on through the new round'); ok(E.log.some((l) => /E5 restart .*-> PASS/.test(l)), 'E5 restart PASS', E.log.filter((l) => /E5 /.test(l)).join('\n'));
    flush(E); run('e9', 3); run('heard yes', 15); run('heard no', 0.1); ok(E.run(90, () => ended(E)), '!e9 ends by itself'); ok(/yes=1 no=0/.test(table(E)['E9 fixed'].kv) && /yes=0 no=1/.test(table(E)['E9 one'].kv) && /yes=0 no=0/.test(table(E)['E9 hull'].kv), '!heard is counted for each of the three', JSON.stringify(table(E))); ok(E.clientSent > 0, 'the sound for one client was sent');
    flush(E); run('e2 me', 0); ok(E.run(80, () => ended(E)), '!e2 me ends by itself'); ok(/embed=\S+ jump=/.test(table(E)['E2 feel'].kv), 'and leaves its numbers in a HUMAN row', JSON.stringify(table(E)['E2 feel']));
    run('form P3 nocol', 0.1); ok(E.ent('tk_P3_hull')._col === false, '!form P3 nocol'); run('form P3 excl', 0.1); ok(E.ent('tk_P3_hull')._col, '!form P3 excl'); run('form P1 excl', 0.1); ok(E.api.labTank('P1').form === 'solid', '!form P1 excl is refused'); run('form P1 solidpush', 0.1); ok(E.api.labTank('P1').pushOn, '!form P1 solidpush');
    run('world grid', 0.1); ok(E.api.lab.world.name === 'grid', '!world grid'); run('tour D2 sbend 150', 30); ok(E.api.labTank('D2').pos.x > -900, '!tour drives it', E.api.labTank('D2').pos.x); run('world trace', 0.1);
    run('tune fast', 0.1); ok(E.api.labTank('D1').cfg.vmaxRoad === 400, '!tune fast'); run('tune street', 0.1); ok(E.api.labTank('D1').cfg.vmaxRoad === 300 && E.log.some((l) => /street: top 300, full lock \d+ u\/s at \S+ deg\/s, radius \d+ u, rolls out in \d+ u/.test(l)), '!tune street, with circle and way to roll out'); run('tune base', 0.1); ok(E.api.labTank('D1').cfg.vmaxRoad === 330, '!tune base'); run('tune push.crushFrom 90', 0.1); ok(E.api.labTank('D1').cfg.push.crushFrom === 90, '!tune with a path'); run('tune show', 0.1); run('tune ewrite move', 0.1); run('tour X1 laneE 150', 2); ok(E.ent('tk_X1_hull')._writes.Move > 100, '!tune ewrite move'); run('tune crush 0', 0.1); run('tune nonsense 3', 0.1);
    for (const c of ['dbg 2', 'status', 'help', 'bots 6', 'home', 'reset', 'dbg 0', 'cam hull', 'out', 'nonsense']) run(c, 0.3); ok(E.players.filter((c) => c._bot && c._on).length === 6, '!bots 6'); ok(!E.api.LabExp.isAuto() && !LX(), '!help does not set itself off');
    run('auto quick', 1, undefined); ok(E.api.LabExp.isAuto(), 'say !auto from the server console, no player'); run('stop', 0.2, undefined); E.scriptIn.e4({}); E.run(0.2); ok(LX() === 'e4', 'script input e4'); E.scriptIn.stop({}); E.run(0.2); E.cheats.tl('e6'); E.run(0.2); ok(LX() === 'e6', 'console command tl'); E.cheats.tl('stop'); E.run(0.2);
    // an exception or an overrun ends that experiment only
    E.api.LabExp.list.e4.gen = function* () { yield; throw new Error('made up'); }; E.api.LabExp.list.e2.budget = 0.5; E.api.LabExp.ORDER.splice(2, 9, 'g6'); flush(E); run('auto quick', 0); ok(E.run(60, () => ended(E)), 'auto goes on after an exception and an overrun'); const T = table(E); ok(/exception/.test((T['E4 all'] || {}).kv) && /timeout/.test((T['E2 all'] || {}).kv) && st(T, 'G6 shells') !== 'missing', 'both INVALID', JSON.stringify(T));
    whole(E, 'commands'); ok(E.exceptions().every((x) => /made up/.test(x)) && !E.problems.length, 'commands: no other exception, no bad call', JSON.stringify(E.problems.concat(E.exceptions()).slice(0, 4)));
}
{
    const E = makeEngine({ profile: 'ideal', patch: (t) => t.replace('autostart: 0', 'autostart: 3') }); E.run(8); ok(E.api.LabExp.isAuto(), '--auto 3 starts by itself');
}

// ---------------------------------------------------------------- unattended: nobody there, a warm-up, bots that wait for a player, a round restart in the middle
{
    const auto = (E) => E.api.LabExp.isAuto(), J = (E) => E.log.filter((l) => /LABRESULT/.test(l)).length;
    let E = makeEngine({ profile: 'ideal', warmup: true }); E.run(18); ok(!auto(E), 'alone: not before 20 s'); ok(E.players.filter((c) => c._bot).length === 20, 'alone: the bots come in without a player'); E.run(3); ok(auto(E), 'alone: !auto starts 20 s after the map load'); E.chat('!stop'); E.run(0.2); ok(J(E) === 1 && verdict(E).status === 'stopped', 'a stopped run says so in LABRESULT'); E.run(40); ok(!auto(E), 'and does not start again'); clean(E, 'alone');
    E = makeEngine({ profile: 'ideal', warmup: true }); E.cvars.mp_teamname_1 = 'labauto_quick'; E.join(false, 2); E.run(60, () => E.api.LabExp.busy() === 'e2'); E.run(20); E.command('mp_restartgame 1'); E.run(2);
    ok(E.log.some((l) => /round restarted: E2 starts again/.test(l)), 'switch: a round restart in E2 puts E2 back in the queue'); ok(E.run(900, () => ended(E)), 'switch: labauto_quick with a player there runs to the end'); const V = verdict(E); ok(V.status === 'done' && V.run === 'auto_quick' && V.form === 'excl' && V.invalid === 0 && V.decision === 'clear', 'and gives the same answer', JSON.stringify(V)); E.run(60); ok(J(E) === 1 && !auto(E), 'once per map load'); whole(E, 'unattended'); clean(E, 'unattended');
    E = makeEngine({ profile: 'ideal' }); E.join(false, 2); E.run(40); ok(!auto(E), 'a player there: no automatic start'); E.cvars.mp_teamname_1 = 'labauto'; E.run(1.5); ok(auto(E), 'until the switch says so'); for (let i = 0; i < 2; i++) { E.run(8); E.command('mp_restartgame 1'); E.run(2); } ok(E.log.some((l) => /E4 all INVALID|E4 end reason=round_restart -> INVALID/.test(l)), 'a second restart in one experiment: INVALID, next'); clean(E, 'restarts');
    E = makeEngine({ profile: 'ideal' }); E.cvars.mp_teamname_1 = 'labmanual'; E.run(40); ok(!auto(E), 'labmanual: never by itself');
    E = makeEngine({ profile: 'ideal' }); E.run(2); E.chat('!world grid'); E.run(40); ok(!auto(E), 'a command typed before: called off');
    E = makeEngine({ profile: 'ideal' }); E.run(2); E.reloadScript(); E.run(22); ok(auto(E), 'a script reload before the start keeps it'); E.reloadScript(); E.run(30); ok(!auto(E), 'a reload during the run ends it for good');
    E = makeEngine({ profile: 'ideal' }); E.run(1); E.leave(E.players[0]); const cmd = E.cvars; E.run(20); ok(auto(E), 'a missing bot is asked for'); void cmd; E.run(6); ok(E.api.LabExp.busy() === 'e4', 'and the run goes on', E.log.slice(-3).join());
    E = makeEngine({ profile: 'nocheats' }); E.run(1); E.chat('!e2 quick'); ok(E.run(60, () => ended(E)), 'nocheats: !e2 ends'); ok(verdict(E).invalid === 1 && verdict(E).fail === 0, 'nocheats: bots that walk by themselves make E2 INVALID, not FAIL', JSON.stringify(verdict(E)));
    flush(E); E.chat('!auto quick'); E.run(12); ok(E.log.filter((l) => /!!! THE BOTS DO NOT STAND STILL.*sv_cheats 1/.test(l)).length === 1, 'nocheats: one loud line before the first experiment'); ok(E.run(300, () => ended(E)) && verdict(E).decision === 'incomplete' && verdict(E).fail === 0, 'nocheats: the run ends as incomplete', JSON.stringify(verdict(E))); clean(E, 'nocheats');
}
if (process.argv.includes('--full')) {
    const E = makeEngine({ profile: 'ideal' }); E.run(1); flush(E); E.chat('!auto'); ok(E.run(1800, () => ended(E)), 'full !auto ends'); console.log('      game time ' + Math.round(E.time) + ' s');
    for (const l of E.log) { const m = /end (\S+) after (\S+) s/.exec(l); if (m) { const b = E.api.LabExp.list[m[1].toLowerCase()].budget; console.log('      ' + m[1] + ' ' + m[2] + ' s of ' + b); ok(Number(m[2]) <= b * 1.2, m[1] + ' ' + m[2] + ' s, budget ' + b); } } const J = verdict(E); console.log('      ' + JSON.stringify(J)); ok(J.decision === 'clear' && J.fail === 0 && J.invalid === 0 && !J.provisional, 'full: clear'); clean(E, 'full');
}
console.log(fails ? fails + ' FAILED' : 'all ok (simulated)'); process.exitCode = fails ? 1 : 0;
