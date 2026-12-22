"""server_cost.py: script cost on a dedicated server of our own (no window, no plugins, LAN, own port), then everything taken away again.

  python tools/server_cost.py                 what would happen; reads only
  python tools/server_cost.py --go [--stop-at HH:MM]
  python tools/server_cost.py --clean         after a crash: takes the map copy away if it is ours

skink52 allowed (23 Dec 2026) one temporary copy of the test map in game/csgo/maps. The copy is made only where nothing exists, and removed only while it
still is byte for byte what we put there. Refuses while slime_server.lock exists or any cs2.exe runs. AI-generated (Claude)."""
import argparse, hashlib, json, os, subprocess, sys, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
NOTE = os.path.join(ROOT, 'out', 'server_map_copy.json')

BOTS = '#mp_warmup_end; bot_join_after_player 0; mp_limitteams 0; mp_autoteambalance 0; bot_quota_mode normal; bot_quota %d'


def sha(p):
    with open(p, 'rb') as f: return hashlib.sha256(f.read()).hexdigest()


def put(src, dst, note=NOTE, data=None):
    """Copies src to dst. 'x' mode: an existing file stops it. The note is written first, so a crash can always be cleaned."""
    data = data or open(src, 'rb').read(); h = hashlib.sha256(data).hexdigest()
    if os.path.lexists(dst): raise SystemExit('BLOCKED: %s exists already and is not touched' % dst)
    with open(note, 'x', encoding='utf-8') as f: json.dump(dict(dst=dst, sha=h, at=time.strftime('%Y-%m-%d %H:%M:%S')), f)
    try:
        with open(dst, 'xb') as f: f.write(data)
    except FileExistsError: os.remove(note); raise SystemExit('BLOCKED: %s appeared meanwhile' % dst)
    if sha(dst) != h: raise SystemExit('the copy differs from the map: run --clean by hand after a look at ' + dst)


def take(note=NOTE, tries=20):
    """Removes our copy. True = gone. A file that is no longer ours stays, and so does the note."""
    if not os.path.exists(note): return True
    n = json.load(open(note, encoding='utf-8')); dst = n['dst']
    if os.path.lexists(dst):
        if sha(dst) != n['sha']: print('NOT REMOVED: %s is not what we put there' % dst); return False
        for k in range(tries):
            try: os.remove(dst); break
            except PermissionError: time.sleep(1)
    if os.path.lexists(dst): print('NOT REMOVED: %s is still in use' % dst); return False
    os.remove(note); return True


def main():
    import k4game as K
    ap = argparse.ArgumentParser(); ap.add_argument('--go', action='store_true'); ap.add_argument('--clean', action='store_true'); ap.add_argument('--stop-at', default=''); ap.add_argument('--bots', type=int, nargs='*', default=[20, 60]); b = ap.parse_args()
    src = os.path.join(K.GAME_ADDON, 'maps', K.MAP + '.vpk'); dst = os.path.join(K.CSGO, 'maps', K.MAP + '.vpk')
    if b.clean: ok = take(); print('gone' if ok else 'STILL THERE', dst); return 0 if ok else 1
    if os.path.exists(NOTE): print('BLOCKED: an earlier copy was not cleaned: --clean first'); return 3
    why = [x for x in (K.slime_lock() and 'slime_server.lock is held: ' + K.slime_lock(), K.cs2_running() and 'cs2.exe runs: %s' % K.cs2_running(), os.path.lexists(dst) and dst + ' exists') if x]
    print('from', src, '%.1f MB' % (os.path.getsize(src) / 1e6)); print('to  ', dst); print('\n'.join('BLOCKED: ' + x for x in why) or 'nothing in the way')
    if why: return 3
    if not b.go: return 0
    js = os.path.join(K.GAME_ADDON, 'maps', 'scripts', K.MAP + '.vjs_c')     # a dedicated server does not mount the addon: the script goes inside the one map file
    rc = 1; put(src, dst, data=__import__('vpk_add').add(src, {'maps/scripts/%s.vjs_c' % K.MAP: open(js, 'rb').read()}))
    try:
        rc = subprocess.call([sys.executable, os.path.join(HERE, 'desk.py'), '--', sys.executable, os.path.join(HERE, 'lab_run.py'), BOTS % b.bots[0], '--server', '--launch', '--timeout', '110', '--free-gb', '2',
                              '--until', r'LABRESULT \{.*"run":"E6"', '--stop-at', b.stop_at, '--also', '!e6'] + [x for n in b.bots[1:] for x in (BOTS % n, '!e6')])
    finally:
        gone = take(); print('map copy gone:', gone and not os.path.lexists(dst), '| cs2.exe running:', K.cs2_running() or 'none', '| lock:', K.slime_lock() or 'none', flush=True)
    return rc if gone else 8


if __name__ == '__main__': sys.exit(main())
