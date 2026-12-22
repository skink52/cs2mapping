# Copy of the mg_monsoon performance kit's k4perf.py (22 Dec 2026) with the addon, window size and names changed; used by lab_run.py for its
# off-screen launch, private settings folder and clean shutdown.
"""mg_monsoon in-game performance test (job K4, 22 Dec 2026). Starts its own CS2 off screen without focus, loads the compiled addon map,
fills it with bots, measures frame time at fixed cameras, runs A/B switches, writes a table, closes the CS2 it started. Python 3.10+, psutil.

  python k4perf.py preflight                 every guard, nothing started (exit 0 = clear to run, 3 = blocked)
  python k4perf.py plan                      the exact command line, environment, settings file and command list; nothing started
  python k4perf.py run    [options]          the client test
  python k4perf.py server [options]          the server tick-time test (a dedicated server of our own, no plugins)
  python k4perf.py parse  <run dir>          rebuild results.md / .json from the raw files
  python k4perf.py restore <run dir>         put the user's CS2 settings back from the run's backup (only if a run was killed half way)

What it never does: write the user's cs2_video.txt / convars / keys / autoexec (CS2 runs with USRLOCALCSGO = a folder of its own and
-playtest, which stops user-config and Steam Cloud writes; hashes are checked before and after), touch another cs2.exe, take the focus,
deploy, or start while any cs2.exe, a map compile or slime_server.lock exists.
Written by Claude (AI) for skink52; not hand-written."""
from __future__ import annotations
import argparse
import contextlib
import csv
import ctypes
import ctypes.wintypes as wt
import glob
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import socket
import statistics
import subprocess
import sys
import threading
import time

sys.dont_write_bytecode = True
import psutil  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(r'C:\source1\cs2mapping\autoport')
import vconsole  # noqa: E402  the repo's console client (netcon mode)

ADDON = MAP = os.environ.get('K4_ADDON', 'mg_tanklab')
CS2 = os.environ.get('CS2_ROOT') or r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'
BIN, CSGO = os.path.join(CS2, 'game', 'bin', 'win64'), os.path.join(CS2, 'game', 'csgo')
EXE = os.path.join(BIN, 'cs2.exe')
GAME_ADDON = os.path.join(CS2, 'game', 'csgo_addons', ADDON)
USERDATA = os.environ.get('K4_USERDATA') or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(CS2))), 'userdata')
SLIME_LOCKS = [r'C:\cs2server\slime_server.lock', r'F:\CS2Offload\cs2server\slime_server.lock']
LIVE_LOCK = r'C:\source1\cs2port\work\cs2live\cs2.lock'      # autoport's "one user of the game at a time" (cs2live.exclusive)
HEAVY = ('resourcecompiler.exe', 'vrad3.exe', 'vrad2.exe', 'visbuilder.exe', 'blender.exe', 'hammer.exe')
EYE = 64.0
W, H = 1280, 720
OWNER = 'mg_tanklab session'
u32 = ctypes.WinDLL('user32', use_last_error=True)
u32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
WNDENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
u32.EnumWindows.argtypes = [WNDENUM, wt.LPARAM]

# The A/B switches: the commands that turn the thing off (or change it). Cvars are read first and put back to what was read.
# Flags and help of every name: names.json. Ones flagged DEVONLY in this build are left out: a retail console may refuse them.
AB = {
    'half_res': (['mat_viewportscale 0.5'], 'GPU or CPU: a quarter of the pixels. No change = CPU-bound'),
    'shadows': (['r_shadows 0'], 'sun shadow cascades and light shadows'),
    'particles': (['r_drawparticles 0'], 'rain, falls, fog cards, smoke, tracers'),
    'fog': (['ent_fire mv_haze Disable'], 'the env_gradient_fog (an input; Enable puts it back)'),
    'water': (['r_csgo_water_refraction 0', 'r_csgo_water_effects 0'], 'water refraction and effects'),
    'translucent': (['r_csgo_render_translucent 0'], 'every translucent draw: water, cards, glass'),
    'sky3d': (['r_draw3dskybox 0'], 'the 3D skybox'),
    'fade_half': (['sc_fade_distance_scale_override 0.5'], 'prop fade distances halved'),
    'lod1': (['sc_force_lod_level 1'], 'every model at LOD 1: what the finest LODs cost'),
    'hud': (['r_drawpanorama 0'], 'Panorama (HUD, the mv_hud layouts)'),
    'post': (['r_csgo_postprocess_enable 0'], 'post-processing'),
    'overlays': (['r_csgo_render_overlays 0'], 'static overlays'),
    'no_vis': (['sc_no_vis 1'], 'vis culling off: what the vis data saves'),
}
AB_DEFAULT = ['half_res', 'shadows', 'particles', 'fog', 'water', 'translucent', 'sky3d', 'fade_half', 'lod1', 'hud']
AB_CAMS = ['heli', 'flag_b', 'temple_court', 'falls']
QUICK_CAMS = ['ct_spawn', 'flag_b', 'temple_court', 'heli']
# asked with `help <name>` at the start: one the client refuses is reported and its step skipped
NEED = ['cl_showfps', 'cl_printfps', 'cl_resetfps', 'vprof_lite_start', 'vprof_lite_stop', 'vprof_lite_dump',
        'engine_frametime_print_report', 'stats_display', 'stats_collect_gpu', 'stats_print_gpu', 'spec_goto', 'spec_mode',
        'jpeg_screenshot', 'engine_no_focus_sleep', 'fps_max', 'fps_max_ui', 'r_always_render_all_windows', 'bot_quota', 'bot_stop',
        'map_workshop', 'sys_info']
NEED_SERVER = ['vprof_lite_start', 'vprof_lite_dump', 'engine_frametime_print_report', 'stats', 'bot_quota', 'bot_stop']


class Blocked(Exception):
    pass


class Failed(Exception):
    pass


