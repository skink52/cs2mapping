"""try_tank.py: the test tank for a person. Starts CS2 in front, sets it up, shows what to try beside the game. AI-generated (Claude).

  TRY_THE_TANK.cmd (double click)          or   python tools/try_tank.py --go
  TRY_THE_TANK_IN_TOWN.cmd                 or   python tools/try_tank.py --go --town      the same tank on the real map mg_coldfront
  without --go                             only says whether it could start, and what it would start; starts nothing
  --go --check SECONDS                     our own check in a granted slot: load, read the setup back, quit the CS2 it started
  --no-panel                               without the small window beside the game (!sheet in the chat hides and shows it)
  --stand-in                               the grey tank even when ours is there
  --old                                    the test tank of 22 Dec, when the new script is not there; without it the launcher says that the new one is missing
  --panel-test SECONDS                     only the small window, without CS2

Uses the player's own CS2 settings and changes none. Never closes a CS2 it did not start. -insecure: no VAC servers in this one session.
The numbers are written to lab/out/try_<time>.json at every change and printed at the end; the console goes to lab/out/try_<time>.log."""
import argparse, ctypes, json, os, re, subprocess, sys, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.environ.get('CS2MAPPING', 'C:/source1/cs2mapping') + '/autoport')
sys.path.append('D:/work/warfare3/pylib')      # psutil: pip from inside the Claude app lands in a folder only the app sees, a double click does not find it there
import psutil, vconsole, cs2live
cs2live.LOAD_FAILED = r"invalid map|can't find map|couldn't find map|failed to load map|map load failed|Host_Error|no such map"      # not 'missing map': CS2 says 'missing mapgroupsSP entry' on every good load
CS2 = 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive'; GAME = CS2 + '/game'
ARGS = ['-tools', '-retail', '-novid', '-noassetbrowser', '+sv_steamauth_enforce', '0', '-steam', '-dx11', '-insecure', '-addon', '', '-playtest',
        '-maxplayers', '64', '+sv_lan', '1', '+bot_join_after_player', '0', '+game_type', '3', '+game_mode', '0']
NEED = 16      # GB of commit: one start took about 15 (lab/STATUS.md, second session of 22 Dec). The slot's check prints what it takes now
BUILD = re.compile(rb'TR_BUILD = "\w+"'); OWN = 'mg_tanklab_own'; SEAT = r'trial seated at'; NUMBERS = re.compile(r'TRIAL (\{.*?\})')
OLD_SHEET = """W A S D  drive     SPACE  brake    SHIFT  slow
MOUSE  turret      MOUSE1  fire     hold E  roof gun, and back

Type  !solo D1  to get in.   !home  if stuck

1  Drive.  Too fast? Too slow?
2  Drive the street with bends.  Turns well?
3  Drive over the kerbs.  Too bumpy?
4  Turn the turret, shoot.  Too slow?
5  Look around.  Too near? Too far?
6  Drive against a wall.  Heavy enough?"""      # for the script of 22 Dec, when the new one is not compiled yet

age = lambda p: os.path.getmtime(p) if os.path.isfile(p) else 0
def read(p):
    try:
        with open(p, 'rb') as f: return f.read()
    except OSError: return b''


def ready(addon, js):
    """is the trial script compiled there, and from the source that lies beside it?"""
    src, out = '%s/content/csgo_addons/%s/maps/scripts/%s.js' % (CS2, addon, js), '%s/csgo_addons/%s/maps/scripts/%s.vjs_c' % (GAME, addon, js)
    a, b = read(src), read(out); m = BUILD.search(a); return bool(m) and m[0] in b and age(out) >= age(src)


