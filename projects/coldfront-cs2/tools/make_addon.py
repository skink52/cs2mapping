"""make_addon.py: puts a generated map, the script and the HUD together and copies them into the CS2 addon mg_coldfront.

  python tools/make_addon.py --gen D:/work/warfare3/gen/v5/out             stage it and show what a deploy would copy (writes nothing into CS2)
  python tools/make_addon.py --gen ... --apply                             the same, then copy (create/deploy_addon.py: held while CS2 tools or a compile has the addon)
  ... --script-only                                                        only the script

The map's layout hash (run.json) must be that of --layout, and the script is built from the same file. Compile afterwards (docs/BUILD.md).
AI-generated (Claude) for skink52."""
import argparse, glob, hashlib, json, os, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\', '/'); REPO = os.environ.get('CS2MAPPING', 'C:/source1/cs2mapping'); ADDON = 'mg_coldfront'
sha = lambda p, f=hashlib.sha256: f(open(p, 'rb').read()).hexdigest()


def run(*c):
    r = subprocess.run([str(v) for v in c], cwd=ROOT, capture_output=True, text=True, encoding='utf8', errors='replace')
    if r.returncode: print(r.stdout[-1500:], r.stderr[-1500:]); sys.exit('stopped: %s gave exit %d' % (' '.join(map(str, c[:3])), r.returncode))
    return r.stdout.strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--gen', required=True); ap.add_argument('--layout', default=ROOT + '/data/layout_blockout.json')
    ap.add_argument('--stage', default='D:/work/warfare3/stage'); ap.add_argument('--apply', action='store_true'); ap.add_argument('--script-only', action='store_true'); ap.add_argument('--force-vmap', action='store_true'); ap.add_argument('--debug', action='store_true', help='adds lab/debug/99_debug.js: a test build'); a = ap.parse_args()
    st = a.stage.rstrip('/') + '/addon'; js = st + '/maps/scripts/%s.js' % ADDON; lay = a.stage.rstrip('/') + '/layout'
    j = json.load(open(a.gen + '/run.json', encoding='utf8')); h = sha(a.layout, hashlib.sha1)      # ctx.sha
    if not h.startswith(j['layout']): sys.exit('stopped: the map was made from layout %s, not from %s (%s)' % (j['layout'], a.layout, h[:16]))
    if os.path.isdir(st): shutil.rmtree(st)                                                       # our own staging folder, made again every time
    os.makedirs(st + '/maps/scripts')
    print(run(sys.executable, 'tools/export_layout.py', '--in', a.layout, '--dir', lay).splitlines()[-1]); run(sys.executable, 'tools/cf_hud.py')
    print(run('node', 'tools/build_script.mjs', '--no-stubs', '--layout', lay + '/layout.json', '--grids', lay + '/grids.json', '--out', js))
    if a.debug: open(js, 'a', encoding='utf8', newline='\n').write('\n' + open(ROOT + '/lab/debug/99_debug.js', encoding='utf8').read()); print('TEST BUILD with 99_debug.js')
    api = run(sys.executable, REPO + '/create/test/api.py', '--strict', '--check', js); print('api check:', api.splitlines()[-1])
    if not a.script_only:
        for n, s in j['sha256'].items():
            if sha(a.gen + '/' + n) != s: sys.exit('stopped: %s is not the file run.json names' % n)
            shutil.copyfile(a.gen + '/' + n, st + '/maps/' + n)
        shutil.copytree(ROOT + '/out/addon/panorama', st + '/panorama')
        for d in glob.glob(a.gen + '/addon/*'): shutil.copytree(d, st + '/' + os.path.basename(d), dirs_exist_ok=True)
        print(run(sys.executable, 'tools/cf_sounds.py', '--need', a.gen + '/sound_events.json', '--out', st + '/soundevents/soundevents_addon.vsndevts'))
    rec = a.stage.rstrip('/') + '/deploy'; os.makedirs(rec, exist_ok=True)
    c = [sys.executable, '-B', '-I', REPO + '/create/deploy_addon.py', '--addon', ADDON, '--tree', st, '--record-dir', rec, '--show'] + ['--apply'] * a.apply + ['--force-vmap'] * a.force_vmap
    rc = subprocess.run(c).returncode; print({0: 'copied' if a.apply else 'dry run: nothing written into CS2', 3: 'HELD: CS2 tools or a compile has the addon'}.get(rc, 'stopped with exit %d' % rc)); return rc


if __name__ == '__main__': sys.exit(main())
