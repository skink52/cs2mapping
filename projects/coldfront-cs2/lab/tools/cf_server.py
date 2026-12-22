"""cf_server.py: what mg_coldfront's script costs on a dedicated server of our own (LAN, own port, no plugins, no window in front), then everything taken away.

  python lab/tools/cf_server.py                       what would happen; starts nothing
  python lab/tools/cf_server.py --go [--bots 64] [--secs 150] [--stop-at HH:MM]
  python lab/tools/server_cost.py --clean             with K4_ADDON=mg_coldfront, after a crash

Same rules as server_cost.py (its put / take): one temporary map copy in game/csgo/maps, only where nothing exists, removed only while it is still ours; refuses while
slime_server.lock exists or a cs2.exe runs. Reads the script's own perf: lines. AI-generated (Claude)."""
import argparse, os, re, subprocess, sys, time, types
sys.dont_write_bytecode = True; os.environ['K4_ADDON'] = 'mg_coldfront'
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); OUT = 'D:/work/warfare3/look'


def inner(b):
    import k4game as K
    run = os.path.join(OUT, 'server_' + time.strftime('%Y%m%d_%H%M%S')); os.makedirs(run); a = types.SimpleNamespace(exe=None, rt=False, dx11=True, port=29311, game_port=27115, allow_busy=True, out=run); show = r'\[cf\]|JS|script|rror'
    late = lambda: bool(b.stop_at) and time.strftime('%H:%M') >= b.stop_at
    with K.Game(a, run, server=True) as g:
        try:
            g.cmd('sv_password cf%d' % os.getpid(), wait=.5); t0 = time.time()
            while time.time() - t0 < 120 and '[cf]' not in '\n'.join(g.c.texts(0)): g.alive(); time.sleep(2)
            if '[cf]' not in '\n'.join(g.c.texts(0)): print('THE SCRIPT DID NOT START'); return 4
            g.cmd('sv_cheats 1', 'ent_fire cf_script RunScriptInput cf_test_tankai', wait=1)      # bots do not drive in the real game; here they must, for the cost
            print('script running after %.0f s; bots: %s' % (time.time() - t0, g.fill(b.bots, 60)), flush=True); t1 = time.time(); cur = len(g.c.texts(0))
            while time.time() - t1 < b.secs and not late():
                g.alive(); time.sleep(2); new = g.c.since(cur); cur += len(new)
                for l in new:
                    if '[cf]' in l.text: print(l.text[:420], flush=True)
            r = g.load.between(t1, time.time()); print('RUNNER cpu: cs2 %s %%, others %s %% (at most %s %%)' % (r.get('cs2_cpu'), r.get('other_cpu'), r.get('other_max')), flush=True)
        finally:
            tx = g.c.texts(0); open(run + '/console.log', 'w', encoding='utf8').write('\n'.join(tx)); seen = {}
            for l in tx:
                if re.search(show, l) and 'perf:' not in l: k = re.sub(r'\d+', '#', l)[:170]; seen[k] = seen.get(k, 0) + 1
            print('\n'.join('%4d x %s' % (n, l) for l, n in sorted(seen.items(), key=lambda v: -v[1])[:40])); print('run:', run, flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--go', action='store_true'); ap.add_argument('--bots', type=int, default=64); ap.add_argument('--secs', type=float, default=150); ap.add_argument('--stop-at', default=''); ap.add_argument('--inner', action='store_true'); b = ap.parse_args()
    if b.inner: return inner(b)
    import k4game as K, server_cost as S, vpk_add
    src = os.path.join(K.GAME_ADDON, 'maps', K.MAP + '.vpk'); dst = os.path.join(K.CSGO, 'maps', K.MAP + '.vpk'); js = os.path.join(K.GAME_ADDON, 'maps', 'scripts', K.MAP + '.vjs_c')
    why = [x for x in (K.slime_lock() and 'slime_server.lock is held', K.cs2_running() and 'cs2.exe runs: %s' % K.cs2_running(), os.path.lexists(dst) and dst + ' exists', os.path.exists(S.NOTE) and 'an earlier copy was not cleaned: server_cost.py --clean',
        not os.path.exists(src) and src + ' is missing', not os.path.exists(js) and js + ' is missing') if x]
    print('from', src); print('to  ', dst); print('\n'.join('BLOCKED: ' + x for x in why) or 'nothing in the way')
    if why: return 3
    if not b.go: return 0
    rc = 1; S.put(src, dst, data=vpk_add.add(src, {'maps/scripts/%s.vjs_c' % K.MAP: open(js, 'rb').read()}))
    try: rc = subprocess.call([sys.executable, os.path.join(HERE, 'desk.py'), '--', sys.executable, os.path.abspath(__file__), '--inner', '--bots', str(b.bots), '--secs', str(b.secs), '--stop-at', b.stop_at])
    finally: gone = S.take(); print('map copy gone:', gone and not os.path.lexists(dst), '| cs2.exe running:', K.cs2_running() or 'none', '| lock:', K.slime_lock() or 'none', flush=True)
    return rc if gone else 8


if __name__ == '__main__': sys.exit(main())
