"""cf_look.py: first look at mg_coldfront in a CS2 of our own: load it, read the console, a picture and frame times at each place, then bots and the script's perf lines.

  python lab/tools/cf_look.py --launch --onscreen [--bots 20] [--goal 0,1,0] [--bot-secs 90] [--stop-at HH:MM] [--only A,B] [--near] [--bright]

On screen only while skink52 allows it (off screen Windows caps the frame rate at about 30). Without --launch it prints its cameras. Runs in <--out>/<stamp>:
console.log, shots/*.jpg, look.json. Needs a slot from the management session. AI-generated (Claude)."""
import argparse, json, math, os, re, sys, time, types
sys.dont_write_bytecode = True; os.environ.setdefault('K4_ADDON', 'mg_coldfront')
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [HERE, PROJ + '/tools']


def cameras(near=False):
    import layout_core as C
    d = json.load(open(PROJ + '/data/layout_blockout.json', encoding='utf8')); L = C.Layout(d) if hasattr(C, 'Layout') else None; R = None
    try: R = C.Raster(L)
    except Exception as x: print('no heights from the layout (%s): 0 is used' % x)
    z = lambda x, y: float(R.height(x, y)) if R else 0.0; out = []
    def add(name, eye, to, up, upto=60):
        e = (eye[0], eye[1], z(*eye) + up); t = (to[0], to[1], z(*to) + upto); h = math.dist(e[:2], t[:2])
        out.append(dict(name=name, eye=e, ang=(math.degrees(math.atan2(e[2] - t[2], h)), math.degrees(math.atan2(t[1] - e[1], t[0] - e[0])))))
    add('over_sw', (-3000, -3000), (0, 0), 1500); add('over_ne', (3000, 3000), (0, 0), 1500)
    add('gunship', (2300, -1900), (0, 0), 3200)      # the gunner's place in the circle, wide view
    for f in d['flags']:
        x, y = f['at']; s = 1 if x + y < 0 or f['id'] == 'C' else -1; n = math.hypot(x, y) or 1; u = (-x / n, -y / n) if n > 1 else (.7, .7)
        add(f['id'] + '_high', (x + u[0] * 900 - u[1] * 300, y + u[1] * 900 + u[0] * 300), (x, y), 520); add(f['id'] + '_street', (x + u[0] * 520 + u[1] * 90, y + u[1] * 520 - u[0] * 90), (x, y), 66)
    for k in ('west', 'east'):
        x, y = d['bases'][k]['at']; add('base_' + k, (x * .86, y * .86), (x, y), 260)
    if near:      # close to walls, materials, models: a map can load without an error and still have black walls
        def side(name, at, r, up, upto):      # from the side of the map's middle
            x, y = at; n = math.hypot(x, y) or 1; add(name, (x - x / n * r + y / n * r * .5, y - y / n * r - x / n * r * .5), at, up, upto)
        for h in d['buildings']:
            if not h.get('doors'): continue
            dx, dy = h['doors'][0][:2]; P = h.get('poly') or ([h['box'][:2], h['box'][2:]] if h.get('box') else [(dx, dy)]); cx, cy = h.get('at') or (sum(q[0] for q in P) / len(P), sum(q[1] for q in P) / len(P)); n = math.hypot(dx - cx, dy - cy) or 1; u = ((dx - cx) / n, (dy - cy) / n)
            add('near_' + h['id'], (dx + u[0] * 190 + u[1] * 70, dy + u[1] * 190 - u[0] * 70), (dx, dy), 66, 90); add('in_' + h['id'], (dx - u[0] * 40, dy - u[1] * 40), (cx, cy), 62, 55)
        for v in d['tank_parks']: side('park_' + v['id'], v['at'], 420, 120, 50)
        for v in d['racks']: side('rack_' + v['id'], v['at'], 130, 60, 40)
        for v in d['aa']: side('aa_' + v['id'], v['at'], 230, 80, 50)
        for v in d['bridges']: p = v['line'][0]; q = v['line'][-1]; add('bridge_' + v['id'], (p[0] + (p[0] - q[0]) * .35, p[1] + (p[1] - q[1]) * .35), q, 90, 40)
        for v in d['landmarks']:
            if v.get('at'): side('mark_' + v['id'], v['at'], 700, 90, 200)
    return out


