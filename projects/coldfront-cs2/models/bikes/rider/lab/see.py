"""see.py: hidden look at mg_cfr2_rider: pictures of the swinging bar and frame times.   python turn.py rider -- python lab/tools/desk.py --name cfr2 -- python see.py <steps.txt> <out>      AI-generated (Claude) for skink52.
steps: "cfr ..." | "cam x y z pitch yaw" (eye) | "shot name" | "sleep s" | "fps tag" | other console words"""
import os, re, sys, time, types, shutil
sys.dont_write_bytecode = True; os.environ['K4_ADDON'] = 'mg_cfr2_rider'; P = os.path.abspath(os.path.dirname(__file__) + '/../../../..'); sys.path[:0] = [P + '/lab/tools', 'C:/source1/cs2mapping/create']
import k4game as K
K.MAP = 'mg_cfr2_rider'; K.W, K.H = 1600, 900; steps, out = sys.argv[1:3]; run = out + '/rider_' + time.strftime('%H%M%S'); [shutil.rmtree(os.path.join(out, d), ignore_errors=True) for d in (os.listdir(out) if os.path.isdir(out) else []) if d.startswith('rider_')]; os.makedirs(run)
a = types.SimpleNamespace(exe=None, rt=False, dx11=True, port=29311, game_port=27115, allow_busy=True, out=run); bl, no = K.preflight(a); bl = [x for x in bl if not x.startswith('a compile or render')]; print('\n'.join('BLOCKED ' + x for x in bl), flush=True)
if bl: sys.exit(3)
with K.Client(a, run) as g:
    aw = None
    for _ in range(30):
        try: aw = K.vconsole.Console(port=K.vconsole.PORT, awake=True).connect(); break
        except K.vconsole.ConsoleError: time.sleep(1)
    try:
        cur = g.c.cursor(); g.c.send('map_workshop mg_cfr2_rider mg_cfr2_rider'); t0 = time.time(); ok = False
        while time.time() - t0 < 180 and not ok: g.alive(); time.sleep(2); aw and aw.wake(True); ok = bool(re.search(r'\[cfr\] bikes|ChangeTeam\(\) CTMDBG', '\n'.join(g.c.texts(cur))))
        print('loaded', ok, round(time.time() - t0), flush=True); time.sleep(8); g.cmd('sv_cheats 1', 'bot_quota 0', 'mp_warmup_end', 'fps_max 0', wait=1); time.sleep(3); g.spectate(); time.sleep(1)
        for l in open(steps, encoding='utf8').read().split('\n'):
            l = l.strip(); g.alive()
            if not l or l[0] == '#': continue
            if l.startswith('sleep '): time.sleep(float(l[6:]))
            elif l.startswith('shot '):
                g.cmd('cl_drawhud 0', 'cl_showfps 0', 'r_drawviewmodel 0', wait=.1); q = g.shot(l[5:]); q and os.path.exists(str(q)) and shutil.copy2(str(q), out + '/' + l[5:] + '.jpg'); print('shot', l[5:], bool(q), flush=True)
            elif l.startswith('fps '): r = g.window(l[4:], 4.0); print('FPS', l[4:], {k: r.get(k) for k in ('last60', 'last240', 'last1000', 'avg_ms', 'p99_ms')}, flush=True)
            elif l.startswith('cam '):
                x = [float(v) for v in l[4:].split()]
                try: g.go(dict(name='c', eye=x[:3], ang=x[3:5]))
                except K.Failed as e: print(e, flush=True)
            else:
                n = g.c.cursor(); g.cmd(l, wait=.35); [print(' ', t.strip()[:240], flush=True) for t in g.c.texts(n) if '[cfr]' in t]
    finally: open(out + '/console.log', 'w', encoding='utf8').write('\n'.join(g.c.texts(0)))
