"""Look at player models in Garry's Mod itself: starts the game (single player, muted, out of sight), poses each model, takes pictures, reads the console.

  python -I gmodtest.py --only lol_jinx,lol_yasuo                     the addons under test: gmod_ports/addons/<slug> (default: every member of lol_pack)
  python -I gmodtest.py --addon <addon folder> [--only slug,..]       one addon folder, e.g. a pack: every model its lua registers, or the named ones
  options:  --tag <name>      own folder for this run's pictures and report (preview/ingame/<name>/); default: straight into preview/ingame/
            --stock           Valve's male_07 and alyx first, with the stock citizen hands: what right looks like
            --parts body,fp,strip,ragdoll     --map gm_flatgrass      --con "mat_hdr_level 2" (may repeat)   --max <s> hard limit   --size 1280x720
            --wait <s>        wait this long for a full-screen game to close before giving up
            --queue <s>       wait this long for another gmodtest.py to finish (default 1200): one test at a time on the PC
            --window offscreen    a normal window past the edge of the screens instead of the hidden desktop
            --sheets <raw folder>  only build the sheets again from saved shots        --check   only say whether the game may start now

Pictures: <out>/preview/ingame/[tag/]<slug>_sheet.png (all of it), <slug>_body.png, _fp.png, _motion.png; _bodies_<n>.png and _hands_<n>.png compare the models of a run; the single shots in raw/<slug>/.
Report:   <out>/reports/ingame/<tag or run>/report.txt, result.json, console.log. Exit: 0 fine, 2 "crazy bone weight" seen, 3 a model or the harness failed, 4 not started.

What it does to the game's folder, and undoes again (also after a crash, at the next start): copies the addons to garrysmod/addons/zz_gmodtest_*,
a job to garrysmod/data/gmodtest; cfg/, the *.db files and the video settings in the registry are put back as they were. The Workshop is off (-noworkshop).
The game runs on a hidden Windows desktop of its own: it cannot take the focus. host_framerate 60 fixes the time step, so slow captures do not disturb jiggle.
AI-generated (Claude); private testing.
"""
import argparse, ctypes, ctypes.wintypes as wt, glob, json, os, re, shutil, subprocess, sys, time, winreg
from collections import Counter, OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, 'gmod_ports.json'), encoding='utf-8'))
OUT = CFG.get('out', 'C:/source1/gmod_ports')
GAME = os.environ.get('GMOD_DIR', 'F:/SteamLibrary/steamapps/common/GarrysMod')
GM = GAME + '/garrysmod'
MARK = 'gmodtest_made_this.txt'
KEEP = OUT + '/reports/ingame/_restore'
REG = r'Software\Valve\Source\garrysmod\Settings'
HOME = {'gm_flatgrass': [448, 384, -12280]}                             # the same spot every time (the spawn point is a random one)
STOCK = [dict(slug='hl2_male07', mdl='models/player/group03/male_07.mdl'), dict(slug='hl2_alyx', mdl='models/player/alyx.mdl')]
u32, k32 = ctypes.WinDLL('user32', use_last_error=True), ctypes.WinDLL('kernel32', use_last_error=True)
u32.CreateDesktopW.restype = wt.HANDLE
u32.CreateDesktopW.argtypes = [wt.LPCWSTR, wt.LPCWSTR, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
u32.CloseDesktop.argtypes = [wt.HANDLE]
u32.GetForegroundWindow.restype = wt.HWND
u32.MonitorFromWindow.restype = wt.HANDLE
u32.MonitorFromWindow.argtypes = [wt.HWND, wt.DWORD]
u32.GetMonitorInfoW.argtypes = [wt.HANDLE, ctypes.c_void_p]
u32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
WNDENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


class SI(ctypes.Structure):
    _fields_ = [('cb', wt.DWORD), ('r', wt.LPWSTR), ('desktop', wt.LPWSTR), ('title', wt.LPWSTR)] + [(n, wt.DWORD) for n in 'x y xs ys xc yc fill flags'.split()] + \
               [('show', wt.WORD), ('cbr', wt.WORD), ('lpr', ctypes.c_void_p), ('i', wt.HANDLE), ('o', wt.HANDLE), ('e', wt.HANDLE)]


class PI(ctypes.Structure): _fields_ = [('proc', wt.HANDLE), ('thread', wt.HANDLE), ('pid', wt.DWORD), ('tid', wt.DWORD)]
class MI(ctypes.Structure): _fields_ = [('cb', wt.DWORD), ('mon', wt.RECT), ('work', wt.RECT), ('flags', wt.DWORD)]


def windows(pid=None):
    out = []
    def cb(h, _):
        q = wt.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(q))
        if u32.IsWindowVisible(h) and (pid is None or q.value == pid): out.append((h, q.value))
        return True
    u32.EnumWindows(WNDENUM(cb), 0)
    return out


