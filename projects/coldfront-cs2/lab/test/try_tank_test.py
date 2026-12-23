"""try_tank_test.py: the launcher's own decisions, with made-up folders, a made-up console and a made-up CS2. Starts no CS2. AI-generated (Claude).
  --no-window   without the part that makes the small window (off the screen); use it while somebody plays or CS2 runs"""
import argparse, contextlib, io, json, os, re, sys, tempfile, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools')); import try_tank as T
n = bad = 0; NO_WINDOW = '--no-window' in sys.argv      # read now: a case below puts its own words into sys.argv
def ok(c, t):
    global n, bad; n += 1
    if not c: bad += 1; print('FAIL', t)
def put(p, text, at):
    os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w').write(text); os.utime(p, (at, at))
B1, B2 = 'x\nconst TR_BUILD = "aaaa1111";', 'x\nconst TR_BUILD = "bbbb2222";'
with tempfile.TemporaryDirectory() as d:
    T.CS2, T.GAME, T.ROOT = d, d + '/game', d + '/lab'; c, g, t = d + '/content/csgo_addons/mg_tanklab/', d + '/game/csgo_addons/mg_tanklab/', time.time() - 1000; A = argparse.Namespace(town=False, stand_in=False, old=False); names = ['models/x/%d.vmdl' % i for i in range(7)]
    T.running = lambda: ''; T.room = lambda: 40.0; T.psutil = argparse.Namespace(process_iter=lambda *a: [], virtual_memory=lambda: argparse.Namespace(available=2 ** 35))
    put(c + 'maps/scripts/mg_tanklab.js', 'old', t); put(g + 'maps/scripts/mg_tanklab.vjs_c', 'old', t + 1); put(g + 'maps/mg_tanklab.vpk', 'x', t); ok(T.plan(A)[1:3] == ('mg_tanklab', False), 'old script: not the new one'); no = T.blocked(A, *T.plan(A)[:3]); ok('not ready' in no, 'the old tank is refused: ' + no); A.old = True; ok(T.blocked(A, *T.plan(A)[:3]) == '', '--old takes it'); A.old = False
    put(c + 'maps/scripts/mg_tanklab.js', B1, t + 5); ok(not T.plan(A)[2], 'copied, not compiled: still the old one'); put(g + 'maps/scripts/mg_tanklab.vjs_c', B1, t + 6); ok(T.plan(A)[1:3] == ('mg_tanklab', True), 'new script, stand-in'); ok(T.blocked(A, *T.plan(A)[:3]) == '', 'and it may start')
    put(c + 'maps/scripts/mg_tanklab.js', B2, t + 5); ok(not T.plan(A)[2], 'another build is compiled than the one that lies there'); put(c + 'maps/scripts/mg_tanklab.js', B1, t + 5)
    for v, part in ((15.9, 'needs 16'), (16.1, '')): T.room = lambda v=v: v; no = T.blocked(A, *T.plan(A)[:3]); ok(part in no and bool(no) == bool(part), 'memory %.1f: %s' % (v, no))
    for v, part in (('game', 'Close it'), ('server', 'Tell Claude')): T.running = lambda v=v: v; ok(part in T.blocked(A, *T.plan(A)[:3]), 'CS2 there: ' + v)
    T.running = lambda: ''; put(d + '/lab/out/trial/own_tank.json', json.dumps(dict(models=names)), t); put(c + 'maps/mg_tanklab_own.vmap', 'x', t); put(g + 'maps/mg_tanklab_own.vpk', 'x', t + 9)
    for q in names[:6]: put(c + q, 'x', t); put(g + q + '_c', 'x', t + 2)
    ok(T.plan(A)[1] == 'mg_tanklab', 'six of seven models: stand-in'); put(c + names[6], 'x', t); put(g + names[6] + '_c', 'x', t + 2); ok(T.plan(A)[1] == 'mg_tanklab_own', 'all there: our own'); A.stand_in = True; ok(T.plan(A)[1] == 'mg_tanklab', '--stand-in'); A.stand_in = False
    put(d + '/lab/out/trial/own_tank.json', json.dumps(dict(models=names, errors=['x'])), t); ok(T.plan(A)[1] == 'mg_tanklab', 'a stage with faults: stand-in'); put(d + '/lab/out/trial/own_tank.json', json.dumps(dict(models=names)), t)
    put(c + names[3], 'x', t + 50); ok(T.plan(A)[1] == 'mg_tanklab', 'a model newer than its compile: stand-in'); A.town = True; ok(T.plan(A)[2] is False and 'town' in T.blocked(A, 'mg_tanklab', 'mg_tanklab', False), 'the town is not ready')
R = T.result(['[cf] TRIAL {"STREET":300,"TOWN":[420,100]}', 'x', '[cf] trial at 1 2 yaw 3 ROAD speed 4 walls touched 7', '[cf] TRIAL {"STREET":330,"TOWN":[420,100]}', 'TRIAL {"half":']); ok(R['changed'] == {'STREET': [300, 330]} and R['walls'] == 7, 'the last numbers %s' % R); ok(T.result(['nothing']) is None, 'no numbers')

