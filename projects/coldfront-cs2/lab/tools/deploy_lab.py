"""deploy_lab.py: copies the staged lab into content/csgo_addons/mg_tanklab. A DRY RUN unless --apply.

  python tools/deploy_lab.py                 what would be copied; writes nothing
  python tools/deploy_lab.py --apply         copy it
  ... [--script-only]                        only the script (the map did not change)
  ... [--force-vmap]                         replace a map in the addon that the last deploy did not write (saved in Hammer?); backed up first

A thin front for REPO create/deploy_addon.py, which does the work: only changed files, backups first, a manifest per run in out/deploy/,
HELD (exit 3) while a cs2.exe with -tools has this addon open, or an unknown one, or a compile of it runs. This file adds: only this
addon and only the three staged files, and no deploy of a stage older than its sources (exit 2). AI-generated (Claude) for skink52."""
import argparse, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
REPO = os.environ.get('CS2MAPPING', 'C:/source1/cs2mapping'); ADDON = 'mg_tanklab'
FILES = [('maps/%s.vmap' % ADDON, 'out/maps/%s.vmap' % ADDON), ('maps/scripts/%s.js' % ADDON, 'out/maps/scripts/%s.js' % ADDON),
         ('lighting/postprocessing/%s/thermal.vpost' % ADDON, 'out/content/lighting/postprocessing/%s/thermal.vpost' % ADDON)]
NEWER = {'out/maps/%s.vmap' % ADDON: ['yard.json', 'entities.json', 'map/make_map.py'], 'out/maps/scripts/%s.js' % ADDON: ['src', 'yard.json', 'out/grid.json']}


def newest(rel):
    q = os.path.join(ROOT, rel)
    if os.path.isdir(q): return max([os.path.getmtime(os.path.join(q, f)) for f in os.listdir(q)] or [0])
    return os.path.getmtime(q) if os.path.exists(q) else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--apply', action='store_true'); ap.add_argument('--script-only', action='store_true'); ap.add_argument('--force-vmap', action='store_true')
    a = ap.parse_args(); files = [f for f in FILES if not a.script_only or f[0].endswith('.js')]; bad = []
    for _, src in files:
        if not os.path.isfile(os.path.join(ROOT, src)): bad.append(src + ' is missing')
        for s in NEWER.get(src, []):
            if os.path.isfile(os.path.join(ROOT, src)) and newest(s) > newest(src) + 1: bad.append('%s is older than %s' % (src, s))
    if bad:
        print('\n'.join('PROBLEM: ' + b for b in bad) + '\nrun python tools/make_lab.py first'); return 2
    rec = os.path.join(ROOT, 'out', 'deploy'); os.makedirs(rec, exist_ok=True); lst = os.path.join(rec, 'files.txt')
    with open(lst, 'w', encoding='utf-8', newline='\n') as f: f.write('# written by tools/deploy_lab.py\n' + ''.join('%s <- %s\n' % (d, s) for d, s in files))
    cmd = [sys.executable, '-B', '-I', REPO + '/create/deploy_addon.py', '--addon', ADDON, '--list', lst, '--list-root', ROOT, '--record-dir', rec, '--show']
    rc = subprocess.run(cmd + (['--apply'] if a.apply else []) + (['--force-vmap'] if a.force_vmap else [])).returncode
    print({0: 'copied' if a.apply else 'dry run: nothing was written; --apply does it', 3: 'HELD: CS2 tools or a compile has the addon: nothing was written'}.get(rc, 'stopped with exit %d' % rc))
    return rc


if __name__ == '__main__': sys.exit(main())
