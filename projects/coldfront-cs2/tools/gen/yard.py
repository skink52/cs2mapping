"""yard.py: what people of the town use every day, each place whole and where it belongs: playground between the workers' houses and the estate, washing lines and carpet bar, garden plot by the line keeper's shed, bus stops,
the school's bicycle stand, the self-help point at the cellar stairs, the miners' stone at the fork, signposts, dust bins, sledges by doors, heaps shovelled from the steps.

Models: tools/make_yard.py (own_addon source 'yard'). A place is a list of things in its own frame; every thing is tried against C.may_dress (solids, ways, doors, spawns, tank lanes), roads and what is
already standing there, moved a little if need be, and left out if nothing helps (see the notes). Only things a man would walk into are solid; all are low or can be seen and shot through.
AI-generated (Claude) for skink52. Not compiled."""
import json, math, os
import numpy as np
import shapes as S

HOME = os.environ.get('COLDFRONT_YARD', 'F:/CS2Offload/coldfront_extras_20261229/yard'); REL = 'models/coldfront/yard/cf_yard_%s.vmdl'
# signposts: at = where, near the fork; arms = (picture of tools/make_yard.py ARMS, direction in the world). Oberau 0, Salzgrund 1, Tarnwitz 2, Schacht I 3, Ellerkrug 4, Brackmund 5, Bahnhof 6, Holderau 7
WAYS = {
    'way_e': {'at': (1505, 610), 'arms': ((5, 24), (6, -80), (0, 140))},
    'way_w': {'at': (-1500, -610), 'arms': ((2, 200), (7, 100), (3, -28))},
    'way_n': {'at': (-1440, 2290), 'arms': ((0, 12), (4, 192), (6, -45))},
    'way_s': {'at': (1440, -2290), 'arms': ((3, -20), (2, 194), (6, 75))},
    'way_c': {'at': (846, 1196), 'arms': ((5, 40), (0, 150), (6, -42))},
}
SOLID = {'swing', 'slide', 'globe', 'seesaw', 'sandpit', 'bench', 'fence', 'gate', 'shelter', 'stop', 'hut', 'butt', 'compost', 'coldframe', 'plotsign', 'carpetbar', 'washline', 'bins', 'kennel', 'hutch', 'defence', 'stretchers', 'memorial', 'block'} | set(WAYS)
POSTS = {'stop', 'shelterway', 'playsign', 'feeder'} | set(WAYS)          # what they carry is over a man's head
LEGS = {'swing', 'washline', 'carpetbar'}          # one walks under these: only their posts are told to the other passes


