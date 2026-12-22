"""make_lab.py: everything of mg_tanklab that can be made without CS2, in order, then staged for tools/deploy_lab.py.

  python tools/make_lab.py [--auto N] [--no-tests]      build all and stage; exit 1 when a step or check fails
  python tools/make_lab.py --check                      change nothing: are the staged files those of the present sources?

Steps: make_yard --check, bake_grid, map/make_map.py, map/make_look.py, tools/build.mjs [--auto N] (the script), the Node tests, REPO
api.py --strict --check and tscheck.sh on the script, REPO check_mesh.py on the map. Stage (what goes to the addon):
  out/maps/mg_tanklab.vmap, out/maps/scripts/mg_tanklab.js, out/content/lighting/postprocessing/mg_tanklab/thermal.vpost
A step whose source file another builder has not delivered yet is SKIPPED and named at the end. No CS2, no compiler, no copy outside
this folder. AI-generated (Claude) for skink52. "All passed" here means simulated / checked offline, nothing more."""
import argparse, hashlib, os, shutil, subprocess, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
REPO = os.environ.get('CS2MAPPING', 'C:/source1/cs2mapping')
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
STAGE = [('out/mg_tanklab.vmap', 'out/maps/mg_tanklab.vmap'), ('out/mg_tanklab.js', 'out/maps/scripts/mg_tanklab.js')]
TESTS = ['world', 'core', 'yard_drive', 'apply', 'lab']      # check_names.py runs after them
p = lambda *a: os.path.join(ROOT, *a)
sha = lambda f: hashlib.sha256(open(f, 'rb').read()).hexdigest() if os.path.exists(f) else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--auto', type=int, default=0); ap.add_argument('--no-tests', action='store_true')
    ap.add_argument('--check', action='store_true'); a = ap.parse_args()
    failed, skipped, tail = [], [], {}

    def run(name, cmd, needs=None):
        if needs and not os.path.exists(p(needs)): print('SKIP  %-18s %s is not there yet' % (name, needs)); skipped.append(name); return
        r = subprocess.run(cmd, cwd=ROOT, env=ENV, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=240)
        lines = [l for l in (r.stdout + r.stderr).splitlines() if l.strip()]
        print('%-5s %-18s %s' % ('ok' if not r.returncode else 'FAIL', name, lines[-1][:150] if lines else ''), flush=True)
        if r.returncode:
            failed.append(name)
            for l in [l for l in lines if 'FAIL' in l or 'rror' in l][:8] or lines[-8:]: print('        ' + l[:200])
        if any(l.startswith('SKIP') for l in lines): skipped.append(name + ' (partly)')

    py = sys.executable
    if a.check:
        run('yard data', [py, 'tools/make_yard.py', '--check']); run('grid', ['node', 'tools/bake_grid.mjs', '--check']); run('map', [py, 'map/make_map.py', '--verify'], 'out/mg_tanklab.vmap')
        run('heat look', [py, 'map/make_look.py', '--check']); run('script', ['node', 'tools/build.mjs', '--check'] + (['--auto', str(a.auto)] if a.auto else []), 'tools/build.mjs')
        for s, d in STAGE:
            if sha(p(s)) is None or sha(p(s)) != sha(p(d)): print('FAIL  %s is not the present %s' % (d, s)); failed.append(d)
    else:
        run('yard data', [py, 'tools/make_yard.py', '--check']); run('grid', ['node', 'tools/bake_grid.mjs']); run('map', [py, 'map/make_map.py']); run('heat look', [py, 'map/make_look.py'])
        run('script', ['node', 'tools/build.mjs'] + (['--auto', str(a.auto)] if a.auto else []), 'tools/build.mjs')
        for t in [] if a.no_tests else TESTS: run('test ' + t, ['node', 'test/%s.test.mjs' % t], 'test/%s.test.mjs' % t)
        if not a.no_tests: run('test log tools', [py, 'test/logtools_test.py']); run('names', [py, 'test/check_names.py'])
        run('api names', [py, REPO + '/create/test/api.py', '--strict', '--check', p('out', 'mg_tanklab.js')], 'out/mg_tanklab.js')
        run('type check', [shutil.which('sh') or 'sh', REPO + '/create/test/tscheck.sh', p('out', 'mg_tanklab.js').replace('\\', '/')], 'out/mg_tanklab.js')
        run('mesh check', [py, REPO + '/create/check_mesh.py', p('out', 'mg_tanklab.vmap')])
        for s, d in STAGE:
            if os.path.exists(p(s)): os.makedirs(os.path.dirname(p(d)), exist_ok=True); shutil.copyfile(p(s), p(d)); print('stage %s' % d)
    print('\n%s%s' % ('FAILED: ' + ', '.join(failed) if failed else 'all steps passed (offline checks and a mock, not CS2)', '; skipped: ' + ', '.join(skipped) if skipped else ''))
    return 1 if failed else 0


if __name__ == '__main__': sys.exit(main())
