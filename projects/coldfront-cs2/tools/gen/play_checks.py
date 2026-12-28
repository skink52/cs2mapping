"""play_checks.py: offline checks of what play.py and light.py write (called by checks.run; one test each in test/gen/test_play.py).

Every check takes C after the build and gives (name, ok, value, detail) like the ones in checks.py. Checked offline only. AI-generated (Claude) for skink52."""
import json, math, os, re
import numpy as np
import ctx as X
import light, play, play_clips, play_nav, play_sky, play_sound, town_way
import shapes as S

SOLID = ('world', 'detail')


def short(q, n=8): q = [str(i) for i in q]; return '; '.join(q[:n]) + (' ... %d more' % (len(q) - n) if len(q) > n else '')


def ents(C, cls=None, pre=''):
    """(name, class, origin, properties) of what the main map holds"""
    if getattr(C, 'main_ents', None) is None: C.main_ents = [n for n in X.vmaplib.new_children if n.type == 'CMapEntity']
    for e in C.main_ents:
        p = X.G.props_of(e); n = p.get('targetname') or ''
        if (cls is None or p.get('classname') == cls) and n.startswith(pre): yield n, p.get('classname'), tuple(e.get('origin')), p


# ---------------------------------------------------------------- places
def scenes(C):
    bad = []
    for cls, at, box in C.scenes:
        r = play.SCENE_ROOM[cls]; q = (at[0] + r[0], at[1] + r[1], at[0] + r[2], at[1] + r[3])
        if q[0] < box[0] + 8 or q[1] < box[1] + 8 or q[2] > box[3] - 8 or q[3] > box[4] - 8: bad.append(cls + ' runs into a wall')
        if abs(at[2] - box[2] - (7 if cls == 'team_select' else 0)) > .1: bad.append(cls + ' at the wrong height')
        n = sum(1 for b in C.d['bases'].values() for l in b['lobby'] if q[0] - 16 < l[0] < q[2] + 16 and q[1] - 16 < l[1] < q[3] + 16)
        if n: bad.append('%s: %d lobby spawns in the picture' % (cls, n))
    yield 'team select, intro and end places have their room', not bad and len(C.scenes) == 4, '%d of 4' % (len(C.scenes) - len(bad)), short(bad)