class Yard:
    def __init__(self, C):
        self.C = C; self.J = json.load(open(HOME + '/yard.json')); self.n = {}; self.out = []; self.done = []; self.steps = 0; self.K = None; self.at = lambda A, x, y: float(C.gl.at(A, x, y)); self.old = self.standing()
        import ctx as X
        if getattr(C.gl, 'snow', None) and 'w_steps' in X.MATS and hasattr(getattr(C, 'sheet', None), 'kept'):
            import ground_dress, winter
            from scipy.spatial import cKDTree
            B = [np.asarray(b, float).reshape(-1, np.asarray(b).shape[-1])[:, :2] for b in winter.BODY if len(b)]; self.tree = cKDTree(np.vstack(B)) if B else None; self.K = ground_dress.Marks(C)

    def standing(self):
        """where small things already lie (they are not solid, so nobody else tells us)"""
        import vmaplib
        P = []
        for e in vmaplib.walk(self.C.map.root, set()) if hasattr(self.C.map, 'root') else ():
            if e.type != 'CMapEntity': continue
            q = e.get('entity_properties'); m = q and q.get('model')
            if m and not any(w in m for w in ('_grass', 'cf_house', 'cf_front', 'track_straight', '_trim')): o = e.get('origin'); P.append((float(o[0]), float(o[1]), float(o[2]), m.split('/')[-1]))
        return P

    def rect(self, m, at, yaw, pad=1.0):
        v = self.J[m]; a, b = (v['min'], v['max']) if m not in POSTS else ((-6, -6), (6, 6)); c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2; return S.rect((at[0] + c * x - s * y, at[1] + s * x + c * y), (b[0] - a[0] + 2 * pad, b[1] - a[1] + 2 * pad), yaw)

    def why(self, m, at, yaw, mine=(), road=6.0, wall=0, keep=True):
        """what is in the way of a thing, or None. wall: it may touch this much of what stands behind it"""
        C = self.C; q = self.rect(m, at, yaw, -wall if wall else 1.0); v = self.J[m]
        for p, k in self.done:
            if p is not None and k not in mine and S.touch(q, p): return 'ours: ' + k
        t = C.may_dress(q, min(96.0, v['max'][2]))
        if t and t.startswith('yard ') and mine: t = next((k for k in C.hits(q, C.surf(*S.centre(q)) + 1, C.surf(*S.centre(q)) + min(96.0, v['max'][2])) if not k.startswith('yard ')), None)          # ours: looked at above
        if t == 'reserved: green' and all('weeds' in k for x, y, _, k in self.old if k.startswith('cf_g_') and S.dist(x, y, q) < 34): t = None         # dry grass grows through a fence and under a swing; a shrub does not
        if t: return t
        if m in POSTS:                                       # what it carries over a man's head must not stick in a wall either
            a, b = v['min'], v['max']; e = self.local(at, yaw, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, b[0] - a[0] + 4, b[1] - a[1] + 4); g = C.surf(*at); k = next((k for k in C.hits(e, g + 40, g + b[2]) if not k.startswith('yard ')), None)
            if k: return 'its board in ' + k
        c = S.centre(q); z = [C.surf(*p) for p in q] + [C.surf(*c)]
        if max(z) - min(z) > (9 if max(v['max'][0] - v['min'][0], v['max'][1] - v['min'][1]) < 100 else 13): return 'slope %.0f' % (max(z) - min(z))
        if road is not None and min(self.at(C.gl.road, *p) for p in q + [c]) < road: return 'road'
        if min(self.at(C.gl.track, *p) for p in q + [c]) < 30: return 'track'
        if min(self.at(C.gl.foot, *p) for p in q + [c]) < 14: return 'path'
        if self.at(C.gl.snow.roof, *c) > .4 and m not in ('sledge_up',): return 'roof'
        b = S.bounds(q)
        for x, y, zz, k in self.old:
            if k.startswith('cf_g_weeds'): continue
            if b[0] < x < b[2] and b[1] < y < b[3] and S.inside(x, y, q) and abs(zz - z[-1]) < 90: return 'stands there: ' + k
        return None

    def local(self, p, yaw, x, y, w, d): c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); return S.rect((p[0] + c * x - s * y, p[1] + s * x + c * y), (w, d), yaw)

    def lid(self, q, z):
        """player clip over a roof one could climb from a bin or a water butt (play_clips.py: no roof is a place to stand)"""
        C = self.C; q = S.ccw(list(q)); C.mesh(S.prism(q, z, z + 260, 'clip'), 'clip', 'clip/yard/%d' % len(self.done)); C.clipped = getattr(C, 'clipped', []) + [(q, z, z + 260, 'yard')]

    def put(self, m, at, yaw=0.0, name=None, mine=(), near=0.0, road=6.0, wall=0, force=False, tilt=None, color=None):
        """one thing; near: it may move this far to find room. Returns its place or None"""
        tries = [(0.0, 0.0)] + [(r * math.cos(a), r * math.sin(a)) for r in np.arange(6, near + 1, 6) for a in np.arange(12) * math.pi / 6]; t0 = None
        for d in tries:
            p = (at[0] + d[0], at[1] + d[1]); t = None if force else self.why(m, p, yaw, mine, road, wall)
            if t is None: break
            t0 = t0 or t
        else: self.out.append('%s at %d %d (%s)' % (name or m, at[0], at[1], t0)); return None
        C = self.C; v = self.J[m]; q = self.rect(m, p, yaw, 0.0); z = sorted(C.surf(*k) for k in q + [S.centre(q)]); h = (z[0] + z[len(z) // 2]) / 2 + (.0 if v['min'][2] < -2 else .2)
        if tilt is None:                                     # long things follow the ground
            L = v['max'][0] - v['min'][0]; c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); a, b = C.surf(p[0] + c * v['min'][0], p[1] + s * v['min'][0]), C.surf(p[0] + c * v['max'][0], p[1] + s * v['max'][0]); tilt = (-math.degrees(math.atan2(b - a, L)), 0.0) if m in ('fence', 'gate', 'bike_down', 'sledge', 'kale', 'bench') else (0.0, 0.0); h = (a + b) / 2 if tilt[0] else h
        kv = dict(rendercolor=color) if color else {}; C.prop(REL % m, (round(p[0], 2), round(p[1], 2), round(h, 2)), yaw, key='yard/%s%d' % (name or m, len(self.done)), solid='6' if m in SOLID else '0', tilt=tilt, **kv)
        if m in LEGS: self.done.append((q, name or m)); [C.solid(S.rect((p[0] + math.cos(math.radians(yaw)) * x, p[1] + math.sin(math.radians(yaw)) * x), (6, 2 * w), yaw), h - 4, h + v['max'][2], 'yard ' + m, 'detail') for x, w in dict(swing=((-71, 35), (71, 35)), washline=((-88, 2), (88, 2)), carpetbar=((-44, 2), (44, 2)))[m]]
        else:
            self.done.append((q, name or m))
            if m == 'shelter':                               # open frame: boards to 37 u, a bench, a roof; not one block
                for x, y, w, d, z0, z1 in ((0, 24, 124, 3, -4, 37), (-62, 0, 3, 50, -4, 37), (62, 0, 3, 50, -4, 37), (0, 14, 104, 18, -4, 20)): C.solid(self.local(p, yaw, x, y, w, d), h + z0, h + z1, 'yard shelter', 'detail')
                C.solid(self.local(p, yaw, 0, -1, 136, 66), h + 91, h + 99.5, 'yard shelter roof', 'detail'); self.lid(self.local(p, yaw, 0, -1, 136, 66), h + 99.5)
            elif m in POSTS and m in SOLID: C.solid(self.local(p, yaw, 0, 0, 4, 4), h - 4, h + v['max'][2], 'yard pole ' + m, 'detail')
            elif m in SOLID: a, b = v['solid']; c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2; C.solid(S.rect((p[0] + c * x - s * y, p[1] + s * x + c * y), (b[0] - a[0], b[1] - a[1]), yaw), h - 4, h + b[2], 'yard ' + m, 'detail'); m == 'hut' and self.lid(self.local(p, yaw, 0, 0, 80, 64), h + 93)
        self.n[m] = self.n.get(m, 0) + 1; return p

    def place(self, name, at, yaw, things, **k):
        """things: (model, x, y, yaw[, options]) in the frame of the place; what belongs together may touch"""
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); n = 0
        for m, x, y, a, *o in things: n += self.put(m, (at[0] + c * x - s * y, at[1] + s * x + c * y), yaw + a, '%s/%s' % (name, m), **dict(k, **(o[0] if o else {}))) is not None
        return n

    def walk(self, pts, at=(0, 0), yaw=0.0):
        """a line of boot prints, bent a little, in the frame of a place; none on roads, under roofs, inside things or where snow lies thick"""
        if not self.K: return
        C = self.C; c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); ln = [(at[0] + c * x - s * y, at[1] + s * x + c * y) for x, y in pts]
        def ok(x, y): return S.inside(x, y, C.d['boundary']) and self.at(C.gl.road, x, y) > 4 and self.at(C.gl.track, x, y) > 60 and self.at(C.gl.snow.roof, x, y) < .2 and not C.hits(S.rect((x, y), (14, 14)), C.surf(x, y) + 2, C.surf(x, y) + 40)
        self.K.strip('w_steps', ln, 16, 96, (0, 1) if self.steps % 2 else (1, 0), ('sett', 'asphalt', 'slab', 'line', 'ballast'), step=48, keep=ok); self.steps += 1


