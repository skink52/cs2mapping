"""checks.py: offline checks of a generated mg_coldfront: what the context knows (solids, names, heights) and what the written files hold.

  run(C, vmaps)   -> [(name, ok, value, detail)], also written to <out>/checks.json
ok is True, False (red) or None (yellow: over the aim, under the stop). A red line does not stop the run; run_gen prints the list and --strict makes it the exit code.
All of this is checked offline; none of it says how the map behaves in CS2. AI-generated (Claude) for skink52."""
import collections, json, math, os, re, subprocess, sys
import numpy as np
import ctx as X
import play, play_checks
import shapes as S

HULL, HULL_H, HEAD, STEP = (300.0, 146.0), 105.0, 135.0, 24.0                     # tank, its height, the free height a lane needs, what the tracks climb
MAN = 32.0; TALL = 72.0
BUDGET = {'static props': (5000, 6500), 'world meshes': (2500, 4000), 'networked entities': (1200, 2000), 'materials': (300, 400)}      # DESIGN section 13: aim, stop
SERVER_ONLY = ('info_target', 'info_player_terrorist', 'info_player_counterterrorist', 'func_nav_markup', 'visibility_hint', 'prop_static', 'light_environment',
    'info_map_parameters', 'env_combined_light_probe_volume', 'team_select', 'end_of_match',
               'terrorist_team_intro', 'counterterrorist_team_intro', 'skybox_reference', 'trigger_hurt', 'point_script')      # not counted as networked (estimate)


def short(items, n=8): items = [str(i) for i in items]; return '; '.join(items[:n]) + (' ... %d more' % (len(items) - n) if len(items) > n else '')


# ---------------------------------------------------------------- what the script needs, written out from docs/SCRIPT_PLAN.md section 13
def wanted(C):
    d = C.d; w = {'cf_script': 'point_script', 'cf_params': 'info_map_parameters', 'cf_hud': 'custom_hud_layout'}
    w.update({'cf_hud_%d' % k: 'custom_hud_layout' for k in range(2, play.HUD_COPIES + 1)}); n = play.pool_counts()
    DYN, FX, SND, TGT = 'prop_dynamic', 'info_particle_system', 'point_soundevent', 'info_target'
    for s, b in (('w', d['bases']['west']), ('e', d['bases']['east'])):
        for i in range(len(b['spawns'])): w['cf_spawn_%s_%d' % (s, i + 1)] = TGT
        for i in range(len(b['lobby'])): w['cf_lobby_%s_%d' % (s, i + 1)] = TGT
        for i in (1, 2):
            t = 'cf_tank_%s%d_' % (s, i); w.update({t + q: DYN for q in ('hull', 'turret', 'barrel', 'roof_mg', 'track_l', 'track_r', 'wreck')})
            w.update({t + 'cam': TGT, t + 'dust': FX, t + 'snd': SND, t + 'fire': SND}); w.update({t + q: FX for q in ('thin', 'dark', 'burn', 'death')})
        w.update({'cf_gunship_%s_%s' % (s, q): DYN for q in ('body', 'prop1', 'prop2', 'prop3', 'prop4', 'guns', 'wreck_tail', 'wreck_wing', 'wreck_engine')})
    if play.bikes_on(C):
        for s in 'we':
            for i in (1, 2): b = 'cf_bike_%s_%d_' % (s, i); w.update({b + q: DYN for q in ('body', 'fork', 'wheel_f', 'wheel_r', 'rig_d', 'rig_p', 'fig_d', 'fig_p', 'hit', 'stand')}); w.update({b + 'cam': TGT, b + 'smoke': FX, b + 'snd': SND})
    w.update({'cf_gunship_cam': TGT, 'cf_gunship_smoke': FX, 'cf_gunship_fire': FX}); w.update({'cf_gunship_flare_%d' % i: FX for i in range(1, 7)})
    for f in d['flags']:
        i = f['id'].lower(); w.update({'cf_flag_' + i: TGT, 'cf_pole_' + i: DYN, 'cf_flagcloth_' + i: DYN}); w.update({'cf_flagspawn_%s_%d' % (i, k + 1): TGT for k in range(len(f['spawns']))})
    for i in range(1, len(d['aa']) + 1): w.update({'cf_aa_%d_%s' % (i, q): DYN for q in ('base', 'mount', 'guns', 'belt')}); w['cf_aa_%d_lamp' % i] = 'light_omni2'
    w.update({'cf_%s_%s' % (l['id'], k): 'light_omni2' for l in d['lamps'] for k in ('amber', 'red')})
    ids = [r['id'] for r in d['racks']]; ex = X.PROJECT + '/out/real/layout.json'
    if os.path.exists(ex): ids = [r['id'] for r in json.load(open(ex, encoding='utf8')).get('racks', [])] or ids      # the exporter's ids win: the script reads those
    for r in ids: w['cf_rack_' + r] = DYN; w.update({'cf_rack_%s_t%d' % (r, k): DYN for k in (1, 2, 3)})
    for key, name, cls in (('SHELL', 'shell', DYN), ('ROCKET', 'rocket', DYN), ('MISSILE', 'missile', DYN), ('PICKUP', 'pickup', DYN), ('MINE', 'mine', DYN),
        ('BOOM', 'fx_boom', FX), ('SMOKE', 'fx_smoke', FX), ('MUZZLE', 'fx_muzzle', FX), ('TRACER', 'fx_tracer', DYN)):
        for k in range(1, n[key] + 1):
            w['cf_%s_%d' % (name, k)] = cls
            if name in ('rocket', 'missile') or name == 'shell' and getattr(C, 'own_fx', False): w['cf_%s_%d_trail' % (name, k)] = FX
    if getattr(C, 'own_fx', False): w.update({'cf_fx_shot_%s_%d' % (s, i): FX for s in 'we' for i in (1, 2)}); w.update({'cf_fx_%s_%d' % (n, i): FX for n in ('shotdust', 'shotpave') for i in range(1, 5)})
    for i in range(1, n['TORCH'] + 1): w.update({'cf_fx_torch_%d' % i: FX, 'cf_torch_%d_snd' % i: SND})
    for ev, k in play.sound_pools().items(): w['cf_snd_' + ev] = SND; w.update({'cf_snd3d_%s_%d' % (ev, i): SND for i in range(1, k + 1)})
    w.update({'cf_snd_' + e: SND for e in ('prep', 'go', 'last', 'cap_e', 'cap_w', 'win_e', 'win_w', 'draw')}); return w