def own_ready():
    """our own tank: its map, all seven models and its muzzle blast compiled, and newer than their sources"""
    try: J = json.loads(read(ROOT + '/out/trial/own_tank.json') or b'{}'); names = J.get('models') or []
    except ValueError: J, names = {}, []
    c, g = CS2 + '/content/csgo_addons/mg_tanklab/', GAME + '/csgo_addons/mg_tanklab/'
    if len(names) != 7 or not age(g + 'maps/%s.vpk' % OWN) or age(g + 'maps/%s.vpk' % OWN) < age(c + 'maps/%s.vmap' % OWN): return False
    if J.get('errors'): return False
    return all(age(g + n + '_c') and age(c + n) and age(g + n + '_c') >= age(c + n) for n in names + (J.get('effects') or []))


def plan(a):
    """(addon, map, new script?, words for the person)"""
    if a.town: return 'mg_coldfront', 'mg_coldfront', ready('mg_coldfront', 'mg_coldfront'), 'the real map'
    new = ready('mg_tanklab', 'mg_tanklab'); own = new and not a.stand_in and own_ready()
    return 'mg_tanklab', OWN if own else 'mg_tanklab', new, 'the test yard, ' + ('our own tank' if own else 'a grey stand-in: judge how it moves, not how it looks')


class _Mem(ctypes.Structure): _fields_ = [('n', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ('tp', 'ap', 'tpf', 'apf', 'tv', 'av', 'x')]
def room():
    """GB Windows can still promise to programs (memory and page file): a CS2 that gets none crashes, whatever the free memory says"""
    m = _Mem(); m.n = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.apf / 2 ** 30


def running():
    """'game', 'server' (a test server without a window: never the player's to close) or an empty string"""
    out = ''
    for p in psutil.process_iter(['name', 'exe', 'cmdline']):
        if (p.info['name'] or '').lower() != 'cs2.exe': continue
        t = ('%s %s' % (p.info['exe'] or '', ' '.join(p.info['cmdline'] or []))).lower().replace('\\', '/')
        if '-dedicated' not in t and '/cs2server/' not in t: return 'game'
        out = 'server'
    return out


COMPILERS = ('resourcecompiler.exe', 'vrad3.exe')


def building(secs=3):
    """processor cores the map compilers use now, 0 without one. The last step of a compile runs alone on one core for hours: CS2 fits beside that"""
    use = lambda p: sum(p.cpu_times()[:2])
    ps = []
    for p in psutil.process_iter(['name']):
        try:
            if (p.info['name'] or '').lower() in COMPILERS: ps.append((p, use(p)))
        except psutil.Error: pass
    if not ps: return 0
    if any(p.info['name'].lower() == 'vrad3.exe' for p, _ in ps): return 99      # light on the graphics card: never beside it
    t = time.time(); time.sleep(secs); n = 0
    for p, was in ps:
        try: n += use(p) - was
        except psutil.Error: pass
    return n / (time.time() - t)


def blocked(a, addon, m, new):
    r = running()
    if r == 'game': return 'CS2 is already running. Close it, then start this again.'
    if r: return 'A test server is running in the background. Tell Claude: it has to stop first.'
    if building() > 2.5: return 'A map is being built right now. Try again when that is done.'
    if room() < NEED: return 'Other jobs on this PC still use its memory: %.0f GB left, CS2 needs %d. Tell Claude, or wait a few minutes, then start this again.' % (room(), NEED)
    if psutil.virtual_memory().available < 5 * 2 ** 30: return 'Less than 5 GB of memory is free. Close something large, then start this again.'
    if not os.path.isfile('%s/csgo_addons/%s/maps/%s.vpk' % (GAME, addon, m)): return 'The map is not built on this PC.'
    if a.town and not new: return 'The town is not ready for the tank test yet. Use TRY_THE_TANK instead.'
    if not new and not a.old: return 'The new tank is not ready on this PC yet. Tell Claude: the script of the tank test is not compiled. (The old test tank: try_tank.py --go --old)'
    return ''


# ---------------------------------------------------------------- the small window beside the game
class Panel:
    """always on top, never takes a click or the keyboard, only there while CS2 is in front.
    Make it BEFORE CS2 starts: the first window of a program gets the keyboard once (seen in test/try_tank_test.py); it is handed back at once"""
    def __init__(self, text, pid):
        import tkinter as tk
        front = ctypes.windll.user32.GetForegroundWindow()
        self.pid, self.on, self.shown, self.want, self.u = pid, True, False, False, ctypes.windll.user32
        for f, t in (('GetForegroundWindow', ctypes.c_void_p), ('GetParent', ctypes.c_void_p)): getattr(self.u, f).restype = t
        self.u.GetParent.argtypes = [ctypes.c_void_p]; self.u.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.c_void_p]; self.u.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
        self.u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]; self.u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]; self.u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [ctypes.c_int] * 4 + [ctypes.c_uint]
        self.u.SetLayeredWindowAttributes.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_ubyte, ctypes.c_uint]
        r = self.tk = tk.Tk(); r.withdraw(); r.title('The test tank: what to try'); r.overrideredirect(True); r.configure(bg='#14181c')
        tk.Label(r, text=text, font=('Consolas', 12), justify='left', anchor='w', bg='#14181c', fg='#f2efe4', padx=12, pady=10).pack(); r.update_idletasks()
        w, h = r.winfo_reqwidth(), r.winfo_reqheight(); self.at = (r.winfo_screenwidth() - w - 12, max(0, (r.winfo_screenheight() - h) // 2), w, h); r.geometry('%dx%d+%d+%d' % (w, h, *self.at[:2])); r.update_idletasks()
        self.h = self.u.GetParent(r.winfo_id()) or r.winfo_id(); self.u.SetWindowLongW(self.h, -20, self.u.GetWindowLongW(self.h, -20) | 0x08000000 | 0x20 | 0x80000 | 0x80 | 0x8)      # no activate, clicks go through, layered, no taskbar, topmost
        self.u.SetLayeredWindowAttributes(self.h, 0, 215, 2); self.u.IsWindowVisible.argtypes = [ctypes.c_void_p]; self.u.SetForegroundWindow.argtypes = [ctypes.c_void_p]
        if front and self.u.GetForegroundWindow() != front: self.u.SetForegroundWindow(front)

    def step(self):
        pid = ctypes.c_ulong(0); self.u.GetWindowThreadProcessId(self.u.GetForegroundWindow(), ctypes.byref(pid)); want = self.on and (self.pid is None or pid.value == self.pid)
        self.want = want
        if want: self.u.SetWindowPos(self.h, ctypes.c_void_p(-1), self.at[0], self.at[1], 0, 0, 0x0001 | 0x0010 | (0 if self.shown else 0x0040))      # no size, no activate, show
        elif self.shown: self.u.ShowWindow(self.h, 0)
        self.shown = want; self.tk.update()

    def seen(self): return bool(self.shown and self.u.IsWindowVisible(self.h))      # what Windows says; not whether it lies over the picture of the game

    def close(self):
        try: self.tk.destroy()
        except Exception: pass


def watch(proc, con, P, seconds, start=None, asks=0):
    """until CS2 closes (or our check is over): the small window, !sheet, a seat for the player, and every change of the numbers written down at once.
    start = where to look for the seat from (None: nothing to wait for). Returns what was seen"""
    s = dict(seated=start is None, shown=0, front=0, asked=0, told=False, lost=False, build='', picture=''); at = start if start is not None else con.cursor(); end = time.time() + seconds if seconds else None; side = False; t0 = time.time(); ask = t0 + 6
    todo = list(DRIVE) if end else []; seat_at = 0
    while proc.poll() is None and (end is None or time.time() < end):
        if todo and s['seated']:                                                # our own check drives a little and takes pictures
            seat_at = seat_at or time.time()
            if time.time() - seat_at >= todo[0][0]:
                try: con.send(todo.pop(0)[1])
                except vconsole.ConsoleError: pass
        now = con.cursor(); L = con.texts(at); at = now
        for t in L:
            m = re.search(r'trial sheet (on|off)', t)
            if m and P: P.on = m[1] == 'on'
            if re.search(r'trial side \d', t) and not side: side = True; ask = time.time() + 20      # he, or load_map(), has picked one: the script seats him in a few seconds
            if re.search(SEAT, t) and not s['seated']: s['seated'] = True; s['build'] = (re.search(r'build (\w+)', t) or ['', ''])[1]; print('You are in the tank. Have fun.', flush=True)
        if any(NUMBERS.search(t) for t in L):
            try: save(con)
            except OSError as e: print("(the numbers could not be written now: %s)" % e, flush=True)
        if not s['seated'] and asks and time.time() > ask:                      # a team for him; never a second one when he has picked his own
            try:
                if s['asked'] < asks and not side: s['asked'] += 1; con.send('jointeam 3 1')
                elif not s['told']: s['told'] = True; print('You are not in the tank yet. In the game: press M, pick a team, wait 5 seconds. Then type  !tank  in the chat.', flush=True)
            except vconsole.ConsoleError: pass                                  # CS2 is closing: the loop ends with it
            ask = time.time() + 20
        if P:
            try: P.step(); s['front'] += P.want; s['shown'] += P.want and P.seen()
            except Exception as e: print('(the window beside the game stopped: %s; type !help in the chat instead)' % e, flush=True); P.close(); P = None; s['lost'] = True
        if P and end and P.want and not s['picture'] and time.time() > end - 0.4 * seconds: s['picture'] = picture()      # our own check only, and only while CS2 is in front
        time.sleep(0.05 if todo and s['seated'] else 0.2)
    return s


def to_front(pid):
    """the game's window to the front, once, when the map is ready: whoever started this waits for it. Windows refuses that to a program nobody clicked, so ALT is tapped first"""
    u = ctypes.windll.user32; got = []; F = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    u.IsWindowVisible.argtypes = [ctypes.c_void_p]; u.SetForegroundWindow.argtypes = [ctypes.c_void_p]; u.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]; u.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.c_void_p]; u.GetForegroundWindow.restype = ctypes.c_void_p
    def each(h, _):
        q = ctypes.c_ulong(0); u.GetWindowThreadProcessId(h, ctypes.byref(q))
        if q.value == pid and u.IsWindowVisible(h) and u.GetWindowTextLengthW(h): got.append(h)
        return True
    u.EnumWindows(F(each), None)
    if not got: return False
    if u.GetForegroundWindow() in got: return True
    u.keybd_event(0x12, 0, 0, 0); u.SetForegroundWindow(got[0]); u.keybd_event(0x12, 0, 2, 0); time.sleep(0.3); return u.GetForegroundWindow() in got