def playground(Y):
    """between the workers' houses, the estate's barn and the garage yard: the one flat piece of ground the housing office had left. The west fence has a hole, one panel lies in the snow"""
    at, yaw = (-1428, -1456), -42.0; f = 96
    T = [('swing', -95, 74, 0), ('slide', 92, 104, 180), ('globe', -114, -66, 0), ('sandpit', 106, -58, 0), ('seesaw', 8, -62, 90), ('bench', 112, -128, 180), ('bin', 62, -130, 180), ('snowman', 44, 50, 12, dict(near=18)), ('sledge', 128, 62, 14)]
    T += [('fence', -144 + f * i, 148, 0) for i in range(4)] + [('fence', -144 + f * i, -148, 180) for i in range(4)] + [('fence', -196, -98 + f * i, 90, dict(tilt=(0, 0))) for i in (0, 2)] + [('fence', 196, -96, -90), ('fence', 196, 96, -90), ('gate', 197, -24, -90), ('gate', 221, 54, -14), ('playsign', 212, -60, 90)]
    # the place moves as a whole when something stands in it already (a shrub, a drum): the nearest spot where everything fits, or where least is lost
    def lost(a, y, stop):
        c, s = math.cos(math.radians(y)), math.sin(math.radians(y)); k = 0
        for m, u, v, w, *_ in T:
            if k < stop: p = (a[0] + c * u - s * v, a[1] + s * u + c * v); k += (1 if m in ('fence', 'bin', 'bench', 'playsign', 'sledge') else 4) * all(Y.why(m, (p[0] + e[0], p[1] + e[1]), y + w, ('play/fence', 'play/gate')) is not None for e in (ROOM if m in BIG else ROOM[:1]))
        return k
    BIG = ('swing', 'slide', 'globe', 'seesaw'); ROOM = [(0, 0)] + [(12 * math.cos(i * math.pi / 3), 12 * math.sin(i * math.pi / 3)) for i in range(6)]; T = [q if q[0] not in BIG else (*q[:4], dict(near=12)) for q in T]
    best = None
    for d, a, t in sorted((math.hypot(i, j) * 12 + abs(t) * 4, (at[0] + 12 * i, at[1] + 12 * j), yaw + t) for i in range(-7, 8) for j in range(-7, 8) for t in (-8, -4, 0, 4, 8, 172, 176, 180, 184, 188)):
        k = lost(a, t, best[0] if best else 99)
        if best is None or k < best[0]: best = (k, a, t, d)
        if k == 0: break
    at, yaw = best[1:3]; Y.C.note('yard: playground at %d %d yaw %d, moved %.0f, lost %d' % (*at, yaw, best[3], best[0]))
    n = Y.place('play', at, yaw, T, mine=('play/fence', 'play/gate'))
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); p = (at[0] - 214 * c - 0 * s, at[1] - 214 * s + 2 * c)
    if Y.C.may_dress(S.rect(p, (30, 80), yaw), 24) is None: C = Y.C; C.prop(REL % 'fence', (round(p[0], 2), round(p[1], 2), round(C.surf(*p) + 2.5, 2)), yaw + 96, key='yard/play_fallen', solid='0', tilt=(0, 86)); Y.n['fence'] += 1; Y.done.append((S.rect(p, (44, 100), yaw), 'play/fallen')); n += 1
    for w in ([(280, 26), (200, 24), (130, 22), (60, 14), (0, 24), (-66, 34), (-72, 74), (-66, 108)], [(120, 26), (180, 62), (182, 90), (172, 100)], [(-14, 104), (-8, 60), (60, 26), (96, 44), (128, 50)], [(-20, 26), (-46, -10), (-90, -40)], [(30, 14), (30, -60), (56, -124), (110, -118)], [(72, 28), (72, 70), (36, 78), (16, 48), (40, 24), (68, 32)], [(-230, 0), (-150, 10), (-66, 12), (-20, 26)]): Y.walk(w, at, yaw)
    return n