def names(C):
    w = wanted(C); have = C.main['names']; miss = [n for n in w if n not in have]; wrong = ['%s is %s' % (n, have[n]) for n in w if n in have and not have[n].startswith(w[n])]
    more = sorted({re.sub(r'\d+', 'n', n) for n in have if n.startswith('cf_') and n not in w})
    yield 'names the script asks for', not miss and not wrong, '%d of %d' % (len(w) - len(miss), len(w)), short(['missing ' + m for m in miss] + wrong)
    yield 'names the script does not know', True, len(more), short(more, 20)


def counts(C):
    d = C.d; k = C.main['keys']; bad = []
    for name, n, pre in (('houses', len(d['buildings']), r'town/(?!gate_room)[^/]+/(body|floor)$'), ('walls', len(d['walls']), r'wall/[^/]+/0$'),
        ('cover', len(d['cover']), r'cover/[^/]+/0$'),
        ('rail cars', len(d['railcars']), r'railcars/[^/]+/0$'), ('roofs over places', len(d['canopies']) - 2, r'canopy/[^/]+$'),
                         ('gate rooms', len(d['rooms']), r'town/gate_room_./floor$'), ('trees', sum(1 for q in C.R.items if q['kind'] == 'tree'), r'tree/\d+$'), ('bridges',
                             len(d['bridges']), r'bridge/[^/]+/deck$'), ('edge clips', len(d['edge']), r'clip/edge/\d+$'), ('stairs down', 4, r'cellar/[^/]+/stair$')):
        got = sum(1 for q in k if re.match(pre, q)); sec, lead = dict(walls=('walls', 'wall/'), cover=('cover', 'cover/')).get(name, (None, None))
        if sec:                                          # a model may stand there instead of the block: any key of its own counts, and what is missing is named
            miss = sorted({q['id'] for q in d[sec]} - {q[len(lead):].split('/')[0] for q in k if q.startswith(lead)})
            if miss: bad.append('%s missing: %s' % (name, ' '.join(miss)))
        elif name == 'roofs over places':
            miss = sorted({q['id'] for q in d['canopies'] if not q['id'].startswith('gate_room')} - {q.split('/')[1] for q in k if q.startswith('canopy/')})
            if miss: bad.append('roofs missing: %s' % ' '.join(miss))
        elif got != n: bad.append('%s %d of %d' % (name, got, n))
    yield 'counts against the layout', not bad, 'all' if not bad else len(bad), short(bad)


