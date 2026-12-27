"""test_town.py: the parts are closed shapes, and the town stands with whole, damaged and ruined houses, twice the same.

  python test/gen/test_town.py        about 3 minutes; builds in memory only, writes nothing into the project
AI-generated (Claude) for skink52."""
import hashlib, math, os, re, sys, time
os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)) + '/tools/gen')
import numpy as np
import ctx as X, shapes as S, vmesh
import ground, town, play, light
import town_parts as T, town_house as H, town_cover as O

BIG = ('church', 'S1', 'B1')                              # three large open houses with walls, floors and stairs may take more; the whole town stays under 0.4 M
OUT = X.GEN + '/town/test'; n_ok = n_bad = 0; P = T.P


def say(ok, what, more=''):
    global n_ok, n_bad
    n_ok += bool(ok); n_bad += not ok; print('  %-4s %s%s' % ('ok' if ok else 'FAIL', what, '  | ' + str(more)[:300] if more and not ok else ''), flush=True)


def closed(what, *shapes):
    e = [P.check(s[:3]) for s in shapes]; say(not any(e), what, [q for q in e if q][:2])


def parts():
    p = S.rect((40, 60), (260, 220), 23); sd = T.Side(p[0], p[1], 5.0); f = O.Fr((3, 4), 37, 2); import random; r = random.Random(1)
    closed('slab with a door, two windows and a slit', T.slab(sd, 12, 0, 150, [(60, 56, 0, 104), (150, 48, 46, 100), (220, 24, 46, 72)], 'plaster', 'slab')[0])
    closed('slab with an opening right in a corner', T.slab(sd, 12, 0, 150, [(10, 20, 46, 100)], 'plaster', 'slab')[0])
    closed('round and pointed arch', *T.arch(sd, 100, 80, 130, 40, 12, 'rubble'), *T.arch(sd, 100, 40, 130, 32, 12, 'rubble', True))
    closed('sacks, wheels, logs, cans', f.bag(0, 0, 0, 34, 20, 12, 'sack', r), f.disc(0, 30, -4, 4, 27, 'tyre' if 'tyre' in X.MATS else 'soot'), f.roll(-50, 50, 0, 10, 10, 'log'),
        f.can(0, 0, 0, 12, 34, 'iron'))


def build(change=None):
    """town in memory: (context, {mesh key: (v, f, m)}, digest)"""
    C = X.Ctx(out=OUT, look='grey', log=lambda s: None); X.polite()
    if change: change(C)
    rec = {}; last = []; h = hashlib.sha256(); keep = vmesh.polymesh_open, vmesh.mesh_node
    def poly(v, f, m, **kw): last[:] = [(np.array(v, float), f, m)]; return None
    def node(_, *a, key=None, **kw):
        rec[key] = last[0]; h.update(repr((key, last[0][0].round(4).tolist(), last[0][1], last[0][2], sorted(kw.items(), key=str))).encode()); return None
    vmesh.polymesh_open, vmesh.mesh_node = poly, node; C.prop = lambda *a, **k: h.update(repr((a, sorted(k.items(), key=str))).encode())
    try:
        for q in (town, play, light, ground): q.plan(C)
        town.build(C)
    finally: vmesh.polymesh_open, vmesh.mesh_node = keep
    return C, rec, h.hexdigest()


def look(C, rec, what):
    red = [q for q in C.notes if q.startswith('RED')]; say(not red, what + ': no red note', red); say(not C.bad, what + ': no refused shape', C.bad)
    tri = {}; far = 0
    for k, (v, f, m) in rec.items():
        g = k.split(':')[-1]; b = re.search(r'town/([^/]+)/', k); n = sum(len(q) - 2 for q in f)
        if b: q = b[1] + (' rooms' if '/rooms/' in k else ''); tri[q] = tri.get(q, 0) + n      # what stands inside is counted by itself
        if not all(str(q).startswith(X.T) for q in m): far = max(far, max(float(np.ptp(v[q], 0).max()) for q in f))
    idle = [k for k, (v, f, m) in rec.items() if len({i for q in f for i in q}) != len(v)]
    say(not idle, what + ': no corner without a face (hangs the map load)', idle[:5])
    big = {k: n for k, n in tri.items() if n > (10000 if k in BIG else 7500)}; say(not big, what + ': no house over 7,500 triangles', big); say(far <= 513, what + ': no huge face', far)
    miss = [b['id'] for b in C.d['buildings'] if b['id'] not in tri]; say(not miss, what + ': every building stands', miss)
    shut = []
    for b in C.d['buildings']:
        if b.get('state') == 'ruin': continue
        for d in b.get('doors') or []:
            if d[2] >= 40 and not b.get('enter'): continue
            g = C.surf(d[0], d[1]); r = S.rect(d[:2], (30, 30), b.get('yaw', 0))
            if d[2] >= 40 and C.hits(r, g + 20, g + 70): shut.append((b['id'], d[:3], C.hits(r, g + 20, g + 70)[:2]))
    say(not shut, what + ': every door is a hole men fit through', shut)