def blocker():
    """Why the game may not start now: Garry's Mod already runs, or another program fills a whole screen (a game). '' = free."""
    r = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace').stdout
    names = {int(m[1]): m[0] for m in re.findall(r'^"([^"]+)","(\d+)"', r, re.M)}
    for pid, n in names.items():
        if n.lower() in ('gmod.exe', 'gmod_win64.exe', 'hl2.exe'): return '%s is already running (pid %d)' % (n, pid)
    r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', "Get-Process | Where-Object { $_.WS -gt 1GB -and $_.Path -like '*\\steamapps\\common\\*' } | ForEach-Object { $_.ProcessName + ' (pid ' + $_.Id + ')' }"],
                       capture_output=True, text=True, errors='replace').stdout.strip()
    if r: return 'a game is running: ' + r.splitlines()[0]                 # also one that is minimised at the moment
    for h, pid in windows():
        c, t, rc, mi, cl = ctypes.create_unicode_buffer(80), ctypes.create_unicode_buffer(120), wt.RECT(), MI(), wt.DWORD()
        u32.GetClassNameW(h, c, 80)
        u32.GetWindowTextW(h, t, 120)
        if u32.IsIconic(h) or c.value in ('Progman', 'WorkerW', 'Shell_TrayWnd') or u32.GetWindowLongW(h, -20) & 0x20: continue    # 0x20: click-through overlays
        if u32.GetWindowLongW(h, -16) & 0x00C00000 == 0x00C00000: continue                                                          # a title bar: a normal window
        ctypes.windll.dwmapi.DwmGetWindowAttribute(wt.HWND(h), 14, ctypes.byref(cl), 4)
        if cl.value: continue
        u32.GetWindowRect(h, ctypes.byref(rc))
        mi.cb = ctypes.sizeof(mi)
        u32.GetMonitorInfoW(u32.MonitorFromWindow(h, 2), ctypes.byref(mi))
        if (rc.left, rc.top, rc.right, rc.bottom) == (mi.mon.left, mi.mon.top, mi.mon.right, mi.mon.bottom) and names.get(pid, '').lower() not in ('explorer.exe', 'textinputhost.exe'):
            return 'a full-screen program is open: %s "%s"' % (names.get(pid, pid), t.value)
    return ''


def queue(secs):
    """One test at a time on this PC: several sessions share the game's folder. The lock goes with the process, so a crash cannot leave it behind."""
    import msvcrt
    os.makedirs(OUT + '/reports/ingame', exist_ok=True)
    f, t, told = open(OUT + '/reports/ingame/_lock', 'a+b'), time.time(), False
    while True:
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            return f
        except OSError:
            if time.time() - t > secs: print('NOT STARTED: another gmodtest.py is still running after %d s' % secs); sys.exit(4)
            if not told: print('another gmodtest.py is running: waiting for it, at most %d s' % secs, flush=True); told = True
            time.sleep(2)


