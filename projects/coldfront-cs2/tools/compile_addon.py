"""compile_addon.py: compiles what make_addon.py --apply put into content/csgo_addons/mg_coldfront: our own models, script, HUD, sounds, 3D sky, map.

  python tools/compile_addon.py                       what would be compiled (starts nothing)
  python tools/compile_addon.py --go [--preset nav|full|final|entities] [--only own|parts|sky|map]

own = the list of tools/own_addon.py (materials, then models) in lots, only what changed; the first time takes long. The sky and the map only start when every material and model of the lists has its compiled file.
Measured on 23 Dec: map with --preset nav 446 s with nav in the briefing rooms, about 1,500 s more without it (Early Occupy Times); with full (baked light) about 57 minutes on a busy PC.
The guess for nav stays at 2,400 s (stop at 7,200 s) until a build with the seeds of 23 Dec has been timed.
full = baked light at 1024, final = at 2048 (what players get); create/bake_blocks.py runs beside both.
Uses all cores: only in a slot given by the management session. Each step runs under watchdog.py; logs in <--log>. Stops at the first step that fails.
AI-generated (Claude) for skink52."""
import argparse, glob, os, re, subprocess, sys, time
REPO = os.environ.get('CS2MAPPING', 'C:/source1/cs2mapping'); WD = 'C:/source1/cs2port/autoport/watchdog.py'; NAME = 'mg_coldfront'
A = 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/content/csgo_addons/' + NAME


def fresh(p):
    """does it look as if this file has to be compiled: no compiled file yet, or it or a file it names is newer"""
    c = p.replace('/content/', '/game/', 1) + '_c'
    if not os.path.exists(c): return True
    t = os.path.getmtime(c)
    if os.path.getmtime(p) > t: return True
    for q in set(re.findall(r'"((?:materials|models|particles)/[^"\n]+\.\w+)"', open(p, encoding='utf8', errors='replace').read())) if p.endswith(('.vmat', '.vmdl')) else ():
        if os.path.exists(A + '/' + q) and os.path.getmtime(A + '/' + q) > t: return True
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--go', action='store_true'); ap.add_argument('--preset', default='nav'); ap.add_argument('--only', default='')
    ap.add_argument('--own', default='D:/work/warfare3/stage/own_compile_list.txt'); ap.add_argument('--log', default='D:/work/warfare3/compile'); a = ap.parse_args(); os.makedirs(a.log, exist_ok=True); st = time.strftime('%H%M')
    parts = [p.replace('\\', '/') for q in ('maps/scripts/*.js', 'soundevents/*.vsndevts', 'panorama/styles/**/*.css', 'panorama/layout/**/*.xml', 'lighting/**/*.vpost', 'materials/coldfront/sky/*.vmat') for p in sorted(glob.glob(A + '/' + q, recursive=True))]
    lst = a.log + '/parts.txt'; open(lst, 'w', encoding='utf8').write('\n'.join(parts) + '\n'); rc = [sys.executable, REPO + '/tools/rcompile.py']
    want = [p for p in open(a.own, encoding='utf8').read().split('\n') if p] if os.path.exists(a.own) else []; mine = [A + '/' + p for p in want if os.path.exists(A + '/' + p)]
    new = [p for p in mine if fresh(p)]; known = set(new); old = [p for p in mine if p not in known]      # all of them go to the compiler, which knows best; this only sets how many go in one call: a call that finds nothing to do still costs 16 s
    lots = [L[i:i + n] for L, n in ((new, 25), (old, 100)) for i in range(0, len(L), n)]      # rcompile.py stops one call after 600 s; 2048 ground textures take 6 to 23 s each (24 Dec)
    for i, L in enumerate(lots): open('%s/own_%02d.txt' % (a.log, i), 'w', encoding='utf8').write('\n'.join(L) + '\n')
    print('own: %d of %d files are in the addon; %d look new or changed, %d calls' % (len(mine), len(want), len(new), len(lots)))
    light = a.preset in ('full', 'final')
    m = lambda n, p, *x: rc + ['map', '%s/maps/%s.vmap' % (A, n), '--preset', p, '--log', '%s/%s_%s.log' % (a.log, n, st), *x]
    steps = [('own', 10 * len(L) + 20, rc + ['asset', '--list', '%s/own_%02d.txt' % (a.log, i), '--log', '%s/own_%02d_%s.log' % (a.log, i, st)]) for i, L in enumerate(lots)] + [('parts', 60, rc + ['asset', '--list', lst, '--force', '--log', '%s/parts_%s.log' % (a.log, st)]), ('sky', 120, m(NAME + '_3dskybox', a.preset if light else 'fast')), ('map', 5400 if light else 2400, m(NAME, a.preset))]
    for n, t, c in steps:
        if a.only and n not in a.only.split(','): continue
        print('== %s, about %d s (guess): %s' % (n, t, ' '.join(c[1:4]) + ' …'), flush=True)
        if not a.go: continue
        lost = [p for p in mine + parts if p.endswith(('.vmat', '.vmdl', '.vpcf')) and not os.path.exists(p.replace('/content/', '/game/', 1) + '_c')] if n in ('sky', 'map') else []
        if lost: print('stopped before the %s: %d of our files are not compiled, first %s' % (n, len(lost), lost[0])); return 1      # a map baked without its sky picture was black (23 Dec)
        helper = None      # the card gets the lightmap in small blocks, or the driver resets on a heavy map (Monsoon, 24 Dec)
        if light and n in ('sky', 'map'): helper = subprocess.Popen([sys.executable, REPO + '/create/bake_blocks.py', A.replace('/content/', '/game/', 1) + '/_vrad3', '--hours', '4'], stdout=open('%s/blocks_%s_%s.log' % (a.log, n, st), 'w'), stderr=subprocess.STDOUT, creationflags=0x08000000)
        # map 2700: the bake's helpers end, the tree's CPU sum drops, and the watchdog calls the last nav step (one core, 6 to 25 min, no log line) idle until the old sum is passed: v15 was ended that way on 25 Dec
        t0 = time.time(); r = subprocess.run([sys.executable, WD, '--label', 'coldfront ' + n, '--expect', str(t), '--heartbeat', '60', '--stall', '2700' if n == 'map' else '600', '--max', str(max(900, 3 * t)), '--log', '%s/wd_%s_%s.log' % (a.log, n, st), '--', sys.executable, 'C:/source1/cs2port/autoport/memgate.py', '--need', '4', '--label', 'coldfront ' + n, '--'] + c, cwd='D:/work/warfare3').returncode
        if helper: helper.terminate(); print('== blocks: ' + open('%s/blocks_%s_%s.log' % (a.log, n, st)).read().strip().replace('\n', ' | '))
        print('== %s: exit %d after %.0f s' % (n, r, time.time() - t0), flush=True)
        if r: return r
        if n == 'map':      # --lobby: the 64 starts stand in closed rooms on purpose; plain --navcheck called that an error and ended v12 with exit 1
            q = subprocess.run([sys.executable, REPO + '/tools/navcheck.py', '%s/maps/%s.vpk' % (A.replace('/content/', '/game/', 1), NAME), '--vmap', '%s/maps/%s.vmap' % (A, NAME), '--lobby', '--min-areas', '5000'], capture_output=True, text=True)
            print('== navcheck: exit %d' % q.returncode); print('\n'.join([l for l in (q.stdout + q.stderr).split('\n') if l and 'off_island_lobby' not in l][:25]), flush=True)
            if q.returncode: return q.returncode
    print('%d parts' % len(parts)); return 0


if __name__ == '__main__': sys.exit(main())
