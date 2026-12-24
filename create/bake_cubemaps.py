"""Bakes a map's cubemaps (what water, wet stone and metal reflect) into the compiled map: the last build step, after resourcecompiler. Windows, CS2 installed.

usage: python create/bake_cubemaps.py --addon A [--map M]              dry run: says what is in the way and what it would do; starts and changes nothing
       python create/bake_cubemaps.py --addon A [--map M] --go         does it: starts CS2's Workshop Tools minimised with the addon and closes it again
       python create/bake_cubemaps.py --addon A [--map M] --check      only reads the compiled map: are cubemaps in it? exit 1 = no
       python create/bake_cubemaps.py --addon A [--map M] --restore    puts back the .vpk as it was before the last bake
       python create/bake_cubemaps.py --selftest                       a made-up .vpk and a stand-in for the game; no CS2
options: --map (default: the addon's name)   --cs2 DIR (default $CS2_ROOT or the usual Steam folder)   --timeout 3600
         --lock FILE   a file whose existence means "hands off" (a test server's lock); repeat it. Also $CS2_BAKE_LOCKS, separated by ;
Exit codes: 0 done / nothing in the way / cubemaps present, 1 failed or none, 2 something is in the way of --go, or a usage error.

Why: resourcecompiler places the probe volumes and fills their light probes, but it does not render their cubemaps (gameinfo.gi switches that path off
itself), so a command-line build has no maps/<map>/cubemaps/env_cubemap_array.vtex_c where Valve's maps have one, and shiny surfaces reflect a
default. The game renders them: console command `buildcubemaps`, tools mode, map loaded. It repacks the .vpk itself and loads the map again.
What --go does: copies the .vpk aside (game/csgo_addons/<addon>/_before_cubemaps/, outside maps/: don't upload it), starts the tools minimised, loads the map with
`map_workshop`, switches particles off (they would be baked in), sends `buildcubemaps`, waits for its end messages, closes the game, looks into the
.vpk, and puts the old one back when anything went wrong. It refuses while CS2 or a compiler runs. It never ends a CS2 that somebody else started.
Every new map compile writes a new .vpk without cubemaps: bake again each time.

How far checked: Unit tested with a stand-in for the game (--selftest); the dry run and --check on a real install. --go has NOT been run by this tool. The
same command typed by hand was In-game verified on one map (docs/reference/cs2-gotchas.md "Vis and compile": 15 volumes in 8 seconds, one file added).
Uses autoport/cs2live.py. AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE)."""
import argparse, os, re, shutil, struct, subprocess, sys, tempfile, time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the messages of the bake, as client.dll holds them
OK = re.compile(r'Finished building cubemaps|Force-reloading resident cubemaps|Re-loading map')
BAD = re.compile(r'Must be in tools mode|Must enable .* in gameinfo|No map loaded|No TEMP directory|Could not deduce full path|Cannot build cubemaps for cubemap'
                 r'|Failed to (compile cubemaps|pack \S+|read \S+vpk|write \S+(vpk|exr))|because it is still loaded|game shutdown before cubemaps|Could not find a \.vmap_c')
SETUP = ['sv_cheats 1', 'r_always_render_all_windows 1', 'engine_no_focus_sleep 0', 'mat_fullbright 0', 'r_drawskybox 1', 'r_draw3dskybox 1', 'r_drawparticles 0', 'fog_enable 1']
BUSY = ('cs2.exe', 'resourcecompiler.exe', 'vrad3.exe')


def outcome(line):
    """what a console line says about the bake: 'ok', 'bad' or None"""
    return 'bad' if BAD.search(line) else 'ok' if OK.search(line) else None


def paths(a):
    """(the compiled map, its copy from before the bake)"""
    root = os.path.join(a.cs2, 'game', 'csgo_addons', a.addon); return os.path.join(root, 'maps', a.map + '.vpk'), os.path.join(root, '_before_cubemaps', a.map + '.vpk')


def cubemaps(vpk):
    """[(file, bytes)] of the cubemaps in a compiled map; reads the .vpk's directory only (a map can be over a gigabyte)"""
    with open(vpk, 'rb') as fh:
        sig, ver, tree = struct.unpack('<III', fh.read(12))
        if sig != 0x55aa1234: raise ValueError('%s is no .vpk' % vpk)
        if ver != 1: fh.read(16)
        d = fh.read(tree)
    p = 0; out = []
    def text():
        nonlocal p
        e = d.index(b'\0', p); v = d[p:e].decode('utf-8', 'replace'); p = e + 1; return v
    while True:
        ext = text()
        if not ext: return out
        while True:
            folder = text()
            if not folder: break
            while True:
                name = text()
                if not name: break
                _, pre, _, _, size, _ = struct.unpack_from('<IHHIIH', d, p); p += 18 + pre
                if folder.endswith('/cubemaps'): out.append(('%s/%s.%s' % (folder, name, ext), size + pre))