def say(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def read(p):
    try:
        with open(p, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return ''


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        f.write(s)


# ---------------------------------------------------------------- guards
def cs2_running():
    return [p.info['pid'] for p in psutil.process_iter(['pid', 'name']) if (p.info['name'] or '').lower() == 'cs2.exe']


def fullscreen_app():
    """Title of a foreground window that covers its whole monitor without being maximised (a game, a video), else None."""
    h = u32.GetForegroundWindow()
    if not h:
        return None
    r = wt.RECT()
    u32.GetWindowRect(h, ctypes.byref(r))
    b, c = ctypes.create_unicode_buffer(200), ctypes.create_unicode_buffer(80)
    u32.GetWindowTextW(h, b, 200)
    u32.GetClassNameW(h, c, 80)
    if c.value in ('Progman', 'WorkerW', 'Shell_TrayWnd') or not b.value:
        return None
    sw, sh = u32.GetSystemMetrics(0), u32.GetSystemMetrics(1)
    return b.value if r.left <= 0 and r.top <= 0 and r.right >= sw and r.bottom >= sh and not u32.IsZoomed(h) else None


def idle_seconds():
    class L(ctypes.Structure):
        _fields_ = [('cb', wt.UINT), ('t', wt.DWORD)]
    i = L(ctypes.sizeof(L), 0)
    u32.GetLastInputInfo(ctypes.byref(i))
    return ((ctypes.windll.kernel32.GetTickCount() - i.t) & 0xFFFFFFFF) / 1000


def port_free(p):
    with contextlib.closing(socket.socket()) as s:
        s.settimeout(1)
        return s.connect_ex(('127.0.0.1', p)) != 0


def live_lock_owner():
    if not os.path.exists(LIVE_LOCK):
        return None
    try:
        with open(LIVE_LOCK) as f:
            i = json.load(f)
        return i.get('owner', '?') if psutil.pid_exists(int(i.get('pid', -1))) and time.time() - i.get('time', 0) < 900 else None
    except (OSError, ValueError):
        return 'unreadable lock' if time.time() - os.path.getmtime(LIVE_LOCK) < 60 else None


def slime_lock():
    for p in SLIME_LOCKS:
        if os.path.exists(p):
            return '%s: %s' % (p, read(p)[:200].strip())
    return None


def preflight(a, fake=False):
    """(blocks, notes). Everything here only reads."""
    bl, no = [], []
    names = {(p.info['name'] or '').lower() for p in psutil.process_iter(['name'])}
    if not fake:
        run = cs2_running()
        if run:
            bl.append('cs2.exe is already running (pid %s): never started beside it, never closed by this tool' % ', '.join(map(str, run)))
        busy = sorted(names & set(HEAVY))
        if busy:
            bl.append('a compile or render is running (%s): the numbers would be wrong' % ', '.join(busy))
        if 'steam.exe' not in names:
            bl.append('Steam is not running: start Steam and sign in first')
        vpk = os.path.join(GAME_ADDON, 'maps', MAP + '.vpk')
        if os.path.isfile(vpk):
            no.append('map vpk %.0f MB, compiled %s' % (os.path.getsize(vpk) / 1e6, time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(vpk)))))
        else:
            bl.append('no compiled map: ' + vpk)
        lk = slime_lock()
        if lk:
            bl.append('slime_server.lock is held: ' + lk)
        if ctypes.windll.shell32.IsUserAnAdmin():
            bl.append('this shell is elevated: run it as the normal user, as the game is played')
        f = fullscreen_app()
        if f:
            bl.append('a full-screen window is in front (%s): wait until it is closed' % f[:60])
    who = live_lock_owner()
    if who:
        bl.append('autoport is using the game (%s)' % who)
    for p in (a.port, a.port + 1):
        if not port_free(p):
            bl.append('TCP port %d is in use (choose another with --port)' % p)
    psutil.cpu_percent(None)
    time.sleep(0.3 if fake else 4)
    cpu = psutil.cpu_percent(None)
    (no if cpu <= 20 or a.allow_busy or fake else bl).append('CPU load before the start: %.0f %%%s' % (cpu, '' if cpu <= 20 else ' (over 20 %: wait, or --allow-busy)'))
    mem = psutil.virtual_memory().available / 2 ** 30
    (no if mem >= 7 or fake else bl).append('%.1f GB of memory free (needs about 9)' % mem)
    d = os.path.abspath(a.out)
    while not os.path.isdir(d):
        d = os.path.dirname(d)
    if shutil.disk_usage(d).free < 2 ** 30:
        bl.append('under 1 GB free where the results go')
    return bl, no


# ---------------------------------------------------------------- the user's settings: a private copy for the test, a check of the real ones
def user_dir():
    def age(d):
        p = os.path.join(d, 'local', 'cfg', 'cs2_machine_convars.vcfg')
        return os.path.getmtime(p) if os.path.exists(p) else 0
    c = [d for d in glob.glob(os.path.join(USERDATA, '*', '730')) if os.path.isdir(os.path.join(d, 'local', 'cfg'))]
    return max(c, key=age) if c else None


def user_files():
    """{relative name: path} of every file of the user's that CS2 could write."""
    d, out = user_dir(), {}
    if d:
        for sub in ('local/cfg', 'remote', 'remote/cfg'):
            for p in glob.glob(os.path.join(d, sub, '*')):
                if os.path.isfile(p) and not p.endswith('.dt'):         # .dt: Steam's own inventory caches, rewritten by any session
                    out[os.path.relpath(p, d).replace('\\', '/')] = p
    for rel in ('autoexec.cfg', 'cfg/autoexec.cfg', 'cfg/config.cfg', 'console.log'):
        p = os.path.join(CSGO, *rel.split('/'))
        if os.path.isfile(p):
            out['game/' + rel] = p
    return out


def video_txt(src):
    """The user's own cs2_video.txt with ONLY the window, resolution and vsync changed: quality stays what they play with."""
    want = {'setting.defaultres': W, 'setting.defaultresheight': H, 'setting.fullscreen': 0, 'setting.coop_fullscreen': 0,
            'setting.nowindowborder': 1, 'setting.mat_vsync': 0, 'setting.fullscreen_min_on_focus_loss': 0}
    s = read(src) if src else ''
    s = s or '"video.cfg"\n{\n}\n'
    for k, v in want.items():
        rx = re.compile(r'("%s"\s+)"[^"]*"' % re.escape(k), re.I)
        if rx.search(s):
            s = rx.sub(lambda m: '%s"%s"' % (m[1], v), s)
        else:
            s = s.rstrip().rstrip('}') + '\t"%s"\t\t"%s"\n}\n' % (k, v)
    return s


def make_usr(run):
    """<run>/usr: the settings folder CS2 gets instead of the Steam profile's. Machine convars are a copy; quality as the user has it."""
    cfg = os.path.join(run, 'usr', 'cfg')
    os.makedirs(cfg, exist_ok=True)
    d = user_dir()
    text = video_txt(os.path.join(d, 'local', 'cfg', 'cs2_video.txt') if d else None)
    write(os.path.join(cfg, 'cs2_video.txt'), text); write(os.path.join(cfg, 'cs2_video_tools.txt'), text)      # with -tools CS2 reads the second one (its default: vsync on, 4x MSAA)
    mc = os.path.join(d, 'local', 'cfg', 'cs2_machine_convars.vcfg') if d else ''
    if os.path.exists(mc):
        shutil.copy2(mc, cfg)
    return os.path.join(run, 'usr'), text


def backup(run):
    man = {}
    for rel, p in user_files().items():
        q = os.path.join(run, 'backup', *rel.split('/'))
        os.makedirs(os.path.dirname(q), exist_ok=True)
        shutil.copy2(p, q)
        man[rel] = dict(path=p, sha=sha(p))
    write(os.path.join(run, 'backup.json'), json.dumps(man, indent=1))
    return man


def verify(run, restore=True):
    """Compare the user's files with the backup and put changed or lost ones back. Returns the names that differed."""
    man, bad = json.loads(read(os.path.join(run, 'backup.json'))), []
    for rel, e in man.items():
        now = sha(e['path']) if os.path.exists(e['path']) else None
        if now != e['sha']:
            bad.append(rel)
            if restore and not cs2_running():
                shutil.copy2(os.path.join(run, 'backup', *rel.split('/')), e['path'])
    return bad


# ---------------------------------------------------------------- the window: off screen, never in front
def offscreen_x():
    return u32.GetSystemMetrics(76) + u32.GetSystemMetrics(78) + 64      # right edge of the virtual desktop + 64