def waiting(C):
    """the waiting rooms (play.briefing): few enough props, none within 40 of a man's place or in the room a picture place needs, at most four lamps"""
    import props_in, room_sets as Q
    size = {'models/%s.vmdl' % p: Q.facts()[n][:2] for n, (p, _) in Q.PROPS.items() if n in Q.facts()}; size.update({o['model']: (o['lo'], o['hi']) for o in props_in._OWN.values()}); bad = []; most = 0; next(ents(C), None)
    for (s, b), men in zip(C.lobbies, [q['lobby'] for q in C.d['bases'].values()]):
        E = [(p, at, e) for e in C.main_ents for p in [X.G.props_of(e)] for at in [e.get('origin')] if all(b[k] - 1 < at[k] < b[k + 3] + 1 for k in range(3))]; props = [q for q in E if q[0].get('classname') == 'prop_static']; most = max(most, len(props))
        if len(props) > 60: bad.append('%s: %d props' % (s, len(props)))
        if sum(q[0].get('classname').startswith('light_') for q in E) > 4: bad.append(s + ': more than four lamps')
        keep = [(S.rect(q[:2], (80, 80)), 'a man') for q in men] + [([(at[0] + r[i], at[1] + r[j]) for i, j in ((0, 1), (2, 1), (2, 3), (0, 3))], c) for c, at, box in C.scenes if tuple(box) == tuple(b) for r in [play.SCENE_ROOM[c]]]
        for p, at, e in props:
            m = p.get('model')
            if m not in size: bad.append('%s: no size known of %s' % (s, m)); continue
            (x0, y0, _), (x1, y1, _) = size[m][0], size[m][1]; k = e.get('scales')[0]; a = math.radians(e.get('angles')[1]); f = [(at[0] + (x * math.cos(a) - y * math.sin(a)) * k, at[1] + (x * math.sin(a) + y * math.cos(a)) * k) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
            bad += ['%s: %s in the room of %s' % (s, m.split('/')[-1][:-5], w) for q, w in keep if S.touch(f, q)]
    yield 'waiting rooms: props clear of the men and the picture places', not bad, '%d props at most, %d allowed' % (most, 60), short(sorted(set(bad)))


def zones(C):
    """the base zone (data for the script): every base spawn, both parks and the repair place of the side inside it, none of its corners outside the play line"""
    bad = []; P = play.tanks(C)
    for side, b in C.d['bases'].items():
        s = play.SIDES[side]; z = b['kill_zone']['poly']
        bad += ['%s spawn %d %d' % (s, *q[:2]) for q in b['spawns'] if not S.inside(*q[:2], z)] + ['park ' + i for i, p in P if i[0] == s and not S.inside(*p['at'], z)]
        bad += ['repair ' + r['id'] for r in C.d['repair'] if r['id'] == 'repair_' + s and not S.inside(*r['at'], z)]
        bad += ['corner %d %d of %s' % (*q, s) for q in z if S.dist(*q, C.d['boundary']) > 40]
        bad += ['%s gap %d %d not on the edge' % (s, *g[:2]) for g in b['kill_zone'].get('gaps', []) if S.edge_dist(*g[:2], z) > 60]
        other = [q for k, o in C.d['bases'].items() if k != side for q in o['spawns']]; bad += ['enemy spawn in ' + s for q in other if S.inside(*q[:2], z)]
    yield 'kill zones hold their own base and nothing else', not bad, len(bad), short(bad)


def parts(C):
    """every part of tank, gunship and gun hangs where models/*/parts.json says"""
    bad = []; at = {n: (o, p) for n, _, o, p in ents(C)}; J = lambda k: json.load(open('%s/models/%s/parts.json' % (X.PROJECT, k), encoding='utf8'))
    T, G, A = [J(k).get('models', J(k)) for k in ('tanks', 'gunships', 'aa')]
    def rel(n, root, yaw):
        a, b = at[n][0], at[root][0]
        c, s = math.cos(math.radians(-yaw)), math.sin(math.radians(-yaw))
        x, y = a[0] - b[0], a[1] - b[1]; return x * c - y * s, x * s + y * c, a[2] - b[2]
    for i, p in play.tanks(C):
        for q, m in T['cf_tank_' + i[0]]['parts'].items():
            if q in ('hull', 'wreck'): continue
            r = rel('cf_tank_%s_%s' % (i, q), 'cf_tank_%s_hull' % i, p['yaw'])
            if math.dist(r, m['pivot_hull']) > .3: bad.append('%s %s at %s, model says %s' % (i, q, [round(v, 1) for v in r], m['pivot_hull']))
    for n, a in enumerate(C.d['aa'], 1):
        for q in ('mount', 'guns', 'belt'):
            z = at['cf_aa_%d_%s' % (n, q)][0][2] - at['cf_aa_%d_base' % n][0][2]; w = A['cf_aa_w']['parts'][q]['pivot'][2]
            if abs(z - w) > .3: bad.append('gun %d %s at %.0f, model says %.0f' % (n, q, z, w))
        if at['cf_aa_%d_belt' % n][1].get('parentname') != 'cf_aa_%d_guns' % n: bad.append('belt %d not on its gun' % n)
    for s in 'we':
        want = G['cf_gunship_' + s]['parts']['prop'].get('pivots'); got = [rel('cf_gunship_%s_prop%d' % (s, k), 'cf_gunship_%s_body' % s, 0) for k in range(1, 5)]
        if want and any(min(math.dist(g, w) for w in want) > 1 for g in got): bad.append('gunship %s propellers off their hubs' % s)
    yield 'parts hang where the models say', not bad, '%d off' % len(bad), short(bad)


def lamps(C):
    bad = []; at = {n: o for n, _, o, _ in ents(C, 'light_omni2')}
    for i, q, want in C.lamp_at:
        t = C.hit(q[0], q[1], q[2] - 4, q[2] + 4, 4, SOLID)
        if t: bad.append('%s inside %s' % (i, t))
        if not (-60 < q[2] - want < 220): bad.append('%s at %d, the layout says %d' % (i, q[2], want))
        if any('cf_%s_%s' % (i, k) not in at for k in ('amber', 'red')) or at['cf_%s_amber' % i] != at['cf_%s_red' % i]: bad.append(i + ' has no pair')
    on = [n for n, _, _, p in ents(C, 'light_omni2', 'cf_') if p.get('enabled') != '0' or p.get('clientSideEntity') != '0']; bad += [n + ' burns at the start or lives on the client' for n in on]
    yield 'lamps in free air, two states, off at the start', not bad and len(C.lamp_at) == len(C.d['lamps']), '%d of %d' % (len(C.lamp_at) - len(bad), len(C.d['lamps'])), short(bad)


def racks(C):
    """a man can reach the rack from the ground in front of it, and the tubes stand on it"""
    bad = []
    for r in C.d['racks']:
        x, y = r['at']; z = C.stand(x, y); ok = 0
        for k in range(16):
            a = k * math.pi / 8; p = (x + 56 * math.cos(a), y + 56 * math.sin(a)); f = C.stand(*p); ok += abs(f - z) < 40 and not C.hit(*p, f + 20, f + 70, 16)
        if ok < 4: bad.append('%s: %d of 16 sides free' % (r['id'], ok))
    yield 'racks can be reached', not bad, '%d of %d' % (len(C.d['racks']) - len(bad), len(C.d['racks'])), short(bad)


# ---------------------------------------------------------------- limits
def roofs(C):
    """no roof, wall top or wagon top is a place to stand (DESIGN section 6): every such top from tops() has a clip over it that ends higher than anybody jumps"""
    have = {}
    for q, a, b, tag in C.clipped:
        B = S.bounds(q); [have.setdefault((i, j), []).append((q, a, b)) for i in range(int((B[0] - 16) // 256), int((B[2] + 16) // 256) + 1)
                for j in range(int((B[1] - 16) // 256), int((B[3] + 16) // 256) + 1)]
    decks = [(town_way.plan(w), w['floor'] - 24.0) for w in C.d.get('sky_ways', [])] + [(S.ccw(C.core.poly_of(q)), (float(q['z']) if 'z' in q else C.surf(*S.centre(C.core.poly_of(q))) + q['clear']) - 1.5) for q in C.d['canopies'] if q['id'].startswith('gate_room')]; lid = lambda x, y, z: min([z + 150] + [f for q, f in decks if f > z and S.dist(x, y, q) < 24])      # under a covered way the clip fills all there is
    near = lambda x, y: have.get((int(x // 256), int(y // 256)), ()); over = lambda x, y, z: any(a <= z + 2 and b >= lid(x, y, z) and S.dist(x, y, q) < 2 for q, a, b in near(x, y))
    bad = []; n = 0
    for q, a, _, tag in play_clips.tops(C):
        n += 1; pts = [S.centre(q)] + [((p[0] * 3 + S.centre(q)[0]) / 4, (p[1] * 3 + S.centre(q)[1]) / 4) for p in q]
        if not all(over(*p, a) for p in pts): bad.append('%s at %d %d' % (tag, *S.centre(q)))
    yield 'no roof, wall or wagon top to stand on', not bad, '%d of %d' % (n - len(bad), n), short(bad)
    # a clip over a top must not close a way men walk: doors, stairs, streets under it
    bad = []; W = [('base ' + k, q[:2]) for k, b in C.d['bases'].items() for q in b['spawns']] + [('flag ' + f['id'], s['at']) for f in C.d['flags'] for s in f['spawns']]
    W += [('path', S.at_s(l['line'], s)) for l in C.d['nav']['strips'] for s in np.arange(0, S.cum(l['line'])[-1], 64)]
    for tag, (x, y) in W:
        z = C.stand(x, y)
        if z > -500 and any(a < z + 72 and b > z + 20 and S.dist(x, y, q) < 14 for q, a, b in near(x, y)) and not C.hit(x, y, z + 20, z + 72, 14, SOLID): bad.append('%s at %d %d' % (tag, x, y))
    yield 'clips over tops leave the paths free', not bad, len(bad), short(bad)


def stairs(C):
    """the ramp clip covers every step edge and never stands more than one step over a tread"""
    bad = []
    for k, lo, hi, w, z0, z1, n in C.ramps:
        v = np.array(play_clips.ramp(lo, hi, w, z0, z1, n)[0]); L = math.dist(lo, hi); u = ((hi[0] - lo[0]) / L, (hi[1] - lo[1]) / L); s = (v[:, 0] - lo[0]) * u[0] + (v[:, 1] - lo[1]) * u[1]
        top = {round(float(a), 2): max(v[np.abs(s - a) < .5, 2]) for a in s}; a = sorted(top); h, r = (z1 - z0) / n, L / n
        for i in range(n):
            e = np.interp(r * i, a, [top[q] for q in a]) - (z0 + h * (i + 1))
            if not -.6 < e < h + .6: bad.append('%s step %d: %+.1f' % (k, i + 1, e)); break
        if h > 18: bad.append('%s: steps of %.1f' % (k, h))
    want = sum(1 for b in C.d['buildings'] if b.get('enter') and b.get('upper') and b['inside']['stair']['form'] == 'straight') + len(C.cellar['wells']) + len(C.d.get('outer_stairs', []))
    yield 'ramp clips on the straight stairs', not bad and len(C.ramps) == want, '%d of %d' % (len(C.ramps) - len(bad), want), short(bad)


def throws(C):
    n = sum(1 for k in (C.main['keys'] if hasattr(C, 'main') else C._n) if k.startswith('clip/grenade/'))
    yield 'grenade clip behind the play line', n == len(C.d['edge']), '%d of %d' % (n, len(C.d['edge'])), ''


# ---------------------------------------------------------------- bots
def nav(C):
    e = play_nav.estimate(C)
    yield 'nav: walkable cells for bots (stop 75,000 = 13,500 areas)', \
        False if e['cells'] > play_nav.STOP else None if e['cells'] > .95 * play_nav.STOP else True, \
        '%d = about %d areas' % (e['cells'], e['areas']), ''
    yield 'nav: flags and bases in one piece', not e['cut_off'] and e['share'] > .97, '%.1f %%' % (100 * e['share']), short(e['cut_off'])
    P = [('flag ' + f['id'], f['at']) for f in C.d['flags']] + [('deploy ' + f['id'], s['at']) for f in C.d['flags'] for s in f['spawns']] + [('seed', q)
            for q in play_nav.seeds(C)] + [('spawn', q[:2]) for b in C.d['bases'].values() for q in b['spawns']]
    P += [('path', S.at_s(l['line'], s)) for l in C.d['nav']['strips'] for s in np.arange(0, S.cum(l['line'])[-1], 48)]; bad = {}; R = np.array(C.nav_rects)
    for t, (x, y) in P:
        if ((R[:, 0] < x) & (R[:, 2] > x) & (R[:, 1] < y) & (R[:, 3] > y)).any(): bad.setdefault(t, []).append('%s at %d %d' % (t, x, y))
    hard = [v for k, q in bad.items() if not k.startswith('deploy') for v in q]
    yield 'nav: no NONAV box over a flag, a seed, a base spawn or a bot path', not hard, len(hard), short(hard)
    low = []
    for i, q, z in C.nav_up:
        g = [C.ground(x, y) for x in np.linspace(q[0], q[2], 9) for y in np.linspace(q[1], q[3], 9)]
        if max(g) + 60 > z: low.append('%s: ground %d, box from %d' % (i, max(g), z))
    yield 'nav: boxes over first floors stay off the street', not low, len(low), short(low)


# ---------------------------------------------------------------- sound
def sound(C):
    """no more than eight loops near one man (DESIGN section 11), tried on a 200 u grid; nothing sits inside a solid"""
    b = S.bounds(C.d['boundary']); GX, GY = np.meshgrid(np.arange(b[0], b[2], 200.0), np.arange(b[1], b[3], 200.0))
    n = sum((np.hypot(GX - at[0], GY - at[1]) < r * play_sound.NEAR).astype(int) for _, _, r, at in C.loops)
    yield 'loops near one man', int(n.max()) <= play_sound.MOST, '%d at most (limit %d)' % (n.max(), play_sound.MOST), ''
    bad = ['%s in %s' % (q[0], t) for q in C.loops + C.scapes for t in [C.hit(*q[3][:2], q[3][2] - 3, q[3][2] + 3, 3, SOLID)] if t]; yield 'sound places in free air', not bad, len(bad), short(bad)
    open_ = [h['id'] for h in C.d['buildings'] if h.get('enter')]; miss = [i for i in open_ if i not in {q[0] for q in C.scapes}]
    yield 'a soundscape for every open house', not miss, '%d of %d' % (len(open_) - len(miss), len(open_)), short(miss)
    ask = set(getattr(C, 'events', {})); known = {'cf.' + k for k, n in play.sound_pools().items() if n} | {'cf.%s.flat' % k for k in play.sound_pools()} | {'cf.' + k for k in play.FLAT} | {'cf.tank_loop', 'cf.torch_loop', 'cf.tank_burn'} | ({'cf.bike_loop'} if play.bikes_on(C) else set())
    odd = sorted(e for e in ask if e not in known and not e.startswith('cf.amb.'))
    yield 'sound event names: the script\'s or cf.amb.*', not odd and known <= ask, len(ask), short(odd + sorted('missing ' + e for e in known - ask))


# ---------------------------------------------------------------- light
def probes(C):
    P = C.probes; bad = ['%s and %s' % (a[0], b[0]) for i, a in enumerate(P) for b in P[i + 1:] if a[3] == b[3] and a[1][2] < b[1][5] and b[1][2] < a[1][5]
            and S.touch(S.grow(S.ccw(a[4]), -.5), S.grow(S.ccw(b[4]), -.5))]
    yield 'light probe volumes', not bad, '%d, none over 120 voxels an axis' % len(P), short(bad)
    bad = ['%s in %s' % (p[0], t) for p in P for t in [C.hit(*p[5][:2], p[5][2] - 8, p[5][2] + 8, 8, SOLID)] if t]; yield 'cubemaps taken in free air', not bad, len(bad), short(bad)
    out = [t for t, (x, y) in [('flag ' + f['id'], f['at']) for f in C.d['flags']] + [('base ' + k, b['at']) for k, b in C.d['bases'].items()]
            if not any(p[3] == 0 and S.inside(x, y, p[4]) for p in P)]
    yield 'a cubemap at every flag and base', not out, len(out), short(out)
    n = sum(np.prod([(p[1][k + 3] - p[1][k]) / p[2] for k in range(3)]) if p[3] != 1 else S.area(S.ccw(p[4])) * (p[1][5] - p[1][2]) / p[2] ** 3 for p in P)
    yield 'light probe voxels', None if n > 1.5e6 else True, '%.2f million' % (n / 1e6), ''


FOG = ((2000, .03), (4525, .14), (6500, .25), (10000, .43))                          # DESIGN section 12: distance, both fogs together


def fog_at(L, d):
    f = lambda q: q['max'] * min(1, max(0, (d - q['start']) / (q['end'] - q['start']))) ** q['exp']; return 1 - (1 - f(L['gradient_fog'])) * (1 - f(L['cubemap_fog']))


def fog(C):
    L = C.d['light']; bad = ['%d u: %.0f %%, plan %.0f' % (d, 100 * fog_at(L, d), 100 * w) for d, w in FOG if abs(fog_at(L, d) - w) > .02]
    p = {n: q for n, _, _, q in ents(C, None, 'cf_')}; w = (('cf_haze', 'fogstart', L['gradient_fog']['start']), ('cf_haze', 'fogend', L['gradient_fog']['end']),
            ('cf_haze', 'fogmaxopacity', L['gradient_fog']['max']), ('cf_fog_sky', 'cubemapfogstartdistance',
        L['cubemap_fog']['start']), ('cf_fog_sky', 'cubemapfogenddistance', L['cubemap_fog']['end']), ('cf_fog_sky', 'cubemapfogmaxopacity', L['cubemap_fog']['max']),
                ('cf_post', 'minexposure', L['exposure']['min']), ('cf_post', 'maxexposure', L['exposure']['max']))
    bad += ['%s %s is %s' % (n, k, p.get(n) and p[n].get(k)) for n, k, v in w if n not in p or abs(float(p[n].get(k)) - v) > 1e-6]
    yield 'fog and exposure as planned', not bad, '%.0f %% at 6,500 u' % (100 * fog_at(L, 6500)), short(bad)


def sun(C):
    """the side of the white mountain that the town sees is the lit one"""
    p, y, _ = light.sun_angles(C); p, y = math.radians(p), math.radians(y); to = np.array([-math.cos(p) * math.cos(y), -math.cos(p) * math.sin(y), math.sin(p)]); o = play_sky.heap(C)
    u = np.array((*[-v for v in o['at']], 0.0)); u /= np.linalg.norm(u); a = math.atan2(o['h'], o['r'])
    n = u * math.sin(a) + np.array((0, 0, math.cos(a))); v = float(n @ to); yield 'the sun lights the mountain\'s side towards the town', v > .5, 'cosine %.2f' % v, ''


def sky(C):
    """3D sky: starts under the main map's own ground, leaves no step at the edge, and the mountain is seen over it from both first-look places"""
    if not getattr(C, 'sky_rim', None): yield '3D sky joins the ground', None, 'not built', ''; return
    Q, Z = C.sky_rim; x0, y0, _, x1, y1, _ = C.shell; g = np.array([C.ground(np.clip(x, x0 + 24, x1 - 24), np.clip(y, y0 + 24, y1 - 24)) for x, y in Q[1]]); d = Z[1] - g; bad = []
    if d.max() > 0 or d.min() < -8: bad.append('edge %.1f to %.1f u' % (d.min(), d.max()))
    if (Z[0] - g).max() > 0: bad.append('inner ring over the ground')
    yield '3D sky joins the ground', not bad, '%.1f u under it' % -d.max(), short(bad); o = play_sky.heap(C); bad = []
    for c in C.d['light']['heap']['cameras']:
        a, z = c['at'], C.surf(*c['at'][:2]) + 64; L = math.dist(a[:2], o['at']); H = o['h']; t = np.arange(0.01, .98, .004); hi = 0
        for f in (.4, .6, .8, .95):
            q = [(a[0] + (o['at'][0] - a[0]) * s, a[1] + (o['at'][1] - a[1]) * s, z + (H * f - z) * s) for s in t if s * L < L - o['r'] * (1 - f) - 200]
            free = not any(C.shell[0] < x < C.shell[3] and C.shell[1] < y < C.shell[4] and (C.ground(x, y) > h or C.hit(x, y, h - 1, h + 1, 1, SOLID)) for x, y, h in q); hi += free
        if hi < 2: bad.append('%s: %d of 4 heights seen' % (c['id'], hi))
    yield 'the white mountain is seen from the first-look places', not bad, '%d of %d' % (len(C.d['light']['heap']['cameras']) - len(bad), len(C.d['light']['heap']['cameras'])), short(bad)


def store(C):
    """everything the script takes out later waits inside the dark room"""
    a = play.STORE; bad = []; pat = ('cf_shell_', 'cf_rocket_', 'cf_missile_', 'cf_pickup_', 'cf_mine_', 'cf_fx_', 'cf_crate_', 'cf_medbox_', 'cf_snd', 'cf_gunship_', 'cf_torch_'); n = 0
    for p in pat:
        for name, cls, at, _ in ents(C, None, p):
            n += 1
            if not all(a[k] + 4 < at[k] < a[k + 3] - 4 for k in range(3)): bad.append('%s at %d %d %d' % (name, *at))
    yield 'pools wait in the store room', not bad, '%d things' % n, short(bad)
    # CS2 deletes a prop_dynamic whose model has propdata, and says so in the log only (v16: both rifles of the East). Every gun has it
    guns = [(name, cls) for name, cls, _, p in ents(C) if re.match(r'(models/weapons|weapons)/', p.get('model') or '')]
    yield 'guns hang on a class that keeps them', all(c == 'prop_dynamic_override' for _, c in guns), '%d of them' % len(guns), short('%s is a %s' % g for g in guns if g[1] != 'prop_dynamic_override')


ALL = (scenes, waiting, zones, parts, lamps, racks, roofs, stairs, throws, nav, sound, probes, fog, sun, sky, store)


def run(C):
    for f in ALL:
        try: yield from f(C)
        except Exception as e: yield 'check stopped: ' + f.__name__, False, type(e).__name__, str(e)[:300]
