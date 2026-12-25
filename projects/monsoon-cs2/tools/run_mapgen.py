"""The whole job on one machine: waterfall materials, map, 3D skybox, then the checks side by side. Prints time and peak memory per stage and
writes them to <out>/run_mapgen.json. AI-generated (Claude) for skink52. Works on Windows too, but the PC's own order is docs/BUILD.md.

usage: python run_mapgen.py [--no-gen] [--no-sky] [--checks mesh,world,play,spawn,place] [--jobs N] [--out ../out]
Each stage's output: <out>/logs/<stage>.log. --jobs: checks at a time (default 2: each holds the map's scene, 1.5-2 GB). `place` is
check_world 13-16 (mv_placecheck.py), run on its own beside the rest of check_world. The waterfall's materials are only written with MV_CLOUD_DATA set (on the PC they are there already).
Exit 1 when the generator or a check fails.
"""
import argparse, json, os, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))


def peak_mb(pid):
    """peak memory of a process and its children so far, MB (Linux; 0 elsewhere)"""
    try:
        with open('/proc/%d/status' % pid) as f: v = [int(l.split()[1]) for l in f if l.startswith('VmHWM')]
        with open('/proc/%d/task/%d/children' % (pid, pid)) as f: kids = [int(k) for k in f.read().split()]
        return (v or [0])[0] / 1024.0, kids
    except OSError: return 0.0, []


def stage(name, cmd, logs, res):
    t0 = time.time(); top = {}
    with open(os.path.join(logs, name + '.log'), 'w') as f:
        p = subprocess.Popen([sys.executable, '-u'] + cmd, stdout=f, stderr=subprocess.STDOUT, cwd=HERE)
        while True:
            q = [p.pid]
            while q: k = q.pop(); m, kids = peak_mb(k); top[k] = max(top.get(k, 0.0), m); q += kids
            try: p.wait(0.5); break
            except subprocess.TimeoutExpired: pass
    res[name] = dict(exit=p.returncode, seconds=round(time.time() - t0, 1), peak_mb=round(max(top.values())))
    print('%-10s exit %d  %6.1f s  peak %5.0f MB' % (name, p.returncode, res[name]['seconds'], res[name]['peak_mb'])); sys.stdout.flush()
    return p.returncode


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--no-gen', action='store_true'); ap.add_argument('--no-sky', action='store_true'); ap.add_argument('--checks', default='mesh,play,world,place,spawn')
    ap.add_argument('--jobs', type=int, default=2); ap.add_argument('--out', default=os.path.join(HERE, '..', 'out')); a = ap.parse_args()
    out = os.path.abspath(a.out); addon = os.path.join(out, 'addon'); vmap = os.path.join(addon, 'maps', 'mg_monsoon.vmap'); logs = os.path.join(out, 'logs')
    os.makedirs(logs, exist_ok=True); os.environ.setdefault('MV_STONE_TINT_SWAP', '1'); res = {}; t0 = time.time()
    if not a.no_gen:
        if os.environ.get('MV_CLOUD_DATA') and stage('waterfall', ['mv_waterfall.py', 'materials', addon], logs, res): return 1
        if stage('map', ['make_map.py', os.path.join(out, 'template.vmap'), vmap, addon], logs, res): return 1
    if not a.no_sky: stage('sky', ['make_sky.py'], logs, res)
    C = dict(mesh=['check_mesh.py', vmap], world=['check_world.py', vmap, '--no-place'], play=['check_play.py', vmap], place=['mv_placecheck.py', vmap],
             spawn=['check_spawn.py', vmap, '--out', os.path.join(out, 'spawn')])
    todo = [c for c in a.checks.split(',') if c]; lock = threading.Lock()
    def work():
        while True:
            with lock:
                if not todo: return
                c = todo.pop(0)
            stage(c, C[c], logs, res)
    T = [threading.Thread(target=work) for _ in range(max(1, a.jobs))]
    for t in T: t.start()
    for t in T: t.join()
    print('all %.0f s' % (time.time() - t0))
    with open(os.path.join(out, 'run_mapgen.json'), 'w') as f: json.dump(res, f, indent=1)
    return 1 if any(r['exit'] for r in res.values()) else 0


if __name__ == '__main__': sys.exit(main())