class WindowGuard(threading.Thread):
    """Every window of our process goes past the right edge of the desktop and to the bottom, and never keeps the focus.
    Setting .minimise puts it minimised without activation (that measures CS2's background throttle, not the map)."""

    def __init__(self, pid):
        super().__init__(daemon=True)
        self.pid, self.stop, self.moves, self.steals, self.minimise = pid, False, 0, 0, False
        self.kids, self.kids_at, self.quiet, self.log, self.lost_at = set(), 0.0, set(), [], 0.0
        self.x, self.last_fg, self.rect = offscreen_x(), u32.GetForegroundWindow(), None

    def windows(self):
        out = []

        @WNDENUM
        def cb(h, _):
            q = wt.DWORD()
            u32.GetWindowThreadProcessId(h, ctypes.byref(q))
            if (q.value == self.pid or q.value in self.kids) and u32.IsWindowVisible(h):
                out.append(h)
            return True
        u32.EnumWindows(cb, 0)
        return out

    def run(self):
        left = u32.GetSystemMetrics(76)
        while not self.stop:
            if time.time() - self.kids_at > 1:                       # the tools start VConsole2 as a child: keep it off screen too
                self.kids_at = time.time()
                with contextlib.suppress(psutil.Error):
                    self.kids = {c.pid for c in psutil.Process(self.pid).children(recursive=True)}
            wins = self.windows()
            for h in wins:
                if h not in self.quiet:                              # WS_EX_NOACTIVATE: Windows does not make it the active window by itself (22 Dec: focus was taken 36 polls long)
                    self.quiet.add(h)
                    u32.SetWindowLongW(h, -20, u32.GetWindowLongW(h, -20) | 0x08000000)
                r, c = wt.RECT(), wt.RECT()
                u32.GetWindowRect(h, ctypes.byref(r))
                u32.GetClientRect(h, ctypes.byref(c))
                if c.right > 300:
                    self.rect = (r.left, r.top, c.right, c.bottom)
                if self.minimise:
                    if not u32.IsIconic(h):
                        u32.ShowWindow(h, 7)                                          # SW_SHOWMINNOACTIVE
                elif u32.IsIconic(h):
                    u32.ShowWindow(h, 4)                                              # SW_SHOWNOACTIVATE
                elif r.left < self.x - 64 and r.right > left:
                    u32.SetWindowPos(h, 1, self.x, 0, 0, 0, 0x0001 | 0x0010 | 0x4000)  # to the bottom; NOSIZE, NOACTIVATE, ASYNC
                    self.moves += 1
            if os.environ.get('LAB_DESK'):                              # own hidden desktop (desk.py): nothing here can reach the user's; desk.py counts
                time.sleep(0.1)
                continue
            fg, q = u32.GetForegroundWindow(), wt.DWORD()
            if fg:
                u32.GetWindowThreadProcessId(fg, ctypes.byref(q))
            if q.value == self.pid or q.value in self.kids:
                self.steals += 1
                self.minimise = True                                 # and stays down: showing it again fought with the user for 22 s on 22 Dec
                if time.time() - self.lost_at > 1:                   # one line per incident: when and which window
                    b = ctypes.create_unicode_buffer(120)
                    u32.GetWindowTextW(fg, b, 120)
                    self.log.append([time.strftime('%H:%M:%S'), b.value, round(idle_seconds())])
                    print('FOCUS TAKEN %s by "%s"' % (self.log[-1][0], b.value), flush=True)
                self.lost_at = time.time()
                for h in wins:
                    u32.ShowWindow(h, 7)                                              # Windows gives the focus back to the window before it
                if self.last_fg:
                    u32.SetForegroundWindow(self.last_fg)
            elif fg:
                self.last_fg = fg
            time.sleep(0.02)


class Load(threading.Thread):
    """What else the PC did, every 2 s: a window measured beside other work is flagged in the table."""

    def __init__(self, pid):
        super().__init__(daemon=True)
        self.pid, self.rows, self.stop = pid, [], False

    def run(self):
        n, procs = psutil.cpu_count(), {}
        psutil.cpu_percent(None)
        while not self.stop:
            time.sleep(2)
            tot, mine, top = psutil.cpu_percent(None), 0.0, ('', 0.0)
            for p in psutil.process_iter(['pid', 'name']):
                q = procs.setdefault(p.info['pid'], p)
                try:
                    c = q.cpu_percent(None) / n
                except psutil.Error:
                    procs.pop(p.info['pid'], None)
                    continue
                if p.info['pid'] == self.pid:
                    mine = c
                elif p.info['pid'] and c > top[1]:
                    top = (p.info['name'], c)
            self.rows.append(dict(t=time.time(), total=tot, cs2=round(mine, 1), other=round(max(0, tot - mine), 1), top=top[0], idle=round(idle_seconds())))

    def between(self, t0, t1):
        r = [x for x in self.rows if t0 - 1 <= x['t'] <= t1 + 2]
        if not r:
            return {}
        return dict(other_cpu=round(statistics.mean(x['other'] for x in r), 1), other_max=max(x['other'] for x in r),
                    top=max(r, key=lambda x: x['other'])['top'], cs2_cpu=round(statistics.mean(x['cs2'] for x in r), 1))


# ---------------------------------------------------------------- launch
def argv_env(a, run, usr, server=False):
    log = 'tl_%s.log' % os.path.basename(run)
    if server:
        args = ['-dedicated', '-insecure', '-addon', ADDON, '-maxplayers', '64', '-port', str(a.game_port), '-netconport', str(a.port + 1),
                '-consolelog', log, '+sv_lan', '1', '+game_type', '3', '+game_mode', '0', '+sv_hibernate_when_empty', '0',
                '+bot_join_after_player', '0', '+map', MAP]
    else:
        args = (['-tools', '-retail'] + (['-gpuraytracing'] if getattr(a, 'rt', False) else []) + ['-novid', '-noassetbrowser', '+sv_steamauth_enforce', '0'] if getattr(a, 'tools', True) else []) + [
                '-steam', '-dx11' if a.dx11 else '-vulkan', '-insecure', '-addon', ADDON, '-playtest', '-maxplayers', '64', '-sw', '-noborder',
                '-w', str(W), '-h', str(H), '-x', str(offscreen_x()), '-y', '0', '-netconport', str(a.port), '-consolelog', log,
                '+sv_lan', '1', '+engine_no_focus_sleep', '0', '+fps_max', '0', '+fps_max_ui', '0', '+r_always_render_all_windows', '1',
                '+snd_mute_losefocus', '1', '+volume', '0', '+bot_join_after_player', '0', '+game_type', '3', '+game_mode', '0']
    env = dict(USRLOCALCSGO=usr, SteamAppId='730', SteamGameId='730', SDL_WINDOW_ACTIVATE_WHEN_SHOWN='0',
               SDL_WINDOW_ACTIVATE_WHEN_RAISED='0', SDL_FORCE_RAISEWINDOW='0')
    head = [x.strip('"') for x in shlex.split(a.exe, posix=False)] if a.exe else [EXE]
    return head + args, env, log