def flats(Y):
    """behind the flats: what hung there on Sunday still hangs"""
    n = Y.place('flats', (-22, 1733), 2.7, [('washline', 0, 0, 0)], near=18) + Y.place('flats', (118, 1700), 2.7, [('bins', 0, 0, 180)], near=12) + Y.place('flats', (150, 1770), 2.7, [('carpetbar', 0, 0, 0)], near=24)
    Y.walk([(-150, 1700), (-90, 1722), (20, 1722), (90, 1728), (118, 1730)]); Y.walk([(110, 1732), (140, 1752), (176, 1754)])
    # workers' house: hutches at the garden fence, their owner's wood
    n += Y.place('workers', (1948, -334), 30.6, [('hutch', 0, 0, 0)], near=50, mine=()) + Y.place('workers', (1845, -341), 90, [('bins', 0, 0, 0)], near=12) + Y.place('workers', (1885, -262), 0, [('block', 0, 0, 0)], near=30)
    n += Y.put('sledge_up', (1638.6, -397), -90, 'workers/sledge_up', wall=3) is not None; Y.walk([(1836, -240), (1878, -300), (1930, -345), (1956, -352)]); return n


def plot(Y):
    """allotment by the line keeper's shed: fence to the road, hut, frames, two beds of kale, poles and compost"""
    at = (2690, 40); T = [('hut', 40, 78, 0), ('butt', 96, 74, 0), ('coldframe', -48, 84, 0), ('kale', -46, 20, 0), ('kale', -46, -34, 0), ('beans', 34, -6, 0), ('compost', 88, -52, 0), ('feeder', 32, -66, 0), ('plotsign', -126, 24, -90)]
    T += [('fence', 24, 134, 0)]; n = Y.place('plot', at, 0, T, near=18, mine=('plot/fence',))
    n += Y.place('keeper', (2675, -212), 0, [('kennel', 0, 0, 0), ('block', 78, -46, 40), ('heap_b', -84, 14, 80)], near=30)
    Y.walk([(-150, -8), (-106, -10), (-60, -10), (10, 40), (34, 44)], at); Y.walk([(10, 40), (4, 50), (-40, 54)], at); Y.walk([(8, 38), (6, -30), (54, -40), (60, -58)], at); Y.walk([(2560, -240), (2620, -262), (2676, -262), (2730, -284)]); return n