def running():
    r = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace').stdout
    return {l.split('","')[0].strip('"').lower() for l in r.splitlines() if l}


def problems(a, names=None):
    """what stands in the way of a bake now"""
    v, _ = paths(a); out = []; names = running() if names is None else names
    if not os.path.exists(v): out.append('no compiled map: %s' % v)
    out += ['%s is running' % n for n in BUSY if n in names]
    out += ['locked: %s' % q for q in a.lock if q and os.path.exists(q)]
    tmp = os.environ.get('TEMP')
    if not tmp: out.append('TEMP is not set (the bake writes there)')
    if os.path.exists(v):
        need = 4 * os.path.getsize(v) + 2 ** 30
        for d in {os.path.splitdrive(os.path.abspath(q))[0] + os.sep for q in (v, tmp or v)}:
            if shutil.disk_usage(d).free < need: out.append('%s has under %.1f GB free' % (d, need / 2 ** 30))
    return out


def report(v):
    c = cubemaps(v); print('%s: %s' % (os.path.basename(v), ', '.join('%s %.1f MB' % (f, n / 1e6) for f, n in c) if c else 'NO cubemaps in it')); return bool(c)


def bake(a, game=None, settle=20.0):
    """game: a stand-in for autoport/cs2live.py (the self test)"""
    if game is None:
        sys.path.append(os.path.join(REPO, 'autoport')); import cs2live as game
    v, b = paths(a); t0 = time.time(); before = os.path.getsize(v); was = os.stat(v).st_mtime_ns; done = None; pid = None
    os.makedirs(os.path.dirname(b), exist_ok=True); shutil.copy2(v, b); print('copy of the map: %s' % b, flush=True)
    try:
        with game.exclusive('bake_cubemaps'):
            s = game.launch(a.addon, wait=240); pid = s['pid']; print('CS2 tools: %s, pid %s' % (s['state'], pid), flush=True)
            try:
                g = game.connect(addon=a.addon); r = g.load_map(a.map, a.addon, timeout=600)
                if not r['ok']: raise RuntimeError('the map did not load: %s' % r['reason'])
                g.command(SETUP, wait=1.0); time.sleep(settle)                      # textures stream in before the first face is rendered
                seen = g.c.cursor(); g.c.send('buildcubemaps'); end = time.time() + a.timeout; beat = time.time()
                while time.time() < end and done is None:
                    time.sleep(min(1.0, settle)); lines = g.c.texts(seen); seen += len(lines)
                    for l in lines:
                        if re.search(r'ubemap|to vpk|ipping', l): print('  %5.0f s  %s' % (time.time() - t0, l.strip()[:200]), flush=True)
                        o = outcome(l)
                        if o == 'bad': done = 'FAILED: ' + l.strip(); break
                        if o == 'ok': done = 'ok'
                    if time.time() - beat > 60: beat = time.time(); print('  %5.0f s  ...' % (beat - t0), flush=True)
                time.sleep(min(10.0, settle))                                      # the map loads itself again
            finally: print(game.stop(pid), flush=True)
    except Exception as e: done = 'FAILED: %s' % e
    good = done == 'ok' and report(v) and os.stat(v).st_mtime_ns != was      # written anew: a second bake of one build leaves the size as it was
    print('%s after %.1f min, map %.0f -> %.0f MB' % ('BAKED' if good else done if done and done != 'ok' else 'TIMED OUT' if done is None else 'FAILED: the game said it was done, but wrote no cubemaps into the .vpk',
                                                      (time.time() - t0) / 60, before / 1e6, os.path.getsize(v) / 1e6))
    if not good: shutil.copy2(b, v); print('the map is as it was before (copied back)')
    return 0 if good else 1


# ---------------------------------------------------------------- self test
def _vpk(path, files):
    """a small one-file .vpk (version 1)"""
    tree = b''; data = b''
    for f, d in files.items():
        folder, name = f.rsplit('/', 1); stem, ext = name.split('.')
        tree += ext.encode() + b'\0' + folder.encode() + b'\0' + stem.encode() + b'\0' + struct.pack('<IHHIIH', 0, 0, 0x7fff, len(data), len(d), 0xffff) + b'\0\0'; data += d
    tree += b'\0'
    with open(path, 'wb') as fh: fh.write(struct.pack('<III', 0x55aa1234, 1, len(tree)) + tree + data)