class Game:
    """One CS2 of our own, from start to a verified close."""

    def __init__(self, a, run, server=False):
        self.a, self.run, self.server = a, run, server
        self.c = self.guard = self.load = self.proc = self.ps = None
        self.missing, self.held, self.t0, self.lock_at, self.before = set(), False, time.time(), 0.0, {}
        self.port = a.port + 1 if server else a.port
        self.logdirs = [self.run] if a.exe else [CSGO, GAME_ADDON]

    def __enter__(self):
        try:
            self.start()
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def start(self):
        a, run = self.a, self.run
        backup(run)
        usr, video = make_usr(run)
        argv, env, self.log = argv_env(a, run, usr, self.server)
        self.before = self.game_files()
        write(os.path.join(run, 'launch.json'), json.dumps(dict(argv=argv, env=env, video=video, started=time.strftime('%Y-%m-%d %H:%M:%S')), indent=1))
        if not a.exe:
            self.take_lock()
            if cs2_running() or slime_lock():
                raise Blocked('a cs2.exe or slime_server.lock appeared since the preflight')
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 7 if self.server else 4            # server console: minimised, not active. Game: shown (off screen), not active
        self.t0 = time.time()
        self.proc = subprocess.Popen(argv, cwd=run if a.exe else BIN, env={**os.environ, **env}, startupinfo=si,
                                     creationflags=subprocess.CREATE_NEW_CONSOLE if self.server and not a.exe else subprocess.CREATE_NO_WINDOW)
        self.ps = psutil.Process(self.proc.pid)
        self.ctime = self.ps.create_time()
        say('started pid %d' % self.proc.pid)
        if not self.server:
            self.guard = WindowGuard(self.proc.pid)
            self.guard.start()
        self.load = Load(self.proc.pid)
        self.load.start()
        self.check_isolated()
        self.connect()

    def take_lock(self):
        os.makedirs(os.path.dirname(LIVE_LOCK), exist_ok=True)
        if live_lock_owner():
            raise Blocked('autoport took the game since the preflight')
        with contextlib.suppress(OSError):
            os.remove(LIVE_LOCK)                             # stale: its owner is gone or it is over 15 min old (cs2live's own rule)
        try:
            fd = os.open(LIVE_LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise Blocked('autoport took the game since the preflight') from None
        with os.fdopen(fd, 'w') as f:
            json.dump(dict(pid=os.getpid(), owner=OWNER, time=time.time()), f)
        self.held, self.lock_at = True, time.time()

    def game_files(self):
        out = {}
        for d in (CSGO, os.path.join(CSGO, 'screenshots'), GAME_ADDON, os.path.join(GAME_ADDON, 'screenshots')):
            for p in glob.glob(os.path.join(d, '*')):
                if os.path.isfile(p):
                    out[p] = (os.path.getmtime(p), os.path.getsize(p))
        return out

    def alive(self):
        if self.proc.poll() is not None:
            dumps = [os.path.basename(p) for p in glob.glob(os.path.join(BIN, 'cs2_*.mdmp')) if os.path.getmtime(p) > self.t0]
            raise Failed('CS2 exited (code %s); new crash dumps: %s' % (self.proc.returncode, dumps or 'none'))
        if self.held and time.time() - self.lock_at > 60:
            self.lock_at = time.time()
            with open(LIVE_LOCK, 'w') as f:
                json.dump(dict(pid=os.getpid(), owner=OWNER, time=time.time()), f)

    def check_isolated(self, wait=90):
        """The log must say CS2 took our settings folder. If it names another one the game is stopped at once (first writes come ~15 s in)."""
        want, t = os.path.normcase(os.path.normpath(os.path.join(self.run, 'usr'))), time.time()
        while time.time() - t < wait:
            self.alive()
            s = ''.join(read(os.path.join(d, self.log)) for d in self.logdirs)
            m = re.search(r'\bUSRLOCAL\s+"([^"]+)"', s)
            if m:
                if os.path.normcase(os.path.normpath(m[1].strip())) != want:
                    raise Failed('CS2 uses the real settings folder (%s), not the test one: stopped' % m[1].strip())
                say('settings isolated: ' + m[1].strip())
                return
            time.sleep(0.25)
        raise Failed('the log did not name the settings folder in %d s: stopped, so the real settings cannot be touched' % wait)

    def connect(self, wait=240):
        t = time.time()
        while time.time() - t < wait:
            self.alive()
            try:
                self.c = vconsole.Console(port=self.port, netcon=True).connect()
            except vconsole.ConsoleError:
                time.sleep(1)
                continue
            with contextlib.suppress(vconsole.ConsoleError):
                if self.c.ping(20) is not None:
                    say('console answers after %.0f s' % (time.time() - self.t0))
                    return
            self.c.close()
            self.c = None
            time.sleep(1)
        raise Failed('no console on port %d after %d s' % (self.port, wait))

    def cmd(self, *cmds, wait=0.4):
        self.alive()
        return self.c.run(list(cmds), wait=wait)

    def cvar(self, n):
        for l in self.cmd(n, wait=0.3):
            m = re.search(r'(?:^|\s)"?%s"?\s*=\s*"?([^"\s]+)' % re.escape(n), l)
            if m:
                return m[1]
        return None

    def probe(self):
        """Does this client accept each name? `help x` prints the entry, or says there is none."""
        for n in NEED_SERVER if self.server else NEED:
            out = ' '.join(self.cmd('help ' + n, wait=0.15))
            if n not in out or re.search(r'no cvar or command|unknown command|not found', out, re.I):
                self.missing.add(n)
        say('refused by this build: ' + (', '.join(sorted(self.missing)) or 'nothing'))
        return sorted(self.missing)

    def bot_count(self):
        st = '\n'.join(self.cmd('status', wait=1.2))
        m = re.search(r'(\d+)\s+humans?,\s*(\d+)\s+bots?', st)
        return int(m[2]) if m else len(re.findall(r'\bBOT\b', st))

    def fill(self, n, wait=150):
        self.cmd('sv_cheats 1', 'bot_join_after_player 0', 'mp_limitteams 0', 'mp_autoteambalance 0', 'bot_quota_mode normal', 'bot_quota %d' % n, wait=0.5)
        t, got, grew = time.time(), -1, time.time()
        while time.time() - t < wait:
            time.sleep(4)
            new = self.bot_count()
            if new > got: grew = time.time()
            if new >= n or (new > 0 and time.time() - t > 40 and time.time() - grew > 25):      # a loaded PC adds them in jerks
                return new
            got = new
        return max(got, 0)

    def __exit__(self, *exc):
        res = {}
        if self.c:
            with contextlib.suppress(Exception):
                self.c.send('quit')
        if self.proc:
            with contextlib.suppress(Exception):
                self.proc.wait(25 if self.c else 0.1)
            if self.proc.poll() is None:
                with contextlib.suppress(psutil.Error):
                    if self.ps.create_time() == self.ctime:              # still the process we started, not a reused pid
                        for k in self.ps.children(recursive=True):
                            k.kill()
                        self.ps.kill()
                        res['killed'] = True
                with contextlib.suppress(Exception):
                    self.proc.wait(10)
        if self.proc:
            dumps = [os.path.basename(p) for p in glob.glob(os.path.join(BIN, 'cs2_*.mdmp')) if os.path.getmtime(p) > self.t0]
            res.update(exit_code=self.proc.poll(), crash_dumps=dumps)
        for t in (self.guard, self.load):
            if t:
                t.stop = True
        if self.c:
            write(os.path.join(self.run, 'console_netcon.txt'), '\n'.join('%.2f %s' % (l.received - self.t0, l.text) for l in self.c.lines))
            self.c.close()
        time.sleep(1)
        if self.before:                                                  # what the run left in the game folder comes here; nothing else is touched
            for p, v in self.game_files().items():
                if self.before.get(p) != v and re.match(r'(tl_\d.*\.log|prof_.*\.csv|k4_.*)$', os.path.basename(p)):
                    with contextlib.suppress(OSError):
                        shutil.move(p, os.path.join(self.run, os.path.basename(p)))
        if os.path.exists(os.path.join(self.run, 'backup.json')):
            res['user_files_changed'] = verify(self.run)
        if self.guard:
            res.update(focus_steals=self.guard.steals, focus_incidents=self.guard.log, window_moves=self.guard.moves, window=self.guard.rect)
        if self.load:
            write(os.path.join(self.run, 'pc_load.json'), json.dumps(self.load.rows))
        if self.held:
            with contextlib.suppress(OSError, ValueError):
                if json.loads(read(LIVE_LOCK)).get('pid') == os.getpid():
                    os.remove(LIVE_LOCK)
        write(os.path.join(self.run, 'close.json'), json.dumps(res, indent=1))
        bad = res.get('user_files_changed')
        say('closed; user settings %s; focus taken %s times' % ('unchanged' if not bad else 'CHANGED and put back: ' + ', '.join(bad), res.get('focus_steals', '-')))
        return False


# ---------------------------------------------------------------- the client on the map
class Client(Game):
    map = MAP

    def load_map(self, name, addon=None, wait=420):
        for cmd in (['map_workshop %s %s' % (addon, name)] if addon and 'map_workshop' not in self.missing else []) + ['map ' + name]:
            say('loading: ' + cmd)
            at, t, bad = self.c.cursor(), time.time(), None
            self.c.send(cmd)
            while time.time() - t < wait and not bad:
                self.alive()
                time.sleep(3)
                bad = re.search(r"invalid map|can't find map|couldn't find map|failed to load map|map load failed|no such map|Host_Error", '\n'.join(self.c.texts(at)), re.I)
                if bad or self.c.ping(10) is None:
                    continue
                st = self.cmd('status', wait=1.0)
                if any(re.search(r'loaded spawngroup.*\b%s\b|^\s*map\s*[:=].*\b%s\b' % (name, name), l, re.I) for l in st) and self.pos():
                    say('in game after %.0f s' % (time.time() - t))
                    return time.time() - t
            say('  not loaded that way: %s' % (bad[0] if bad else 'timeout'))
        raise Failed('the map did not load')

    def pos(self):
        for l in self.cmd('getpos', wait=0.3):
            m = re.search(r'(?:setpos|spec_goto)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)[;\s]+(?:setang\s+)?([-\d.]+)\s+([-\d.]+)', l)
            if m:
                return [float(v) for v in m.groups()]
        return None

    def spectate(self):
        self.cmd('sv_cheats 1', 'mp_warmup_end', 'mp_limitteams 0', 'mp_autoteambalance 0', 'jointeam 1 1', wait=1.5)
        self.cmd('spec_mode 4', 'cl_showfps 2', wait=0.5)

    def emitters(self):
        """The map stops the falls and fog emitters while no living human is near (CONFIG.FXGATE): a spectator has to start them."""
        self.cmd('ent_fire mv_falls_fx_* Start', 'ent_fire mv_atmos_fog_* Start', wait=0.2)

    def throttle(self):
        """CS2's own words in `status`: "App active: no, 0ms inactive sleep". Over 0 ms = the background throttle is on."""
        for l in self.cmd('status', wait=1.0):
            m = re.search(r'App active:\s*(\w+),\s*(\d+)ms inactive sleep', l)
            if m:
                return dict(active=m[1], sleep_ms=int(m[2]))
        return None

    def go(self, cam):
        e, ang, p = cam['eye'], cam['ang'], None
        goto = 'spec_goto %g %g %g %g %g' % (*e, *ang)
        for t in ([goto], ['spec_mode 4', goto], ['setpos %g %g %g' % (e[0], e[1], e[2] - EYE), 'setang %g %g 0' % tuple(ang)]):
            self.cmd(*t, wait=0.4)
            p = self.pos()
            if p and math.dist(p[:2], e[:2]) < 24 and abs(p[2] - e[2]) < 80:
                return p
        raise Failed('the camera did not go to %s (it is at %s)' % (cam['name'], p))

    def window(self, tag, sec):
        """One measured window, three counts of the same frames: vprof lite (by budget group), the histogram cl_showfps 4 writes when it is
        switched back to 2, and cl_printfps (the last 60 / 240 / 1000 frames)."""
        raw = os.path.join(self.run, 'raw')
        os.makedirs(raw, exist_ok=True)
        vp = os.path.join(raw, tag + '_vprof.csv').replace('\\', '/')
        self.cmd('vprof_lite_start; cl_resetfps; cl_showfps 4', wait=0.0)
        t0 = time.time()
        time.sleep(sec)
        t1 = time.time()
        out = self.cmd('cl_printfps; engine_frametime_print_report; vprof_lite_dump "%s"; cl_showfps 2' % vp, wait=0.9)
        write(os.path.join(raw, tag + '.txt'), '\n'.join(out))
        for d in [CSGO, GAME_ADDON, os.path.join(self.run, 'usr')] if not self.a.exe else [self.run]:
            p = os.path.join(d, 'prof_%s.csv' % self.map)
            if os.path.isfile(p) and os.path.getmtime(p) >= t0 - 2:
                with contextlib.suppress(OSError):
                    shutil.move(p, os.path.join(raw, tag + '_prof.csv'))
                break
        r = parse_window(raw, tag)
        r.update(seconds=round(t1 - t0, 2), load=self.load.between(t0, t1))
        r['noisy'] = r['load'].get('other_cpu', 0) > 15
        return r

    def gpu(self, tag):
        """Its own 2.5 s after the frame window: collecting GPU times must not colour the frame times."""
        if {'stats_print_gpu', 'stats_display', 'stats_collect_gpu'} & self.missing:
            return {}
        self.cmd('stats_display 1', 'stats_collect_gpu true', wait=0.1)
        time.sleep(2.5)
        out = self.cmd('stats_print_gpu', wait=0.8)
        self.cmd('stats_collect_gpu false', 'stats_display 0', wait=0.1)
        write(os.path.join(self.run, 'raw', tag + '_gpu.txt'), '\n'.join(out))
        return parse_gpu(out)

    def shot(self, name):
        if 'jpeg_screenshot' in self.missing:
            return None
        at = self.c.cursor()
        self.c.send('jpeg_screenshot k4_%s 85' % name.lower())
        h = self.c.wait_for(r'Screenshot written to:\s*(.+)', 10, since=at)
        if not h:
            return None
        p = re.search(r'Screenshot written to:\s*(.+)', h.text)[1].strip().strip('"')
        for q in [p] if os.path.isabs(p) else [os.path.join(d, p) for d in self.logdirs]:
            if os.path.isfile(q):
                time.sleep(0.3)
                to = os.path.join(self.run, 'shots', name + '.jpg')
                os.makedirs(os.path.dirname(to), exist_ok=True)
                shutil.move(q, to)
                return to
        return p

    def sweep(self, cam):
        """Eight headings of 1.2 s each: which way is the heaviest from here."""
        o = {}
        for k in range(8):
            y = round((cam['ang'][1] + 45 * k) % 360, 1)
            self.cmd('spec_goto %g %g %g 5 %g' % (*cam['eye'], y), 'cl_resetfps', wait=0.0)
            time.sleep(1.2)
            o[str(y)] = parse_printfps(self.cmd('cl_printfps', wait=0.2)).get('avg_ms')
        return o


def all_cams():
    return json.loads(read(os.path.join(HERE, 'k4_cams.json')))['cams']


def cams_of(a):
    n = [x for x in a.cams.split(',') if x] or (QUICK_CAMS if a.quick else None)
    return [x for x in all_cams() if not n or x['name'] in n]


def ab_pass(g, a, res, byname, save):
    """normal - switched - normal, for each switch: the two normals either side show the drift."""
    names = [t for t in (a.toggles.split(',') if a.toggles else AB_DEFAULT) if t in AB]
    todo = [c for c in (a.ab_cams.split(',') if a.ab_cams else AB_CAMS) if c in byname]
    for i, cn in enumerate(todo):
        g.go(byname[cn])
        g.emitters()
        time.sleep(5)
        d = res['ab'].setdefault(cn, {})
        base = g.window('ab_%s_base' % cn, a.ab_window)
        for t in names:
            cmds = AB[t][0]
            old = {c.split()[0]: g.cvar(c.split()[0]) for c in cmds if not c.startswith('ent_fire')}
            g.cmd(*cmds, wait=0.2)
            ok = all(same(g.cvar(c.split()[0]), c.split()[1]) for c in cmds if not c.startswith('ent_fire'))
            r = None
            if ok:
                time.sleep(3.0 if t == 'fog' else 2.0)
                r = g.window('ab_%s_%s' % (cn, t), a.ab_window)
            g.cmd(*(['%s %s' % (n, v) for n, v in old.items() if v is not None] or ['ent_fire mv_haze Enable']), wait=0.2)
            if not ok:
                d[t] = dict(refused=True)
                say('  %s %s: refused by this build' % (cn, t))
                continue
            time.sleep(3.0 if t == 'fog' else 2.0)
            nxt = g.window('ab_%s_after_%s' % (cn, t), a.ab_window)
            b = [x['avg_ms'] for x in (base, nxt) if x.get('avg_ms')]
            m = sum(b) / len(b) if b else None
            d[t] = dict(base_ms=m and round(m, 2), with_ms=r.get('avg_ms'), saves_ms=round(m - r['avg_ms'], 2) if m and r.get('avg_ms') else None,
                        drift_ms=round(abs(b[0] - b[1]), 2) if len(b) == 2 else None, p99_with=r.get('p99_ms'), noisy=r['noisy'] or nxt['noisy'])
            base = nxt
            say('  %s %s: saves %s ms (drift %s)' % (cn, t, d[t]['saves_ms'], d[t]['drift_ms']))
            save()
        say('  progress ab %d/%d' % (i + 1, len(todo)))


def run_client(a, run):
    cams = cams_of(a)
    passes = [p for p in a.passes.split(',') if p and not (a.quick and p in ('ab', 'control'))]
    vpk = os.path.join(GAME_ADDON, 'maps', MAP + '.vpk')
    res = dict(kind='client', map=MAP, resolution=[W, H], api='dx11' if a.dx11 else 'vulkan', hidden=a.hidden_mode, started=time.strftime('%Y-%m-%d %H:%M'),
               passes={}, ab={}, notes=[], vpk=dict(mb=round(os.path.getsize(vpk) / 1e6, 1), compiled=time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(vpk)))) if os.path.isfile(vpk) else None)

    def save():
        write(os.path.join(run, 'results.json'), json.dumps(res, indent=1))
    save()
    with Client(a, run) as g:
        res['missing_commands'] = g.probe()
        if 'cl_showfps' in g.missing and 'vprof_lite_dump' in g.missing:
            raise Failed('neither frame-time source is accepted by this build')
        write(os.path.join(run, 'sys_info.txt'), '\n'.join(g.cmd('sys_info', wait=2.0)))
        res['load_seconds'] = round(g.load_map(MAP, ADDON), 1)
        g.spectate()
        if a.hidden_mode == 'minimised':
            g.guard.minimise = True
            time.sleep(2)
        res['cvars'] = {n: g.cvar(n) for n in ('engine_no_focus_sleep', 'fps_max', 'fps_max_ui', 'r_always_render_all_windows', 'mat_viewportscale', 'sv_cheats')}
        res['throttle'] = g.throttle()
        say('throttle: %s' % res['throttle'])
        if a.hidden_mode == 'offscreen' and res['throttle'] and res['throttle']['sleep_ms'] > 0:
            raise Failed('CS2 says it sleeps %d ms a frame in the background: the numbers would be the throttle, not the map' % res['throttle']['sleep_ms'])
        save()

        def one(cam, tag, extras):
            g.go(cam)
            g.emitters()
            time.sleep(4)
            r = g.window(tag, a.window)
            if r['noisy']:
                say('  %s: other programs used %s %% CPU (%s): measured again' % (tag, r['load']['other_cpu'], r['load']['top']))
                r = g.window(tag, a.window)
            if extras:
                r['gpu'] = g.gpu(tag)
            say('  %-22s %s' % (tag, brief(r)))
            return r

        def walk(name, which, extras):
            say('pass %s: %d cameras' % (name, len(which)))
            d = res['passes'].setdefault(name, {})
            for i, c in enumerate(which):
                try:
                    d[c['name']] = one(c, '%s_%s' % (name, c['name']), extras)
                    if name == 'static' and not a.no_sweep:
                        d[c['name']]['sweep_ms'] = g.sweep(c)
                    if name == 'static' and not a.no_shots:
                        g.go(c)
                        time.sleep(0.5)
                        d[c['name']]['shot'] = g.shot(c['name'])
                except Failed as e:
                    g.alive()
                    res['notes'].append('%s %s: %s' % (name, c['name'], e))
                    say('  ' + str(e))
                save()
                say('  progress %s %d/%d' % (name, i + 1, len(which)))

        if 'empty' in passes:                                            # the map alone, no bots
            g.cmd('bot_quota_mode normal', 'bot_quota 0', 'bot_kick', wait=2)
            walk('empty', [c for c in cams if c['name'] in QUICK_CAMS] or cams[:3], True)
        if {'static', 'live', 'ab'} & set(passes):
            res['bots'] = g.fill(a.bots)
            say('bots in game: %s of %s' % (res['bots'], a.bots))
            if res['bots'] < a.bots:
                res['notes'].append('only %s of %s bots joined this listen server' % (res['bots'], a.bots))
            say('letting them deploy and spread for %d s' % a.warm)
            time.sleep(a.warm)
        if 'live' in passes:                                             # bots fighting: what a player gets, less repeatable
            walk('live', cams, False)
        if 'static' in passes:                                           # bots standing: repeatable, for comparing builds
            g.cmd('bot_stop 1')
            time.sleep(3)
            walk('static', cams, True)
        if 'ab' in passes:
            if {'static', 'live'} & set(passes):                          # a fresh 20-minute round: the switches need ~15 minutes of it
                g.cmd('bot_stop 0', 'mp_restartgame 1', wait=1)
                say('round restarted for the A/B pass; %d s to deploy' % a.warm)
                time.sleep(a.warm)
            g.cmd('bot_stop 1')
            ab_pass(g, a, res, {c['name']: c for c in all_cams()}, save)
        res['map_log'] = [l for l in g.c.texts() if re.search(r'\[mv\] (perf|HUD|particle gate|mg_monsoon script|round over)', l)][-12:]
        if any('round over' in l for l in g.c.texts()):
            res['notes'].append('a round ended during the test (20-minute clock): bots redeployed, so the passes after it had them elsewhere')
        save()
        if 'control' in passes:                                          # a Valve map with the same bots and settings, for scale
            g.cmd('bot_stop 0', 'bot_quota 0', 'bot_kick', wait=1)
            g.map = a.control
            g.load_map(a.control)
            g.spectate()
            g.fill(a.bots)
            time.sleep(40)
            g.cmd('bot_stop 1')
            p, d = g.pos(), res['passes'].setdefault('control_' + a.control, {})
            for k in range(4):
                d['yaw%d' % (90 * k)] = one(dict(name='control', eye=p[:3], ang=[0, 90 * k]), 'control_yaw%d' % (90 * k), True)
            save()
    res['close'] = json.loads(read(os.path.join(run, 'close.json')))
    save()
    return res