def school(Y):
    """in front of the trade school: hoops for the bicycles, two still there and one that fell; the stop of line 4 on the road's edge"""
    n = Y.place('school', (880, 688), 137.2, [('bikestand', 0, 0, 0, dict(road=None))], near=48); p = next((q for q, k in Y.done if k == 'school/bikestand'), None)
    if p is not None: c = S.centre(p); n += Y.place('school', c, 137.2, [('bike_a', -30, -22, 90, dict(force=True)), ('bike_b', 10, -21, 90, dict(force=True))]) + Y.place('school', c, 137.2, [('bike_down', 78, -14, 12, dict(road=None))], near=30)
    return n


def stops(Y):
    """shelter with its bench turned to the road, the pole with the H at the kerb"""
    n = 0
    import winter
    B = [np.asarray(b, float).reshape(-1, np.asarray(b).shape[-1])[:, :2] for b in winter.BODY if len(b)]; B = np.vstack(B) if B else np.zeros((0, 2))
    def snowed(a, yaw):                                  # corners of drifts and frozen puddles under a shelter: its floor is swept, and what lies half under a wall of boards looks torn
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); d = B - np.array(a); u, v = d @ (c, s), d @ (-s, c); return int(((np.abs(u) < 82) & (np.abs(v) < 52)).sum())
    for k, (at, yaw) in enumerate(STOPS):                # along the road to the nearest place where no drift lies and all of it fits
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); T = [(at[0] + c * u - s * v, at[1] + s * u + c * v) for u in sorted(range(-264, 265, 12), key=abs) for v in (0, 8, -8)]; e_ = Y.at(Y.C.gl.road, *at); T = [q for q in T if abs(Y.at(Y.C.gl.road, *q) - e_) < 14]          # as near to the road as it was
        T = [(snowed(q, yaw), math.dist(q, at), q) for q in T if Y.why('shelter', q, yaw, road=None) is None and Y.why('stop', (q[0] + 92 * c + 24 * s, q[1] + 92 * s - 24 * c), yaw, road=None) is None]
        if T: a_ = at; m_, _, at = min(T); Y.C.note('yard: stop %d moved %.0f u along the road, corners of snow under it %d, before %d' % (k, math.dist(a_, at), m_, snowed(a_, yaw)))
        n += Y.place('stop%d' % k, at, yaw, [('shelter', 0, 0, 0, dict(road=None)), ('stop', 92, -24, 0, dict(road=None, near=18)), ('bin', -84, 8, 0, dict(road=None, near=12)), ('heap_b', 142, 16, 30, dict(near=30))])
    return n