# ---------------------------------------------------------------- men
def places(C):
    d = C.d; P = [('base ' + s, q) for s in d['bases'] for q in d['bases'][s]['spawns']] + [('flag ' + f['id'], s['at']) for f in d['flags'] for s in f['spawns']]
    bad, steep = [], []
    for tag, (x, y) in P:
        z = C.stand(x, y); h = C.hits(S.rect((x, y), (MAN + 2, MAN + 2)), z + 2, z + TALL + 4)
        if h or not S.inside(x, y, d['boundary']): bad.append('%s at %d %d: %s' % (tag, x, y, h[0] if h else 'outside'))
        a = [C.surf(x + u, y + v) for u in (-16, 16) for v in (-16, 16)]
        if max(a) - min(a) > 20 or C.R.water[int((y - C.R.y0) / 8), int((x - C.R.x0) / 8)] > z: steep.append('%s at %d %d' % (tag, x, y))
    yield 'spawns and deploy points on free ground', not bad, '%d of %d' % (len(P) - len(bad), len(P)), short(bad)
    yield 'spawns on level dry ground', not steep, len(steep), short(steep)
    bad = [c['at'] for c in d['crash'] if C.hits(S.ngon(c['at'], 150, 12), C.surf(*c['at']) + 20, C.surf(*c['at']) + 300)]
    yield 'crash places open', not bad, len(d['crash']) - len(bad), short(bad)


def doors(C):
    bad = []; n = 0
    for i, b in enumerate(C.d['buildings']):
        p = S.ccw(C.core.poly_of(b)); z = C.R.bz[i]
        for o in b.get('doors') or []:
            n += 1; e = min(range(len(p)), key=lambda k: S.dist(o[0], o[1], [p[k - 1], p[k], p[k]])); a = math.degrees(math.atan2(p[e][1] - p[e - 1][1], p[e][0] - p[e - 1][0]))
            h = C.hits(S.rect(o[:2], (36, 96), a), z + 19, z + 73)
            if h: bad.append('%s at %d %d: %s' % (b['id'], o[0], o[1], h[0]))
            s = max(C.surf(o[0] + u, o[1] + v) for u in (-20, 20) for v in (-20, 20)) - z
            if abs(s) > 18: bad.append('%s at %d %d: ground %+d' % (b['id'], o[0], o[1], s))
    yield 'doors free and level', not bad, '%d of %d' % (n - len(bad), n), short(bad)


# ---------------------------------------------------------------- tanks
def lanes(C):
    bad, rough, n = {}, [], 0
    for r in C.d['tank_routes']:
        ln = [q[:2] for q in r['line']] + ([r['line'][0][:2]] if r.get('loop') else []); q = S.cum(ln); L = q[-1]
        def at(s): return S.at_s(ln, s % L if r.get('loop') else s, q)
        for s in np.arange(0, L, 48.0):
            a, b, m = at(s - 110), at(s + 110), at(s)
            if math.dist(a, b) < 1: continue
            n += 1; box = S.rect(m, HULL, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))); f = [deck(C, *c) for c in box + [m]]; z = max(f)
            h = C.hits(box, z + STEP, z + HEAD, kinds=('world', 'detail'))
            for t in h: bad.setdefault(t, []).append((r['id'], round(m[0]), round(m[1])))
    v = ['%s (%s at %d %d, %d places)' % (t, *w[0], len(w)) for t, w in sorted(bad.items(), key=lambda k: -len(k[1]))]
    yield 'tank lanes free for a hull of 300 x 146 x 105', not bad, '%d places tried' % n, short(v, 10)
    bad = {}                                                                         # streets for tanks beside the routes: things may stand there on purpose, roof posts may not
    for r in C.d['roads']:
        if not r.get('tank'): continue
        ln = [q[:2] for q in r['line']]; q = S.cum(ln)
        for s in np.arange(0, q[-1], 48.0):
            m = S.at_s(ln, s, q); z = deck(C, *m)
            for t in C.hits(S.ngon(m, 100, 8), z + STEP, z + HEAD, kinds=('world', 'detail')):
                if t.endswith(' post'): bad.setdefault(t, '%s (%s at %d %d)' % (t, r['id'], *m))
    yield 'no roof post in a street for tanks', not bad, len(bad), short(list(bad.values()), 10)
    bad = [i for i, p in play.tanks(C) if C.hits(S.rect(p['at'], HULL, p['yaw']), C.surf(*p['at']) + STEP, C.surf(*p['at']) + HEAD, kinds=('world', 'detail'))]
    yield 'tank parks free', not bad, 4 - len(bad), short(bad)
    low = [o['id'] for k in ('walls', 'cover', 'props', 'railcars') for o in C.d[k] if STEP < o['h'] < 44]; yield 'no solid 24 to 44 u high', not low, len(low), short(low)