def selftest():
    import contextlib
    bad = 0; MAP = {'maps/demo/world.vwrld_c': b'w' * 500}; CUBES = dict(MAP, **{'maps/demo/cubemaps/env_cubemap_array.vtex_c': b'c' * 900})
    def check(name, ok):
        nonlocal bad
        print('%-4s %s' % ('ok' if ok else 'FAIL', name)); bad += not ok
    class Game:                                     # says `lines` after buildcubemaps, and then has written `files`
        def __init__(s, vpk, lines, files, loads=True): s.vpk, s.say, s.files, s.loads, s.sent, s.log, s.stopped, s.c = vpk, lines, files, loads, [], [], 0, s
        exclusive = staticmethod(lambda owner: contextlib.nullcontext())
        def launch(s, addon, wait): return dict(state='started', pid=1)
        def connect(s, addon): return s
        def load_map(s, m, addon, timeout): return dict(ok=s.loads, reason='no such map')
        def command(s, cmds, wait): s.sent += cmds
        def cursor(s): return len(s.log)
        def texts(s, at): return s.log[at:]
        def send(s, cmd): s.sent.append(cmd); s.log += s.say; s.files and _vpk(s.vpk, s.files)
        def stop(s, pid): s.stopped += 1; return 'stopped'
    with tempfile.TemporaryDirectory() as d:
        a = argparse.Namespace(cs2=d, addon='demo', map='demo', timeout=1.5, lock=[os.path.join(d, 'x.lock')]); v, b = paths(a); os.makedirs(os.path.dirname(v))
        def go(lines, files, start=MAP, **k):
            _vpk(v, start); os.utime(v, (1e9, 1e9)); g = Game(v, lines, files, **k); rc = bake(a, g, settle=0.05); return g, rc, bool(cubemaps(v))
        g, rc, has = go(['Building 15 cubemaps', 'Zipping to vpk', 'Finished building cubemaps'], CUBES)
        check('a good bake stays, the copy has none', rc == 0 and has and not cubemaps(b)); check('particles are off before the bake, the game is closed', g.sent.index('r_drawparticles 0') < g.sent.index('buildcubemaps') and g.stopped == 1)
        g, rc, has = go(['Finished building cubemaps'], CUBES, start=CUBES); check('baked a second time without a new build: good', rc == 0 and has)
        check('an old bake is not taken for a new one', go(['Finished building cubemaps'], None, start=CUBES)[1] == 1)
        for name, lines, files, k in (('an error message', ['Must be in tools mode!'], CUBES, {}), ('done, but nothing in the .vpk', ['Finished building cubemaps'], None, {}), ('no answer', ['Building 15 cubemaps'], CUBES, {}), ('the map does not load', [], None, dict(loads=False))):
            g, rc, has = go(lines, files, **k); check('%s: failed, the old map is back, the game closed' % name, rc == 1 and not has and g.stopped == 1 and open(v, 'rb').read() == open(b, 'rb').read())
        check('in the way: CS2, a compiler, a lock', len(problems(a, {'cs2.exe', 'resourcecompiler.exe'})) == 2 and not problems(a, set())); open(a.lock[0], 'w').close(); check('the lock counts', len(problems(a, set())) == 1)
        check('messages', [outcome(l) for l in ('Building 3 cubemaps', 'Re-loading map demo', 'Failed to write maps/demo.vpk because it is still loaded')] == [None, 'ok', 'bad'])
    print('%d failed' % bad); return 1 if bad else 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--addon'); p.add_argument('--map'); p.add_argument('--cs2', default=os.environ.get('CS2_ROOT') or r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive')
    p.add_argument('--timeout', type=float, default=3600.0); p.add_argument('--lock', action='append', default=[q for q in os.environ.get('CS2_BAKE_LOCKS', '').split(';') if q])
    for f in ('--go', '--check', '--restore', '--selftest'): p.add_argument(f, action='store_true')
    a = p.parse_args(argv)
    if a.selftest: return selftest()
    if not a.addon: p.print_usage(); print('--addon is needed'); return 2
    a.map = a.map or a.addon; v, b = paths(a)
    if a.check:
        if not os.path.exists(v): print('no compiled map: %s' % v); return 2
        return 0 if report(v) else 1
    if a.restore:
        if not os.path.exists(b): print('no copy to put back: %s' % b); return 1
        shutil.copy2(b, v); print('put back: %s' % v); return 0
    if os.path.exists(v): report(v)
    q = problems(a); print('\n'.join('in the way: ' + x for x in q) or 'nothing in the way')
    if a.go: return 2 if q else bake(a)
    print('dry run. --go would: copy the map aside, start "cs2.exe -tools -addon %s" minimised, map_workshop %s %s, buildcubemaps, close it, check the .vpk' % (a.addon, a.addon, a.map)); return 0


if __name__ == '__main__': sys.exit(main())
