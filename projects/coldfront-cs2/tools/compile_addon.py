"""compile_addon.py: compiles what make_addon.py --apply put into content/csgo_addons/mg_coldfront: script, HUD, sounds, 3D sky, map.

  python tools/compile_addon.py                       what would be compiled (starts nothing)
  python tools/compile_addon.py --go [--preset nav|full|entities] [--only parts|sky|map]

Uses all cores: only in a slot given by the management session. Each step runs under watchdog.py; logs in <--log>. Stops at the first step that fails.
AI-generated (Claude) for skink52."""
import argparse, glob, os, subprocess, sys, time
REPO = os.environ.get('CS2MAPPING', 'C:/source1/cs2mapping'); WD = 'C:/source1/cs2port/autoport/watchdog.py'; NAME = 'mg_coldfront'
A = 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/content/csgo_addons/' + NAME


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--go', action='store_true'); ap.add_argument('--preset', default='nav'); ap.add_argument('--only', default='')
    ap.add_argument('--log', default='D:/work/warfare3/compile'); a = ap.parse_args(); os.makedirs(a.log, exist_ok=True); st = time.strftime('%H%M')
    parts = [p.replace('\\', '/') for q in ('maps/scripts/*.js', 'soundevents/*.vsndevts', 'panorama/images/**/*.png', 'panorama/styles/**/*.css', 'panorama/layout/**/*.xml', 'lighting/**/*.vpost') for p in sorted(glob.glob(A + '/' + q, recursive=True))]
    lst = a.log + '/parts.txt'; open(lst, 'w', encoding='utf8').write('\n'.join(parts) + '\n'); rc = [sys.executable, REPO + '/tools/rcompile.py']
    m = lambda n, p, *x: rc + ['map', '%s/maps/%s.vmap' % (A, n), '--preset', p, '--log', '%s/%s_%s.log' % (a.log, n, st), *x]
    steps = [('parts', 60, rc + ['asset', '--list', lst, '--force', '--log', '%s/parts_%s.log' % (a.log, st)]), ('sky', 120, m(NAME + '_3dskybox', 'full' if a.preset == 'full' else 'fast')), ('map', 900 if a.preset == 'full' else 300, m(NAME, a.preset, '--navcheck'))]
    for n, t, c in steps:
        if a.only and n not in a.only.split(','): continue
        print('== %s, about %d s (guess): %s' % (n, t, ' '.join(c[1:4]) + ' …'), flush=True)
        if not a.go: continue
        t0 = time.time(); r = subprocess.run([sys.executable, WD, '--label', 'coldfront ' + n, '--expect', str(t), '--heartbeat', '60', '--stall', '600', '--max', '900', '--log', '%s/wd_%s_%s.log' % (a.log, n, st), '--', sys.executable, 'C:/source1/cs2port/autoport/memgate.py', '--need', '4', '--label', 'coldfront ' + n, '--'] + c, cwd='D:/work/warfare3').returncode
        print('== %s: exit %d after %.0f s' % (n, r, time.time() - t0), flush=True)
        if r: return r
    print('%d parts' % len(parts)); return 0


if __name__ == '__main__': sys.exit(main())