# --- the game's folder: put in, take out --------------------------------------------------------------------------------------------
def remove_ours(path):
    """Only a real folder carrying our mark, below garrysmod; never through a link."""
    p = os.path.realpath(path)
    if not os.path.isdir(path): return
    if os.path.normcase(p) != os.path.normcase(os.path.abspath(path)): raise RuntimeError('%s is a link: not touched' % path)
    if not os.path.isfile(path + '/' + MARK): raise RuntimeError('%s has no %s: not ours, not touched' % (path, MARK))
    shutil.rmtree(path)


def reg_read():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG) as k:
            return [list(winreg.EnumValue(k, i)) for i in range(winreg.QueryInfoKey(k)[1])]
    except OSError: return []


def save_settings():
    os.makedirs(KEEP + '/files', exist_ok=True)
    files = [f for f in glob.glob(GM + '/cfg/*') + glob.glob(GM + '/*.db') + glob.glob(GM + '/settings/*') + [GM + '/GameState.txt', GM + '/voice_ban.dt'] if os.path.isfile(f)]
    m = {}
    for i, f in enumerate(files):
        shutil.copy2(f, '%s/files/%d' % (KEEP, i))
        m[f] = i
    json.dump(dict(files=m, reg=[r for r in reg_read() if not isinstance(r[1], bytes)], console=os.path.getsize(GM + '/console.log') if os.path.isfile(GM + '/console.log') else -1), open(KEEP + '/pending.json', 'w'), indent=1)


def restore():
    """Undo everything a run (or a run that was cut off) did to the game's folder. Returns the settings files that had changed."""
    changed = []
    if os.path.isfile(KEEP + '/pending.json'):
        s = json.load(open(KEEP + '/pending.json'))
        for f, i in s['files'].items():
            b = open('%s/files/%d' % (KEEP, i), 'rb').read()
            if not os.path.isfile(f) or open(f, 'rb').read() != b:
                shutil.copy2('%s/files/%d' % (KEEP, i), f)
                changed.append(os.path.relpath(f, GM))
        now = {r[0]: r for r in reg_read()}
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG) as k:
            for n, v, t in s['reg']:
                if now.get(n, [0, None])[1] != v:
                    winreg.SetValueEx(k, n, 0, t, v)
                    changed.append('registry ' + n)
        log = GM + '/console.log'
        if os.path.isfile(log):
            if s['console'] < 0: os.remove(log)
            else:
                with open(log, 'r+b') as f: f.truncate(s['console'])
        shutil.rmtree(KEEP)
    for p in glob.glob(GM + '/addons/zz_gmodtest_*') + [GM + '/data/gmodtest']: remove_ours(p)
    return changed


def put(src, name):
    d = '%s/addons/zz_gmodtest_%s' % (GM, name)
    os.makedirs(d)
    open(d + '/' + MARK, 'w').write('temporary copy made by gmodtest.py from %s; safe to delete\n' % src)
    if src: shutil.copytree(src, d, dirs_exist_ok=True, ignore=shutil.ignore_patterns('addon.json', '*.gma', '*.log'))
    return d


def registered(folder):
    """{slug: (model path, hands path)} from an addon's lua, slug from the hands' file name"""
    out = OrderedDict()
    bymdl = {m['mdl'].lower(): m['slug'] for m in CFG['models'] if 'mdl' in m}
    for f in sorted(glob.glob(folder + '/lua/**/*.lua', recursive=True)):
        t = open(f, encoding='utf-8', errors='replace').read()
        hands = dict(re.findall(r'AddValidHands\(\s*"([^"]+)"\s*,\s*"([^"]+)"', t))
        for n, p in re.findall(r'AddValidModel\(\s*"([^"]+)"\s*,\s*"([^"]+)"', t):
            out[bymdl.get(p.lower(), os.path.splitext(os.path.basename(p))[0])] = (p, hands.get(n))
    return out