def walking(g, n=12, secs=3.0):
    """how many of n bots, seen through their own eyes, get further than 60 u in some seconds. Tried on no bot yet: 0 of n at every setting means this does not work, not that they stand"""
    go = seen = 0; g.spectate(); g.cmd('spec_mode 2', wait=.4)
    for _ in range(n):
        g.cmd('spec_next', wait=.4); a = g.pos(); time.sleep(secs); b = g.pos()
        if a and b: seen += 1; go += math.dist(a[:2], b[:2]) > 60
    return '%d of %d bots walk' % (go, seen)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--launch', action='store_true'); ap.add_argument('--onscreen', action='store_true'); ap.add_argument('--bots', type=int, default=20); ap.add_argument('--goal', default='', help='measure the bots at these settings of bot_path_require_reachable_goal, one after the other: 0,1,0')
    ap.add_argument('--bot-secs', type=float, default=90); ap.add_argument('--stop-at', default=''); ap.add_argument('--only', default=''); ap.add_argument('--out', default='D:/work/warfare3/look'); ap.add_argument('--port', type=int, default=29311)
    ap.add_argument('--fps', action='store_true', help='also frame times at each place'); ap.add_argument('--near', action='store_true', help='also one picture close to every house, model and bridge'); ap.add_argument('--bright', action='store_true', help='mat_fullbright 1: without baked light every shadow is black and hides broken materials'); ap.add_argument('--load-wait', type=float, default=240); b = ap.parse_args(); order = b.only.split(',') if b.only else None; cams = cameras(b.near); cams = [c for k in order for c in cams if c['name'].split('_')[0] == k or c['name'] == k] if order else cams
    print('\n'.join('%-10s eye %6.0f %6.0f %5.0f  pitch %4.0f yaw %5.0f' % (c['name'], *c['eye'], *c['ang']) for c in cams))
    if not b.launch: return 0
    if b.onscreen: os.environ['LAB_DESK'] = 'onscreen'
    import k4game as K
    run = os.path.join(b.out, time.strftime('%Y%m%d_%H%M%S')); os.makedirs(run); a = types.SimpleNamespace(exe=None, rt=False, dx11=True, port=b.port, game_port=27115, allow_busy=True, out=run)
    bl, no = K.preflight(a); no += [x for x in bl if x.startswith('a compile or render')]; bl = [x for x in bl if not x.startswith('a compile or render')]; print('\n'.join(no + ['BLOCKED ' + x for x in bl]))
    if bl: return 3
    late = lambda: bool(b.stop_at) and time.strftime('%H:%M') >= b.stop_at; res = dict(cams={}, load=None)
    with K.Client(a, run) as g:
        awake = None
        for _ in range(30):
            try: awake = K.vconsole.Console(port=K.vconsole.PORT, awake=True).connect(); break
            except K.vconsole.ConsoleError: time.sleep(1)
        try:
            cur = g.c.cursor(); g.c.send('map_workshop %s %s' % (K.ADDON, K.MAP)); t0 = time.time()
            while True:
                g.alive(); time.sleep(2)
                if awake: awake.wake(True)
                txt = '\n'.join(g.c.texts(cur))
                if re.search(r'NO_MAP|Failed to mount world vpk', txt): print('THE MAP DID NOT LOAD'); return 4
                if '[cf] mg_coldfront script' in txt and re.search(r'SIGNONSTATE_\w+ -> SIGNONSTATE_FULL|\[cf\] round \d+ start', txt): time.sleep(6); break
                if time.time() - t0 > b.load_wait or late(): print('LOAD TIMEOUT'); return 4
            res['load'] = round(time.time() - t0, 1); print('loaded in %.0f s' % res['load'], flush=True); time.sleep(5); g.cmd('fps_max 0', 'fps_max_tools 0', wait=.2)      # tools mode holds itself at about 30 while another window has the focus
            g.spectate(); g.cmd(*['mat_fullbright 1'] * b.bright); time.sleep(3); print('throttle:', g.throttle(), flush=True)
            for c in cams:
                if late(): print('STOP: the slot ends'); break
                try: p = g.go(c)
                except K.Failed as x:
                    print(c['name'], x, flush=True)
                    if g.pos() is None:      # CS2 hangs: which threads work?
                        T0 = {t.id: t.user_time for t in g.ps.threads()}; time.sleep(4); print('HANG: busy threads (s of 4):', sorted(((round(t.user_time - T0.get(t.id, 0), 2), t.id) for t in g.ps.threads()), reverse=True)[:5], 'cpu', g.ps.cpu_percent(1.0), flush=True); return 5
                    continue
                time.sleep(1.5); w = g.window(c['name'], 3.0) if b.fps else {}; g.cmd('cl_showfps 0', 'cl_drawhud 0', wait=.5); s = g.shot(c['name']); res['cams'][c['name']] = w; print('%-10s %s %s' % (c['name'], json.dumps(w, default=str)[:260], os.path.basename(str(s))), flush=True)
            if b.bots and not late():
                g.cmd('bot_quota_mode normal', 'bot_join_after_player 0', 'bot_quota %d' % b.bots, wait=1); t0 = time.time()
                while time.time() - t0 < b.bot_secs and not late(): g.alive(); time.sleep(2)
                print('bots:', g.bot_count(), flush=True); near = [c for c in cams if c['name'] in ('A_street', 'B_high', 'C_street', 'D_street', 'E_high', 'base_west', 'base_east')] or cams[:3]
                for goal in b.goal.split(',') if b.goal else ['']:              # bot_path_require_reachable_goal: 0 = every path is searched to its end, 1 = only areas the nav build reached from a start
                    if goal: g.cmd('sv_cheats 1', 'bot_path_require_reachable_goal ' + goal, wait=.5); time.sleep(60)      # paths they have already are used up first
                    pre = 'bots%s_' % goal
                    for c in near:
                        if late(): break
                        try:        # a new round puts the camera's player into a team: back to spectator before every picture
                            g.spectate(); g.go(c); time.sleep(1); n = pre + c['name']; res['cams'][n] = w = g.window(n, 5.0); g.shot(n); print(n, json.dumps(w, default=str)[:260], flush=True)
                        except K.Failed as x: print(pre + c['name'], x, flush=True)
                    if goal and not late(): res['walk' + goal] = w = walking(g); print('goal %s: %s, setting now %s' % (goal, w, g.cvar('bot_path_require_reachable_goal')), flush=True)
        finally:
            tx = g.c.texts(0); open(os.path.join(run, 'console.log'), 'w', encoding='utf8').write('\n'.join(tx)); json.dump(res, open(os.path.join(run, 'look.json'), 'w'), indent=1, default=str)
            bad = [l for l in tx if re.search(r'\[cf\]|error|exception|missing|failed|not found|could ?n.t', l, re.I)]; seen = {}
            for l in bad: seen[re.sub(r'\d+', '#', l)[:140]] = seen.get(re.sub(r'\d+', '#', l)[:140], 0) + 1
            print('--- lines worth reading (%d kinds)' % len(seen)); print('\n'.join('%4d x %s' % (n, l) for l, n in sorted(seen.items(), key=lambda v: -v[1])[:70])); print('run:', run)
    return 0


if __name__ == '__main__': sys.exit(main())