STOPS = [((-430, 1447), 7), ((885, -2453), -165)]          # nothing stands between them and the road, and no way through the walls is narrowed


def selfhelp(Y):
    """at the stairs down to the cellars: where the people of the street were to meet when the sirens went. Orange with the blue triangle is the sign of civil defence"""
    n = Y.place('help', (1302, 778), 133.6, [('defence', 0, 0, 0, dict(wall=2)), ('stretchers', -92, -8, 0)], near=16); n += Y.put('shelterway', (1180, 905), 45, 'help/shelterway', near=60) is not None; n += Y.put('shelterway', (-1180, -905), 225, 'help/shelterway', near=60) is not None
    return n


def stone(Y): Y.walk([(872, 1180), (868, 1206), (858, 1222)]); return int(Y.put('memorial', (868, 1262), 0, 'stone', near=30) is not None)


def signs(Y): return sum(Y.put(k, v['at'], 0, near=230, road=8) is not None for k, v in WAYS.items())


HOMES = (('O2', ('washline', 'block')), ('M1', ('hutch', 'kale', 'beans', 'block')), ('A_house', ('kennel', 'washline', 'feeder')), ('M1e', ('washline',)), ('O1', ('feeder', 'compost')), ('N1', ('rack',)), ('D_goods', ('rack',)), ('E_hall', ('rack',)), ('S1', ('rack',)), ('base_w1', ('snowman', 'sledge')), ('base_e1', ('snowman', 'sledge')))


def homes(Y):
    """the yards of the houses people still live in or work in: each has two or three of these, close to a wall of the house; 'rack' = hoops along the wall with the bicycles of those who came in this morning"""
    F = getattr(Y.C, 'front', None); n = 0; H = {h.id: h for h in F.H} if F else {}
    for k, T in HOMES:
        if k not in H: continue
        W = []
        for w in H[k].W:
            try: W.append((w, np.array(w.sd.P(0, 0, 0), float)[:2], np.array(w.sd.P(1, 0, 0), float)[:2], np.array(w.sd.n, float)[:2], float(w.sd.L)))
            except Exception: pass
        for m in T:
            best = None; mm = 'bikestand' if m == 'rack' else m; v = Y.J[mm]; half = (v['max'][0] - v['min'][0]) / 2
            for w, a, b, nn, L in W:
                yaw = math.degrees(math.atan2(nn[0], -nn[1])); D = [(d[0] - 26, d[1] + 26) for d in w.doors if d[2] < 24]; low = [q[:2] for q in w.windows if q[2] < v['max'][2] - 2]
                for d in ((v['max'][1] + 3,) if m in ('rack', 'hutch', 'kennel') else (40, 64, 90, 120)) if m != 'washline' else (56, 80, 110, 140):
                    for u in np.arange(half + 8, L - half - 7, 16) if L > 2 * half + 16 else (L / 2,):
                        if any(q[0] < u + half and q[1] > u - half for q in D + (low if m in ('hutch', 'kennel') else [])): continue
                        p = a + (b - a) * u + nn * d; s_ = d * .3 + abs(u - L / 2) * .15 + (40 if w.front and m != 'rack' else 0) + (60 if not w.front and m == 'rack' else 0)
                        if (best is None or s_ < best[0]) and Y.why(mm, p, yaw, road=4 if m == 'rack' else 24) is None and all(q != 'homes/' + m or math.dist(S.centre(r_), p) > 300 for r_, q in Y.done): best = (s_, p, yaw, nn)
            if best is None: Y.out.append('%s of %s' % (m, k)); continue
            _, p, yaw, nn = best; q = Y.put(mm, p, yaw, 'homes/' + m, road=None); n += q is not None
            if m == 'rack' and q: n += Y.place('homes', q, yaw, [(('bike_a', 'bike_b')[(n + i) % 2], x, y, 90, dict(force=True)) for i, (x, y) in enumerate(((-30, -22), (10, -21), (30, -22))[:2 + n % 2])])
            elif q: e = q + nn * 60; Y.walk([tuple(q + nn * 34 + np.array((-nn[1], nn[0])) * 90), tuple(q + nn * 40), tuple(q + nn * 34 - np.array((-nn[1], nn[0])) * 90)])
    return n


