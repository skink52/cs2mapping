"""server_flood.py: the HUD floods against a REAL connection: a dedicated server of our own (SF_SERVER, without its plugins) and one hidden client that joins it over the network. AI-generated (Claude) for skink52,
27 Dec 2026. Why: the game's own client showed no limit (60,000 letters, 27 Dec); a dedicated server packs for a real client, as on the day of the crashes.

  python create/test/hudflood/server_flood.py status          what would hold it up, what is in; changes nothing
  python create/test/hudflood/server_flood.py go [modes]      default many8,many: 32 layout entities, 8 KB in each, and 60 KB in each (the other modes too; what each does: flood.js); one map build (1 minute), then
                                                          4 to 7 minutes a mode, 60 at the most. Hidden, no window, no focus. Puts everything back itself
  python create/test/hudflood/server_flood.py back            only after a go that was ended hard: stops our server, everything as before
  go options: --loose        the script and the layout as loose files on the server at once (go tries the packed file first and turns to this by itself)
              --game-map     also puts the packed map into the game's own game/csgo/maps for the time of the test (only if the client says it has no such map)
What go does: refuses beside any cs2.exe, a compiler, GPU_RESERVED.txt or somebody's slime_server.lock (never touched), and when server and game are not the same version; writes our own lock; builds the test addon
zz_hudflood (make_addon.py install); packs script, layout and styles into the map file as a Workshop file carries them, the mode written into the script; the same file goes to the server (game/csgo/maps) and to the
test addon; the server's gameinfo.gi is the plain one (gameinfo.gi.vanilla: the same without the metamod line) for that time, so no plugin runs, none is changed. Afterwards: gameinfo.gi, map, lock as before,
whatever else the server wrote is moved into the run folder, the test addon is taken off.
Every mode has a server and a client of its own, so a break costs only its own mode. A mode ends at the first size that breaks: overflow words in a console, the server gone, or the client thrown out.
Results: results_server.txt (and runs/server_<time>/, pictures in <mode>/client/shots): for each mode the last size that held and the first that did not, the server's last lines, how much of it the client's picture
showed, and what follows. What it is measured against: CS2 packs the whole entity into a buffer of 98,304 bytes (networksystem.dll, CFlattenedSerializer::Encode, read 27 Dec 2026), so "text" should break there."""
import hashlib, json, os, re, shutil, socket, subprocess, sys, time, types
sys.dont_write_bytecode = True; E = os.environ.get
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); H = E('SF_HOME', HERE + '/work'); S = E('SF_SERVER', 'C:/cs2server'); GAME = E('SF_GAME', 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive'); TEST = 'SF_TEST' in os.environ; os.makedirs(H, exist_ok=True)
K4 = E('SF_K4', 'D:/work/monsoon_pt9/ingame/k4'); ADDON = 'zz_hudflood'; CS = S + '/game/csgo'; LOCK = S + '/slime_server.lock'; MINE = 'hudflood: a HUD test (create/test/hudflood/server_flood.py back)'
STATE = H + '/server_state.json'; RES = H + '/results_server.txt'; PORT = 27245; MODES = ['text', 'burst', 'burstcls', 'on', 'off', 'reset', 'unset', 'join', 'ever', 'many', 'many8']; DEFAULT = ['many8', 'many']; AWAY = ('join', 'ever', 'many', 'many8'); BUFFER = 98304; T0 = time.time()
LIMIT = dict(server=float(E('SF_T_SERVER', 180)), join=float(E('SF_T_JOIN', 150)), flood=float(E('SF_T_FLOOD', 260)), still=float(E('SF_T_STILL', 45)), long=float(E('SF_T_LONG', 900)), away=float(E('SF_T_AWAY', 200)), all=float(E('SF_T_ALL', 3600)))
BAD = re.compile(r'overflow|Serializer::Encode|PackEntity|FATAL|m_vecClassNames|m_vecPanelIds|m_vecPlayerLayoutStates|maximum number of', re.I)
class Stop(Exception): pass
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
def say(*a):
    t = ' '.join(map(str, a)); print(time.strftime('%H:%M:%S'), t, flush=True); open(RES, 'a', encoding='utf-8').write(time.strftime('%Y-%m-%d %H:%M:%S ') + t + '\n')
def state(**v):
    s = {}
    if os.path.exists(STATE):
        with open(STATE) as f: s = json.load(f)
    if v:
        s.update(v)
        with open(STATE + '.tmp', 'w') as f: json.dump(s, f, indent=1)
        for i in range(20):      # (somebody reads it just now: Windows refuses the exchange for that moment)
            try: os.replace(STATE + '.tmp', STATE); break
            except PermissionError: time.sleep(.1)
        else: raise Stop('the state file could not be written')
    return s
def text(p):
    try: return open(p, encoding='utf-8', errors='replace').read()
    except OSError: return ''
def procs():
    """every cs2.exe: (pid, path, started)"""
    if TEST: return [tuple(x) for x in json.loads(E('SF_PROCS', '[]'))]
    import psutil; o = []
    for p in psutil.process_iter(['name']):
        if (p.info['name'] or '').lower() == 'cs2.exe':
            try: o.append((p.pid, (p.exe() or '').replace('\\', '/'), p.create_time()))
            except psutil.Error: o.append((p.pid, '?', 0))
    return o
def holds():
    s = state(); out = ['cs2.exe runs (%d, %s)' % p[:2] for p in procs()]
    if os.path.exists(E('SF_RESERVED', 'D:/work/GPU_RESERVED.txt')): out.append('D:/work/GPU_RESERVED.txt is there')
    if os.path.exists(LOCK): out.append('an earlier go was not put back: run back first' if text(LOCK) == MINE else 'the test server is taken: ' + text(LOCK)[:160].strip())
    elif s.get('step') not in (None, 'as before'): out.append('an earlier go was not put back: run back first')
    v = [dict(re.findall(r'(\w+Version)=([\d.]+)', text(p + '/game/csgo/steam.inf'))).get('PatchVersion') for p in (S, GAME)]
    if not v[0] or v[0] != v[1]: out.append('server and game are not the same version (%s, %s): the client could not join' % tuple(v))
    g, n = text(CS + '/gameinfo.gi').splitlines(), text(CS + '/gameinfo.gi.vanilla').splitlines()
    if not n or [l for l in g if 'csgo/addons/metamod' not in l] != n: out.append('gameinfo.gi.vanilla is not the server\'s gameinfo.gi without its metamod line')
    if os.path.exists(CS + '/maps/%s.vpk' % ADDON): out.append('there is a %s.vpk on the server already' % ADDON)
    return out
def listing():
    """every file of the server (crash dumps land in bin/win64): {path under game/: (size, time)}"""
    o = {}
    for r, ds, fs in os.walk(S + '/game'):
        for f in fs:
            p = os.path.join(r, f).replace('\\', '/')
            try: q = os.stat(p); o[p[len(S) + 6:]] = [q.st_size, int(q.st_mtime)]
            except OSError: pass
    return o
def spare(p):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.bind(('0.0.0.0', p)); return True
    except OSError: return False
    finally: s.close()
def pack(mode, dst):
    """the built map with the addon's other files in it, the mode in the script"""
    sys.path.insert(0, K4); import vpk_add; g = GAME + '/game/csgo_addons/%s/' % ADDON; x = {}
    for f in ('maps/scripts/flood.vjs_c', 'panorama/layout/custom_game/hudflood.vxml_c', 'panorama/styles/custom_game/hudflood.vcss_c', 'panorama/layout/custom_game/hudmany.vxml_c', 'panorama/styles/custom_game/hudmany.vcss_c'): x[f] = open(g + f, 'rb').read()
    a, b = b'"auto:none      "', ('"auto:%-10s"' % mode).encode(); j = x['maps/scripts/flood.vjs_c']
    if j.count(a) != 1 or len(a) != len(b): raise Stop('the compiled script has no place for the mode (%d): is flood.js the one with AUTO?' % j.count(a))
    x['maps/scripts/flood.vjs_c'] = j.replace(a, b); w = vpk_add.add(H + '/pack/built.vpk', x); open(dst, 'wb').write(w); return x


class Server:
    def __init__(s, run, mode): s.log = 'hudflood_%s.log' % mode; s.p = None; s.run = run; s.mode = mode
    def start(s):
        exe = json.loads(E('SF_SERVER_EXE')) if TEST else [S + '/game/bin/win64/cs2.exe']
        # (never +sv_lan 1 here: the setting takes hold when the map is up, CS2 starts its Steam server anew for it, closes the 'server' UDP socket and opens no other: nobody can join. 27 Dec 2026, 13:11.
        #  Without a Steam account token the server is for the local network only anyway)
        a = exe + ['-dedicated', '-console', '-insecure', '-port', str(PORT), '-maxplayers', '64', '-consolelog', s.log, '+sv_hibernate_when_empty', '0', '+game_type', '3', '+game_mode', '0', '+bot_quota', '0',
                   '+mp_autokick', '0', '+mp_backup_round_auto', '0', '+mp_warmup_pausetimer', '1', '+sv_steamauth_enforce', '0', '+map', ADDON]
        i = subprocess.STARTUPINFO(); i.dwFlags |= subprocess.STARTF_USESHOWWINDOW; i.wShowWindow = 0
        s.p = subprocess.Popen(a, cwd=S if TEST else S + '/game/bin/win64', startupinfo=i, stdin=subprocess.DEVNULL if TEST else None, creationflags=0x08000000 if TEST else 0x10)
        import psutil; state(pid=s.p.pid, started=psutil.Process(s.p.pid).create_time())
    def text(s): return text(CS + '/' + s.log)
    def dead(s): return s.p.poll() is not None
    def wait(s, rx, sec):
        t = time.time()
        while time.time() - t < sec:
            m = re.search(rx, s.text())
            if m: return m
            if s.dead(): return None
            time.sleep(.5)
        return None
    def stop(s):
        if s.p and s.p.poll() is None:
            s.p.kill()
            try: s.p.wait(20)
            except subprocess.TimeoutExpired: pass
        if os.path.exists(CS + '/' + s.log):
            t = '%s/%s_server.log' % (s.run, s.mode); time.sleep(.5); shutil.copyfile(CS + '/' + s.log, t); os.remove(CS + '/' + s.log)


def listens(t):
    """does the server take connections? The last word in its log about its UDP socket: the port, or None"""
    m = [x for x in re.finditer(r"Network socket 'server' opened on port (\d+)|Closing 'server' UDP listen socket", t)]; return int(m[-1][1]) if m and m[-1][1] else None
def how_far(server, client):
    """what became of a client that did not get in, in words, from both logs"""
    if not re.search(r'Remote Connect \(', client): return 'the client never took the connect command'
    m = re.findall(r"Client #\d+ \"([^\"]*)\" connected @ (\S+)", server); st = re.findall(r"Client \d+ '[^']*' signon state (\w+) -> (\w+)", server); d = re.findall(r'Disconnected from server: ([^\r\n]*)', client)
    lost = re.findall(r"[^\r\n]*(?:Missing map|missing map|map .{0,60}(?:not found|differs)|Failed loading resource \"maps/zz_hudflood\.|couldn't find map|can't find map)[^\r\n]*", client, re.I)
    if not m: return 'it called, the server %s' % ('never answered (it has no open port: %s)' % 'its log closes the socket' if listens(server) is None else 'never answered, though port %d is open' % listens(server)) + ('; ' + d[-1][:160] if d else '')
    return 'the server took it (%s), it got as far as %s' % (m[-1][1], st[-1][1] if st else '?') + ('; the map is missing on the client: ' + lost[-1].strip()[:160] + '. Try --game-map' if lost else '') + ('; ' + d[-1][:160] if d else '')
def client(run, tools):
    """a CS2 of our own beside our server: k4game.py does it (own settings folder, hidden desktop, closes only its own)"""
    if TEST: import sf_fake_client as F; return F.Client(run, tools)
    os.environ['K4_ADDON'] = os.environ['K4_MAP'] = ADDON; sys.path.insert(0, K4); import k4game as K
    K.OWNER = 'hudflood'; K.W, K.H = 1280, 720
    if not hasattr(K, '_sf'):
        K._sf = (K.cs2_running, K.slime_lock); a0, l0 = K._sf
        K.cs2_running = lambda: [p for p in a0() if p != state().get('pid')]; K.slime_lock = lambda: None if text(LOCK) == MINE else l0()
        ci = K.Client.check_isolated; K.Client.check_isolated = lambda self, wait=90: ci(self, 240)
    a = types.SimpleNamespace(exe=None, rt=False, dx11=True, port=29371, game_port=27175, allow_busy=True, out=run, tools=tools); os.makedirs(run, exist_ok=True); bl, no = K.preflight(a); bl = [b for b in bl if 'blender.exe' not in b and 'CPU load' not in b]
    if bl: raise Stop('the client may not start: ' + '; '.join(bl))
    c = K.Client(a, run)
    for d in c.logdirs:      # the log's name is the same in every run: an old one would be read as this one's (27 Dec 2026)
        f = os.path.join(d, 'tl_%s.log' % os.path.basename(run))
        if os.path.exists(f): os.replace(f, f[:-4] + time.strftime('_%Y%m%d_%H%M%S.log', time.localtime(os.path.getmtime(f))))
    return c
def lan():
    q = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: q.connect(('10.255.255.255', 9)); return q.getsockname()[0]
    except OSError: return '127.0.0.1'
    finally: q.close()


def place(mode, loose, game_map):
    x = pack(mode, H + '/pack/%s.vpk' % ADDON); f = H + '/pack/%s.vpk' % ADDON; put = state().get('put', [])
    for t in [CS + '/maps/%s.vpk' % ADDON, GAME + '/game/csgo_addons/%s/maps/%s.vpk' % (ADDON, ADDON)] + ([GAME + '/game/csgo/maps/%s.vpk' % ADDON] if game_map else []):
        if t not in put and '/csgo_addons/' not in t:
            if os.path.exists(t): raise Stop('there is a file of somebody else: ' + t)
            put.append(t); state(put=put)
        shutil.copyfile(f, t)
    if loose:
        for k, b in x.items():
            t = CS + '/' + k
            if t not in put:
                if os.path.exists(t): raise Stop('there is a file of somebody else: ' + t)
                put.append(t); state(put=put)
            os.makedirs(os.path.dirname(t), exist_ok=True); open(t, 'wb').write(b)
def one(mode, run, how):
    """(how it ended, last step line). how: what is known to work so far (loose, tools, address)"""
    d = '%s/%s' % (run, mode); os.makedirs(d)
    for loose in ([True] if how.get('loose') else [False, True]):
        place(mode, loose, how.get('game_map')); srv = Server(run, mode + ('_loose' if loose and not how.get('loose') else '')); srv.start()
        if srv.wait(r'\[flood\] build 2 ready', LIMIT['server']): how['loose'] = loose; break
        T = srv.text(); end = 'the server ended by itself' if srv.dead() else 'no word of the script in %.0f s' % LIMIT['server']; srv.stop(); say(mode, 'server, %s: %s; its last lines: %s' % ('loose files' if loose else 'packed file', end, ' | '.join(T.strip().splitlines()[-4:])[:500]))
    else: return ('the server does not run the test map', '')
    say(mode, 'server is up, script runs (%s)' % ('loose files' if how['loose'] else 'packed file'))
    t = time.time()
    while listens(srv.text()) is None and time.time() - t < (2 if TEST else 20): time.sleep(.5)
    if listens(srv.text()) is None: srv.stop(); say(mode, 'the server has no open port, no client could reach it: see "Closing \'server\' UDP listen socket" in its log'); return ('the server takes no connections', '')
    say(mode, 'it listens on port %d' % listens(srv.text()))
    try:
        for tools in ([how['tools']] if 'tools' in how else [True, False]):
            try:
                with client('%s/client%s' % (d, '' if tools else '_plain'), tools) as g:
                    joined = None
                    for adr in ([how['adr']] if 'adr' in how else ['127.0.0.1', lan()]):
                        g.cmd('connect %s:%d' % (adr, PORT), wait=1); joined = srv.wait(r'\[flood\] human in, slot (\d+)', LIMIT['join'] / (1 if 'adr' in how else 2))
                        if joined or srv.dead(): break
                    if not joined:
                        say(mode, 'the client did not join (%s client): %s' % ('tools' if tools else 'plain', how_far(srv.text(), '\n'.join(g.c.texts(0))))); continue
                    how.update(tools=tools, adr=adr); say(mode, 'client joined, slot %s, through %s' % (joined[1], adr)); g.cmd('jointeam 2 1', wait=.5)
                    return watch(mode, srv, g, adr)
            except Stop: raise
            except Exception as e:      # noqa: BLE001 (the client's end is a result too)
                T = srv.text(); t = tally(mode, T); say(mode, 'the client ended: %s; the server %s' % (str(e)[:300], 'is gone too' if srv.dead() else 'runs on'))
                if t['tried']:
                    how.update(tools=tools); C = ' '.join(text(os.path.join(r, f)) for r, _, fs in os.walk(d) for f in fs if f.endswith('.txt')); say(mode, 'the server\'s last lines:', last_words(T))
                    return ('broke' if BAD.search(unflood(T) + unflood(C)) or srv.dead() else 'the client went, no word why', T)
        return ('no client joined', '')
    finally: srv.stop()
unflood = lambda t: '\n'.join(x for x in t.splitlines() if '[flood]' not in x and 'hudflood_' not in x)
def last_words(t, n=6):
    """the last lines of a server's log that say something, words about an overflow first"""
    L = [x.strip()[:220] for x in t.splitlines() if x.strip()]; bad = [x for x in L if BAD.search(x) and '[flood]' not in x and 'CommandLine' not in x][:4]; return ' | '.join(bad + [x for x in L[-n:] if x not in bad])
def tally(mode, t):
    """from the script's lines: sizes tried, held (a step is held when the next one goes out), the last held and the first that was not, each with the script's own counts"""
    tried, held, last = [], [], None
    for x in t.splitlines():
        m = re.search(r'\[flood\] %s (?:step|size) (\d+): (?:to )?(\d+) (KB|letters|entries) goes out(.*)' % mode, x)
        if m:
            if m[3] != 'KB' and tried: held.append(tried[-1])
            tried.append((int(m[2]), m[3])); continue
        if re.search(r'\[flood\] %s (?:size \d+: \d+ KB )?held' % mode, x) and tried: held.append(tried[-1])
        m = re.search(r'(\d+) letters, (\d+) entries on, (\d+) entries ever \| count now (\d+) B, count ever (\d+) B', x)
        if m: last = tuple(map(int, m.groups()))
    return dict(tried=tried, held=held[-1] if held else None, first=tried[-1] if tried and (not held or held[-1] != tried[-1]) else None, counts=last)
def seen(jpg):
    """what the client's picture shows: (labels with text of 400, green squares of 512); layout of make_addon.py: head 4 %, 20 rows of 20 labels 4 % each, 8 rows of 64 squares 2 % each"""
    from PIL import Image; import numpy as np
    a = np.asarray(Image.open(jpg).convert('RGB')).astype(int); h, w = a.shape[:2]; cut = lambda x0, x1, y0, y1: a[round(y0 * h):round(y1 * h), round(x0 * w):round(x1 * w)]
    t = sum(int((cut(c / 20, (c + 1) / 20, .04 + r * .04, .08 + r * .04).min(2) > 130).sum() >= 12) for r in range(20) for c in range(20)); q = 0
    for r in range(8):
        for c in range(64): m = cut((c + .25) / 64, (c + .75) / 64, .845 + r * .02, .855 + r * .02).reshape(-1, 3).mean(0); q += int(m[1] > 140 and m[0] < 110 and m[2] < 110)
    return t, q
def cells(jpg):
    """many: how many of the 32 cells are green with letters on them"""
    from PIL import Image; import numpy as np
    a = np.asarray(Image.open(jpg).convert('RGB')).astype(int); h, w = a.shape[:2]; n = 0
    for i in range(32):
        c = a[round((i // 20 * .04 + .004) * h):round((i // 20 * .04 + .036) * h), round((i % 20 / 20 + .002) * w):round((i % 20 / 20 + .048) * w)]
        n += int(((c[:, :, 1] > 150) & (c[:, :, 0] < 110) & (c[:, :, 2] < 110)).mean() > .4 and (c.max(2) < 110).sum() >= 8)
    return n
def watch(mode, srv, g, adr):
    t0 = moved = time.time(); n = 0; c0 = g.c.cursor(); away = 0; rejoin = 0; flood, still = (LIMIT['long'], LIMIT['away']) if mode in AWAY else (LIMIT['flood'], LIMIT['still']); full = None
    def gone():
        say(mode, 'the server %s; its last lines: %s' % ('is gone' if srv.dead() else 'runs on', last_words(srv.text())))
        try: say(mode, "the client's last lines:", last_words('\n'.join(g.c.texts(c0))))
        except Exception as e: say(mode, 'the client says nothing more:', str(e)[:200])      # noqa: BLE001
    FULL = '-> SIGNONSTATE_FULL'; fulls = None; called = 0
    while time.time() - t0 < flood:
        dead = srv.dead(); T = srv.text(); L = T.splitlines(); L = L[:len(L) if T.endswith('\n') or dead else -1]      # (dead first: then its log is complete)
        if fulls is not None and T.count(FULL) > fulls: say(mode, '  the client was all the way in %.0f s after it called' % (time.time() - called)); fulls = None
        for x in L[n:]:
            n += 1
            if '[flood]' in x:
                moved = time.time(); m = re.search(r'shown: (\d+) texts, (\d+) squares', x)
                if m:
                    z = tally(mode, '\n'.join(L[:n])); q = z['tried'][-1] if z['tried'] else (0, ''); p = g.shot('%s_%d%s' % (mode, q[0], '_back' if rejoin and z['held'] == q else '')); s_ = None
                    if p and os.path.isfile(p): s_ = seen(p)
                    W.setdefault(mode, []).append((q[0], int(m[1]), int(m[2]), s_)); say(mode, '  %d %s: the client shows %s (wanted: %s texts, %s squares)' % (*q, '%d texts, %d squares' % s_ if s_ else 'no picture', m[1], m[2]))
                elif 'cells' in x:
                    z = tally(mode, '\n'.join(L[:n])); q = z['tried'][-1]; w = int(re.search(r'shown: (\d+)', x)[1]); p = g.shot('%s_%d%s' % (mode, q[0], '_back' if z['held'] == q else '')); c = cells(p) if p and os.path.isfile(p) else None
                    W.setdefault(mode, []).append((q[0], w, 0, None if c is None else (c, 0))); say(mode, '  %d KB in %d entities%s: the client shows %s of them' % (q[0], w, ', after the join' if z['held'] == q else '', 'no picture' if c is None else c))
                elif 'gone again' in x: gone(); return ('broke', srv.text())
                elif 'REJOIN' in x:
                    k = srv.text().count('Sending full update to client'); g.cmd('cl_fullupdate', wait=3)
                    if full is None: full = srv.text().count('Sending full update to client') > k; say(mode, '  cl_fullupdate %s' % ('works: the server sends everything anew' if full else 'does nothing here, leaving and coming back does it'))
                    away = time.time(); rejoin += 1; g.cmd('disconnect', wait=0 if TEST else 3); fulls = srv.text().count(FULL); called = time.time(); g.cmd('connect %s:%d' % (adr, PORT), wait=0 if TEST else 1)
                elif 'back in, slot' in x: say(mode, '  back after %.0f s' % (time.time() - away)); away = 0; g.cmd('jointeam 2 1', wait=.2)
                elif 'did not come back' in x: say(mode, how_far(srv.text(), '\n'.join(g.c.texts(c0)))); gone(); return ('the client could not come back', srv.text())
            elif BAD.search(x) and 'CommandLine' not in x: say(mode, 'server says:', x.strip()[:300]); time.sleep(0 if TEST else 4); gone(); return ('broke', srv.text())
            elif 'Dropped client' in x and not away: time.sleep(0 if TEST else 2); say(mode, 'the client was thrown out: ' + x.strip()[:200]); gone(); return ('broke', srv.text())
        if any('MAX reached' in x for x in L): return ('max', T)
        if dead: gone(); return ('broke' if tally(mode, T)['tried'] else 'the server ended before the flood', T)
        b = [x for x in g.c.texts(c0) if BAD.search(x) and '[flood]' not in x]
        if b: say(mode, 'client says:', b[0].strip()[:300]); gone(); return ('broke', srv.text())
        if away and rejoin and time.time() - away > 45 and full != 'again': full = 'again'; g.cmd('connect %s:%d' % (adr, PORT), wait=1)
        if time.time() - moved > still: return ('stopped moving' if tally(mode, T)['tried'] else 'the flood never started', T)
        g.alive(); time.sleep(.1 if TEST else .5)
    return ('time is up', srv.text())
W = {}      # mode -> [(size, texts wanted, squares wanted, (texts, squares) the picture shows)]


def judge(R):
    """R: mode -> (how it ended, the server's log). What it means, in lines"""
    Z = {m: tally(m, t) for m, (h, t) in R.items()}
    for m, z in Z.items():
        if R[m][0] == 'broke' and z['held'] and not z['first']: z['first'] = z['held']      # (it held, and broke when it was emptied)
    L = []; nm = lambda q: 'nothing' if not q else '%d %s' % q; ran = [m for m in R if Z[m]['tried']]
    if not ran: return ['NOTHING LEARNT: the flood itself never ran (%s)' % '; '.join('%s: %s' % (m, h[0]) for m, h in R.items())]
    broke = lambda m: m in ran and R[m][0] == 'broke'; atall = lambda m: m in ran and R[m][0] == 'max'
    for m in R: L.append('%-8s last that held: %-14s first that broke: %-14s (%s)' % (m, nm(Z[m]['held']), nm(Z[m]['first']) if broke(m) or 'client' in R[m][0] else 'none', R[m][0]))
    good = lambda m: [w for w in W.get(m, []) if w[3] and w[3][0] >= .8 * w[1] and w[3][1] >= .8 * w[2]]
    for m in [m for m in ran if W.get(m)]:
        w = W[m]; g = good(m); L.append('%-8s the client\'s picture showed it at %d of %d sizes%s' % (m, len(g), len(w), ', the largest %s' % g[-1][0] if g else ': "no break" says little here, look at the pictures'))
    size = None
    if broke('text'):
        a, b = (Z['text']['held'] or (0,))[0], Z['text']['first'][0]; size = b; L.append('text: the entity breaks between %d and %d letters. %s' % (a, b, 'That is the buffer of 98,304 bytes read in networksystem.dll' if a - 2000 <= BUFFER - 1000 <= b + 4000 else 'That is NOT the 98,304 bytes read in networksystem.dll: a smaller limit counts'))
    elif atall('text'): L.append('text: no break at %s, past the buffer of 98,304 bytes: letters are not packed there, or not in full' % nm(Z['text']['held']))
    full = size + 1000 if size else BUFFER      # what fits, measured if possible
    if 'burst' in ran: L.append('burst: ' + ('breaks at %d KB in one tick%s' % (Z['burst']['first'][0], '' if size is None else ', %s' % ('no sooner than in small steps: how much changes in one tick does not matter' if Z['burst']['first'][0] * 1000 >= size - 8000 else 'SOONER than in small steps (%d): what changes in one tick matters' % size)) if broke('burst') else 'no break (%s)' % R['burst'][0]))
    if broke('on'): n = Z['on']['first'][0]; L.append('on: breaks at %d entries that are on: about %.1f bytes each' % (n, (full - 4052) / n))
    elif 'on' in ran: L.append('on: no break at %s (%s): under %.1f bytes each' % (nm(Z['on']['held']), R['on'][0], (full - 4052) / max(1, (Z['on']['held'] or (1,))[0])))
    if broke('burstcls'): L.append('burstcls: breaks at %d entries in one tick' % (Z['burstcls']['first'][0] * 250))
    elif 'burstcls' in ran: L.append('burstcls: no break at %d entries in one tick (%s)' % ((Z['burstcls']['held'] or (0,))[0] * 250, R['burstcls'][0]))
    for m in ('off', 'reset', 'unset'):
        if broke(m): n = Z[m]['first'][0]; L.append('%s: breaks at %d entries although all are off again: about %.1f bytes each. AN ENTRY COUNTS FOR EVER ("ever")' % (m, n, (full - 4052) / n))
        elif atall(m): L.append('%s: no break at %s that are off again: %s' % (m, nm(Z[m]['held']), 'only what is ON counts ("now")' if broke('on') else 'nothing to compare with, "on" did not break either'))
        elif m in ran: L.append('%s: not decided (%s)' % (m, R[m][0]))
    for m, w in (('join', 'text that is there when somebody joins'), ('ever', 'entries that were, when somebody joins')):
        if broke(m): L.append('%s: breaks at %d KB of %s%s' % (m, Z[m]['first'][0], w, '' if m == 'ever' or size is None else ', %s' % ('the same as without a join' if Z[m]['first'][0] * 1000 >= size - 20000 else 'SOONER than without a join (%d): the full state matters' % size)))
        elif m in ran: L.append('%s: no break at %s of %s (%s)' % (m, nm(Z[m]['held']), w, R[m][0]))
    for m, w in (('many8', 'our real case'), ('many', 'far more than our maps have')):
        if m not in ran: continue
        q = Z[m]['held'] or (0,); f = (Z[m]['first'] or (0,))[0]
        if atall(m): L.append('%s: 32 entities, %d KB in all (%s), held, joins too: 98,304 bytes is the limit of ONE entity, not of all together' % (m, q[0], w))
        elif R[m][0] in ('broke', 'the client could not come back', 'the client went, no word why'): L.append('%s: %d KB in all held, %d KB did not (%s): THERE IS A LIMIT FOR ALL TOGETHER, or for one join' % (m, q[0], f, R[m][0]))
        else: L.append('%s: not decided (%s), %d KB held' % (m, R[m][0], q[0]))
    return L


def put_back(run=None):
    """everything as before; every step can be done twice"""
    s = state()
    if s.get('step') in (None, 'as before'): return ['nothing to put back']
    out = []
    if s.get('pid') and not TEST:
        import psutil
        try:
            p = psutil.Process(s['pid'])
            if abs(p.create_time() - s['started']) < 2 and 'cs2server' in (os.path.realpath(p.exe()) + p.exe()).lower(): p.kill(); p.wait(20); out.append('our server stopped')
        except psutil.Error: pass
    b = H + '/server_gameinfo.gi.before'
    if s.get('gameinfo'):
        if not os.path.exists(b) or sha(b) != s['gameinfo']: out.append('FAULT: the copy of gameinfo.gi is not the one that was taken: put it back by hand')
        elif sha(CS + '/gameinfo.gi') != s['gameinfo']: shutil.copy2(b, CS + '/gameinfo.gi'); out.append('gameinfo.gi as before' if sha(CS + '/gameinfo.gi') == s['gameinfo'] else 'FAULT: gameinfo.gi')
    for p in s.get('put', []):
        if os.path.exists(p): os.remove(p)
    if s.get('put'): out.append('%d files of the test taken off' % len(s['put']))
    if s.get('listing'):                                                     # what the server itself wrote
        was = json.load(open(s['listing'])); old, had = was['files'], set(was['dirs']); new = listing(); left = H + '/runs/leftovers_%s' % time.strftime('%Y%m%d_%H%M%S') if not run else run + '/server_leftovers'
        extra = [k for k in new if k not in old]; other = [k for k in new if k in old and new[k] != old[k] and k not in ('csgo/gameinfo.gi', 'bin/win64/steam_appid.txt')]; gone = [k for k in old if k not in new]
        for k in extra: os.makedirs(os.path.dirname(left + '/' + k), exist_ok=True); shutil.move(S + '/game/' + k, left + '/' + k)
        d = sorted({os.path.dirname(k) for k in extra + [p[len(S) + 6:] for p in s.get('put', []) if p.startswith(CS + '/')]}, key=len, reverse=True)
        for k in d:
            while k and k not in had and os.path.isdir(S + '/game/' + k) and not os.listdir(S + '/game/' + k): os.rmdir(S + '/game/' + k); k = os.path.dirname(k)
        out.append('%d other files the server wrote moved to %s%s' % (len(extra), left, '' if not other + gone else '; CHANGED or gone on the server: ' + ', '.join((other + gone)[:6])))
    if s.get('addon'):
        if TEST: rc = 0
        else: r = subprocess.run([sys.executable, HERE + '/make_addon.py', 'remove'], capture_output=True, text=True); rc = r.returncode
        out.append('the test addon is off' if rc == 0 else 'FAULT: the test addon is still there: ' + (r.stdout + r.stderr)[-200:])
    if os.path.exists(LOCK) and text(LOCK) == MINE: os.remove(LOCK); out.append('our lock is off')
    if not any(x.startswith('FAULT') for x in out): state(step='as before', pid=None, put=[], gameinfo=None, listing=None, addon=None)
    return out
def go(modes, loose, game_map):
    h = holds()
    if not h and not all(map(spare, (PORT, PORT + 5))): h = ['UDP port %d is in use' % PORT]
    if h: print('NOT NOW: ' + '; '.join(h)); return 3
    run = '%s/runs/server_%s' % (H, time.strftime('%Y%m%d_%H%M%S')); run += '' if not os.path.exists(run) else '_%d' % os.getpid(); os.makedirs(run); os.makedirs(H + '/pack', exist_ok=True); rc = 1
    try:
        with open(LOCK, 'x', encoding='utf-8') as f: f.write(MINE)
    except FileExistsError: print('NOT NOW: somebody took the test server just now'); return 3
    if os.path.exists(STATE): os.remove(STATE)
    try:
        state(step='go', at=time.strftime('%Y-%m-%d %H:%M'), run=run, put=[]); say('==== floods against a dedicated server:', ','.join(modes))
        json.dump(dict(files=listing(), dirs=[os.path.join(r, d).replace('\\', '/')[len(S) + 6:] for r, ds, _ in os.walk(S + '/game') for d in ds]), open(run + '/listing.json', 'w')); state(listing=run + '/listing.json')
        state(addon=True)
        if not TEST:
            r = subprocess.run([sys.executable, HERE + '/make_addon.py', 'install'], capture_output=True, text=True); open(run + '/make_addon.txt', 'w', encoding='utf-8').write(r.stdout + r.stderr)
            if r.returncode: raise Stop('the test addon did not build: ' + (r.stdout + r.stderr)[-300:])
        shutil.copyfile(GAME + '/game/csgo_addons/%s/maps/%s.vpk' % (ADDON, ADDON), H + '/pack/built.vpk')
        g = CS + '/gameinfo.gi'; shutil.copy2(g, H + '/server_gameinfo.gi.before'); state(gameinfo=sha(g)); shutil.copyfile(CS + '/gameinfo.gi.vanilla', g); say('built; the server runs without plugins for the test')
        R, how = {}, dict(game_map=game_map)
        if loose: how['loose'] = True
        for m in modes:
            if time.time() - T0 > LIMIT['all']: say('the time for the whole test is up; not run:', m); continue
            R[m] = one(m, run, how); z = tally(m, R[m][1]); say('%-8s %s; held %s, %s' % (m, R[m][0], '%d %s' % z['held'] if z['held'] else 'nothing', 'not held %d %s' % z['first'] if z['first'] else 'all sizes'))
            if m == modes[0] and not z['tried']: break      # (nobody in, no server: the next mode would end the same way)
            time.sleep(0 if TEST else 5)
        for x in judge(R): say('=>', x)
        rc = 0
    except (Stop, KeyboardInterrupt, OSError, AssertionError, ImportError) as e: say('STOPPED:', type(e).__name__, e)
    finally:
        for x in put_back(run): say('back:', x)
    print('\nresults: %s, run folder: %s' % (RES, run)); return rc
if __name__ == '__main__':
    A = [a for a in sys.argv[1:] if not a.startswith('--')]; O = [a for a in sys.argv[1:] if a.startswith('--')]
    if not A or A[0] not in ('status', 'go', 'back') or any(o not in ('--loose', '--game-map') for o in O): print(__doc__); sys.exit(2)
    if A[0] == 'status':
        h = holds(); s = state(); print('go could run now' if not h else 'go would refuse now: ' + '; '.join(h)); print('last:', s.get('step'), s.get('at')); sys.exit(0)
    if A[0] == 'back':
        if state().get('step') == 'go' and [p for p in procs() if p[0] != state().get('pid')]: print('NOT NOW: another cs2.exe runs'); sys.exit(3)
        print('\n'.join(put_back())); sys.exit(0)
    M = A[1].split(',') if len(A) > 1 else DEFAULT
    if [m for m in M if m not in MODES]: print('modes:', ','.join(MODES)); sys.exit(2)
    if not TEST and 'LAB_DESK' not in os.environ:      # onto a hidden desktop of its own, windows and all
        sys.exit(subprocess.run([sys.executable, K4 + '/desk.py', '--name', 'hudflood', '--', sys.executable, os.path.abspath(__file__), *sys.argv[1:]]).returncode)
    sys.exit(go(M, '--loose' in O, '--game-map' in O))