def deck(C, x, y):
    for p, z, tag in C.floors:
        if callable(z) and S.inside(x, y, p): return z(x, y)
    return C.surf(x, y)


def fire_line(C):
    """no straight shot from a tank in its park to a tank in the other park"""
    T = play.tanks(C); bad = []
    for i, p in T:
        for j, q in T:
            if i[0] != 'w' or j[0] != 'e': continue
            a = np.array((*p['at'], C.surf(*p['at']) + 80)); L = math.dist(p['at'], q['at'])
            for h in (30, 70, 100):
                b = np.array((*q['at'], C.surf(*q['at']) + h)); free = True
                for t in np.arange(260 / L, 1 - 160 / L, 12.0 / L):
                    c = a + (b - a) * t
                    if C.ground(c[0], c[1]) > c[2] or C.hit(c[0], c[1], c[2] - 1, c[2] + 1, 0.5, ('world', 'detail')): free = False; break
                if free: bad.append('%s to %s, %d u over the ground' % (i, j, h))
    yield 'no line of fire from park to park', not bad, len(bad), short(bad)


# ---------------------------------------------------------------- closed?
def closed(C):
    b = C.d['boundary']; bad = []
    for i in range(len(b)):
        L = math.dist(b[i - 1], b[i])
        for s in np.arange(4, L, 16.0):
            x, y = b[i - 1][0] + (b[i][0] - b[i - 1][0]) * s / L, b[i - 1][1] + (b[i][1] - b[i - 1][1]) * s / L; g = C.surf(x, y)
            if not all(C.hit(x, y, z, z + 1, 14, ('clip',)) for z in (g + 1, 700, 1399)): bad.append((round(x), round(y)))
    yield 'play line closed by clips', not bad, '%d gaps' % len(bad), short(bad); bad = []; P = C.cellar['rooms'] + [w['poly'] for w in C.cellar['wells']]
    for i, p in enumerate(P):
        for k in range(len(p)):
            a, c = p[k - 1], p[k]; L = math.dist(a, c); u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
            for s in np.arange(6, L - 4, 8.0):
                x, y = a[0] + u[0] * s + u[1] * 6, a[1] + u[1] * s - u[0] * 6
                if not any(S.inside(x, y, q) for j, q in enumerate(P) if j != i) and not C.hit(x, y, -150, -149, 3, ('world',)): bad.append((round(x), round(y)))
    yield 'cellar walls closed', not bad, '%d gaps' % len(bad), short(bad); bad = []
    for i, h in enumerate(C.d['buildings']):
        if not h.get('enter'): continue
        p = S.ccw(C.core.poly_of(h)); z = C.R.bz[i] + h['h'] - 4
        for k in range(len(p)):
            a, c = p[k - 1], p[k]; L = math.dist(a, c)
            for s in np.arange(16, L - 14, 16.0):
                x, y = a[0] + (c[0] - a[0]) * s / L, a[1] + (c[1] - a[1]) * s / L
                if not C.hit(x, y, z, z + 1, 7, ('world',)): bad.append('%s %d %d' % (h['id'], x, y))
    yield 'house walls closed under the eaves', not bad, '%d gaps' % len(bad), short(bad)