# ---- a whole run with a made-up CS2: a clock that jumps, a console that says what the case wants
SEATED = '[cf] trial seated at 9.0, build aaaa1111'
T.picture = lambda: 'pic'
class Clock:
    now = 1000.0
    def time(s): return s.now
    def sleep(s, k): s.now += k
    def strftime(s, f, *a): return 'x'
class Con:
    """events: (seconds after the start, line). 'DEAD' ends the console and, when code is not None, CS2; 'HUNG' = no answer to commands from then on"""
    def __init__(s, clock, events, code=0): s.c, s.t0, s.ev, s.code, s.sent, s.extra, s.dead = clock, clock.now, sorted(events), code, [], [], False
    def lines(s): return [x for t, x in sorted(s.ev + s.extra) if s.c.now - s.t0 >= t]
    def up(s, w): return w not in s.lines()
    def cursor(s): return len(s.lines())
    def texts(s, at=0): return s.lines()[at:]
    def send(s, c):
        if not s.up('DEAD'): raise T.vconsole.ConsoleError('CS2 closed the console connection')
        s.sent.append(c)
        if c.startswith('jointeam') and s.answers: s.extra += [(s.c.now - s.t0 + 0.1, '[cf] trial side 3'), (s.c.now - s.t0 + 4, SEATED)]
    answers = True
class Proc:
    pid = 1
    def __init__(s, con): s.con = con
    @property
    def returncode(s): return s.poll()
    def poll(s): return s.con.code if not s.con.up('DEAD') else None
class Panel:
    want = True
    def __init__(s, lies=False): s.on, s.lies, s.steps = True, lies, 0
    def step(s): s.steps += 1
    def seen(s): return not s.lies
    def close(s): pass
class Game:
    load = 5.0
    def __init__(s, con, addon, pid): s.c = con
    def load_map(s, m, timeout=0):
        s.c.c.now += s.load
        return dict(ok=s.c.up('DEAD'), reason='console closed', crashed=not s.c.up('DEAD'))
    def command(s, c, wait=0):
        if not s.c.up('HUNG'): raise T.cs2live.GameError('CS2 (pid 1) has not responded for 30 s')
        s.c.send(c[0])
    def cvars(s, k): return {'sv_cheats': '1'}
def case(events, check=0, code=0, answers=True, lies=False, new=True, outdir=None, build='aaaa1111'):
    clock = Clock(); T.time = clock; T.cs2live.Game = Game; con = Con(clock, events, code); con.answers = answers; P = Panel(lies); T.SAVE.clear(); T.SAVE.update(map='m', room=40.0, build=build, out=os.path.join(outdir, 'try_x')); a = argparse.Namespace(check=check, no_panel=False); o = io.StringIO()
    with contextlib.redirect_stdout(o): r = T.play(Proc(con), con, P, a, 'mg_tanklab', 'mg_tanklab', new, 'SHEET', clock.now)
    return r, o.getvalue(), con, P
with tempfile.TemporaryDirectory() as d:
    N = lambda t, v: (t, '[cf] TRIAL {"STREET":%d}' % v); J = lambda: json.load(open(d + '/try_x.json'))
    r, o, con, P = case([(3, '[cf] trial side 2'), N(4, 300), (4.5, SEATED), N(30, 345), (60, 'DEAD')], outdir=d); ok(r == 0 and not any('jointeam' in c for c in con.sent) and 'You are in the tank' in o and 'M, pick' not in o and 'CS2 closed.' in o, 'seated while the map still loaded: no second team. ' + o); ok(J()['changed'] == {'STREET': [300, 345]}, 'the numbers are on the disk')
    r, o, con, P = case([(60, 'DEAD')], outdir=d); ok([c for c in con.sent if 'jointeam' in c] == ['jointeam 3 1'] and 'You are in the tank' in o, 'no team picked: asked for once'); ok(P.steps > 100, 'the window is served all the time, also before he sits: %d' % P.steps)
    r, o, con, P = case([(7, '[cf] trial side 2'), (20, SEATED), (60, 'DEAD')], outdir=d); ok(not any('jointeam' in c for c in con.sent) and 'M, pick' not in o, 'he picks a side himself just then: left alone ' + str(con.sent))
    r, o, con, P = case([(200, 'DEAD')], answers=False, outdir=d); ok(sum('jointeam' in c for c in con.sent) == 3 and o.count('press M') == 1, 'never seated: three tries, told once')
    r, o, con, P = case([(4, SEATED), N(4, 300), N(20, 400), (30, 'DEAD')], code=3221225477, outdir=d); ok(r == 1 and 'crashed (code 0xC0000005)' in o and J()['last'] == {'STREET': 400}, 'a crash during the game is said, the numbers are kept: ' + o)
    r, o, con, P = case([(5.1, 'DEAD')], code=1, outdir=d); ok(r in (0, 1) and 'Traceback' not in o and 'CS2 closed' in o, 'the console closes during the setup: ' + o)
    r, o, con, P = case([(4.9, 'HUNG'), (5.5, SEATED), N(20, 300), (40, 'DEAD')], outdir=d); ok(r == 0 and 'slow to answer' in o and 'You are in the tank' in o and P.steps > 100, 'a slow CS2: said, and it goes on: ' + o)
    r, o, con, P = case([(2, 'DEAD')], code=3221225477, outdir=d); ok(r == 1 and 'did not load' in o and 'crashed' in o, 'a crash while loading: ' + o)
    r, o, con, P = case([(4, SEATED), N(4, 300)], check=40, outdir=d); ok(r == 0 and 'CHECK GOOD' in o and 'pic' in o and re.search(r'shown [1-9]\d\d of', o), 'our own check: ' + o)
    r, o, con, P = case([(4, SEATED), N(4, 300)], check=40, lies=True, outdir=d); ok(r == 1 and 'CHECK BAD' in o and 'shown 0 of' in o, 'a window nobody could see fails the check: ' + o)