def run_server(a, run):
    res = dict(kind='server', map=MAP, started=time.strftime('%Y-%m-%d %H:%M'), windows=[],
               notes=['no human connected: the HUD, chat and networking costs of 64 people are not in these numbers'])

    def save():
        write(os.path.join(run, 'results.json'), json.dumps(res, indent=1))
    save()
    with Game(a, run, server=True) as g:
        t, ok = time.time(), False
        while time.time() - t < 420 and not ok:
            g.alive()
            time.sleep(4)
            ok = g.c.ping(10) is not None and any(re.search(r'\b%s\b' % MAP, l) and re.search('spawngroup|^\\s*map', l) for l in g.cmd('status', wait=1.0))
        if not ok:
            raise Failed('the server did not load the map')
        say('map up after %.0f s' % (time.time() - t))
        res['missing_commands'] = g.probe()
        res['bots'] = g.fill(a.server_bots)
        say('bots in game: %s; %d s to deploy' % (res['bots'], a.warm + 30))
        time.sleep(a.warm + 30)
        steps = (('play1', []), ('play2', []), ('bots_stopped', ['bot_stop 1']), ('no_bots', ['bot_stop 0', 'bot_quota 0', 'bot_kick']))
        for i, (nm, pre) in enumerate(steps):
            if pre:
                g.cmd(*pre)
                time.sleep(6)
            raw = os.path.join(run, 'raw')
            os.makedirs(raw, exist_ok=True)
            vp = os.path.join(raw, 'srv_%s_vprof.csv' % nm).replace('\\', '/')
            g.cmd('vprof_lite_start', wait=0.0)
            t0 = time.time()
            time.sleep(a.server_seconds)
            t1 = time.time()
            out = g.cmd('stats; engine_frametime_print_report; vprof_lite_dump "%s"' % vp, wait=1.2)
            write(os.path.join(raw, 'srv_%s.txt' % nm), '\n'.join(out))
            r = parse_window(raw, 'srv_' + nm)
            r.update(name=nm, seconds=round(t1 - t0), load=g.load.between(t0, t1))
            res['windows'].append(r)
            save()
            say('  %s: active avg %s ms, P99 %s ms, worst %s ms (progress server %d/%d)' % (nm, f1(r.get('active_ms'), 2), f1(r.get('active_p99'), 2), f1(r.get('vmax_ms')), i + 1, len(steps)))
        res['map_log'] = [l for l in g.c.texts() if '[mv] perf' in l][-8:]
    res['close'] = json.loads(read(os.path.join(run, 'close.json')))
    save()
    return res