# --- the run ------------------------------------------------------------------------------------------------------------------------
def start(cmd, desktop):
    s, p = SI(), PI()
    s.cb = ctypes.sizeof(s)
    s.flags, s.show = 1, 4 if desktop else 7                              # STARTF_USESHOWWINDOW; no-activate / minimised no-activate
    if desktop: s.desktop = 'winsta0\\' + desktop
    if not k32.CreateProcessW(None, ctypes.create_unicode_buffer(subprocess.list2cmdline(cmd)), None, None, False, 0x4000, None, GAME, ctypes.byref(s), ctypes.byref(p)):   # BELOW_NORMAL
        raise ctypes.WinError(ctypes.get_last_error())
    return p


def run(models, folders, a, shots, rep):
    pend = restore()
    if pend: print('put back after an earlier run that was cut off:', ', '.join(pend))
    save_settings()
    desk = None
    t0, steals, why, proc = time.time(), 0, '', None
    try:
        for i, f in enumerate(folders): put(f, '%02d_%s' % (i, os.path.basename(f.rstrip('/\\'))))
        d = put('', 'harness')
        os.makedirs(d + '/lua/autorun')
        shutil.copy2(HERE + '/gmodtest.lua', d + '/lua/autorun/gmodtest.lua')
        data = GM + '/data/gmodtest'
        os.makedirs(data)
        open(data + '/' + MARK, 'w').write('temporary, made by gmodtest.py; safe to delete\n')
        job = dict(models=models, parts=a.parts.split(','), cvars=[], home=HOME.get(a.map))
        json.dump(job, open(data + '/job.json', 'w'))
        w, h = a.size.lower().split('x')
        cmd = [(GAME + '/gmod_win64.exe').replace('/', '\\'), '-game', 'garrysmod', '-windowed', '-noborder', '-w', w, '-h', h, '-x', '3000', '-y', '0', '-novid', '-nosound', '-nojoy', '-noworkshop',
               '-condebug', '-insecure', '-multirun', '+sv_lan', '1', '+sv_cheats', '1', '+host_framerate', '60', '+engine_no_focus_sleep', '0', '+fps_max', '0']
        for c in a.con: cmd += ['+' + c.split(None, 1)[0], c.split(None, 1)[1]]
        cmd += ['+maxplayers', '1', '+gamemode', 'sandbox', '+map', a.map]
        if a.window == 'hidden':
            desk = u32.CreateDesktopW('gmodtest', None, None, 0, 0x10000000, None)
            if not desk: raise ctypes.WinError(ctypes.get_last_error())
        p = start(cmd, 'gmodtest' if desk else None)
        proc = p
        print('started gmod_win64.exe pid %d on %s, %d model(s), limit %d s' % (p.pid, 'a hidden desktop' if desk else 'a window off the screens', len(models), a.max), flush=True)
        seen, moved, lastfg, plen = 0, time.time(), None, 0
        while True:
            if k32.WaitForSingleObject(p.proc, 20) != 0x102:
                c = wt.DWORD()
                k32.GetExitCodeProcess(p.proc, ctypes.byref(c))
                why = 'the game ended by itself (exit 0x%X)' % c.value
                break
            fg, q = u32.GetForegroundWindow(), wt.DWORD()
            if fg: u32.GetWindowThreadProcessId(fg, ctypes.byref(q))
            if q.value == p.pid:
                steals += 1
                if lastfg: u32.SetForegroundWindow(lastfg)
            elif fg: lastfg = fg
            if not desk:
                for hw, _ in windows(p.pid):
                    u32.SetWindowLongW(hw, -20, u32.GetWindowLongW(hw, -20) | 0x08000000)                      # WS_EX_NOACTIVATE
                    rc = wt.RECT()
                    u32.GetWindowRect(hw, ctypes.byref(rc))
                    if u32.IsIconic(hw): u32.ShowWindow(hw, 4)
                    elif rc.left < 1920: u32.SetWindowPos(hw, 1, 3000, 0, 0, 0, 0x0001 | 0x0010 | 0x4000)
            now = time.time()
            if now - seen > 1:
                seen = now
                try: txt = open(data + '/progress.txt').read()
                except OSError: txt = ''
                n = len(txt) + len(glob.glob(data + '/shots/*')) + (os.path.getsize(GM + '/console.log') if os.path.isfile(GM + '/console.log') else 0)
                if n != plen: plen, moved = n, now
                for l in txt.splitlines()[getattr(run, 'lines', 0):]: print('%6.1f s  %s' % (now - t0, l), flush=True)
                run.lines = len(txt.splitlines())
                if os.path.isfile(data + '/done.txt'):
                    time.sleep(1)
                    d = open(data + '/done.txt').read()
                    why = '' if d == 'done' else d
                    break
            if now - t0 > a.max: why = 'hard limit of %d s reached' % a.max
            elif now - moved > a.stall: why = 'nothing new for %d s' % a.stall
            if why: break
        print('steps: %.0f s; the game was in front on the user\'s desktop %d times (20 ms polls)' % (time.time() - t0, steals), flush=True)
    finally:
        if proc:
            k32.TerminateProcess(proc.proc, 0)
            k32.WaitForSingleObject(proc.proc, 15000)
            time.sleep(1)
        if desk: u32.CloseDesktop(desk)
        os.makedirs(rep, exist_ok=True)
        for f, g in ((GM + '/console.log', 'console.log'), (GM + '/data/gmodtest/result.json', 'result.json')):
            if os.path.isfile(f): shutil.copy2(f, rep + '/' + g)
            elif os.path.isfile(rep + '/' + g): os.remove(rep + '/' + g)
        for f in glob.glob(GM + '/data/gmodtest/shots/*'):
            slug = os.path.basename(f).split('__')[0]
            os.makedirs(shots + '/' + slug, exist_ok=True)
            shutil.move(f, shots + '/' + slug + '/' + os.path.basename(f).split('__', 1)[1])
        ch = restore()
        print('game folder put back%s' % ('; changed by the game and restored: ' + ', '.join(ch) if ch else ''), flush=True)
    return why, time.time() - t0, steals


