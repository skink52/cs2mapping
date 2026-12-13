#!/usr/bin/env python3
"""__NAME__: every step of this project from one place. Run it from this folder.

  python run.py check                    the script against Valve's typings, the type check, the mock engine (all "simulated")
  python run.py deploy [--apply]         copy src/__NAME__.js into the addon (content\\csgo_addons\\__ADDON__\\maps\\scripts\\);
                                         a dry run unless --apply; held while Hammer has the addon open
  python run.py compile                  compile the deployed script (resourcecompiler; a few seconds)
  python run.py build [--preset fast]    compile the map maps/__NAME__.vmap (minutes to an hour: see README "Build the map")

Paths (where CS2 is) come from cs2mapping.toml in the repo root (`python cs2mapping.py init`), else the environment, else the defaults.
Every step is a repo tool run with this project's names: create/test/api.py, create/test/tscheck.sh, create/test/mock_point_script.mjs,
create/deploy_addon.py, tools/rcompile.py. Exit code: 0 OK, 1 a check failed, 2 could not run.
"""
import argparse, glob, os, shutil, subprocess, sys

NAME = '__NAME__'
ADDON = '__ADDON__'
HERE = os.path.dirname(os.path.abspath(__file__))


def repo_root():
    d = HERE
    while d != os.path.dirname(d):
        if os.path.isfile(os.path.join(d, 'cs2mapping.py')) and os.path.isdir(os.path.join(d, 'create', 'test')):
            return d
        d = os.path.dirname(d)
    sys.exit('run.py: the cs2mapping repo was not found above %s (keep the project under projects/)' % HERE)


REPO = repo_root()
sys.path.insert(0, os.path.join(REPO, 'tools'))
import cs2paths  # noqa: E402
cs2paths.export_env()                                    # the settings file's paths, for the tools started below


def sh(cmd, **kw):
    print('> ' + ' '.join('"%s"' % c if ' ' in c else c for c in cmd), flush=True)
    return subprocess.run(cmd, cwd=kw.get('cwd', HERE)).returncode


def check():
    scripts = sorted(glob.glob(os.path.join(HERE, 'src', '*.js')))
    if not scripts:
        print('no scripts in src/'); return 2
    results = {}
    results['api'] = sh([sys.executable, os.path.join(REPO, 'create', 'test', 'api.py'), '--strict', '--check'] + scripts)
    shell = shutil.which('sh') or shutil.which('bash')
    if shutil.which('tsc') and shell:
        results['types'] = sh([shell, os.path.join(REPO, 'create', 'test', 'tscheck.sh')] + scripts)
    else:
        print('type check skipped: needs TypeScript (npm install --global typescript@7.0.2) and sh (Git for Windows)')
    if shutil.which('node'):
        for s in scripts:
            results['mock ' + os.path.basename(s)] = sh(['node', os.path.join(REPO, 'create', 'test', 'mock_point_script.mjs'), s,
                                                         os.path.join(HERE, 'test', 'entities.json'), 'players=16', 'seconds=120'])
    else:
        print('mock engine skipped: needs Node 18+ (https://nodejs.org/en/download)')
    print()
    for k, rc in results.items():
        print('  %-24s %s' % (k, 'OK' if rc == 0 else 'FAILED (exit %d)' % rc))
    bad = [k for k, rc in results.items() if rc]
    print('\n%s. Level: simulated (the names exist and the script runs on a stand-in engine), not "works in game".'
          % ('FAILED: ' + ', '.join(bad) if bad else 'All checks passed'))
    return 1 if bad else 0


def deploy(apply):
    cmd = [sys.executable, '-I', os.path.join(REPO, 'create', 'deploy_addon.py'), '--addon', ADDON, '--list', os.path.join(HERE, 'deploy.txt'),
           '--record-dir', os.path.join(HERE, 'out', 'deploy'), '--show']
    if os.environ.get('CS2_ROOT'):
        cmd += ['--content', os.path.join(os.environ['CS2_ROOT'], 'content', 'csgo_addons'),
                '--game', os.path.join(os.environ['CS2_ROOT'], 'game', 'csgo_addons')]
    return sh(cmd + (['--apply'] if apply else []))


def content_addon():
    return os.path.join(cs2paths.get('cs2_root'), 'content', 'csgo_addons', ADDON)


def compile_script():
    src = os.path.join(content_addon(), 'maps', 'scripts', NAME + '.js')
    if not os.path.isfile(src):
        print('%s is not there yet: python run.py deploy --apply first' % src); return 2
    return sh([sys.executable, os.path.join(REPO, 'tools', 'rcompile.py'), 'asset', src, '--force'])


def build(preset):
    vmap = os.path.join(content_addon(), 'maps', NAME + '.vmap')
    if not os.path.isfile(vmap):
        print('%s is not there yet: make the map first (README.md "Make the map")' % vmap); return 2
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    return sh([sys.executable, os.path.join(REPO, 'tools', 'rcompile.py'), 'map', vmap, '--preset', preset,
               '--log', os.path.join(HERE, 'out', 'build_%s.log' % preset)])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('step', choices=['check', 'deploy', 'compile', 'build'])
    ap.add_argument('--apply', action='store_true', help='deploy: write the files (default: dry run)')
    ap.add_argument('--preset', default='fast', help='build: fast (default), full, final ... (python tools/rcompile.py presets)')
    a = ap.parse_args(argv)
    return {'check': check, 'deploy': lambda: deploy(a.apply), 'compile': compile_script, 'build': lambda: build(a.preset)}[a.step]()


if __name__ == '__main__':
    sys.exit(main())
