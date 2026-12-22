"""lab_run.py: one whole lab session in a CS2 of our own, off screen and never in front (k4game.py), then the verdict.

  python tools/lab_run.py ["!auto quick"] [--timeout 900] [--also "!e6" ...] [--free-gb 4]

Off screen, not minimised: a minimised CS2 sleeps 100 ms a frame. Stops CS2 when free commit falls under --free-gb. AI-generated (Claude)."""
import argparse, os, re, sys, time, types
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import psutil, ctypes
import k4game as K


class MS(ctypes.Structure):
    _fields_ = [('n', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in 'tp ap tc ac tv av x'.split()]


def commit_gb():
    m = MS(); m.n = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.ac / 2 ** 30


def server(a, b, run, out):
    """No client at all: the private LAN server of k4game.py (sv_lan 1, -insecure, no plugins). `say` in its console starts the lab."""
    with K.Game(a, run, server=True) as g, open(out, 'w', encoding='utf-8', newline='\n') as f:
        g.cmd('sv_password lab%d' % os.getpid(), 'sv_cheats 1', wait=0.5); t0 = time.time(); up = False; tried = False
        while time.time() - t0 < 150 and not up:
            g.alive(); time.sleep(2); txt = '\n'.join(g.c.texts(0)); up = '[tl' in txt
            if not up and not tried and time.time() - t0 > 40: tried = True; print('no lab line yet: map_workshop', flush=True); g.c.send('map_workshop %s %s' % (K.ADDON, K.MAP))
        print('lab script running' if up else 'THE LAB DID NOT START', '%.0f s' % (time.time() - t0), flush=True)
        cur = 0 if up else max(0, len(g.c.texts(0)) - 60)
        if not up: print('\n'.join(l.text[:200] for l in g.c.since(cur))); return 4
        g.cmd('sv_cheats 1', wait=0.5); print('sv_cheats =', g.cvar('sv_cheats')); rc = 0
        for what in [b.say] + b.also:                                    # "#cmd" = a console command, anything else is said
            if what.startswith('#'):
                g.cmd(what[1:], wait=8.0); n = g.bot_count(); print('>', what, 'bots now', n, flush=True); want = re.search(r'bot_quota (\d+)$', what); want = int(want[1]) if want else 0
                if n < want:                                             # 23 Dec: 60 asked, 48 came with 32 + 32 spawn points. Ask one by one and show the answer
                    out_ = [str(x) for _ in range(want - n) for x in g.cmd('bot_add', wait=0.3)]; time.sleep(4); print('bot_add said:', sorted({o[:160] for o in out_ if 'ong frame' not in o})[:6], 'bots now', g.bot_count(), flush=True)
                cur = len(g.c.texts(0)); continue
            t1 = time.time()
            while time.time() - t1 < 60 and psutil.cpu_percent(1.0) > 60: pass
            g.c.send('say ' + what); print('>', what, flush=True); t1 = time.time(); end = t1 + b.timeout; hit = False; low = 0; beat = t1
            while time.time() < end and not hit:
                time.sleep(0.25); g.alive(); new = g.c.since(cur); cur += len(new)
                for l in new:
                    f.write(l.text + '\n')
                    if '[tl' in l.text: print(l.text[:400], flush=True)
                    if re.search(b.until, l.text): hit = True
                f.flush()
                if b.stop_at and time.strftime('%H:%M') >= b.stop_at: print('STOP: the slot ends'); return 6
                if time.time() - beat > 5:
                    beat = time.time(); low = low + 1 if low_mem(b) else 0
                    if low >= 3: print('STOP: memory low, free commit %.1f GB' % commit_gb()); return 5
            r = g.load.between(t1, time.time()); note = 'RUNNER cpu during %s: cs2 %s %%, everything else %s %% on average, %s %% at most (%s)' % (what, r.get('cs2_cpu'), r.get('other_cpu'), r.get('other_max'), r.get('top')); print(note, flush=True); f.write(note + '\n')
            if not hit: print('no end line for %s in %g s' % (what, b.timeout)); rc = 2
        return rc


def low_mem(b):
    m = MS(); m.n = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.ap / 2 ** 30 < b.min_ram or m.ac / 2 ** 30 < b.free_gb


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('say', nargs='?', default='!auto quick'); ap.add_argument('--timeout', type=float, default=900)
    ap.add_argument('--also', nargs='*', default=[]); ap.add_argument('--free-gb', type=float, default=4.0); ap.add_argument('--until', default=r'LABRESULT \{')
    ap.add_argument('--port', type=int, default=29311); ap.add_argument('--server', action='store_true', help='a private dedicated server of our own instead of a client: the only place script cost counts'); ap.add_argument('--vulkan', action='store_true', help='default is DX11. Vulkan builds its shaders anew at every start (7 min) and may not save them: read-only path in this launch'); ap.add_argument('--min-ram', type=float, default=1.5); ap.add_argument('--load-wait', type=float, default=900, help='a first load in tools mode compiles for minutes'); ap.add_argument('--stop-at', default='', help='HH:MM: end by then whatever is running'); ap.add_argument('--rt', action='store_true', help='with -gpuraytracing: that made CS2 use Vulkan even with -dx11, and load for 7 min'); ap.add_argument('--onscreen', action='store_true', help='normal desktop; only in hours skink52 has allowed'); ap.add_argument('--launch', action='store_true', help='without it nothing starts'); b = ap.parse_args()
    if b.onscreen: os.environ['LAB_DESK'] = 'onscreen'                          # skink52 allowed it: no focus fight, nothing is minimised
    if not os.environ.get('LAB_DESK'): print('BLOCKED: start it through tools/desk.py, so that CS2 cannot take the focus'); return 3
    if not b.launch: print('BLOCKED: no --launch given; CS2 starts only with a yes from skink52 and a turn from the monsoon session'); return 3
    run = os.path.join(ROOT, 'out', 'runs', time.strftime('%Y%m%d_%H%M%S')); os.makedirs(run)
    a = types.SimpleNamespace(exe=None, rt=b.rt, dx11=not b.vulkan, port=b.port, game_port=27115, allow_busy=True, out=run)
    bl, no = K.preflight(a)
    no += [x for x in bl if x.startswith('a compile or render')]; bl = [x for x in bl if not x.startswith('a compile or render')]   # matters for frame times, not here
    print('\n'.join('  ' + x for x in no)); print('\n'.join('BLOCKED ' + x for x in bl))
    if bl: return 3
    out = os.path.join(run, 'lab_console.log'); rc = 0
    if b.server: return server(a, b, run, out)
    with K.Client(a, run) as g, open(out, 'w', encoding='utf-8', newline='\n') as f:
        awake = None
        for _ in range(30):                                              # tools mode loads and draws only while a VConsole client says "in front"
            try: awake = K.vconsole.Console(port=K.vconsole.PORT, awake=True).connect(); break
            except K.vconsole.ConsoleError: time.sleep(1)
        print('VConsole awake client:', 'connected' if awake else 'NOT connected', flush=True)
        cur = g.c.cursor(); g.c.send('map_workshop %s %s' % (K.ADDON, K.MAP)); t0 = time.time()
        while True:
            g.alive(); time.sleep(3)
            if awake: awake.wake(True)
            if g.guard.log: print('STOP: our window took the focus'); return 7
            txt = '\n'.join(g.c.texts(cur))
            if re.search(r'NO_MAP|Failed to mount world vpk|SIGNONSTATE_SPAWN -> SIGNONSTATE_FULL|\[tl\]', txt): print('load:', re.findall(r'NO_MAP|Failed to mount world vpk|SIGNONSTATE_\w+ -> SIGNONSTATE_\w+|\[tl\].*', txt)[-1][:200], '%.0f s' % (time.time() - t0), flush=True); break
            if time.time() - t0 > b.load_wait or (b.stop_at and time.strftime('%H:%M') >= b.stop_at): print('LOAD TIMEOUT', re.findall(r'SIGNONSTATE_\w+ -> SIGNONSTATE_\w+', txt)[-1:], flush=True); return 4
        time.sleep(4)
        print('throttle:', g.throttle()); g.cmd('sv_cheats 1', wait=1.0); print('sv_cheats =', g.cvar('sv_cheats'))
        g.cmd('fps_max 120', wait=0.2)                                   # an uncapped window off screen would eat the CPU the script is measured on
        for what, until in [(x, b.until) for x in [b.say] + b.also]:
            t1 = time.time()
            if 'e6' in what:
                while time.time() - t1 < 60 and psutil.cpu_percent(1.0) > 60: pass
                note = 'RUNNER cpu before %s: %.0f %% (waited %.0f s)' % (what, psutil.cpu_percent(3.0), time.time() - t1); print(note, flush=True); f.write(note + '\n')
            cur = g.c.cursor(); g.c.send('say ' + what); print('>', what, flush=True); end = time.time() + b.timeout; hit = False; low = 0; beat = time.time()
            while time.time() < end and not hit:
                time.sleep(0.25); g.alive(); new = g.c.since(cur); cur += len(new)
                for l in new:
                    f.write(l.text + '\n')
                    if '[tl' in l.text: print(l.text[:400], flush=True)
                    if re.search(until, l.text): hit = True
                f.flush()
                if b.stop_at and time.strftime('%H:%M') >= b.stop_at: print('STOP: the slot ends'); return 6
                if g.guard.log: print('STOP: our window took the focus'); return 7
                if time.time() - beat > 5:
                    beat = time.time(); low = low + 1 if low_mem(b) else 0
                    if low >= 3: print('STOP: memory low, free commit %.1f GB' % commit_gb()); return 5
            r = g.load.between(t1, time.time()); note = 'RUNNER cpu during %s: cs2 %s %%, everything else %s %% on average, %s %% at most' % (what, r.get('cs2_cpu'), r.get('other_cpu'), r.get('other_max')); print(note, flush=True); f.write(note + '\n')
            if not hit: print('no end line for %s in %g s' % (what, b.timeout)); rc = 2
    print('log:', out); return rc


if __name__ == '__main__': sys.exit(main())