# --- pictures -----------------------------------------------------------------------------------------------------------------------
def sheets(raw, slug, dest, title):
    from PIL import Image, ImageDraw, ImageFont
    f1, f2 = ImageFont.truetype('arialbd.ttf', 15), ImageFont.truetype('arialbd.ttf', 26)
    def cell(n, w, h):
        p = glob.glob('%s/%s/%s.jpg' % (raw, slug, n))
        im = Image.open(p[0]).convert('RGB').resize((w, h), Image.LANCZOS) if p else Image.new('RGB', (w, h), (90, 20, 20))
        return im
    def grid(rows, w, h, cols):
        im = Image.new('RGB', (cols * w, len(rows) * h), (30, 30, 30))
        d = ImageDraw.Draw(im)
        for j, r in enumerate(rows):
            for i, (n, lab) in enumerate(r):
                if n is None: continue
                im.paste(cell(n, w, h), (i * w, j * h))
                d.text((i * w + 5, j * h + 4), lab, font=f1, fill=(255, 235, 120), stroke_width=2, stroke_fill=(0, 0, 0))
        return im
    V, P = ('front', 'side', 'back', 'quarter'), ('idle', 'run', 'crouchwalk', 'pistol', 'smg', 'jump', 'sit', 'fall', 'ragdoll')
    have = lambda s: bool(glob.glob('%s/%s/%s*' % (raw, slug, s)))
    parts = OrderedDict()
    if have('idle__'):
        c = [[('%s__%s' % (p, v), '%s %s' % (p, v)) for v in V] for p in P[:7]] + ([[('fall__' + v, 'falling ' + v) for v in V], [('ragdoll__' + v, 'ragdoll ' + v) for v in V]] if have('ragdoll__') else [])
        if have('close__'): c.append([('close__' + v, 'close ' + v) for v in ('face', 'faceside', 'chest', 'grip')])
        if len(c) % 2: c.append([(None, '')] * 4)
        parts['body'] = grid([c[i] + c[i + 1] for i in range(0, len(c), 2)], 240, 360, 8)
    if have('fp_'):
        c = []
        for w in ('crowbar', 'pistol', 'smg', 'shotgun', '357', 'physgun', 'medkit', 'fists'):
            c += [('fp_%s__%s' % (w, k), '%s %s' % (w, k)) for k in ('idle', 'attack', 'reload') if have('fp_%s__%s' % (w, k))]
        parts['fp'] = grid([c[i:i + 4] for i in range(0, len(c), 4)], 480, 270, 4)
    if have('strip'):
        rows = []
        for s in ('stripside', 'stripback'):
            n = sorted(os.path.basename(p)[:-4] for p in glob.glob('%s/%s/%s__*' % (raw, slug, s)))
            rows.append([(x, x.split('__')[1]) for x in n])
        parts['motion'] = grid(rows, 240, 360, 8)
    if not parts: return None
    os.makedirs(dest, exist_ok=True)
    hh = 40
    full = Image.new('RGB', (1920, hh + sum(p.height for p in parts.values())), (15, 15, 20))
    ImageDraw.Draw(full).text((10, 5), title, font=f2, fill=(255, 255, 255))
    y = hh
    for n, p in parts.items():
        p.save('%s/%s_%s.png' % (dest, slug, n))
        full.paste(p, (0, y))
        y += p.height
    full.save('%s/%s_sheet.png' % (dest, slug))
    return '%s/%s_sheet.png' % (dest, slug)