DRIVE = ((8, 'jpeg_screenshot tt_1stand 88'), (10, '+forward'), (12.5, 'jpeg_screenshot tt_2drive 88'), (13.5, '+left'), (15, 'jpeg_screenshot tt_3bend 88'), (15.5, '-left'), (16, '-forward'), (18, '+attack'), (18.15, 'jpeg_screenshot tt_4shot 88'), (18.6, '-attack'), (20, 'say !cam far'), (23, 'jpeg_screenshot tt_5far 88'), (24, 'say !numbers'))
def picture():
    """the screen as it is, to see whether the small window lies over the game"""
    try:
        from PIL import ImageGrab
        p = SAVE['out'] + '.png'; ImageGrab.grab().save(p); return p
    except Exception as e: return 'none (%s)' % e


SAVE = {}      # map and file name of this run, and the last thing written
def save(con):
    """the numbers so far. Written at every change: closing the black window or a crash of CS2 loses nothing"""
    R = result(con.texts(0))
    if not R or not SAVE: return R
    F = SAVE.setdefault('first', R['first']); R.update(first=F, changed={k: [F.get(k), v] for k, v in R['last'].items() if F.get(k) != v})      # the console forgets its oldest lines in a long game
    if R == SAVE.get('last'): return R
    SAVE['last'] = R
    with open(SAVE['out'] + '.json', 'w', encoding='utf-8', newline='\n') as f: json.dump(dict(map=SAVE['map'], **R), f, indent=1)
    return R