# ---------------------------------------------------------------- the files
def files(C, vmaps):
    d = X.dmx.DMX.load(vmaps[0]); nodes = list(X.G.walk_nodes(X.G.world_of(d))); ents = [c for c in nodes if c.type == 'CMapEntity']
    mesh = [c for c in nodes if c.type == 'CMapMesh']; cls = collections.Counter(X.G.props_of(c).get('classname') for c in ents)
    mats = {m for c in mesh for m in (c.get('meshData').get('materials') or [])}
    vis = [c for c in mesh if not any(m.startswith(X.T) for m in c.get('meshData').get('materials') or [])]; net = sum(n for k, n in cls.items() if k not in SERVER_ONLY)
    got = {'static props': cls['prop_static'], 'world meshes': len(vis), 'networked entities': net, 'materials': len(mats)}
    for k, (aim, stop) in BUDGET.items(): yield 'budget: ' + k, False if got[k] > stop else None if got[k] > aim else True, '%d (aim %d, stop %d)' % (got[k], aim, stop), ''
    live = len(ents) - cls['prop_static']; yield 'entities under 4,000 (static props are baked into the world)', live < 4000, '%d and %d static props' % (live, cls['prop_static']), short(['%s %d' % q for q in cls.most_common(12)], 12)
    miss = sorted(m for m in mats | {X.G.props_of(c).get('model') or '' for c in ents} - {''} if m not in C.pak)
    yield 'materials and models in the install', not miss or C.own, '%d missing' % len(miss), short(miss)
    lo, hi = np.array(C.shell[:3]), np.array(C.shell[3:]); out = []
    for c in mesh:
        st = next(s for s in c.get('meshData').get('vertexData').get('streams') if s.get('semanticName') == 'position')
        v = np.array(st.get('data'), float) + np.array(c.get('origin') or (0, 0, 0), float)
        if (v.min(0) < lo - .5).any() or (v.max(0) > hi + .5).any(): out.append((c.get('meshData').get('materials') or ['?'])[0].split('/')[-1])
        if not np.isfinite(v).all(): out.append('not a number')
    out += [X.G.props_of(c).get('targetname') or X.G.props_of(c).get('classname') for c in ents if (np.array(c.get('origin')) < lo - .5).any() or (np.array(c.get('origin')) > hi + .5).any()]
    yield 'all inside the sky box', not out, len(out), short(out)


def flicker(C, vmaps):
    """two materials in one plane, looking the same way: they flicker in the game. planes.part has moved what it could before the file was written"""
    import planes
    for v in vmaps:
        F = planes.fights(X.dmx.DMX.load(v), C.surf if v.endswith('/%s.vmap' % X.NAME) else None)
        yield 'two materials in one plane, ' + os.path.basename(v), not F, len(F), short(['%s/%s %d u2 at %s' % q for q in F], 10)


def parked(C):
    """no vehicle inside a wall or closer to one than 8 u"""
    bad = []; W = {w['id'] for k in ('walls', 'buildings') for w in C.d[k]}                     # what else stands close by is the layout's own order: queues, trees
    for tag, p, z0, z1 in getattr(C, 'vehicles', ()):
        t = [q for q in C.hits(S.grow(p, 7.5), z0, z1, skip=(tag,)) if q in W]
        if t: bad.append('%s by %s' % (tag, ', '.join(sorted(set(t))[:3])))
    yield 'vehicles 8 u clear of walls', not bad, '%d of %d' % (len(getattr(C, 'vehicles', ())) - len(bad), len(getattr(C, 'vehicles', ()))), short(bad)


def refused(C):
    red = [n for n in C.notes if n.startswith('RED')] + C.bad; yield 'shapes the writer refused, places a pass could not fill', not red, len(red), short(red)


def tool(C, name, args, good=(0,)):
    e = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2')
    r = subprocess.run([sys.executable] + args, capture_output=True, text=True, encoding='utf8', errors='replace', env=e, creationflags=0x4000 if os.name == 'nt' else 0,
        timeout=600)
    with open('%s/log_%s.txt' % (C.out, name.replace(' ', '_')), 'w', encoding='utf8') as f: f.write(r.stdout + r.stderr)
    return r.returncode in good, r