def doors(Y):
    """by the doors of the houses: snow thrown aside from the steps, a sledge at the wall, bins under a blind piece of wall"""
    C = Y.C; F = getattr(C, 'front', None); n = {'heap': 0, 'sledge_up': 0, 'bins': 0}; at = []; r = C.rng('yard/doors')
    if F is None: return n
    for h in F.H:
        for w in h.W:
            try: o = lambda u, d: tuple(np.array(w.sd.P(u, 0, 0), float)[:2] + np.array(w.sd.n, float)[:2] * d); L = float(w.sd.L)
            except Exception: continue
            yaw = math.degrees(math.atan2(w.sd.n[0], -w.sd.n[1])); D = [d for d in w.doors if d[2] < 24]; low = [q for q in w.windows if q[2] < 60]
            for d in D:
                p = o((d[0] + d[1]) / 2, 0)
                if all(math.dist(p, q) > 420 for q in at) and n['heap'] < 14:
                    for sg, e in [(sg, e) for e in (58, 80, 104) for sg in r.sample([-1, 1], 2)]:
                        u = (d[1] + e if sg > 0 else d[0] - e); q = o(u, 46 + (e - 58) / 3); m = ('heap_a', 'heap_b')[n['heap'] % 2]; a = yaw + r.uniform(-25, 25)
                        if -40 < u < L + 40 and Y.why(m, q, a) is None: Y.put(m, q, a, 'door/heap'); n['heap'] += 1; at.append(p); Y.walk([o((d[0] + d[1]) / 2, 14), o((d[0] + d[1]) / 2, 70), o((d[0] + d[1]) / 2 - sg * 30, 150)]); break
                if h.kind in ('home', 'inn', 'weaver', 'baker', 'saddler', 'quarters', 'manor') and n['sledge_up'] < 7:
                    for u in (d[1] + 22, d[0] - 22):
                        if 12 < u < L - 12 and not any(q[0] - 9 < u < q[1] + 9 for q in low) and Y.why('sledge_up', o(u, 1.5), yaw, wall=3) is None: Y.put('sledge_up', o(u, 1.5), yaw, 'door/sledge_up', wall=3); n['sledge_up'] += 1; break
            if n['bins'] < 6 and not D and h.kind in ('home', 'inn', 'weaver', 'baker', 'chemist', 'office', 'shop', 'quarters'):
                for u in np.arange(56, L - 50, 12):
                    if all(math.dist(o(u, 20), q) > 500 for q in at[-40:]) and Y.why('bins', o(u, 16.5), yaw, wall=1) is None: Y.put('bins', o(u, 16.5), yaw, 'wall/bins', wall=1); n['bins'] += 1; at.append(o(u, 20)); break
    return n


def build(C):
    if not getattr(C, 'own', False) or not os.path.exists(HOME + '/yard.json'): C.note('yard: its models are not built (tools/make_yard.py all)'); return
    Y = Yard(C); miss = {k for k in WAYS if k not in Y.J}; assert not miss, 'tools/make_yard.py models: %s' % miss; T = [(f.__name__, f(Y)) for f in (playground, flats, plot, school, stops, selfhelp, stone, signs, homes, doors)]
    if Y.K: Y.K.write((lambda p: Y.tree.query(p)[0] < 30) if Y.tree is not None else None)
    C.note('yard: %d things: %s; %d lines of boot prints' % (sum(Y.n.values()), ', '.join('%s %s' % q for q in T), Y.steps)); C.note('yard: ' + ', '.join('%s %d' % q for q in sorted(Y.n.items())))
    if Y.out: C.note('yard: no room for ' + '; '.join(Y.out))
    if hasattr(C, 'stats'): C.stats['yard/props'] = sum(Y.n.values())