# ---------------------------------------------------------------- parsing
def same(x, y):
    n = {'true': 1.0, 'false': 0.0}
    try:
        return abs(float(n.get(str(x).lower(), x)) - float(n.get(str(y).lower(), y))) < 1e-3
    except (TypeError, ValueError):
        return str(x) == str(y)


def f1(v, d=1):
    return '-' if v is None else '%.*f' % (d, v)


def parse_printfps(lines):
    """'1000 frames: %5.1f fps, avg time:%5.2fms ...' and ' 240 frames: ... min_time, max_time'."""
    o = {}
    for l in lines:
        m = re.search(r'\b(60|240|1000) frames:\s*([\d.]+) fps, avg time:\s*([\d.]+)ms(?:.*?min_time:\s*([\d.]+)ms)?(?:.*?max_time:\s*([\d.]+)ms)?', l)
        if m:
            o['last' + m[1]] = dict(fps=float(m[2]), ms=float(m[3]), max=float(m[5]) if m[5] else None)
    b = o.get('last240') or o.get('last60') or o.get('last1000')
    if b:
        o['avg_ms'] = b['ms']
    return o


def parse_hist(path):
    """The 'Frame Rate, Number of Frames, Percent' table cl_showfps 4 writes when it closes its file: every frame of the window in 1-fps
    bins (0..249; faster frames are only in the total). Each frame counts as the middle of its bin."""
    s = read(path)
    m, i = re.search(r'Total Frames\s*:\s*(\d+)', s), s.find('Percent of Frames')
    if not m or i < 0 or not int(m[1]):
        return {}
    tot, slow = int(m[1]), []                                            # frame times, slowest first
    bins = {int(a): int(b) for a, b in re.findall(r'^\s*(\d+),\s*(\d+),\s*[\d.]+\s*$', s[i:], re.M)}
    for k in sorted(bins):
        slow += [1000.0 / (k + 0.5)] * bins[k]
    slow += [1000.0 / 250] * max(0, tot - len(slow))
    n1 = max(1, round(tot * 0.01))
    return dict(frames=tot, h_avg_ms=round(sum(slow) / len(slow), 2), h_low1_ms=round(sum(slow[:n1]) / n1, 2), h_p99_ms=round(slow[n1 - 1], 2), h_worst_ms=round(slow[0], 1))