def outside_tools(C, vmaps):
    for v in vmaps:
        n = os.path.basename(v); ok, r = tool(C, 'digest ' + n, [X.REPO + '/tools/mapdigest.py', v, '--summary'])
        yield 'mapdigest opens ' + n, ok, 'exit %d' % r.returncode, short(r.stderr.strip().splitlines()[-1:])
        ok, r = tool(C, 'mesh ' + n, [X.REPO + '/create/check_mesh.py', v])
        yield 'check_mesh ' + n, ok, 'exit %d' % r.returncode, short((r.stdout.strip().splitlines() or [''])[-1:])
    ok, r = tool(C, 'sanity', [X.REPO + '/tools/mapsanity.py', vmaps[0], '--mode', 'minigame', '--min-spawns', '32'])
    L = [q for q in r.stdout.splitlines() if re.match(r'\s*(error|warn|ERROR|WARN|FAIL)', q)]
    yield 'mapsanity', ok, 'exit %d' % r.returncode, short(L or r.stdout.strip().splitlines()[-4:], 6)


def solid(C, vmaps):
    """solid_*: what one sees and would bump into stops a man (solids.py), read from the finished file"""
    import solids
    yield from solids.check(C, vmaps)
    import swap2
    yield from swap2.check(C, vmaps)


def run(C, vmaps, tools=True):
    out = []; groups = [names(C), counts(C), places(C), doors(C), lanes(C), fire_line(C), closed(C), play_checks.run(C), refused(C), parked(C), flicker(C, vmaps), files(C, vmaps)] + [g(C, vmaps) for g in GROUND] + ([outside_tools(C, vmaps)] if tools else []) + [solid(C, vmaps)]
    for g in groups:
        try: out += [(n, ok if ok is None else bool(ok), str(v), str(t)) for n, ok, v, t in g]
        except Exception as e: out.append(('check stopped: ' + getattr(g, '__name__', '?'), False, type(e).__name__, str(e)[:300]))
    with open(C.out + '/checks.json', 'w', encoding='utf8') as f: json.dump([dict(name=n, ok=o, value=v, detail=t) for n, o, v, t in out], f, indent=1)
    return out


# ---------------------------------------------------------------- the ground (job `ground`, 1 Jan 2027): measured on the written file by ground_check.py
def ground_joints(C, vmaps):
    """bridges, fords, level crossings, river stairs: does one surface go on where the other ends?"""
    import ground_check as GC
    C.gc_world = GC.World(vmaps[0]); J = GC.joints(C, C.gc_world); bad = [q for q in J if not q['ok']]
    with open(C.out + '/joints.json', 'w', encoding='utf8') as f: json.dump(J, f, indent=1)
    yield 'joints of bridges, fords, crossings and stairs', not bad, '%d of %d, worst step %.1f u' % (len(J) - len(bad), len(J), max(q['step'] for q in J)), short(['%s step %.1f gap %.0f at %s' % (q['id'], q['step'], q['gap'], q['at']) for q in bad], 12)


def ground_faces(C, vmaps):
    """near a way no face of the terrain longer than 64 u"""
    import ground_check as GC
    W = getattr(C, 'gc_world', None) or GC.World(vmaps[0]); f = GC.faces(C, W)
    yield 'terrain faces over 64 u within 400 u of a way', None if f['over'] else True, '%d of %d near, %d in all, longest %.0f u' % (f['over'], f['near'], f['faces'], f['longest']), ''
    yield 'size of the map', f['meshes'] <= 4000, '%d meshes, %d vertices, %d triangles' % (f['meshes'], f['vertices'], f['triangles']), ''; C.gc_world = None


def ground_seams(C, vmaps):
    """every border of two pavings has an edge, and the snow is the same on both sides of a border"""
    if not hasattr(C.sheet, 'kept') or not hasattr(C.sheet, 'W'): return
    import ground_check as GC
    bare, jump = GC.seams(C); yield 'borders of two pavings without an edge', None if bare else True, '%d, %d u' % (len(bare), sum(q['length'] for q in bare)), short(['%s %s at %d %d, %d u' % (q['kind'], '/'.join(q['pair']), *q['at'], q['length']) for q in bare], 10)
    yield 'snow the same on both sides of a border', bool((jump < .02).all()), 'largest jump %.2f' % jump.max(), ''


GROUND = (ground_joints, ground_faces, ground_seams)