def result(lines):
    """the last numbers of the trial, and which of them are not those of the real map"""
    N = []
    for t in lines:
        m = NUMBERS.search(t)
        if m:
            try: N.append(json.loads(m[1]))
            except ValueError: pass
    if not N: return None
    return dict(first=N[0], last=N[-1], changed={k: [N[0].get(k), v] for k, v in N[-1].items() if N[0].get(k) != v}, walls=max([int(m[1]) for t in lines for m in [re.search(r'walls touched (\d+)', t)] if m] or [0]), errors=sum('errors' not in t and bool(re.search(r'\[cf\].*\berror\b', t)) for t in lines))


def ended(proc, wait=15):
    """one plain sentence when CS2 is gone, else an empty string. The console closes a moment before the program does"""
    t = time.time()
    while proc.poll() is None and time.time() - t < wait: time.sleep(0.3)
    if proc.poll() is None: return ''
    c = proc.returncode & 0xffffffff; return 'CS2 closed.' if c < 0x80000000 else 'CS2 crashed (code 0x%X). Your numbers up to then are kept.' % c


def play(proc, con, P, a, addon, m, new, text, t0):
    """the map, the seat, the game. Returns the exit code"""
    g = cs2live.Game(con, addon, proc.pid); start = con.cursor(); quiet = None                    # from before the load: he may pick a team, or load_map() may, while it still loads
    try:
        r = g.load_map(m, timeout=600)
        if not r['ok']: print('The map did not load: %s %s' % (r['reason'], ended(proc, 5) if r.get('crashed') else '')); return 1
        g.command(['sv_cheats 1', 'bot_quota 0', 'bot_kick', 'cl_drawhud_force_radar -1'] if new else ['sv_cheats 1', 'bot_stop 1', 'tl tune street', 'tl reset'], wait=0.6)
        if a.check: quiet = g.cvars(['sv_cheats', 'bot_quota', 'mp_roundtime'])
    except (vconsole.ConsoleError, cs2live.GameError) as e:
        gone = ended(proc, 5)
        if gone: print(gone); return 1
        print('CS2 is slow to answer (%s). The game goes on; if the tank does not answer, close CS2 and start this again.' % e, flush=True)
    print('Ready after %.0f s.' % (time.time() - t0)); print('\n' + text + '\n\nClose CS2 when you are done. One line per number is plenty.\n', flush=True)
    if not to_front(proc.pid): print('(CS2 is loaded: click its window)', flush=True)
    s = watch(proc, con, P, a.check, start if new else None, 3 if new else 0)
    if not a.check: gone = ended(proc, 5); print(gone); return int('crashed' in gone)
    print('\n'.join([x for x in con.texts(0) if '[tl' in x or '[cf]' in x][-14:])); print('read back:', quiet); print('memory: %.0f GB before the start, %.0f GB now, so CS2 took %.0f' % (SAVE['room'], room(), SAVE['room'] - room()))
    alive = proc.poll() is None; panel = a.no_panel or (s['shown'] > 0 and not s['lost'])
    print('seated: %s (asked for a team %d times), window beside the game: shown %d of the %d times CS2 was in front%s' % (s['seated'], s['asked'], s['shown'], s['front'], '' if alive else '. ' + ended(proc)))
    if not a.no_panel: print('picture of the screen: %s   Look at it: the small window must lie over the game' % (s['picture'] or 'none, CS2 was not in front'))
    fresh = s['build'] == SAVE.get('build', ''); print('script: build %s runs%s' % (s['build'] or '?', '' if fresh else ', but %s lies in the content folder: compile it again, or an old copy is inside the map' % SAVE.get('build')))
    ok = s['seated'] and alive and panel and fresh; print('CHECK ' + ('GOOD' if ok else 'BAD')); return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--go', action='store_true'); ap.add_argument('--check', type=float, default=0); ap.add_argument('--town', action='store_true')
    ap.add_argument('--no-panel', action='store_true'); ap.add_argument('--stand-in', action='store_true'); ap.add_argument('--old', action='store_true'); ap.add_argument('--panel-test', type=float, default=0); a = ap.parse_args()
    addon, m, new, what = plan(a); text = OLD_SHEET
    if new or a.panel_test:
        with open(ROOT + ('/trial_sheet_town.txt' if a.town else '/trial_sheet.txt'), encoding='utf-8') as f: text = f.read().strip()
    if a.panel_test:
        P = Panel(text, None); end = time.time() + a.panel_test
        while time.time() < end: P.step(); time.sleep(0.1)
        print('window at %d %d, %d x %d' % P.at); P.close(); return 0
    no = blocked(a, addon, m, new)
    if not a.go: print('Would start: map %s, %s. Script: %s. Memory left: %.0f GB (CS2 needs %d).' % (m, what if new else 'the OLD test tank of 22 Dec', 'the new one, compiled' if new else 'NOT the new one, or not compiled', room(), NEED))
    if no: print('\n  ' + no + '\n'); return 3
    if a.go: print('Map %s: %s.' % (m, what if new else 'the OLD test tank of 22 Dec'))
    if not a.go: print('Everything is there. Nothing was started; --go starts it.'); return 0
    print('Starting CS2. This takes about a minute or two. Then you sit in the tank.', flush=True); args = list(ARGS); args[args.index('-addon') + 1] = addon; P = None
    if not a.no_panel:
        try: P = Panel(text, -1)                                                # hidden until this CS2 is in front
        except Exception as e: print('(no window beside the game: %s; type !help in the chat instead)' % e, flush=True)
    b = BUILD.search(read('%s/content/csgo_addons/%s/maps/scripts/%s.js' % (CS2, addon, addon))) if new else None; SAVE.update(map=m, room=room(), build=b[0].split(b'"')[1].decode() if b else '', out=os.path.join(ROOT, 'out', 'try_%s' % time.strftime('%Y%m%d_%H%M%S')))
    proc = subprocess.Popen([GAME + '/bin/win64/cs2.exe'] + args, cwd=GAME + '/bin/win64', env=dict(os.environ, SteamAppId='730', SteamGameId='730')); t0 = time.time(); con = None
    if P: P.pid = proc.pid
    try:
        while con is None:
            if proc.poll() is not None: print('During its start: ' + ended(proc)); return 1
            if time.time() - t0 > 480: print('No answer from CS2 after 8 minutes. Close it and start this again.'); return 1
            try: con = vconsole.Console(port=vconsole.PORT).connect()
            except vconsole.ConsoleError: time.sleep(2)
        time.sleep(3); return play(proc, con, P, a, addon, m, new, text, t0)
    finally:
        if P: P.close()
        if con is not None:
            try:
                R = save(con)
                with open(SAVE['out'] + '.log', 'w', encoding='utf-8', newline='\n') as f: f.write('\n'.join(con.texts(0)))
                if R: print('Your numbers: ' + (', '.join('%s %s -> %s' % (k, x, y) for k, (x, y) in R['changed'].items()) or 'all as they were'))
                print('log:', SAVE['out'] + '.log')
            except Exception as e: print('no log:', e)
        if a.check and proc.poll() is None:                              # only in our own check, and only the CS2 started above
            try: con and con.send('quit'); proc.wait(20)
            except Exception: proc.terminate()


if __name__ == '__main__': sys.exit(main())