def parse_vprof(path):
    """vprof_lite_dump: BudgetGroup,NumSamples, ActiveAvg,P25,P50,P95,P99, AllAvg,...,AllP99, Max -> {group: {column: ms}}."""
    rows = [[c.strip() for c in r] for r in csv.reader(read(path).splitlines()) if r]
    g = {}
    for r in rows[1:]:
        with contextlib.suppress(ValueError):
            g[r[0]] = {h: float(v) for h, v in zip(rows[0][1:], r[1:])}
    return g


def frame_group(g):
    """The row that is the whole frame: named so, else the one with the largest all-frames average."""
    for n in g:
        if re.fullmatch(r'total|frame|frame ?total.*|total ?frame.*|all', n.strip(), re.I):
            return n
    return max(g, key=lambda n: g[n].get('AllAvg', 0)) if g else None


def parse_window(raw, tag):
    def p(s):
        return os.path.join(raw, tag + s)
    txt = read(p('.txt'))
    r = parse_printfps(txt.splitlines())
    r.pop('avg_ms', None)
    r.update(parse_hist(p('_prof.csv')))
    g, r['src'] = parse_vprof(p('_vprof.csv')), []
    f = frame_group(g)
    if f:
        r['groups'] = {n: dict(avg=v.get('AllAvg'), p99=v.get('AllP99'), max=v.get('Max')) for n, v in sorted(g.items(), key=lambda kv: -kv[1].get('AllAvg', 0))}
        r.update(frame_group=f, vmax_ms=g[f].get('Max'), active_ms=g[f].get('ActiveAvg'), active_p99=g[f].get('ActiveP99'))
    m = re.search(r'FPS: Avg=([\d.]+), P1=([\d.]+)', txt)
    rep = (float(m[1]), float(m[2])) if m else (0, 0)
    m = re.search(r'Summary of (\d+) frames.*?\((\d+) frames excluded', txt)
    if m:
        r.update(report_frames=int(m[1]), report_excluded=int(m[2]))
    # one answer per figure, best source first; "src" says which was used
    for key, cands in (('avg_ms', (('engine report', rep[0] and 1000 / rep[0]), ('histogram', r.get('h_avg_ms')), ('last 1000 frames', (r.get('last1000') or {}).get('ms')))),
                       ('p99_ms', (('engine report', rep[1] and 1000 / rep[1]), ('histogram', r.get('h_p99_ms'))))):
        for nm, v in cands:
            if v:
                r[key] = round(v, 2)
                r['src'].append('%s: %s' % (key, nm))
                break
    w = [x for x in (r.get('vmax_ms') if f and not tag.startswith('srv_') else None, r.get('h_worst_ms'), (r.get('last240') or {}).get('max')) if x]
    r['worst_ms'] = max(w) if w else None
    if rep[0] and 'h_avg_ms' in r and abs(r['h_avg_ms'] - r['avg_ms']) > max(0.8, 0.12 * r['avg_ms']):
        r['disagree'] = 'histogram %.2f ms, report %.2f ms' % (r['h_avg_ms'], r['avg_ms'])
    return r


def parse_gpu(lines):
    g = {}
    for l in lines:
        m = re.match(r'\s*(.+?)\s*:\s*([\d.]+) ms \(\+/-\s*([\d.]+)\) ms', l)
        if m:
            g[m[1].strip()] = float(m[2])
    t = g.pop('Total Frame Time', None)
    return dict(total_ms=t, passes=dict(sorted(g.items(), key=lambda kv: -kv[1])[:14])) if g or t else {}


def fps(ms):
    return f1(1000 / ms if ms else None, 0)


def brief(r):
    return 'avg %s ms (%s fps), 1%% low %s fps, worst %s ms' % (f1(r.get('avg_ms'), 2), fps(r.get('avg_ms')), fps(r.get('p99_ms')), f1(r.get('worst_ms')))


def top_groups(r, n):
    return ', '.join('%s %.2f' % (k, v['avg']) for k, v in [(k, v) for k, v in (r.get('groups') or {}).items() if k != r.get('frame_group') and v['avg']][:n]) or '-'