with tempfile.TemporaryDirectory() as d: r, o, con, P = case([(4, SEATED), N(4, 300)], check=40, build='bbbb2222', outdir=d); ok(r == 1 and 'compile it again' in o, 'another build runs than the one that lies there: ' + o)
# main() from the first line to the last with the made-up CS2: what is started, the check, the files, and that only our own check ends CS2
for args, want in ((['--go', '--no-panel', '--check', '40'], 0), (['--go', '--no-panel'], 0), (['--go', '--no-panel', '--check', '40', 'WRONG'], 1)):
    with tempfile.TemporaryDirectory() as d:
        clock = Clock(); T.time = clock; wrong = args[-1] == 'WRONG'; os.makedirs(d + '/lab/out'); T.ROOT = d + '/lab'; T.CS2 = d; T.GAME = d + '/game'; put(d + '/content/csgo_addons/mg_tanklab/maps/scripts/mg_tanklab.js', B2 if wrong else B1, 5); T.SAVE.clear()
        put(T.ROOT + '/trial_sheet.txt', 'THE SHEET', 5); con = Con(clock, [(12, SEATED), (12, '[cf] TRIAL {"STREET":300}'), (30, '[cf] TRIAL {"STREET":400}')] + ([] if '--check' in args else [(90, 'DEAD')])); started = []; ends = []
        class Started(Proc):
            def __init__(s, cmd, **k): super().__init__(con); started.append(cmd)
            def wait(s, t): ends.append(t)
            def terminate(s): ends.append('hard')
        T.subprocess = argparse.Namespace(Popen=Started); T.vconsole = argparse.Namespace(PORT=1, ConsoleError=T.vconsole.ConsoleError, Console=lambda port: argparse.Namespace(connect=lambda: con)); T.plan = lambda a: ('mg_tanklab', 'mg_tanklab', True, 'the yard'); T.blocked = lambda *a: ''
        sys.argv = ['x'] + [q for q in args if q != 'WRONG']; o = io.StringIO()
        with contextlib.redirect_stdout(o): r = T.main()
        o = o.getvalue(); F = os.listdir(T.ROOT + '/out'); ok(r == want and 'THE SHEET' in o and 'STREET 300 -> 400' in o and sorted(F) == ['try_x.json', 'try_x.log'], 'main %s: %s %s %s' % (args, r, F, o)); ok(len(started) == 1 and started[0][started[0].index('-addon') + 1] == 'mg_tanklab' and bool(ends) == ('--check' in args) and ('quit' in con.sent) == ('--check' in args), 'main %s: starts one CS2 and ends it only in our check %s' % (args, ends))
import time as real; T.time = real
if not NO_WINDOW:
    u = T.ctypes.windll.user32; front = u.GetForegroundWindow(); P = T.Panel('test', -1); P.at = (-3000, 50) + P.at[2:]; time.sleep(0.2); ok(u.GetForegroundWindow() not in (P.h, P.tk.winfo_id()), 'the keyboard is handed back after the window is made')
    P.step(); ok(not u.IsWindowVisible(P.h) and not P.seen(), 'hidden while CS2 is not in front'); P.pid = None
    for _ in range(6): P.step(); time.sleep(0.1)
    ok(P.seen() and u.GetForegroundWindow() not in (P.h, P.tk.winfo_id()), 'shown without taking the keyboard'); P.on = False; P.step(); ok(not u.IsWindowVisible(P.h), '!sheet hides it'); P.close()
    for f in ('trial_sheet.txt', 'trial_sheet_town.txt'):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', f), encoding='utf-8') as h: P = T.Panel(h.read().strip(), -1)
        ok(P.at[3] < P.tk.winfo_screenheight() - 80 and P.at[2] < P.tk.winfo_screenwidth() * 0.3, '%s fits beside the game: %s' % (f, P.at)); print(f, 'window', P.at[2:], 'on a screen of', P.tk.winfo_screenwidth(), P.tk.winfo_screenheight()); P.close()
print(('FAILED %d of ' % bad if bad else 'passed ') + '%d checks of the launcher%s' % (n, ' (without the window)' if NO_WINDOW else '')); sys.exit(bool(bad))