def rooms(C, what):
    """the furniture of town_rooms.py against rules read a second time: nothing in a way kept free, everybody still gets everywhere, nothing through the ceiling"""
    import town_rooms as RM, room_sets as Q, copy
    furn = [k for k, s in enumerate(C.solids) if s[3].endswith(' furniture')]; inner = {F.id for F in C.room_floors}; bad = []
    for k in furn:
        p, z0, _, tag, _ = C.solids[k]; own = tag.split(' ')[0]; up = any(F.id == own and (F.upper or F.deep) and abs(F.z - z0) < 2 for F in C.room_floors)
        for j in C._near(C._khash, S.bounds(p)):
            q, t = C.keep[j]
            if not up and (t.startswith(('deploy', 'flag', 'rack', 'base spawn', 'free corner')) or t.startswith('door') and t != 'door ' + own) and S.touch(S.grow(p, -.6), q): bad.append((tag, t))
            if t == 'walk' and not up and S.touch(p, S.grow(q, -13)): bad.append((tag, t))
    say(len(furn) > 60 and not bad, what + ': %d pieces of furniture, none where men deploy, walk or take a rack' % len(furn), bad[:4])
    E = copy.copy(C); E.solids = [s if k not in set(furn) else ([(9e6, 9e6), (9e6 + 1, 9e6), (9e6, 9e6 + 1)],) + tuple(s[1:]) for k, s in enumerate(C.solids)]; cut = []
    for d in C.inner:
        for up in (False, True)[:len(d['high'])]:
            a, b = [RM.Floor(c, None, d, up).walk for c in (E, C)]; b.points = a.points; now = b.state(b.d)      # the same places, without and with the furniture
            if not (a.now[0] <= now[0] and a.now[1] <= now[1]): cut.append((d['id'], up, len(a.now[0]), len(now[0]), len(a.now[1]), len(now[1])))
    say(not cut, what + ': with the furniture in men still get from every door, stair and window to every other one', cut)
    say({r['id'] for r in C.room_report} <= set(Q.JOBS) and inner >= {b['id'] for b in C.d['buildings'] if b.get('enter') and b.get('state') != 'ruin' and b['id'] != 'church'}, what + ': every place men can enter has its job', sorted({b['id'] for b in C.d['buildings'] if b.get('enter')} - inner))
    import notices; rail = [(P.R.key, n) for P, n, z in C.papers if P.R.rail and abs(z - P.R.rail) < notices.CELL[n][3] / 2 + 1.4 or z - notices.CELL[n][3] / 2 < 6 or z + notices.CELL[n][3] / 2 > P.R.F.high - 4]
    say(len(C.papers) > 40 and not rail, what + ': %d papers, none across a rail or into floor and ceiling' % len(C.papers), rail)
    high = [(r.key, n) for F in C.room_floors for r in F.rooms for n, _, h in r.sets if h > F.high]; say(not high, what + ': nothing taller than its room', high)


def war(C):
    """every third closed house damaged, every fifth a ruin, two enterable ones hit as well; one ruin with its own walls and rubble"""
    k = 0
    for b in C.d['buildings']:
        b.pop('state', None); k += 1
        if b['id'] in H_SPECIAL: continue
        if k % 5 == 0 and not b.get('enter'): b['state'] = 'ruin'
        elif k % 3 == 0: b['state'] = 'damaged'
    b = next(q for q in C.d['buildings'] if q.get('state') == 'ruin'); p = [tuple(map(float, q[:2])) for q in H.house(C, C.d['buildings'].index(b))[1]]; c = S.centre(p)
    b['ruin'] = dict(walls=[dict(line=[p[0], p[1], p[2]], h=150.0), dict(line=[p[3], p[0]], h=60.0)], rubble=[dict(poly=S.rect(c, (80, 60), 20), h=22.0)])


H_SPECIAL = ('church', 'church_tower', 'D_roundhouse'); t0 = time.time(); parts(); a = build(); look(*a[:2], 'as designed'); rooms(a[0], 'as designed'); print('  %.0f s' % (time.time() - t0), flush=True)
b = build(); say(a[2] == b[2], 'two builds are the same', (a[2][:12], b[2][:12])); del b; print('  %.0f s' % (time.time() - t0), flush=True)
c = build(war); print('  states:', {s: sum(q.get('state', 'whole') == s for q in c[0].d['buildings']) for s in ('whole', 'damaged', 'ruin')}); look(*c[:2], 'after the shelling'); rooms(c[0], 'after the shelling')
c = build(lambda C: [q.pop('state', None) for q in C.d['buildings']]); look(*c[:2], 'layout without states')
print('%d ok, %d failed, %.0f s' % (n_ok, n_bad, time.time() - t0)); sys.exit(bool(n_bad))