def report(res, run):
    o = ['# mg_monsoon performance run, %s' % res['started'], '']
    if res['kind'] == 'client':
        o += ['- %d x %d, %s, window %s. Quality: the user\'s own cs2_video.txt, vsync off, fps_max 0 (`launch.json`, `sys_info.txt`).' % (*res['resolution'], res['api'], res['hidden']),
              '- Map vpk: %s. Bots: %s. Refused by this build: %s.' % (res.get('vpk'), res.get('bots'), ', '.join(res.get('missing_commands') or []) or 'nothing'),
              '- Throttle check: %s; cvars %s.' % (res.get('throttle'), res.get('cvars')),
              '- 1 % low = 1000 / P99 frame time. Worst = the slowest single frame of the window. Bound by: GPU when GPU time is over 90 % of the frame.']
        for p, d in res['passes'].items():
            o += ['', '## Pass: %s' % p, '', '| Camera | avg ms | avg fps | P99 ms | 1 % low fps | worst ms | GPU ms | bound by | biggest CPU groups (ms) | heaviest heading | flag |', '|---|---|---|---|---|---|---|---|---|---|---|']
            for n, r in d.items():
                gt, av = (r.get('gpu') or {}).get('total_ms'), r.get('avg_ms')
                sw = {k: v for k, v in (r.get('sweep_ms') or {}).items() if v}
                wh = max(sw, key=sw.get) if sw else None
                flag = 'noisy (%s)' % r['load'].get('top') if r.get('noisy') else r.get('disagree', '')
                o.append('| ' + ' | '.join([n, f1(av, 2), fps(av), f1(r.get('p99_ms'), 2), fps(r.get('p99_ms')), f1(r.get('worst_ms')), f1(gt, 2), '-' if not gt or not av else 'GPU' if gt > 0.9 * av else 'CPU',
                                            top_groups(r, 4), '%s: %.1f ms' % (wh, sw[wh]) if wh else '-', flag]) + ' |')
        for c, d in res['ab'].items():
            o += ['', '## A/B at %s' % c, '', '| Switch | normal ms | switched ms | saves ms | drift ms | verdict | what it prices |', '|---|---|---|---|---|---|---|']
            for t, r in sorted(d.items(), key=lambda kv: -(kv[1].get('saves_ms') if kv[1].get('saves_ms') is not None else -99)):
                s, dr = r.get('saves_ms'), r.get('drift_ms') or 0
                v = 'refused by this build' if r.get('refused') else 'noisy' if r.get('noisy') else 'no data' if s is None else 'within drift' if abs(s) <= max(dr, 0.1) else 'real'
                o.append('| ' + ' | '.join([t, f1(r.get('base_ms'), 2), f1(r.get('with_ms'), 2), f1(s, 2), f1(r.get('drift_ms'), 2), v, AB[t][1]]) + ' |')
    else:
        o += ['- Dedicated server on this PC, %s bots. One tick has 15.6 ms (64 a second). Active = the work, without the wait for the next tick.' % res.get('bots'), '',
              '| Window | active avg ms | active P99 ms | worst ms | share of the 15.6 ms budget | biggest groups (ms) |', '|---|---|---|---|---|---|']
        for r in res['windows']:
            ac = r.get('active_ms')
            o.append('| ' + ' | '.join([r['name'], f1(ac, 2), f1(r.get('active_p99'), 2), f1(r.get('vmax_ms')), '%.0f %%' % (100 * ac / 15.625) if ac else '-', top_groups(r, 5)]) + ' |')
    o += ['', '## Notes', ''] + ['- ' + n for n in res.get('notes', [])] + ['- Close: %s' % res.get('close')] + ['- `%s`' % l.strip()[:400] for l in res.get('map_log', [])]
    write(os.path.join(run, 'results.md'), '\n'.join(o) + '\n')
    return os.path.join(run, 'results.md')


def reparse(run):
    res, raw = json.loads(read(os.path.join(run, 'results.json'))), os.path.join(run, 'raw')
    keep = ('seconds', 'load', 'noisy', 'gpu', 'sweep_ms', 'shot', 'name')
    for p, d in res.get('passes', {}).items():
        for n in d:
            tag = 'control_' + n if p.startswith('control_') else '%s_%s' % (p, n)
            if os.path.exists(os.path.join(raw, tag + '.txt')):
                d[n] = {**parse_window(raw, tag), **{k: d[n][k] for k in keep if k in d[n]}}
    if res.get('windows'):
        res['windows'] = [{**parse_window(raw, 'srv_' + r['name']), **{k: r[k] for k in keep if k in r}} for r in res['windows']]
    write(os.path.join(run, 'results.json'), json.dumps(res, indent=1))
    return report(res, run)


# ---------------------------------------------------------------- command line
def plan(a):
    run = os.path.join(a.out, 'run_PLAN')
    for sv in (False, True):
        v, e, lg = argv_env(a, run, os.path.join(run, 'usr'), sv)
        print('\n%s\n  %s\n  environment: %s\n  log: game\\csgo\\%s (moved to the run folder at the end)' % ('SERVER' if sv else 'CLIENT', subprocess.list2cmdline(v), json.dumps(e), lg))
    d = user_dir()
    old, new = read(os.path.join(d, 'local', 'cfg', 'cs2_video.txt')) if d else '', video_txt(os.path.join(d, 'local', 'cfg', 'cs2_video.txt') if d else None)
    print('\nsettings file: the user\'s cs2_video.txt with these lines changed:')
    for l in new.splitlines():
        if l not in old.splitlines():
            print('  ' + l.strip())
    print('files watched and restored if changed: %d' % len(user_files()))
    c = cams_of(a)
    n = len([t for t in (a.toggles.split(',') if a.toggles else AB_DEFAULT)]) * len(a.ab_cams.split(',') if a.ab_cams else AB_CAMS)
    ps = a.passes.split(',')
    est = 200 + (a.warm if 'ab' in ps else 0) + (4 * (a.window + 11) if 'empty' in ps else 0) + 60 + a.warm + (len(c) * (a.window + 7) if 'live' in ps else 0) + (len(c) * (a.window + 27) if 'static' in ps else 0) + (n * (2 * a.ab_window + 10) if 'ab' in ps and not a.quick else 0)
    print('cameras (%d): %s\nA/B windows: %d switches in all\nestimated length: about %d min (an estimate, never run)' % (len(c), ', '.join(x['name'] for x in c), n, round(est / 60)))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['preflight', 'plan', 'run', 'server', 'parse', 'restore'])
    ap.add_argument('dir', nargs='?')
    ap.add_argument('--out', default=os.path.join(HERE, 'runs'))
    ap.add_argument('--quick', action='store_true', help='4 cameras, no A/B')
    ap.add_argument('--cams', default='', help='camera names, comma separated')
    ap.add_argument('--window', type=float, default=12, help='seconds measured per camera')
    ap.add_argument('--bots', type=int, default=63, help='63 bots + the spectating client = 64')
    ap.add_argument('--warm', type=float, default=75, help='seconds for the bots to deploy and spread')
    ap.add_argument('--passes', default='empty,live,static,ab', help='of empty, live, static, ab, control')
    ap.add_argument('--ab-cams', default='')
    ap.add_argument('--toggles', default='', help='of ' + ', '.join(AB))
    ap.add_argument('--ab-window', type=float, default=6)
    ap.add_argument('--control', default='de_ancient', help='the Valve map of the control pass')
    ap.add_argument('--dx11', action='store_true')
    ap.add_argument('--hidden-mode', choices=['offscreen', 'minimised'], default='offscreen')
    ap.add_argument('--allow-busy', action='store_true')
    ap.add_argument('--no-shots', action='store_true')
    ap.add_argument('--no-sweep', action='store_true')
    ap.add_argument('--port', type=int, default=2131, help='console port; the server test uses the next one')
    ap.add_argument('--game-port', type=int, default=27115)
    ap.add_argument('--server-seconds', type=float, default=60)
    ap.add_argument('--server-bots', type=int, default=64)
    ap.add_argument('--exe', default='', help='dry run: a command that stands in for cs2.exe (k4_fake.py)')
    a = ap.parse_args()
    if a.cmd == 'parse':
        print(reparse(a.dir))
        return 0
    if a.cmd == 'restore':
        if cs2_running():
            print('close CS2 first')
            return 3
        print('put back:', verify(a.dir) or 'nothing had changed')
        return 0
    if a.cmd == 'plan':
        return plan(a)
    bl, no = preflight(a, bool(a.exe))
    for n in no:
        print('  ok     ' + n)
    for b in bl:
        print('  BLOCK  ' + b)
    if bl:
        print('not started')
        return 3
    if a.cmd == 'preflight':
        print('clear to run')
        return 0
    run = os.path.abspath(os.path.join(a.out, time.strftime('%Y%m%d_%H%M%S') + ('_server' if a.cmd == 'server' else '')))
    os.makedirs(run)
    say('results: ' + run)
    try:
        res = (run_server if a.cmd == 'server' else run_client)(a, run)
    except (Failed, Blocked, vconsole.ConsoleError) as e:
        say('FAILED: %s' % e)
        p = os.path.join(run, 'results.json')
        if os.path.exists(p):
            r = json.loads(read(p))
            r['close'] = json.loads(read(os.path.join(run, 'close.json')) or '{}')
            r['notes'].append('stopped early: %s (exit code %s, crash dumps %s)' % (e, r['close'].get('exit_code'), r['close'].get('crash_dumps') or 'none'))
            write(p, json.dumps(r, indent=1))
            print(report(r, run))
        return 2
    print(report(res, run))
    return 0


if __name__ == '__main__':
    sys.exit(main())