def overview(raw, slugs, dest):
    """Every model of a run side by side: _bodies_<n>.png (7 models each) and _hands_<n>.png, one row per model."""
    from PIL import Image, ImageDraw, ImageFont
    f, out = ImageFont.truetype('arialbd.ttf', 17), []
    B = ('idle__front', 'idle__back', 'run__side', 'crouchwalk__side', 'smg__quarter', 'sit__front', 'ragdoll__side', 'stripback__6_turn00')
    F = ('fp_pistol__idle', 'fp_357__reload', 'fp_medkit__idle', 'fp_fists__idle')
    for kind, names, w, h, per in (('bodies', B, 240, 360, 5), ('hands', F, 480, 270, 7)):
        have = [s for s in slugs if any(os.path.isfile('%s/%s/%s.jpg' % (raw, s, n)) for n in names)]
        for k in range(0, len(have), per):
            part = have[k:k + per]
            im = Image.new('RGB', (w * len(names), h * len(part)), (60, 20, 20))
            d = ImageDraw.Draw(im)
            for j, s in enumerate(part):
                for i, n in enumerate(names):
                    q = '%s/%s/%s.jpg' % (raw, s, n)
                    if os.path.isfile(q): im.paste(Image.open(q).convert('RGB').resize((w, h), Image.LANCZOS), (i * w, j * h))
                d.text((6, j * h + 5), s, font=f, fill=(255, 235, 120), stroke_width=2, stroke_fill=(0, 0, 0))
            out.append('%s/_%s_%d.png' % (dest, kind, k // per + 1))
            im.save(out[-1])
    return out


def hands_drawn(raw, slug):
    """share of the fists picture that changes when the hands are left out, in percent; None = no pictures. Stock hands: 14."""
    from PIL import Image, ImageChops
    p = ['%s/%s/%s.jpg' % (raw, slug, n) for n in ('fp_fists__idle', 'nohands')]
    if not all(map(os.path.isfile, p)): return None
    d = ImageChops.difference(*[Image.open(x).convert('L') for x in p]).histogram()
    return 100.0 * sum(d[16:]) / sum(d)


# --- report -------------------------------------------------------------------------------------------------------------------------
WORDS = re.compile(r'model|material|bone|strip|vtx|vvd|checksum|missing|texture|error|studio|\.phy|sequence|attachment|\.lua:|mdl|\bskin\b|vmt|vtf|warning|failed|bad ', re.I)


def report(rep, models, why, secs, steals, a, folders, raw):
    log = open(rep + '/console.log', encoding='utf-8', errors='replace').read() if os.path.isfile(rep + '/console.log') else ''
    res = json.load(open(rep + '/result.json')) if os.path.isfile(rep + '/result.json') else {}
    if not isinstance(res, dict): res = {}
    where, groups = 'before the first model', OrderedDict()
    for l in log.splitlines():
        l = l.strip()
        m = re.match(r'\[gmodtest\] (BEGIN|END) (\S+)', l)
        if m: where = m[2] if m[1] == 'BEGIN' else 'between models'; continue
        if l.startswith('[gmodtest]') and 'ERROR' not in l and 'FAILED' not in l: continue
        if WORDS.search(l): groups.setdefault(where, Counter())[l] += 1
    crazy = len(re.findall('crazy bone weight', log, re.I))
    L = ['Garry\'s Mod test, %s, map %s, %.0f s in all' % (time.strftime('%Y-%m-%d %H:%M'), a.map, secs), 'addons: ' + ', '.join(folders)]
    m = re.search(r'\[gmodtest\] READY.*', log)
    L += [m[0] if m else '!! the test script never reported ready', '!! STOPPED: ' + why if why else 'ran to the end', 'in front on the user\'s desktop: %d polls' % steals]
    L.append('!!!! "crazy bone weight" lines: %d !!!!' % crazy if crazy else 'crazy bone weight lines: 0')
    bad = bool(why)
    for mo in models:
        r = res.get(mo['slug'])
        if not r: L.append('\n== %s: NO RESULT' % mo['slug']); bad = True; continue
        s, b, h = r.get('server') or {}, r.get('body') or {}, r.get('hands_info') or {}
        faults = []
        if not s.get('valid'): faults.append('util.IsValidModel says no')
        if (r.get('shown') or '').lower() != mo['mdl'].lower(): faults.append('the player shows %s' % r.get('shown'))
        if mo.get('hands') and (s.get('hands') or '').lower() != mo['hands'].lower(): faults.append('hands are %s, wanted %s' % (s.get('hands'), mo['hands']))
        if not s.get('ragdoll'): faults.append('no valid ragdoll')
        if r.get('error'): faults.append('script error ' + r['error'])
        for who, o in (('body', b), ('hands', h)):
            faults += ['%s %s %s' % (who, x[0], x[1]) for x in o.get('materials', []) if 'x' not in x[1][:5]]
        for n in ('eyes', 'anim_attachment_RH', 'anim_attachment_LH'):
            if b and n not in b.get('attachments', []): faults.append('no attachment "%s"' % n)
        for k in ('run_seq', 'crouch_seq', 'sit_seq', 'jump_seq'):
            if re.search('idle_all_01|reference|ragdoll', str(r.get(k, ''))) : faults.append('%s = %s' % (k, r[k]))
        seen = hands_drawn(raw, mo['slug'])
        if seen is not None and seen < 1: faults.append('FIRST-PERSON HANDS ARE NOT DRAWN (%.2f %% of the picture)' % seen)
        bad |= bool(faults)
        L.append('\n== %s  %s  %.0f s' % (mo['slug'], mo['mdl'], r.get('seconds', 0)))
        L.append('   ' + ('FAULTS: ' + '; '.join(faults) if faults else 'loads, right hands, textures found'))
        L.append('   body: %s bones (%s procedural), %s hit boxes, %s sequences, materials %s' % (b.get('bones'), b.get('procedural'), b.get('hitboxes'), b.get('sequences'), b.get('materials')))
        L.append('   hands: %s, %s bones, drawn on %s of the fists picture, materials %s' % (s.get('hands'), h.get('bones'), '?' if seen is None else '%.1f %%' % seen, h.get('materials')))
        L.append('   joints in idle, units (forward, left, up): ' + ', '.join('%s %s' % (k, v) for k, v in (b.get('height') or {}).items()))
        L.append('   ragdoll: %s   sequences: %s' % (r.get('ragdoll'), {k: v for k, v in r.items() if k.endswith('_seq')}))
        if isinstance(r.get('fp'), dict): L.append('   view model: ' + '; '.join('%s %s' % (k, [v.get(x) for x in ('idle', 'attack', 'reload')]) for k, v in r['fp'].items()))
    L.append('\n== console lines about models, materials, bones, textures or errors (count, line)')
    for g, c in groups.items():
        L.append('-- %s: %d lines, %d different' % (g, sum(c.values()), len(c)))
        L += ['   x%-5d %s' % (n, l[:220]) for l, n in c.most_common(40)]
    open(rep + '/report.txt', 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('\n'.join(L))
    return 2 if crazy else 3 if bad else 0


def main():
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--only', default='')
    ap.add_argument('--addon')
    ap.add_argument('--tag', default='')
    ap.add_argument('--stock', action='store_true')
    ap.add_argument('--parts', default='body,fp,strip,ragdoll')
    ap.add_argument('--map', default='gm_flatgrass')
    ap.add_argument('--con', action='append', default=[])
    ap.add_argument('--size', default='1280x720')
    ap.add_argument('--max', type=int, default=0)
    ap.add_argument('--stall', type=int, default=120)
    ap.add_argument('--wait', type=int, default=0)
    ap.add_argument('--queue', type=int, default=1200)
    ap.add_argument('--window', default='hidden', choices=['hidden', 'offscreen'])
    ap.add_argument('--sheets')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.check:
        b = blocker()
        print(b or 'free: the game may start')
        sys.exit(4 if b else 0)
    pics = OUT + '/preview/ingame' + ('/' + a.tag if a.tag else '')
    if a.sheets:
        for d in sorted(os.listdir(a.sheets)):
            if not a.only or d in a.only.split(','): print(sheets(a.sheets, d, os.path.dirname(a.sheets.rstrip('/\\')), d))
        print('\n'.join(overview(a.sheets, [d for d in sorted(os.listdir(a.sheets)) if not a.only or d in a.only.split(',')], os.path.dirname(a.sheets.rstrip('/\\')))))
        return
    only = [s for s in a.only.split(',') if s]
    if a.addon: folders = [a.addon]
    else:
        only = only or next(p['members'] for p in CFG['packs'] if p['slug'] == 'lol_pack')
        folders = [OUT + '/addons/' + s for s in only]
    models = list(STOCK) if a.stock else []
    known = OrderedDict()
    for f in folders:
        if not os.path.isdir(f): sys.exit('no addon folder ' + f)
        known.update(registered(f))
    for s in only or known:
        if s not in known: sys.exit('%s is not registered by %s (has: %s)' % (s, folders, ', '.join(known)))
        models.append(dict(slug=s, mdl=known[s][0], hands=known[s][1]))
    a.max = a.max or 180 + 120 * len(models)
    lock = queue(a.queue)                                                # held until this process ends, however it ends
    t = time.time()
    while blocker():
        if time.time() - t > a.wait: print('NOT STARTED:', blocker()); sys.exit(4)
        time.sleep(10)
    rep = OUT + '/reports/ingame/' + (a.tag or time.strftime('%Y%m%d_%H%M%S'))
    raw = pics + '/raw'
    for m in models:                                                     # old shots of the same models in the same place would mix with the new
        for f in glob.glob('%s/%s/*.jpg' % (raw, m['slug'])): os.remove(f)
    why, secs, steals = run(models, folders, a, raw, rep)
    code = report(rep, models, why, secs, steals, a, folders, raw)
    for m in models:
        p = sheets(raw, m['slug'], pics, '%s   %s   %s' % (m['slug'], m['mdl'], a.tag or os.path.basename(rep)))
        if p: print(p)
    if len(models) > 2: print('\n'.join(overview(raw, [m['slug'] for m in models], pics)))
    print('report: %s/report.txt' % rep)
    sys.exit(code)


if __name__ == '__main__': main()
