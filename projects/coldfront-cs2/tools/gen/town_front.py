"""town_front.py: what hangs on, leans at and stands before the house fronts, and what lies under the outside stairs. build(C) is called once from town.py, after the lamps.

One model a house (cf_front_<id>, three LODs) out of the pieces of models/facade/front_kit.py. Nothing is scattered: every piece comes from a rule in RULES with its reason, and has a place
that the rule can name (the low end of a gutter, the lock side of a door, under a window's axis ...). A place is only taken when
  - it is flat wall there: the wall's own picture of depths (shell and trim of the house kit) says so, no opening, no frame, no corner stone, no pipe is covered;
  - nothing solid, no reserved place, no door's swing, no outside stair is in the way;
  - what stands out more than 6 u below 84 u leaves 80 u to walk, has a hull that stops bullets and a clip with splayed ends and a top of 50 degrees that nobody can stand on;
  - no neighbour within NEAR has the same thing.
What is cover comes in pairs, one west, one east. Written: models and materials into OUT, OUT/front.json (every piece, the list of new cover, triangles). AI-generated (Claude) for skink52. Not compiled when written."""
import re, hashlib, importlib.util, json, math, os, pickle, zlib
import numpy as np
import shapes as S
import town_own as TO
import town_parts as T
import town_way as WAY

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).replace('\\', '/'); BIG = os.environ.get('COLDFRONT_FRONT', 'F:/CS2Offload/coldfront_work_20261228/front'); OUT = BIG + '/addon'; CACHE = BIG + '/cache'
REL = 'models/coldfront/front'; SWITCH = (0.0, 45.0, 84.0)      # about 650 and 1,200 u: the last one has no see-through marks any more, see models/houses/export.py
HEAD, OUTMOST, WALK, NEAR, STEP = 84.0, 6.0, 80.0, 620.0, 18.0
RULES = {
    'splash': 'what carts and boots throw at the foot of a wall, with the pale edge of road salt', 'runs': 'water below a sill, strongest at its two ends', 'leak': 'the wall behind a pipe that leaks or has broken off, and round a tap', 'crack': 'a hairline from the corner of an opening, on bricks in steps along the joints; a third of the houses have none', 'rust': 'below iron that is let into the wall',
    'lead': 'every lamp has its cable: up from the lamp, along under the floor, into the meter pipe or a box with a tube through the wall', 'washing': 'stock frames on a yard wall, over the heads', 'drips': 'ice where water runs over an edge',
    'pipe': 'water: every gutter over a street or a yard ends in a pipe at its low end, one for each 330 u of eave; where an upper storey leans out the pipe follows the wall', 'shoe': 'the lowest 50 u are cast iron, because carts and boots reach them; the shoe throws the water into a gully, and that is ice now',
    'barrel': 'rain water for the garden and the wash: on the yard side, under a pipe', 'hopper': 'a flat roof has no gutter: the water goes through the parapet into a hopper', 'lamp': 'over the middle of an outside door', 'number': 'on the lock side of the door at eye height', 'bell': 'under the number', 'letter': 'on the other side of the door, homes and offices',
    'scraper': 'where the snow comes off the boots: beside a door that is used', 'step': 'a door above the street needs a step', 'sign': 'trades hang their sign across the street beside the door', 'awning': 'over a shop window, rolled up for the winter',
    'cellar': 'a cellar gets its air under the axis of a ground floor window, only through a plinth; on the side of the front it is boarded up and sandbagged', 'well': 'where the ground lies higher than the sill the window looks into a light well', 'vent': 'buildings without a cellar need air under the floor',
    'coal': 'coal goes in where the cart can stop: a flap beside a yard door or on the yard side', 'patch': 'render comes off where water, frost, a wheel or a shell got at it: SPOT says which', 'anchor': 'the beams of the first floor of an old house are held by irons: one row, two to four on a wall', 'meter': 'the box of the light company hangs under the place where the line arrives',
    'line': 'the line goes from house to house on insulators and really ends at both', 'box': 'flower boxes under the upper windows of homes, on the street side, one storey of a house', 'ad': 'enamel signs beside a shop or an inn, where people wait', 'snowplate': 'warns under a steep eave beside a door', 'private': 'on what the army or the customs keep shut',
    'street': 'street name at the corner of the first house of a street', 'board': "the bailiff's notices beside his door", 'bench': 'beside the door of an inn or a home, never under a window', 'tap': 'on the kitchen side, wrapped against the frost', 'stove': 'rooms without a chimney get a pipe through the wall: works, garages, quarters', 'ladder': 'hangs under the eave of a barn or a workshop', 'wheel': 'leans at the smithy and the barn',
    'hoist': 'over the loft door or in the middle of the gable of a mill, a barn, a store', 'guard': 'at corners that carts cut', 'logs': 'firewood dries under a long eave without openings', 'leanto': 'a shed against a blind wall of the yard', 'bulkhead': 'the way into the cellar from outside, on the yard side', 'breast': 'the chimney of the kitchen stands outside at the gable', 'buttress': 'old walls that lean are propped, in pairs',
    'oriel': 'a bay on the first floor over the street, in the place of a blind or shut window', 'porch': 'a roof on brackets over a door that people wait at', 'stock': 'tools stand beside the door they are used at', 'under': 'the dry place under an outside stair is used: every house by its trade', 'churns': 'milk waits for the cart beside the door of the cowshed'}
# what each house is; everything else is a home
TRADE = dict(N1='inn', E1='baker', S1='chemist', B1='office', O1='weaver', O1e='customs', E_hall='customs', E_garage='garage', E_guard='guard', A_house='manor', A_barn='barn', A_stable='barn', A_shed='shed', B_mill='mill', B_tannery='works', B_sluice='shed', D_goods='store', D_box='signal', fork_w='weigh', fork_e='garage', works_s='mason', works_n='works', forge='smith',
             depot='store', depot2='store', W1='smith', E2='saddler', NW1='barn', NW2='works', S2a='shop', S2b='shop', O3='garage', M1='home', M1e='home', base_w1='quarters', base_w2='quarters', base_w3='quarters', base_w4='quarters', base_e1='quarters', base_e1b='quarters', base_e2='quarters', base_e3='quarters', base_e3b='quarters')
SIGN = dict(inn='sign_inn', baker='sign_baker', chemist='sign_chemist', saddler='sign_saddler', smith='sign_smith', weaver='sign_weaver', office='sign_office'); STREET = dict(N1=0, NW1=4, W1=5, S2a=1, E2=5, S1=0, E1=4, B1=3)
CELLAR = ('home', 'inn', 'chemist', 'office', 'manor', 'baker', 'shop', 'weaver', 'saddler', 'customs'); HOME = ('home', 'manor', 'inn', 'chemist', 'shop', 'saddler', 'weaver', 'baker')
SPECIAL = {'gate_w', 'gate_e', 'church', 'church_tower', 'D_roundhouse'}


SHUT = dict(W1=0, S2b=1, E2=2, W2=2, NW2=0, S2a=2, O2=2, O2e=0, M1=2, M1e=2, NW1=0)                                          # chain, crossed boards, a note and post in the slot
BODY = dict(N1='barrel', S1='mortar', E1='pretzel', W1='shoe', O1='shuttle')
HOOD = [('N1', 'O1e', 0, 1), ('O1', 'E1', 0, 1), ('A_house', 'S1', 0, 1), (None, 'E_guard', 0, 2)]                          # clay tiles west, slate east, zinc on the state's houses
PREFER = dict(logs=('O2', 'M1', 'O2e', 'M1e'), buttress=('B1',), hoist=('B_mill', 'B_tannery', 'W1'))
SCAR = dict(W2=(-1312, -500), W1=None, NW2=None, E2=(1326, 485), E1=None, SE1=None)
BOARDED = dict(W2=0, O2=2, S2a=1, E2=1, O2e=0, S2b=2)


def kit():
    """the pieces of models/facade, loaded once"""
    if not hasattr(kit, 'm'): s = importlib.util.spec_from_file_location('cf_front_kit', ROOT + '/models/facade/front_kit.py'); kit.m = importlib.util.module_from_spec(s); s.loader.exec_module(kit.m); s = importlib.util.spec_from_file_location('cf_front_special', ROOT + '/models/facade/front_special.py'); kit.m.sp = importlib.util.module_from_spec(s); s.loader.exec_module(kit.m.sp); kit.m.sp.bind(kit.m)
    return kit.m


def signed(i): return TRADE.get(i) in SIGN                      # town_own.py asks: these houses get no plain hanging board
seed = lambda *a: zlib.crc32(repr(a).encode())


# ---------------------------------------------------------------- the wall as it stands
def triangles(r):
    """shell and trim of a house in its own frame: [(points, is it zinc, 'wall' material or '')]"""
    A = kit().AT; y, h = A.STRIPS['zinc'][1:3]; v0, v1 = y / A.N, (y + h) / A.N; ears = kit().HM.ears
    for j in r['shell']:
        V = np.array(j['verts'], float)
        for f, m in zip(j['faces'], j['mats']):
            p = V[f]; n = np.cross(p - p[0], np.roll(p, -1, 0) - p[0]).sum(0); l = np.linalg.norm(n); s = m.split('/')[-1].split('_')
            if l > 1e-6: yield from ((p[list(t)], False, s[3] if len(s) > 3 else 'x') for t in (ears(p, n / l) if len(f) > 3 else [(0, 1, 2)]))
    m = r['trim'][0]
    for p, u, a, g in zip(m.P, m.UV, m.mat, m.sm):
        z = a == 'b' and v0 <= u[:, 1].mean() <= v1
        for k in range(1, len(p) - 1): yield p[[0, k, k + 1]], z and g, ''


def pictures(name, r, c, eave, top):
    """for each of the four walls: how far the skin stands out of the wall's line, every 2 u; what the wall is made of; gutter; pipes that are there already. Kept, because it only depends on the house"""
    k = hashlib.sha1(repr((r.get('key') or name, [tuple(np.round(q, 2)) for q in c], round(top), 6)).encode()).hexdigest()[:20]; f = '%s/%s.pkl' % (CACHE, k)
    if os.path.exists(f): return pickle.load(open(f, 'rb'))
    L = [math.dist(c[w], c[(w + 1) % 4]) for w in range(4)]; U = [((c[(w + 1) % 4][0] - c[w][0]) / L[w], (c[(w + 1) % 4][1] - c[w][1]) / L[w]) for w in range(4)]; H = int((top + 60) // 2); D = [np.full((int(l // 2) + 1, H), -99.0, 'f4') for l in L]; M = [np.zeros((int(l // 2) + 1, H), 'i1') for l in L]; Z = [[] for _ in L]; names = ['x', 'plaster', 'concrete', 'brick', 'rock', 'wood', 'trim']
    for p, zinc, mat in triangles(r):
        for w in range(4):
            u, n = U[w], (U[w][1], -U[w][0]); q = p[:, :2] - c[w]; s = q @ u; d = q @ n
            if d.max() < -9 or d.min() > 40: continue
            if zinc: Z[w].append((float(s.min()), float(s.max()), float(d.min()), float(d.max()), float(p[:, 2].min()), float(p[:, 2].max()), int(zinc)))
            z = p[:, 2] + 40; a = (s[1] - s[0]) * (z[2] - z[0]) - (s[2] - s[0]) * (z[1] - z[0])
            if a < .3: continue                                  # looks away from the street, or is seen edge on
            i0, i1, j0, j1 = max(0, int(s.min() // 2)), min(D[w].shape[0] - 1, int(s.max() // 2) + 1), max(0, int(z.min() // 2)), min(H - 1, int(z.max() // 2) + 1)
            if i1 < i0 or j1 < j0: continue
            I, J = np.meshgrid(np.arange(i0, i1 + 1) * 2.0, np.arange(j0, j1 + 1) * 2.0, indexing='ij'); b1 = ((I - s[0]) * (z[2] - z[0]) - (s[2] - s[0]) * (J - z[0])) / a; b2 = ((s[1] - s[0]) * (J - z[0]) - (I - s[0]) * (z[1] - z[0])) / a; b0 = 1 - b1 - b2; e = b0 * d[0] + b1 * d[1] + b2 * d[2]
            g = D[w][i0:i1 + 1, j0:j1 + 1]; ok = (b0 >= -.001) & (b1 >= -.001) & (b2 >= -.001) & (e > g) & (e < 40); g[ok] = e[ok]; M[w][i0:i1 + 1, j0:j1 + 1][ok] = names.index(mat if mat in names else 'x') if mat else 6
    out = []
    for w in range(4):
        gut = [q for q in Z[w] if q[6] in (10, 11, 12) and q[5] > eave - 60]; pip = {}
        for q in Z[w]:
            if q[6] in (40, 41, 42) and q[4] < 60: pip.setdefault(round((q[0] + q[1]) / 2 / 14), []).append(q)
        P = [((min(q[0] for q in v) + max(q[1] for q in v)) / 2, (min(q[2] for q in v) + max(q[3] for q in v)) / 2) for v in pip.values() if len(v) > 5]; P = [q for i, q in enumerate(P) if all(abs(q[0] - o[0]) > 14 for o in P[:i])]
        out.append(dict(D=D[w], M=M[w], pipes=P, gutter=(min(q[0] for q in gut), max(q[1] for q in gut), sum(q[2] + q[3] for q in gut) / len(gut) / 2, min(q[4] for q in gut)) if gut else None))
    os.makedirs(CACHE, exist_ok=True); pickle.dump(out, open(f, 'wb')); return out


class Wall:
    """one wall of a house: s along it (left to right from the street), z over the house's base"""
    def __init__(self, C, h, w, pic):
        self.C, self.h, self.w = C, h, w; self.a, self.b = h.pl.out(*h.c[w]), h.pl.out(*h.c[(w + 1) % 4]); self.sd = T.Side(self.a, self.b, h.z); self.L = self.sd.L; vars(self).update(pic); self.pipes = [q for q in self.pipes if q[1] > 0 and 0 <= q[0] <= self.L]; self.gutter = self.gutter if self.gutter and self.gutter[2] > 4 else None; self.party = h.info['party'][w]
        self.rects, self.windows, self.doors, self.shops = [], [], [], []; self.level = C.surf(*self.sd.at(self.L / 2, 14)) - h.z; q = h.q['args']; self.front = w == q['front'] or w in (q.get('fronts') or ()) and not h.open
        for p in h.parts:
            if p.get('wall') != w or 's' not in p: continue
            (a, b), (lo, hi) = p['s'], p['z']; used = p.get('cell') == 'open' or p['kind'] == 'door'
            if p['kind'] == 'window': self.windows.append((a, b, lo, hi, used, p.get('cell'), p.get('storey', 0))); self.rects.append((a - 9, b + 9, lo - 9, hi + 9, 'window'))
            elif p['kind'] == 'door': self.doors.append((a, b, lo, hi, bool(p.get('open')), p.get('steps', 0))); self.rects.append((a - 10, b + 10, lo - 30, hi + 9, 'door'))
            elif p['kind'] == 'shop': self.shops.append((a, b, lo, hi)); self.rects.append((a, b, lo - 9, hi + 2, 'shop'))
        self.eave = h.info['eave']; self.gable = h.info['roof'] == 'gable' and (w % 2 == 1) == (h.info['axis'] == 'x'); d = self.D[2:-2, 20:44]; low = np.median(d, 0) if d.size else np.zeros(24); up = np.median(self.D[2:-2, 44:52]) if d.size else 0
        self.plinth = 2.0 * next((i for i in range(23, -1, -1) if low[i] > up + 1.0), -1) + 1.0      # height of the plinth, -1 when there is none
        self.stone = lambda s, z: self.M[min(max(int(s // 2), 0), len(self.M) - 1), min(max(int((z + 40) // 2), 0), self.M.shape[1] - 1)] in (1, 2, 3, 4)

    def g(self, s, d=8.0): return self.C.surf(*self.sd.at(min(max(s, 0), self.L), d)) - self.h.z

    def depth(self, s0, s1, z0, z1): return self.D[max(0, int(math.ceil(s0 / 2))):int(s1 // 2) + 1, max(0, int(math.ceil((z0 + 40) / 2))):int((z1 + 40) // 2) + 1]

    def flat(self, s0, s1, z0, z1, tol=1.2):
        """how far out the wall is on this field, or None when it is not one even piece of wall"""
        if s0 < 2 or s1 > self.L - 2: return None
        d = self.depth(s0, s1, max(z0, self.level - 2), z1)
        if not d.size or d.min() < -8: return None
        return float(np.median(d)) if d.max() - d.min() <= tol else None

    def free(self, s0, s1, z0, z1, but=()): return not any(s0 < b and s1 > a and z0 < d and z1 > c for a, b, c, d, t in self.rects if t not in but and (a, b, c, d) not in but)

    def strip(self, s0, s1, d0, d1): return S.ccw([self.sd.at(s, d) for s, d in ((s0, d0), (s1, d0), (s1, d1), (s0, d1))])

    def room(self, s0, s1, z0, z1, out, start=2.5):
        """None when a thing standing `out` from the wall fits there, else what is in the way"""
        C, h = self.C, self.h; q = self.strip(s0, s1, start, max(out, start + 1.0)); a, b = h.z + z0, h.z + z1
        if self.party: return 'party wall'
        t = C.hits(q, a + .5, b, skip=h.own)
        if t: return t[0]
        if not S.inside(*S.centre(q), C.d['boundary']): return 'outside'
        for p, lo, hi, tag in h.F.stairs:
            if a < hi and b > lo and S.touch(p, q): return tag
        for m in h.F.men:                                        # lamps and the like: nothing hangs where a man walks on a floor above
            if a < m[1] + HEAD and b > m[1] - 2 and out > OUTMOST and S.touch(m[0], q): return 'floor ' + m[2]
        g = self.g((s0 + s1) / 2)
        if out <= OUTMOST or z0 - g >= HEAD: return None
        for p, lo, hi, tag in h.F.doors:
            if a < hi and b > lo and S.touch(p, q): return tag
        t = C.may_dress(q, 60.0, h.z + g)
        if t and t not in h.own: return t
        t = C.hits(self.strip(s0 - 4, s1 + 4, out + .5, out + WALK), h.z + g + 24, h.z + g + 70, skip=h.own); return 'way: ' + t[0] if t else None


class House:
    def __init__(self, C, F, b, i, n, q, name, r):
        self.F, self.b, self.id, self.q, self.name, self.r = F, b, b['id'], q, name, r; self.info, self.parts, self.paint = r['info'], r['parts'], tuple(r['paint']); self.kind = TRADE.get(b['id'], 'shed' if b['id'].startswith('sh_') else 'home'); z = float(C.R.bz[i]); self.open = bool(b.get('enter'))
        if not self.open: g = TO.ground(C, q, TO.Place(q, z), z); up = g[q['args']['front']]; z += 0.0 if abs(up) < 3 else min(70.0, max(-30.0, up))
        self.z = z; self.pl = TO.Place(q, z); self.c = TO.corners(q); self.at = q['at']; self.west = self.at[0] < 0; self.own = (b['id'],); self.hulls, self.done, self.wires = [], [], []; K = kit(); self.K = [K.Kit(l) for l in range(3)]; self.rng = np.random.default_rng(seed('front', name)); self.W = [Wall(C, self, w, p) for w, p in enumerate(pictures(name, r, self.c, self.info['eave'], self.info['eave'] + (self.info['ridge'] or 0) + 20))]
        self.main = max(self.W, key=lambda w: (bool([d for d in w.doors if d[2] < 40]), w.front, w.L)); self.homey = self.kind in HOME

    def put(self, rule, wall, s, z, fn, *a, base=0.0, box=None, out=0.0, name='', **kw):
        """the piece in all three LODs; its real size is measured and kept for the check"""
        k = seed(self.name, rule, wall.w, round(s), round(z)); at = self.c[wall.w]; yaw = math.degrees(math.atan2(*(np.array(self.c[(wall.w + 1) % 4]) - at)[::-1])); r = None; size = None
        for K in self.K:
            K.g = np.random.default_rng(k); n = len(K.m.P); v = fn(K.at(at[0], at[1], 0, yaw=yaw).at(s, -base, z), *a, **kw); r = v if r is None else r
            if K.lod == 0 and len(K.m.P) > n: P = np.vstack(K.m.P[n:]); u = np.array(wall.sd.u); e = np.array([math.cos(math.radians(yaw)), math.sin(math.radians(yaw))]); q = P[:, :2] - at; S_, D_ = q @ e, q @ np.array([e[1], -e[0]]); size = [float(v) for v in (S_.min(), S_.max(), D_.min(), D_.max(), P[:, 2].min(), P[:, 2].max())]; gr = wall.g(s); body = D_[(P[:, 2] > gr + STEP) & (P[:, 2] < gr + HEAD)]; size.append(float(body.max()) if len(body) else 0.0)      # how far out between a man's knee and his head
        if box: wall.rects.append((*box, rule))
        self.done.append(dict(house=self.id, name=self.name, wall=wall.w, rule=rule, piece=name or fn.__name__, s=round(s, 1), z=round(z, 1), size=size, ground=round(wall.g(s), 1), solid=False)); self.F.count[rule] = self.F.count.get(rule, 0) + 1; self.F.where.setdefault(rule, []).append((self.at, self.id, name or fn.__name__)); return r

    def solid(self, wall, s0, s1, out, top, rule, z=None, clip=True, hull=True):
        """what a man and a bullet run into: a hull in the model, a clip with splayed ends whose top runs up to the wall at 50 degrees, and an entry in the list of cover when it is higher than a step"""
        C = self.F.C; g = min(wall.g(s0, out), wall.g(s1, out), wall.g((s0 + s1) / 2)) if z is None else z; sd = wall.sd; q = wall.strip(s0, s1, 0, out)
        if hull: a, t = self.c[wall.w], np.array(self.c[(wall.w + 1) % 4], float) - self.c[wall.w]; t /= np.linalg.norm(t); n = np.array([t[1], -t[0]]); self.hulls.append([(*(np.array(a) + t * s + n * d), h_) for h_ in (g - 4, g + top) for s, d in ((s0, 0), (s1, 0), (s1, out), (s0, out))])
        C.solid(q, self.z + g - 4, self.z + g + top, '%s front %s' % (self.id, rule), 'detail'); self.own += ('%s front %s' % (self.id, rule),); self.done[-1]['solid'] = True; self.done[-1]['top'] = round(top, 1)
        if top <= STEP: return
        e = min(out * .7, 22.0); up = top + out * 1.2
        if clip:
            v = [sd.P(s, d, z_) for s, d, z_ in ((s0 - e, 0, g - 4), (s1 + e, 0, g - 4), (s1, out, g - 4), (s0, out, g - 4), (s0 - e, 0, g + up), (s1 + e, 0, g + up), (s1, out, g + top), (s0, out, g + top))]
            T.mesh(C, T.hull(v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], ['clip'] * 6), 'clip', 'front/%s/%s%d' % (self.name, rule, len(self.done))); self.done[-1]['clip'] = [round(v_, 1) for v_ in (s0 - e, s1 + e, out, g, g + top, g + up)]
        m = sd.at((s0 + s1) / 2, out / 2); self.F.cover.append(dict(id='%s_%s' % (self.id, rule), at=[round(v_, 1) for v_ in m], z=round(self.z + g, 1), height=round(top, 1), size=[round(s1 - s0, 1), round(out, 1)], yaw=round(math.degrees(math.atan2(sd.u[1], sd.u[0])), 1), side='west' if m[0] < 0 else 'east', stops_bullets=bool(hull)))

    def glide(self, w, s, out, g):
        """a slim clip round a down pipe that stands more than 6 u out: both flanks run out along the wall, so a man slides past; nothing to stand on (its top is steep and 96 u up)"""
        l, r = (0.0 if any(q[1] > s - 18 and q[0] < s for q in w.doors) else 13.0), (0.0 if any(q[0] < s + 18 and q[1] > s for q in w.doors) else 13.0); a, b = max(0, s - 4), min(w.L, s + 4); a_, b_ = max(0, a - l), min(w.L, b + r)
        v = [w.sd.P(x, d, z) for x, d, z in ((a_, 0, g - 4), (b_, 0, g - 4), (b, out, g - 4), (a, out, g - 4), (a_, 0, g + 112), (b_, 0, g + 112), (b, out, g + 96), (a, out, g + 96))]
        T.mesh(self.F.C, T.hull(v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], ['clip'] * 6), 'clip', 'front/%s/pipe%d_%d' % (self.name, w.w, round(s))); self.done[-1]['clip'] = [round(v_, 1) for v_ in (a_, b_, out, g, g + 96, g + 112)]

    def snow(self, wall, s0, s1, d0, d1, z):
        """a level top: winter.py lays the snow on it"""
        import winter; winter.top(self.F.C, wall.strip(s0, s1, d0, d1), self.z + z, round(3.6 + 1.8 * float(self.rng.random()), 2))


class Loose(House):
    """a stretch of wall that is not a house of the kit (gate tower, footbridge): a and b are its ends, left to right from the street, z its base"""
    def __init__(self, F, id_, name, a, b, z, west=None, paint=(.55, .5, .42)):
        L = math.dist(a, b); yaw = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])); n = ((b[1] - a[1]) / L, -(b[0] - a[0]) / L); self.at = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); self.q = dict(at=self.at, yaw=yaw, args=dict(footprint=(L, 0.0), front=0)); self.F, self.id, self.name, self.z, self.paint = F, id_, name, z, paint; self.pl = TO.Place(self.q, z); self.c = TO.corners(self.q); self.info = dict(party=[False] * 4, eave=200.0, roof='none', axis='x', storeys=[0.0]); self.parts, self.b = [], {}; self.kind = 'loose'; self.open = True
        self.west = self.at[0] < 0 if west is None else west; self.own = (id_,); self.hulls, self.done, self.wires = [], [], []; self.K = [kit().Kit(l) for l in range(3)]; self.rng = np.random.default_rng(seed('front', name)); H = 200; self.W = [Wall(F.C, self, 0, dict(D=np.zeros((int(L // 2) + 1, H), 'f4'), M=np.ones((int(L // 2) + 1, H), 'i1'), pipes=[], gutter=None))]; self.main = self.W[0]; F.L.append(self)


class Front:
    """everything of one run"""
    def __init__(self, C): self.C = C; self.count, self.where, self.cover, self.stairs, self.doors, self.men, self.H = {}, {}, [], [], [], [], []; self.L = []

    def near(self, h, rule, piece=None, r=NEAR): return any(o[1] != h.id and math.dist(o[0], h.at) < r and (piece is None or o[2] == piece) for o in self.where.get(rule, ()))

    def variant(self, h, rule, kinds):
        """the first kind no neighbour has"""
        k = seed(h.id, rule) % len(kinds); kinds = kinds[k:] + kinds[:k]; return next((q for q in kinds if not self.near(h, rule, q)), kinds[0])


# ---------------------------------------------------------------- rules: water
def skin(w, s, half=3.0):
    """[(z, how far out)] of the wall from the eave down to the ground at one column, with a bend where a storey leans out"""
    P = []; D = w.D[max(0, int((s - half) // 2)):int((s + half) // 2) + 2]; st = [z for z in w.h.info['storeys'] if z < w.eave - 20]; g = min(w.level, w.g(s)); col = lambda a, b: float(np.clip(D[:, max(0, int((a + 40) // 2)):int((b + 40) // 2)].max(0).mean(), 0, 30)) if b - a > 4 else 0.0; B = [(max(z, g), min(z1, w.eave - 14)) for z, z1 in zip(st, st[1:] + [w.eave - 14])]; B = [b for b in B if b[1] - b[0] > 12] or [(g, w.eave - 14)]; d = [col(a + 8, b - 6) for a, b in B]
    P = [(w.eave - 16, d[-1])]
    for k in range(len(B) - 1, 0, -1):
        if abs(d[k] - d[k - 1]) > 1.0: P += [(B[k][0] + 5, d[k]), (B[k][0] - 9, d[k - 1])]
    return P + [(g, d[0])]


def water(F, h):
    K = kit()
    if h.kind == 'shed' and h.id.startswith('sh_') and h.info['roof'] == 'flat': return
    for w in h.W:
        if w.party or w.L < 60: continue
        for s, d in w.pipes: foot(F, h, w, s, d, True); w.rects.append((s - 5, s + 5, -60, w.eave, 'pipe'))
        flat = h.info['roof'] == 'flat'
        if not w.gutter and not flat or flat and w.w not in (h.main.w, (h.main.w + 2) % 4): continue
        want = max(1, round(w.L / 330)) - len(w.pipes); a, b = (w.gutter[0], w.gutter[1]) if w.gutter else (0, w.L); ends = sorted([12.0, w.L - 12.0], key=lambda s: w.g(s)); mid = [w.L * k / 12 for k in range(2, 11)]
        for s in ends + sorted(mid, key=lambda s: min(s, w.L - s)):
            if want < 1: break
            if any(abs(s - p[0]) < 110 for p in w.pipes) or any(abs(s - q['s']) < 110 for q in h.done if q['rule'] in ('pipe', 'hopper') and q['wall'] == w.w): continue
            if not w.free(s - 5, s + 5, w.level - 6, w.eave - 8) or w.room(s - 5, s + 5, w.level + 2, w.eave - 20, 8): continue
            zs = skin(w, s); g = w.g(s); rel = [(z - g, -d) for z, d in zs]; want -= 1
            if flat: h.put('hopper', w, s, g, K.pipe, [(w.eave - 30 - g, rel[0][1])] + rel[1:], 'hopper', 'none', box=(s - 5, s + 5, -60, w.eave))
            else:
                lost = seed(h.id, 'lost') % 3 == 0 and not F.near(h, 'pipe', 'broken', 500) and not any(q['piece'] == 'broken' for q in h.done) and rel[-1][1] == rel[-2][1]; h.put('pipe', w, s, g, K.pipe, rel, (0, -w.gutter[2], w.gutter[3] - g + 1.5), 'broken' if lost else 'none', box=(s - 5, s + 5, -60, w.eave), name='broken' if lost else 'pipe')
                if lost: stain(h, w, 'leak', 'pipe', s, g + 1, g + 92, 30.0)
            foot(F, h, w, s, zs[-1][1] + 2.4, False)


def foot(F, h, w, s, d, old):
    """what is at the lower end of a pipe that stands d out: a cast sleeve and shoe over a gully, or on the yard side of a home a barrel"""
    K = kit(); g = w.g(s); yard = not w.front and not any(q[2] < 40 for q in w.doors)
    if old: h.put('shoe', w, s, g, sleeve, base=d); h.glide(w, s, d + 3.2, g)      # the house kit's pipe stands 9 u out
    if seed(h.id, w.w, round(s), 'leak') % 5 < 3 and not any(q['rule'] == 'leak' and q['wall'] == w.w and abs(q['s'] - s) < 20 for q in h.done): stain(h, w, 'leak', 'pipe', s, g + 1, g + float(h.rng.uniform(56, 128)), float(h.rng.uniform(17, 25)))
    if yard and h.kind in ('home', 'manor', 'weaver', 'inn', 'barn', 'shed') and not F.near(h, 'barrel', r=420):
        for x in (s, s + 6, s - 6, s + 9, s - 9):
            if w.free(x - 14, x + 14, g, g + 44, but=('pipe',)) and x > 14 and x < w.L - 14 and pairs_ok(F, h, 'barrel') and not w.room(x - 14, x + 14, g + 1, g + 44, d + 32) and not any(q[4] and x + 20 > q[0] and x - 20 < q[1] and q[2] < g + 90 for q in w.windows):
                h.put('barrel', w, s, g, spout, x - s, base=d, box=(x - 14, x + 14, g - 6, g + 46)); h.solid(w, x - 13, x + 13, d + 31, 43, 'barrel'); return
    dry = any(q[2] < g + 90 and s + 13 > q[0] - 40 and s - 13 < q[1] + 40 for q in w.doors)      # no ice where people step out of a door
    if not w.room(s - 9, s + 9, g + 2, g + 6, d + 22, start=d + 4): h.put('shoe', w, s, g, K.sp.splash, 0.0 if dry else float(h.rng.uniform(44, 82)), base=d + 9.5, name='splash')


def stain(h, w, rule, cell, x, z0, z1, u, flip=False, tol=1.3, least=.4, up=False):
    """a mark on the wall's own skin where that is one even field; it gives way to the plinth and gets shorter until it fits. up: it is held at its lower end"""
    if rule == 'leak': u = min(u, 2 * min(x, w.L - x) - 1)
    if w.party or rule == 'leak' and u < 12 or rule != 'leak' and (x - u / 2 < 3 or x + u / 2 > w.L - 3): return False
    if not up and z0 < w.plinth + 1: z0 = w.plinth + 1.5
    for k in (1.0, .8, .62, .45):
        if k < least: break
        a, b = (z0, z0 + (z1 - z0) * k) if up else (z0 if rule == 'leak' else z1 - (z1 - z0) * k, z0 + (z1 - z0) * k if rule == 'leak' else z1)
        if b - a < 9: return False
        if any(x - u / 2 < q[1] - 1 and x + u / 2 > q[0] + 1 and a < q[3] - 1 and b > q[2] + 1 for q in [v[:4] for v in w.windows] + [(d[0] - 7, d[1] + 7, d[2] - 9, d[3] + 7) for d in w.doors] + w.shops): continue
        y = w.flat(x - u / 2, x + u / 2, a, b, tol); e = None if y is None else float(w.depth(x - u / 2, x + u / 2, a, b).max())
        if y is None and rule == 'leak':                         # the pipe itself stands before it: the wall at both sides of it counts
            q = [w.flat(max(2, c), min(w.L - 2, d), a, b, tol) for c, d in ((x - u / 2, x - 6), (x + 6, x + u / 2)) if d - c > 1]; q = [v for v in q if v is not None]; y = e = q[0] if q and max(q) - min(q) < 1 else None
        if y is not None: h.put(rule, w, x, a, kit().sp.mark, cell, u, b - a, flip, base=e, name=cell); return True
    return False


def joined(L, top):
    out = []
    for a, b in sorted((max(2.0, a), min(top - 2.0, b)) for a, b in L):
        if b <= a: continue
        if out and a <= out[-1][1] + 3: out[-1] = (out[-1][0], max(b, out[-1][1]))
        else: out.append((a, b))
    return out


def splash_zone(F, h):
    """the dirt that carts and boots throw at the foot of every wall, with the pale edge of the road salt; cut where the plinth ends and left out at doors"""
    for w in h.W:
        if w.party or w.L < 24: continue
        H = 42.0 if w.front or w is h.main else 28.0; L = []; H *= .8 + .35 * (seed(h.id, 'spl') % 100) / 100; stop = sorted([(q[0] - 8, q[1] + 8) for q in w.doors if q[2] < 50]); stop += [(a - 1, b + 1) for a, b, c, d, t in w.rects if t in ('cellar', 'vent', 'coal', 'bulkhead', 'oven', 'scar', 'boarded') and c < w.g(a) + H] + [(q[0] - 7, q[1] + 7) for q in list(w.windows) + list(w.shops) if q[2] - 8 < w.level + H]; stop = joined(stop, w.L); C_ = [2.0]
        for a, b in stop: C_ += [a, b]
        C_ += [w.L - 2.0]; u = float(seed(h.name, w.w) % 96)
        def field(a, b):
            if b - a < 3: return
            g0, g1 = w.g(a), w.g(b); lo, hi = min(g0, g1), max(g0, g1); p = w.plinth
            cuts = [(None, None)] if p < hi + 3 or p > lo + H - 2 else [(None, p), (p + 1.0, None)]; got = []
            for z0, z1 in cuts:
                y = w.flat(a, b, (lo + 1) if z0 is None else z0 + 1, (lo + H - 3) if z1 is None else z1 - 2, 1.5)
                if y is None: break
                got.append((a, b, g0, g1, z0, z1, float(w.depth(a, b, (lo + 1) if z0 is None else z0 + 1, (lo + H - 3) if z1 is None else z1 - 2).max()), u))
            if len(got) == len(cuts) and (hi - lo < 6 or b - a < 20): L.extend(got)
            elif b - a > 10: m = (a + b) / 2; field(a, m); field(m, b)
        for a, b in zip(C_[::2], C_[1::2]):
            n = max(1, int((b - a) // 56))
            for i in range(n): field(a + (b - a) * i / n, a + (b - a) * (i + 1) / n)
        if L: h.put('splash', w, 0.0, 0.0, kit().sp.foot_mark, L, H, base=0.0, name='splash_zone')


def bonds(h, w, s, z):
    """how the bricks lie at a point of a brick wall: (along, height) -> picture and back, read off the face of the house itself; None where there is no brick"""
    AT = kit().AT; A = np.array(AT.suv('brick', 0, 0)); su, sv = AT.suv('brick', 1, 0)[0] - A[0], AT.suv('brick', 0, 1)[1] - A[1]; c = np.array(h.c[w.w], float); u = (np.array(h.c[(w.w + 1) % 4], float) - c) / w.L; n = np.array([u[1], -u[0]])
    for j in h.r['shell']:
        V = np.array(j['verts'], float)
        for f, m, e in zip(j['faces'], j['mats'], j['uvs']):
            if '_brick_' not in m: continue
            p = V[f]; d = (p[:, :2] - c) @ n; q = np.stack([(p[:, :2] - c) @ u, p[:, 2]], 1)
            if d.max() - d.min() > .5 or d.min() < -1 or d.max() > 6 or not (q[:, 0].min() - .1 <= s <= q[:, 0].max() + .1 and q[:, 1].min() - .1 <= z <= q[:, 1].max() + .1): continue
            e = (np.array(e, float) - A) / (su, sv); k = np.hstack([q, np.ones((len(q), 1))])
            if np.linalg.matrix_rank(k, 1e-3) < 3: continue
            X = np.linalg.lstsq(k, e, rcond=None)[0]; return X[:2].T, X[2], (q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max())
    return None


def cracks(F, h, walls):
    """hairlines: no house has more than two, one in three has none. Render: from the corner of an opening, slanting away from it, seldom with a branch. Bricks: in steps along the joints"""
    want = (0, 0, 0, 1, 1, 1, 1, 1, 2, 2)[seed(h.id, 'hair') % 10]; have = 0; brick = h.info['facade'] == 'brick'; used = set(); soft = lambda w, s, z: w.M[min(max(int(s // 2), 0), len(w.M) - 1), min(max(int((z + 40) // 2), 0), w.M.shape[1] - 1)] in ((3,) if brick else (1, 2))
    for w in walls:
        ok = lambda s, z: 4 < s < w.L - 4 and w.g(s) + 6 < z < w.eave - 8 and soft(w, s, z) and w.free(s - 1.5, s + 1.5, z - 1.5, z + 1.5, but=('window', 'door', 'shop')) and not any(a - 1.6 < s < b + 1.6 and lo - 1.6 < z < hi + 1.6 for a, b, lo, hi in [v[:4] for v in w.windows] + [v[:4] for v in w.doors] + [v[:4] for v in w.shops])
        for q in sorted(list(w.windows) + list(w.doors), key=lambda q: seed(h.name, w.w, round(q[0]), round(q[2]), 'c')):
            if have >= want: return
            k = seed(h.name, w.w, round(q[0]), round(q[2]), 'way'); right, up = k % 2, k // 2 % 3 > 0 or q[2] < 40; g = np.random.default_rng(k)
            if (w.w, right) in used: continue                    # never the same twice on one wall
            x, z = (q[1] + 1.8 if right else q[0] - 1.8), (q[3] + 1.8 if up else q[2] - 1.8); dx, dz = (1 if right else -1), (1 if up else -1); L = float(g.uniform(26, 84)); P = []
            for o in range(0, 13):                               # out of the stone frame first
                if ok(x + dx * o, z + dz * o): x, z = x + dx * o, z + dz * o; break
            else: continue
            if brick:
                B = bonds(h, w, x, z)
                if B is None: continue
                M_, t0, (a0, a1, b0, b1) = B; I = np.linalg.inv(M_); bl = kit().AT.N / kit().AT.STRIPS['brick'][3]; bl = bl / max(1, round(bl / 10.0)); e = M_ @ np.array([x, z]) + t0; r = round(e[1] / 3.2); sg = 1 if (M_ @ np.array([dx, 0.0]))[0] > 0 else -1; zg = 1 if (M_ @ np.array([0.0, dz]))[1] > 0 else -1; o = ((r if zg > 0 else r - 1) % 2) * .5; c = round(e[0] / bl + o) - o
                while len(P) < 2 * L / 5.0:                      # along the bed joint to the next upright joint, up that one, on
                    P.append(I @ (np.array([c * bl, r * 3.2]) - t0)); r2 = r + zg; P.append(I @ (np.array([c * bl, r2 * 3.2]) - t0)); r = r2; c = c + sg * (.5 if g.random() < .8 else 1.5)
                P = [p for p in P]; cutoff = next((i for i, p in enumerate(P) if not (ok(*p) and a0 <= p[0] <= a1 and b0 <= p[1] <= b1)), len(P)); P = P[:cutoff]
            else:
                a = math.atan2(dz, dx) + float(g.uniform(-.30, .30)); s = 0.0; P = [np.array([x, z])]; turn = 0.0
                while s < L:
                    turn = .55 * turn + float(g.normal(0, .36)); l = float(g.uniform(2.6, 6.5)); p = P[-1] + l * np.array([math.cos(a + turn), math.sin(a + turn)])
                    if not ok(*p): break
                    P.append(p); s += l
            if len(P) < 5 or sum(math.dist(a, b) for a, b in zip(P, P[1:])) < 20: continue
            S_ = [p[0] for p in P]; Z_ = [p[1] for p in P]; d = [float(w.depth(max(0, p[0] - 1), p[0] + 1, p[1] - 1, p[1] + 1).max()) for p in P]
            if max(d) - min(d) > 1.3 or w.room(min(S_), max(S_), min(Z_), max(Z_), 1.0): continue
            wide = float(g.uniform(2.6, 4.2)) * (.8 if brick else 1.0); T_ = [([(p[0] - x, p[1] - z) for p in P], wide)]
            if not brick and len(P) > 9 and g.random() < .4:     # one branch, thinner
                i = int(len(P) * g.uniform(.35, .6)); a = math.atan2(*(P[i + 1] - P[i])[::-1]) + float(g.choice([-1, 1])) * float(g.uniform(.6, .95)); b = [P[i]]
                for _ in range(int(g.integers(3, 6))):
                    p = b[-1] + float(g.uniform(2.4, 4.5)) * np.array([math.cos(a), math.sin(a)]); a += float(g.normal(0, .3))
                    if not ok(*p): break
                    b.append(p)
                if len(b) > 2: T_.append(([(p[0] - x, p[1] - z) for p in b], wide * .6))
            h.put('crack', w, x, z, kit().sp.hair, T_, base=max(d), name='steps' if brick else 'hairline'); have += 1; used.add((w.w, right))


def wear(F, h):
    """on rendered walls: brick laid bare under a gutter and round a shell mark, hairlines, rust below iron, damp round the tap"""
    K = kit(); sp = K.sp; walls = sorted((w for w in h.W if not w.party and w.L > 80), key=lambda w: (w is not h.main, not w.front, -w.L)); high = seed(h.id, 'high') % 12; got = lambda *k: any(q['rule'] == 'patch' and q['piece'] in k for q in h.done)
    if h.info['facade'] != 'brick':
        for w in walls:                                          # under a gutter that runs over: beside its pipe, or at its end
            if high < 5 and w.gutter and not got('gutter', 'field'):
                for s in [q['s'] for q in h.done if q['wall'] == w.w and q['rule'] in ('pipe', 'shoe')] + [30.0, w.L - 30.0]:
                    if any(bare(F, h, w, k, s, z, up=True, tries=(1, -1, 2, -2), small=(1.0, .75)) for z in (w.eave - 16, w.eave - 26, w.eave - 40) for k in (('field', 'gutter') if high < 2 else ('gutter',))): break
            if not got('shell'):
                for q in [q for q in h.done if q['wall'] == w.w and q['rule'] == 'splinter'][:6]:
                    if bare(F, h, w, 'shell', q['s'], q['z'] - 18, tries=(1, -1, 1.5, -1.5, 2.2, -2.2)): break
            if seed(h.id, 'window') % 4 == 0 and not got('window'):
                for q in sorted(w.windows, key=lambda q: seed(h.name, round(q[0]), round(q[2]))):
                    if bare(F, h, w, 'window', q[1] + 5, q[2] - 16, tries=(-1, 0), small=(1.0,)): break
    cracks(F, h, walls)
    for w in h.W:                                                # below the beam of a storey that leans out, and below the eave where there is no gutter: long dark runs, here and there
        if w.party or not (w.front or w is h.main): continue
        for lv in [z for z in h.info['storeys'][1:] if z < w.eave - 40] + ([w.eave - 6] if not w.gutter else []):
            x = 26.0 + seed(h.name, w.w, round(lv)) % 50
            while x < w.L - 24:
                k = seed(h.name, w.w, round(x), round(lv)) % 9
                if k < 5 and w.M[int(x // 2), min(w.M.shape[1] - 1, int((lv - 24 + 40) // 2))] in (1, 2): any(stain(h, w, 'runs', 'sill%d' % (k % 2), x, lv - o - 26 - 6 * k, lv - o, 40.0 + 4 * k, k % 3 == 0, 1.4, .4) for o in (9.0, 12.0, 15.0, 19.0))
                x += 58 + 13 * k
    for q in list(h.done):
        w = h.W[q['wall']]; s, z = q['s'], q['z']; k = seed(h.name, round(s), round(z)) % 10
        if q['rule'] == 'anchor' and k < 7: stain(h, w, 'rust', 'rust', s, z - 34 - k * 2, z - 8, 8.0, k % 2 > 0, 2.0)
        elif q['rule'] in ('line', 'hoist') or q['rule'] == 'lamp' and k < 6: stain(h, w, 'rust', 'rust', s + (4.5 if q['rule'] == 'line' else 0), z - 30, z - (1 if q['rule'] == 'line' else 6), 6.0, k % 2 > 0, 2.0)
        elif q['rule'] in ('ad', 'street', 'private', 'snowplate') and q['size']: [stain(h, w, 'rust', 'rust', c, q['size'][4] - 13 - k, q['size'][4] + .5, 4.0, k % 2 > 0, 1.6) for c in (q['size'][0] + 2.5, q['size'][1] - 2.5)]
        elif q['rule'] == 'tap': stain(h, w, 'leak', 'wet', s, z - 28, z + 14, 38.0)


def leads(F):
    """every lamp has its current: a lead cable from the lamp up under the next floor and along to the pipe of the meter or, where the house has none there, to a box with a tube through the wall"""
    K = kit(); sp = K.sp
    for h in F.H:
        for q in [q for q in h.done if q['rule'] == 'lamp']:
            w = h.W[q['wall']]; m, z = q['s'], q['z'] + 2.0; T_ = [(o['s'], None) for o in h.done if o['rule'] == 'meter' and o['wall'] == w.w and 24 < abs(o['s'] - m) < 330] + sorted([(x, 1) for x in (13.0, w.L - 13.0, m - 58, m + 58, m - 34, m + 34) if 10 < x < w.L - 10 and abs(x - m) > 24], key=lambda c: (abs(c[0] - m) < 60, abs(c[0] - m))); done = False
            for x, box in T_:
                for zc in np.arange(z + 12, z + 74, 5.0):
                    if zc > w.eave - 10: break
                    a, b = min(x, m), max(x, m)
                    if any(a - 6 < v[1] + 5 and b + 6 > v[0] - 5 and zc + 7 > v[2] - 6 and zc - 2 < v[3] + 6 for v in [v[:4] for v in w.windows] + [v[:4] for v in w.doors] + w.shops) or not w.free(a - 1, b + 1, zc - 2, zc + 2, but=('window', 'door', 'pipe', 'lamp', 'patch', 'shutter', 'meter')) or not w.free(m - 1, m + 1, z + 12, zc, but=('window', 'door', 'pipe', 'lamp', 'patch')): continue
                    n = max(1, int((b - a) // 26)); X = [m + (x - m) * i / n for i in range(n + 1)]; Y = [float(w.depth(min(c, e) - 2, max(c, e) + 2, zc - 2, zc + 2).max()) for c, e in zip(X, X[1:])]; up = w.depth(m - 1, m + 1, z, zc)
                    if min(Y) < -4 or max(Y) - min(Y) > 7 or not up.size or up.min() < -4: continue
                    y0 = float(up.max()); P = [(m, -y0, z), (m, -y0, zc)] if abs(y0 - Y[0]) < .6 else [(m, -y0, z), (m, -y0, zc - 2), (m, -Y[0], zc)]
                    for i in range(1, n):
                        if abs(Y[i] - Y[i - 1]) > .6: P += [(X[i] - (2 if x > m else -2) * (Y[i] > Y[i - 1]), -Y[i - 1], zc), (X[i] + (2 if x > m else -2) * (Y[i] < Y[i - 1]), -Y[i], zc)]
                    P.append((x, -Y[-1], zc)); P = [(c - m, e, f_ - z) for c, e, f_ in P]; h.put('lead', w, m, z, sp.lead, P, name='lead'); done = True
                    if box: h.put('lead', w, x, zc, sp.inlet, base=Y[-1], box=(x - 4, x + 4, zc - 5, zc + 8), name='inlet')
                    break
                if done: break


def washing(F):
    """two washing frames, west and east, each a pair of the stock iron ones on a yard wall high over the heads (cloth_line_01 and _02: 58 wide, 25 out, the clothes hang 42 down; their x points away from the wall)"""
    F.washing = 0
    for p in ((-1760, 507), (2343, 1667)):
        for h, w in sorted(((h, w) for h in F.H for w in h.W if not w.party and w.L > 140 and h.info['eave'] > 180), key=lambda q: math.dist(q[1].sd.at(q[1].L / 2, 0), p))[:14]:
            c = w.sd.s_of((*p, 0)); hit = False
            for z in range(130, 204, 8):
                for s in sorted(np.arange(68, w.L - 67, 6.0), key=lambda s: abs(s - c)):
                    g = w.g(s); y = w.flat(s - 64, s + 64, g + z - 14, g + z + 12, 1.6)
                    if y is None or g + z + 14 > w.eave or not w.free(s - 65, s + 65, g + z - 43, g + z + 13) or w.room(s - 65, s + 65, g + z - 42, g + z + 12, 28): continue
                    for k, o in enumerate((-33.0, 33.0)): a = w.sd.P(s + o, y + .2, 0); F.C.prop('models/props/de_dust/hr_dust/dust_cloth_line/cloth_line_0%d.vmdl' % (1 + (k + F.washing) % 2), (a[0], a[1], h.z + g + z), math.degrees(math.atan2(w.sd.n[1], w.sd.n[0])), key='front/%s/washing%d' % (h.name, k), solid='0', rendercolor='206 214 222')
                    w.rects.append((s - 65, s + 65, g + z - 43, g + z + 13, 'washing')); F.count['washing'] = F.count.get('washing', 0) + 2; F.washing += 1; hit = True; break
                if hit: break
            if hit: break


# ---------------------------------------------------------------- lit windows: which lamp burns behind them
TONES = dict(bulb=(254, 254, 254), lamp=(254, 254, 253), blue=(254, 253, 253), candle=(253, 253, 253)); CANDLE = 'cf_house_s2a'


def tones(name, r):
    """town_own.py asks for every house it writes: the shell with its lit panes given one of four lights. The tint of the material is only the name by which the light is found again (tones_out); winter_mats.py takes the materials over from there"""
    if not any('_glass_' in m and m.endswith('_glow.vmat') for j in r['shell'] for m in j['mats']): return r
    try: import winter_mats; known = {k for k in winter_mats.DATA.get('paneset', {})}
    except Exception: known = set()
    r = dict(r, used=dict(r['used'])); n = 0; shell = []; code = {k: '%02x%02x%02x' % v for k, v in TONES.items()}
    for k, v in TONES.items(): r['used']['cf_house_b_glass_%s_glow' % code[k]] = ('b', tuple(c / 255 for c in v), 'glass', True)
    for j in r['shell']:
        M = list(j['mats'])
        for i, m in enumerate(M):
            if '_glass_' in m and m.endswith('_glow.vmat'):
                k = 'candle' if name == CANDLE and n == 0 else ('lamp', 'bulb', 'lamp', 'blue', 'bulb', 'lamp')[(seed(name, 'light') + n) % 6]; n += 1
                if not known or code[k] + '_glow' in known: M[i] = m.split('_glass_')[0] + '_glass_%s_glow.vmat' % code[k]      # winter's panes are there only after its own materials were made again
        shell.append(dict(j, mats=M))
    return dict(r, shell=shell)


def tones_out(folder, rel):
    """the four lights: colour and strength of what glows, written into the materials that town_own.py has just made"""
    for k, v in TONES.items():
        f = '%s/%s/cf_house_b_glass_%02x%02x%02x_glow.vmat' % (folder, rel, *v)
        if not os.path.exists(f): continue
        (c, b, a), t = kit().ST.TONES[k], open(f).read(); t = re.sub(r'(g_flSelfIllumBrightness) "[^"]*"', r'\1 "%.3f"' % b, t); t = re.sub(r'(g_flSelfIllumAlbedoFactor) "[^"]*"', r'\1 "%.3f"' % a, t); open(f, 'w', newline='\n').write(re.sub(r'(g_vSelfIllumTint) "[^"]*"', r'\1 "[%.6f %.6f %.6f 0.000000]"' % c, t))


def sleeve(K): kit().shoe(K, 0.0, 50.0, 7.0, 2.6) if K.lod < 2 else None


def spout(K, dx):
    """a branch out of the pipe into a barrel before it"""
    m = kit(); m.barrel(K.at(dx, -17.5, 0)); K.lod < 2 and K.tube([(0, .5, 62), (0, -5, 57), (dx * .7, -12, 49), (dx, -14, 44.5)], 1.9, m.ZINC, 7, (False, True))


# ---------------------------------------------------------------- rules: the door
def side_spot(w, d, dirs, half, z0, z1, first=5.0, far=40.0):
    """the first even place beside a door: (middle, how far out)"""
    for k in dirs:
        x = (d[1] if k > 0 else d[0]) + k * (first + half + 5)
        while abs(x - (d[1] if k > 0 else d[0])) < far + half:
            b = w.flat(x - half, x + half, z0, z1) if w.free(x - half - 1, x + half + 1, z0, z1) else None
            if b is not None and not w.room(x - half, x + half, z0, z1, 5.0): return x, b
            x += k * 2.0
    return None


def door(F, h, w, d):
    K = kit(); a, b, lo, hi, open_, steps = d; m = (a + b) / 2; g = w.g(m); z = max(lo, g); lock = 1 if seed(h.name, w.w, round(a)) % 2 else -1; first = w is h.main and d == [q for q in w.doors if q[2] < 40][0]
    old = h.kind in ('inn', 'manor', 'office', 'chemist', 'weaver') or h.kind == 'home' and h.info['facade'] == 'timber'; kind = 2 if h.kind in ('quarters', 'store', 'guard', 'signal') else 1 if old else 0
    zl = hi + 17
    while zl < hi + 46:                                          # over the door; higher where a beam or a stone head is in the way
        y = w.flat(m - 4, m + 4, zl - 7, zl + 8, 2.0) if w.free(m - 7, m + 7, zl - 12, zl + 8) else None
        if y is not None and not w.room(m - 6, m + 6, zl - 14, zl + 6, 20): h.put('lamp', w, m, zl, K.lamp, kind, base=y, box=(m - 9, m + 9, zl - 14, zl + 14), name='lamp%d' % kind); break
        zl += 4
    if h.kind == 'shed' or h.kind == 'barn': return
    if first:
        drop = seed(h.id, 'signs') % 3                           # number always, bell or letter box or both: two or three pieces, never the whole set at every door
        q = side_spot(w, d, (lock, -lock), 5.2, z + 74, z + 83)
        if q: h.put('number', w, q[0], z + 78, K.number, F.number[h.id], base=q[1], box=(q[0] - 6, q[0] + 6, z + 73, z + 84))
        if q and drop != 0 and w.free(q[0] - 3, q[0] + 3, z + 52, z + 60) and h.kind not in ('store', 'garage') and w.flat(q[0] - 3, q[0] + 3, z + 52, z + 60) is not None: h.put('bell', w, q[0], z + 56, K.bell, base=w.flat(q[0] - 3, q[0] + 3, z + 52, z + 60), box=(q[0] - 4, q[0] + 4, z + 51, z + 61))
        if drop != 1 and h.kind not in ('store', 'garage', 'quarters', 'guard', 'signal'):
            q = side_spot(w, d, (-lock, lock), 7.0, z + 50, z + 62)
            if q: h.put('letter', w, q[0], z + 56, K.letter, base=q[1], box=(q[0] - 8, q[0] + 8, z + 48, z + 64))
        q = side_spot(w, d, (-lock, lock), 7.0, z + 1, z + 10, 3.0, 26.0)
        if q: h.put('scraper', w, q[0], w.g(q[0]), K.scraper, base=q[1], box=(q[0] - 7, q[0] + 7, z - 6, z + 11))
    if h.id in SHUT and first:
        k = SHUT[h.id]; y = float(np.median(w.depth(a + 8, b - 8, lo + 20, lo + 70))); h.put('shutdoor', w, m, max(lo, g), K.sp.shut_door, b - a, hi - lo, k, base=y, name=('chain', 'crossed', 'note')[k])
    if not open_ and not steps and 2.0 < lo - g < 14 and not w.room(a - 6, b + 6, g + 1, lo, 15): h.put('step', w, m, g, K.step, b - a + 14, 13.0, lo - g, base=0.0); h.solid(w, a - 7, b + 7, 13, lo - g, 'step', hull=True)
    elif h.open and lo < 40 and abs(lo - g) < 3: h.put('step', w, m, g, K.step, b - a + 10, 9.0, max(1.6, lo - g + .4), base=0.0, name='threshold')


def signs(F, h):
    K = kit(); w = h.main; D = [q for q in w.doors if q[2] < 40]
    if h.kind in SIGN and D and not F.near(h, 'sign', SIGN[h.kind], 1e9):
        d = max(D, key=lambda q: q[4]); g = w.g(d[0])
        for z in [d[3] + 40 + 6 * i for i in range(12)]:
            for x in (d[1] + 26, d[0] - 26, d[1] + 40, d[0] - 40):
                if z - 32 < g + 110 or z > w.eave - 24 or not w.free(x - 3, x + 3, z - 34, z + 12): continue
                y = w.flat(x - 2, x + 2, z - 20, z + 9, 2.5)
                if y is None or w.room(x - 3, x + 3, z - 34, z + 6, 42 + y): continue
                h.put('sign', w, x, z, K.sp.sign_body, BODY.get(h.id, 'plate'), SIGN[h.kind], base=y, box=(x - 5, x + 5, z - 36, z + 14)); break
            else: continue
            break
    for w in h.W:
        for a, b, lo, hi in w.shops:
            z = hi + 6; y = w.flat(a + 4, b - 4, z - 1, z + 7, 9.0)
            if y is not None and z - 6 - w.g(a) > HEAD and w.free(a, b, z - 1, z + 8) and not w.room(a, b, z - 5, z + 6, 12): h.put('awning', w, (a + b) / 2, z, K.awning, b - a - 6, base=y, box=(a, b, z - 4, z + 9))
    plates = {'inn': ('ad_beer', 34, 23), 'baker': ('ad_coffee', 34, 23), 'shop': ('ad_soap', 34, 23), 'store': ('ad_coalad', 34, 23), 'saddler': ('ad_soap', 34, 23), 'manor': ('farm', 48, 18)}
    if h.kind in plates and D: c, u, v = plates[h.kind]; plate(F, h, h.main, 'ad', c, u, v, 74)
    elif D and h.kind not in ('office', 'shed', 'customs', 'guard', 'quarters', 'signal', 'chemist'): c = F.variant(h, 'ad', ['ad_soap', 'ad_coffee', 'ad_beer', 'ad_coalad']); plate(F, h, h.main, 'ad', c, 34, 23, 74) or plate(F, h, h.main, 'ad', c, 25, 17, 96)
    if h.kind in ('customs', 'guard', 'quarters', 'store') and not F.near(h, 'private', r=300): plate(F, h, h.main, 'private', 'private', 27, 16, 70)
    if h.id in STREET:
        for w in sorted(h.W, key=lambda w: -w.L):
            if not any(q['rule'] == 'street' for q in h.done): plate(F, h, w, 'street', 'street%d' % STREET[h.id], 38, 8, 122, corner=True)
    if h.info['roof'] == 'gable' and w.eave > 240 and h.homey and not F.near(h, 'snowplate'):
        for w in h.W:
            if w.gutter and [q for q in w.doors if q[2] < 40] and not any(q['rule'] == 'snowplate' for q in h.done): plate(F, h, w, 'snowplate', 'roofsnow', 26, 16, 70)
    if h.kind == 'office': plate(F, h, h.main, 'board', None, 50, 42, 60)


def plate(F, h, w, rule, cell, u, v, z, corner=False):
    """a flat plate beside the door, or at the corner of the house"""
    K = kit(); D = [q for q in w.doors if q[2] < 40]; g = w.level; X = [18 + u / 2, w.L - 18 - u / 2, 30 + u / 2, w.L - 30 - u / 2] if corner or not D else [x for k in range(8) for x in (D[0][1] + 22 + u / 2 + 12 * k, D[0][0] - 22 - u / 2 - 12 * k)]
    for z in (z, z + 14, z - 8, z + 28) if not corner else (z, z + 10, z + 20):
        for x in X:
            if not w.free(x - u / 2 - 2, x + u / 2 + 2, g + z - v / 2 - 2, g + z + v / 2 + 2): continue
            y = w.flat(x - u / 2, x + u / 2, g + z - v / 2, g + z + v / 2, 2.2)
            if y is None or w.room(x - u / 2, x + u / 2, g + z - v / 2, g + z + v / 2, 5): continue
            y = float(w.depth(x - u / 2, x + u / 2, g + z - v / 2, g + z + v / 2).max()); box = (x - u / 2 - 3, x + u / 2 + 3, g + z - v / 2 - 3, g + z + v / 2 + 3)
            h.put(rule, w, x, g + z, K.board, base=y, box=box) if cell is None else h.put(rule, w, x, g + z, K.sign_flat, cell, u, v, base=y, box=box, name=cell); return True
    return False


# ---------------------------------------------------------------- rules: the foot of the wall
def foot_of_wall(F, h):
    K = kit(); war = lambda w: abs(h.at[0]) < 1400 and w.sd.n[0] * (-1 if h.at[0] > 0 else 1) > .5; n = 0
    for w in h.W:
        if w.party or w.L < 70: continue
        low = [q for q in w.windows if q[2] < 90 and q[6] == 0]
        if h.kind in CELLAR and w.plinth >= 15:
            for i, q in enumerate(low):
                m = (q[0] + q[1]) / 2; g = w.g(m); sill = max(g + 3.5, 3.0); H = min(12.5, w.plinth - 3.8 - sill)
                if H < 7 or i % 2 and not war(w): continue
                y = w.flat(m - 15, m + 15, sill - 2, sill + H + 2, 1.6)
                if y is None or not w.free(m - 17, m + 17, sill - 4, sill + H + 4, but=('window',)) or w.room(m - 17, m + 17, g + 1, sill + H, 5): continue
                b = 2 if war(w) and not w.room(m - 22, m + 22, g + 1, g + 14, 14) else 0; h.put('cellar', w, m, sill, K.cellar, 25.0, H, 'cellar1' if war(w) else 'cellar0', b, sill - g + .5, base=y, box=(m - 18, m + 18, g - 5, sill + H + 5), name='bags' if b else 'cellar'); n += 1
                if b: h.solid(w, m - 18, m + 18, y + 13, 14, 'bags')
        elif h.kind not in CELLAR and w.plinth > 12:
            for m in ([w.L * .25, w.L * .75] if w.L > 160 else [w.L / 2]):
                z = max(w.g(m) + 5, 7.0)
                for x in (m, m + 18, m - 18, m + 34, m - 34):
                    y = w.flat(x - 14, x + 14, z - 4, z + 4, 1.0)
                    if y is not None and z + 4 < w.plinth + 1 and w.free(x - 15, x + 15, z - 5, z + 5) and not w.room(x - 14, x + 14, z - 4, z + 4, 4): h.put('vent', w, x, z, K.vents, 2, base=y, box=(x - 15, x + 15, z - 5, z + 5)); break
    yard = sorted([w for w in h.W if not w.party and not w.front and w.L > 90], key=lambda w: -w.L)
    if h.kind in ('home', 'inn', 'chemist', 'office', 'shop', 'customs', 'manor') and not F.near(h, 'coal', r=300):
        for w in yard: 
            if spot(F, h, w, 'coal', 40, 24, 15, 0, lambda x, g, y: (h.put('coal', w, x, g, K.flap, base=max(0, y), box=(x - 22, x + 22, g - 6, g + 17)), h.solid(w, x - 19, x + 19, y + 22, 14, 'coal'))): break
    damp(F, h)
    for w in yard:                                               # kitchen tap
        if h.kind in ('home', 'inn', 'manor', 'baker', 'barn', 'quarters') and not F.near(h, 'tap', r=300) and spot(F, h, w, 'tap', 8, 6, 36, 30, lambda x, g, y: h.put('tap', w, x, g + 30, K.tap, base=y, box=(x - 5, x + 5, g, g + 36))): break


def spot(F, h, w, rule, width, out, top, from_, do, tol=2.6, step=10.0, order=None, but=()):
    """the first place along a wall where a thing of this size fits between openings; middle of blind stretches first"""
    X = np.arange(width / 2 + 14, w.L - width / 2 - 14 + .1, step); mid = lambda x: min([abs(x - (a + b) / 2) for a, b, c, d, t in w.rects if t in ('window', 'door') and c < top + w.level] or [0]); X = sorted(X, key=order or (lambda x: -min(mid(x), 90) + .01 * abs(x - w.L / 2)))
    for x in X:
        g = w.g(x); a, b = x - width / 2, x + width / 2
        if max(w.g(a, out), w.g(b, out), g) - min(w.g(a, out), w.g(b, out), g) > max(3.0, width * .09): continue
        z0, z1 = g + (from_ - 6 if from_ else 0), g + top
        if not w.free(a - 2, b + 2, z0, z1, but): continue
        y = w.flat(a, b, max(z0, g + 1), z1, tol)
        if y is None or w.room(a, b, z0 + 1, z1, out + max(0, y)): continue
        do(x, g, y); return True
    return False


SPOT = {'strip': 'beside a pipe that leaks', 'foot': 'at the foot, where splash water freezes', 'corner': 'a corner that a cart or a lorry took', 'gutter': 'under a gutter that runs over', 'field': 'under a gutter that has run over for years', 'shell': 'round the mark of a shell', 'knock': 'beside a door, at the height of a barrow', 'window': 'at the corner of a sill: one house in three at most'}
SIZE = {'strip': ((17, 27), (52, 92)), 'foot': ((34, 72), (15, 34)), 'corner': ((17, 27), (34, 58)), 'gutter': ((34, 56), (36, 74)), 'field': ((48, 60), (68, 90)), 'shell': ((34, 52), (34, 50)), 'knock': ((7, 13), (6, 11)), 'window': ((9, 17), (8, 14))}


def bare(F, h, w, spot, x, z, up=False, flip=False, tries=(0,), small=(1.0, .8, .62)):
    """one place where the render has come off down to the bricks, at a place that has a reason (SPOT). up: z is its upper end. It takes the largest size that the wall has room for"""
    kind = {'knock': 'flake', 'window': 'flake'}.get(spot, spot); (u0, u1), (v0, v1) = SIZE[spot]; k = seed(h.name, spot, round(x)); a, b = u0 + (u1 - u0) * (k % 97) / 96, v0 + (v1 - v0) * (k // 97 % 89) / 88
    if F.near(h, 'patch', spot, 330) and spot not in ('knock',): return False
    soft = lambda s, y: w.M[min(max(int(s // 2), 0), len(w.M) - 1), min(max(int((y + 40) // 2), 0), w.M.shape[1] - 1)] in (1, 2)
    for f in small:
        u, v = a * f, b * f
        for d in tries:
            s = x + d * (u / 2 + 6) if spot != 'corner' else x + d * (u / 2 + 1); lo = z - v if up else z; e = 0 if spot == 'corner' else 4
            if s - u / 2 < 2 or s + u / 2 > w.L - 2 or not all(soft(s + p * u / 2, lo + q * v) for p in (-1, 0, 1) for q in (.12, .5, 1)) or not w.free(s - u / 2 - e, s + u / 2 + e, lo - (0 if spot in ('foot', 'strip') else 3), lo + v + 3): continue
            y = w.flat(max(2, s - u / 2 - 2), min(w.L - 2, s + u / 2 + 2), lo + 1, lo + v + 1, .9)
            if y is None or lo < w.g(s) + 90 and w.room(s - u / 2, s + u / 2, max(lo, w.g(s) + 1), lo + v, 3): continue
            h.put('patch', w, s, lo, kit().patch, u, v, k % 9999, base=y, box=(s - u / 2 - 3, s + u / 2 + 3, lo, lo + v + 2), name=spot, kind=kind, flip=flip if spot != 'corner' else d > 0); return True
    return False


def damp(F, h):
    """bare brick low on rendered walls: along a leaking pipe or at its foot, at a corner that a wheel took, beside a door"""
    n = 0; r = seed(h.id, 'bare') % 100
    if h.info['facade'] == 'brick': return
    for w in sorted((w for w in h.W if not w.party and w.L > 80), key=lambda w: (w is not h.main, not w.front, seed(h.name, w.w))):
        if n < 1 and r < 62:
            for q in [q for q in h.done if q['wall'] == w.w and q['rule'] in ('pipe', 'shoe', 'hopper', 'tap')]:
                s = q['s']; z = max(w.plinth, w.g(s)) + .6; spot = ('strip', 'foot')[(seed(h.id, w.w, round(s)) + (r < 24)) % 2]
                if bare(F, h, w, spot, s, z, tries=(1, -1, 1.5, -1.5)) or bare(F, h, w, 'foot' if spot == 'strip' else 'strip', s, z, tries=(1, -1, 1.5, -1.5)): n += 1; break
        if seed(h.id, 'corner') % 3 == 0 and (w.front or w is h.main) and not any(q['piece'] == 'corner' for q in h.done):
            for s, d in ((2.0, 1), (w.L - 2.0, -1)):
                if bare(F, h, w, 'corner', s, w.g(s) + 24 + seed(h.id) % 14, tries=(d,)): break
        if seed(h.id, 'knock') % 5 < 2 and not any(q['piece'] == 'knock' for q in h.done):
            for q in w.doors:
                if q[2] < 40 and (bare(F, h, w, 'knock', q[0] - 13, w.g(q[0]) + 27 + seed(h.id) % 13, tries=(-1, -1.6)) or bare(F, h, w, 'knock', q[1] + 13, w.g(q[1]) + 27 + seed(h.id) % 13, tries=(1, 1.6))): break


# ---------------------------------------------------------------- rules: on the wall
def on_wall(F, h):
    K = kit(); st = [z for z in h.info['storeys'][1:] if z < h.info['eave'] - 40]
    iron = F.variant(h, 'anchor', [0, 1, 2]) if not F.near(h, 'anchor', 'anchor0') else 2 if h.kind in ('barn', 'works', 'smith', 'store') else 1
    rows = 0
    for w in sorted(h.W, key=lambda w: (w is not h.main, not w.front, not w.gable)):      # irons at the floor: one row, old houses only
        if h.info['facade'] not in ('brick', 'render', 'timber', 'slate') or h.kind in ('garage', 'guard', 'quarters', 'signal') or not st or rows >= 2 or w.party or not (w.gable or w is h.main and h.kind in ('barn', 'mill', 'works', 'store', 'office', 'mason')): continue
        n = 2 if w.L < 210 else 3 if w.L < 340 else 4; z = st[0]; P = []
        for i in range(n):
            for o in (0, 8, -8, 16, -16, 24, -24, 32, -32):
                x = w.L * (i + .6) / (n + .2) + o
                if x < 16 or x > w.L - 16 or P and x - P[-1][0] < 40 or not w.stone(x, z) or not w.free(x - 11, x + 11, z - 11, z + 11): continue
                y = w.flat(x - 8, x + 8, z - 10, z + 10, 2.0)
                if y is not None and not w.room(x - 8, x + 8, z - 10, z + 10, 3): P.append((x, float(w.depth(x - 8, x + 8, z - 10, z + 10).max()) - .1)); break
        if len(P) < 2: continue
        rows += 1
        for x, y in P: h.put('anchor', w, x, z, K.anchor, iron, base=y, box=(x - 11, x + 11, z - 12, z + 12), name='anchor%d' % iron)
    if h.homey and not F.near(h, 'box', r=380):
        w = h.main; up = [q for q in w.windows if q[6] == 1 and q[5] not in ('shut', 'open', 'winboard')]
        for a, b, lo, hi, *_ in up:
            m = (a + b) / 2; u = min(b - a, 40.0); z = lo - 13.0
            y = w.flat(m - u / 2, m + u / 2, z - 4, z + 3, 3.0)
            if y is not None and z - w.g(m) > HEAD and w.free(m - u / 2, m + u / 2, z - 5, z + 3) and not w.room(m - u / 2, m + u / 2, z - 5, z + 10, 14): h.put('box', w, m, z, K.window_box, u, base=max(y, float(w.depth(m - u / 2, m + u / 2, z - 4, z + 3).max())), box=(m - u / 2 - 2, m + u / 2 + 2, z - 6, z + 6))
    if h.kind in ('works', 'garage', 'quarters', 'mason', 'weigh', 'guard', 'store', 'signal') and not F.near(h, 'stove', r=300):
        for w in sorted(h.W, key=lambda w: w.front):
            top = min(w.eave - 12, 220.0); z = max(HEAD + 8 + w.level, top - 70)
            if top - z > 26 and w.eave < 236 and not w.party and spot(F, h, w, 'stove', 14, 20, top + 8 - w.level, z - w.level, lambda x, g, y: h.put('stove', w, x, z, K.stovepipe, top - z, base=y, box=(x - 9, x + 9, z - 8, top + 10))): break
    if h.kind in ('barn', 'smith', 'mason', 'shed', 'store') and not F.near(h, 'ladder'):
        for w in sorted(h.W, key=lambda w: (not w.gutter, w.front)):
            if w.L > 170 and not w.party and spot(F, h, w, 'ladder', 134, 6, 112, 94, lambda x, g, y: h.put('ladder', w, x, g + 90, K.ladder, 130.0, base=y, box=(x - 68, x + 68, g + 86, g + 110))): break
    if h.kind in ('mill', 'barn', 'store', 'works') and h.info['roof'] == 'gable' and not F.near(h, 'hoist'):
        for w in sorted((w for w in h.W if w.gable and not w.party), key=lambda w: -bool(w.doors)):
            for z in [w.eave + 34 - 8 * i for i in range(14)]:
                m = w.L / 2
                if z - 50 - w.level < 110 or not w.free(m - 6, m + 6, z - 30, z + 9): continue
                y = w.flat(m - 4, m + 4, z - 26, z + 8, 3.0)
                if y is not None and not w.room(m - 6, m + 6, z - 40, z + 8, 34 + y): h.put('hoist', w, m, z, K.hoist, base=y, box=(m - 6, m + 6, z - 44, z + 12)); break
            else: continue
            break


def lines(F):
    """the light company's wires: from house to house while nothing stands between, a meter box under every end"""
    K = kit(); C = F.C; E = []
    for h in F.H:
        if h.id.startswith('sh_') or h.info['eave'] < 190: continue
        for w in sorted((w for w in h.W if not w.party and w.L > 80), key=lambda w: (not w.front, -w.L)):
            z = min(w.eave - 34, w.level + 236)
            for x in (w.L - 30, 30.0, w.L - 46, 46.0):
                if not w.free(x - 9, x + 9, z - 4, z + 9): continue
                y = w.flat(x - 7, x + 7, z - 3, z + 3, 2.4)
                if y is not None and not w.room(x - 8, x + 8, z - 3, z + 9, 12 + y): E.append((h, w, x, z, y, np.array(w.sd.P(x, y + 9.9, z + 5.2)))); break
            else: continue
            break
    P = sorted((float(np.linalg.norm(a[5] - b[5])), i, j) for i, a in enumerate(E) for j, b in enumerate(E) if i < j); team = list(range(len(E))); used = {}
    for d, i, j in P:
        if d > 640 or team[i] == team[j] or used.get(i, 0) > 2 or used.get(j, 0) > 2: continue
        a, b = E[i][5], E[j][5]; n = int(d / 24); ok = True
        if any(np.dot((b - a)[:2] * s, e[1].sd.n) < 8 for s, e in ((1, E[i]), (-1, E[j]))): continue      # leaves the wall outwards
        for k in range(1, n):
            q = a + (b - a) * k / n; q[2] -= d * .10 * (k / n) * (1 - k / n) * 4 * .5
            if C.hit(q[0], q[1], q[2] - 4, q[2] + 4, 5.0) and 10 < k * d / n < d - 10 or q[2] - C.surf(q[0], q[1]) < 130: ok = False; break
        if not ok: continue
        t, u = team[i], team[j]; team = [t if v == u else v for v in team]; used[i] = used.get(i, 0) + 1; used[j] = used.get(j, 0) + 1; E[i][0].wires.append((a, b, d * .05))
    for i in used:
        h, w, x, z, y, p = E[i]; h.put('line', w, x, z, K.insulators, base=y, box=(x - 9, x + 9, z - 5, z + 10)); g = w.g(x)
        for m in (x, x + 10, x - 10):
            if w.free(m - 9, m + 9, g + 46, g + 70) and w.free(m - 1.5, m + 1.5, g + 70, z) and (f := w.flat(m - 8, m + 8, g + 46, g + 70, 1.6)) is not None and not w.room(m - 8, m + 8, g + 46, g + 70, 5.8 + f - f): h.put('meter', w, m, g + 58, K.meter, z - g - 58, 56.0, base=f, box=(m - 9, m + 9, g + 44, g + 72)); break
    for h in F.H:
        for a, b, sag in h.wires:                                # both wires, drawn by the house they start from
            q = lambda p, o: (lambda x, y_: (h.pl.c * x + h.pl.s * y_, -h.pl.s * x + h.pl.c * y_, p[2] - h.z))(p[0] - h.at[0] + o[0], p[1] - h.at[1] + o[1]); t = (b - a)[:2] / np.linalg.norm((b - a)[:2]); o = (-t[1] * 4.5, t[0] * 4.5)
            for k in (-1, 1):
                for kk in h.K: K.wire(kk, q(a, (o[0] * k, o[1] * k)), q(b, (o[0] * k, o[1] * k)), sag, .4)
            F.count['wires'] = F.count.get('wires', 0) + 1


# ---------------------------------------------------------------- rules: what breaks the box, and what is cover
def pairs_ok(F, h, rule):
    """west and east keep step: nobody gets a third one more"""
    n = [sum(1 for q in F.cover if q['id'].endswith('_' + rule) and q['side'] == s) for s in ('west', 'east')]; mine, other = n if h.west else n[::-1]; return mine <= other and mine < {'barrel': 1, 'wheel': 1}.get(rule, 99)      # one a side: the other side has no place for a second


def blind(h): return sorted((w for w in h.W if not w.party and not w.front), key=lambda w: (len([q for q in w.windows if q[2] < 90]) + 3 * len([q for q in w.doors if q[2] < 40]), -w.L))


def big_logs(F, h, dry):
    K = kit()
    if h.kind in ('customs', 'signal', 'garage', 'guard', 'office') and h.id != 'O1e': return False
    for w in blind(h):
        if not w.gutter and h.info['roof'] != 'flat' or w.L < 120: continue
        for u in (96.0, 78.0, 62.0):
            if spot(F, h, w, 'logs', u + 12, 31, 94, 0, (lambda *a: None) if dry else lambda x, g, y: (h.put('logs', w, x, g, K.logs, u, 21.0, 64.0, seed(h.name) % 999, base=max(0, y), box=(x - u / 2 - 8, x + u / 2 + 8, g - 6, g + 96)), h.solid(w, x - u / 2, x + u / 2, max(0, y) + 22, 74, 'logs')), 3.0): return True
    return False


def big_leanto(F, h, dry):
    K = kit()
    for w in blind(h):
        for u, d in ((100.0, 42.0), (84.0, 36.0), (70.0, 30.0)):
            if w.L > u + 30 and w.eave - w.level > 130 and spot(F, h, w, 'leanto', u + 10, d + 8, 104, 0, (lambda *a: None) if dry else lambda x, g, y: (h.put('leanto', w, x, g, K.leanto, u, d, 74.0, 96.0, seed(h.name) % 2, base=max(0, y), box=(x - u / 2 - 7, x + u / 2 + 7, g - 6, g + 102)), h.solid(w, x - u / 2, x + u / 2, max(0, y) + d, 74, 'leanto')), 3.2): return True
    return False


def big_bulkhead(F, h, dry):
    K = kit()
    if h.kind not in CELLAR: return False
    for w in blind(h):
        if spot(F, h, w, 'bulkhead', 66, 41, 54, 0, (lambda *a: None) if dry else lambda x, g, y: (h.put('bulkhead', w, x, g, K.bulkhead, base=max(0, y), box=(x - 34, x + 34, g - 6, g + 56)), h.solid(w, x - 31, x + 31, max(0, y) + 39, 6, 'bulkhead'), bulk_clip(F, h, w, x, g, max(0, y)))): return True
    return False


def bulk_clip(F, h, w, x, g, y):
    """the flaps lie at 48 degrees: clip along them, no lid over them"""
    sd = w.sd; o = y + 40; hi = 58 + o * .2; v = [sd.P(a, d, z) for a, d, z in ((x - 48, 0, g - 4), (x + 48, 0, g - 4), (x + 31, o, g - 4), (x - 31, o, g - 4), (x - 48, 0, g + hi), (x + 48, 0, g + hi), (x + 31, o, g + 6), (x - 31, o, g + 6))]; T.mesh(F.C, T.hull(v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], ['clip'] * 6), 'clip', 'front/%s/bulkhead' % h.name)
    a, t = np.array(h.c[w.w], float), np.array(h.c[(w.w + 1) % 4], float) - h.c[w.w]; t /= np.linalg.norm(t); n = np.array([t[1], -t[0]]); h.hulls[-1] = [(*(a + t * s + n * d), z) for s in (x - 31, x + 31) for d, z in ((0, g - 4), (o, g - 4), (o, g + 6), (y + 3, g + 48), (0, g + 48))]
    m = sd.at(x, o / 2); h.done[-1].update(top=48.0, clip=[x - 48, x + 48, o, g, g + 6, g + hi]); F.cover.append(dict(id=h.id + '_bulkhead', at=[round(v_, 1) for v_ in m], z=round(h.z + g, 1), height=48.0, size=[62.0, round(o, 1)], yaw=round(math.degrees(math.atan2(sd.u[1], sd.u[0])), 1), side='west' if m[0] < 0 else 'east', stops_bullets=True))


def big_buttress(F, h, dry):
    K = kit()
    if h.kind not in ('office', 'barn', 'mill', 'manor', 'works', 'smith', 'home', 'store', 'shop') or h.info['facade'] == 'sixties': return False
    for w in sorted((w for w in h.W if not w.party and w.L > 150), key=lambda w: (w.front, -w.L)):
        H = min(124.0, w.eave - w.level - 60); X = []
        for x in np.arange(30, w.L - 29, 8.0):
            g = w.g(x); y = w.flat(x - 16, x + 16, g + 1, g + H + 4, 3.2) if w.free(x - 19, x + 19, g - 4, g + H + 6) else None
            if y is not None and not w.room(x - 17, x + 17, g + 1, g + H, 25 + max(0, y)): X.append((x, g, max(0, y)))
        q = next(((a, b) for a in X for b in reversed(X) if b[0] - a[0] > 96), None)
        if q is None: continue
        if not dry:
            for x, g, y in q: h.put('buttress', w, x, g, K.buttress, 30.0, 22.0, H, base=y, box=(x - 18, x + 18, g - 6, g + H + 8)); h.solid(w, x - 16.5, x + 16.5, y + 22, 80, 'buttress')
        return True
    return False


def big_breast(F, h, dry):
    K = kit()
    if h.info['roof'] != 'gable' or h.kind in ('store', 'garage', 'signal', 'shed') or (h.info['ridge'] or 0) < 40: return False
    for w in sorted((w for w in h.W if w.gable and not w.party), key=lambda w: w.front):
        for x in sorted(np.arange(44, w.L - 43, 6.0), key=lambda x: abs(abs(x - w.L / 2) - 26)):
            g = w.g(x); e = h.info['eave'] + h.info['ridge'] * (1 - abs(x - w.L / 2) / (w.L / 2)); up = h.info['eave'] + h.info['ridge'] - e; sh = .36 * (e - g)
            if e - g > 460 or not w.free(x - 21, x + 21, g - 2, g + sh + 14) or not w.free(x - 15, x + 15, g, e): continue
            y = w.flat(x - 20, x + 20, g + 1, g + sh, 3.2); z = w.flat(x - 13, x + 13, g + sh, e - 30, 7.5)
            if y is None or z is None or w.room(x - 21, x + 21, g + 1, e, 20): continue
            over = float(np.clip(w.depth(x - 13, x + 13, e - 24, e + 16).max(), 0, 24)); d = max(14.0, over + 4.0, z + 9)
            if not dry: h.put('breast', w, x, g, K.breast, e - g, 40.0, d, 26.0, up + 38.0, .36, base=0.0, box=(x - 22, x + 22, g - 6, e + 60)); h.solid(w, x - 21, x + 21, d + 1.4, sh, 'breast')
            return True
    return False


def big_porch(F, h, dry, kind=0):
    K = kit()
    for w in [h.main] + [w for w in h.W if w is not h.main]:
        for a, b, lo, hi, *_ in w.doors:
            if lo > 40 or w.party: continue
            m = (a + b) / 2; u = b - a + 34
            for z in (hi + 10, hi + 16, hi + 22, hi + 28):
                if any(q[0] < m + u / 2 + 5 and q[1] > m - u / 2 - 5 and q[2] - 9 < z + 23 and q[3] > z - 25 for q in w.windows): continue
                if not w.free(m - u / 2 - 5, m + u / 2 + 5, z - 4, z + 22, but=('lamp', 'window')) or m - u / 2 < 8 or m + u / 2 > w.L - 8 or z - 26 - w.g(m) < HEAD: continue
                y = w.flat(m - u / 2 - 2, m + u / 2 + 2, z + 2, z + 20, 6.5)
                if y is None or w.room(m - u / 2 - 4, m + u / 2 + 4, z - 3, z + 22, 34 + y): continue
                if any(q['rule'] == 'lamp' and q['wall'] == w.w and abs(q['s'] - m) < 6 for q in h.done): continue
                if not dry: h.put('porch', w, m, z, K.sp.hood, u, 24.0, kind, base=max(0.0, y), box=(m - u / 2 - 6, m + u / 2 + 6, z - 26, z + 24))
                return True
    return False


def big_oriel(F, h, dry):
    K = kit()
    if h.info['facade'] not in ('timber', 'render', 'slate') or not h.homey and h.kind != 'office' or len(h.info['storeys']) < 3: return False
    for w in sorted((w for w in h.W if not w.party and (w.front or w is h.main or w.gable)), key=lambda w: (not w.front, w is not h.main)):
        z = h.info['storeys'][1] + 6; H = min(h.info['storeys'][2] - 14 - z, 92.0)
        if H < 74 or z - 26 - w.level < 94: continue
        for x in sorted([(q[0] + q[1]) / 2 for q in w.windows if q[6] == 1 and not q[4]] + list(np.arange(50, w.L - 49, 14.0)), key=lambda x: abs(x - w.L / 2)):
            u = 62.0; hide = [q for q in w.windows if q[0] - 9 < x + u / 2 + 7 and q[1] + 9 > x - u / 2 - 7 and q[2] - 9 < z + H + 27 and q[3] + 9 > z - 26]
            if any(q[4] or q[0] - 3 < x - u / 2 or q[1] + 3 > x + u / 2 or q[3] > z + H for q in hide) or x < u / 2 + 14 or x > w.L - u / 2 - 14: continue
            if not w.free(x - u / 2 - 7, x + u / 2 + 7, z - 26, z + H + 28, but=[(q[0] - 9, q[1] + 9, q[2] - 9, q[3] + 9) for q in hide]): continue
            y = float(np.median(w.depth(x - u / 2, x + u / 2, z, z + H)))
            if y < -4 or w.room(x - u / 2 - 7, x + u / 2 + 7, z - 26, z + H + 26, 24 + y): continue
            if not dry: h.put('oriel', w, x, z, K.oriel, u, 15.0, H, 'win%d' % (seed(h.name) % 3), base=y - .5, box=(x - u / 2 - 8, x + u / 2 + 8, z - 28, z + H + 30))
            return True
    return False


BIG = [('oriel', big_oriel, 3), ('breast', big_breast, 5), ('buttress', big_buttress, 4), ('logs', big_logs, 4), ('leanto', big_leanto, 4), ('bulkhead', big_bulkhead, 3)]


def breakers(F):
    """what breaks the box: the same number west and east, at most two at a house, never the same at neighbours. The town first, then the outskirts"""
    has = {}; order = lambda west: sorted((h for h in F.H if h.west == west and not h.id.startswith('sh_')), key=lambda h: (math.hypot(*h.at) > 1500, seed(h.id, 'order')))
    for rule, fn, most in BIG:
        for n in range(most):
            got = []
            for west in (True, False): got.append(next((h for h in sorted(order(west), key=lambda h: h.id not in PREFER.get(rule, ())) if has.get(h.id, 0) < 2 and not any(q['rule'] == rule for q in h.done) and not F.near(h, rule) and fn(F, h, True)), None))
            if None in got: break
            for h in got: fn(F, h, False); has[h.id] = has.get(h.id, 0) + 1


# ---------------------------------------------------------------- rules: what stands about
def about(F, h):
    K = kit(); w = h.main; D = [q for q in w.doors if q[2] < 40]
    if h.kind in ('inn', 'home', 'weaver', 'manor', 'baker') and D and not F.near(h, 'bench', r=900) and pairs_ok(F, h, 'bench'):
        spot(F, h, w, 'bench', 60, 19, 21, 0, lambda x, g, y: None if any(q[4] and q[0] - 40 < x + 30 and q[1] + 40 > x - 30 and q[2] < g + 90 for q in w.windows) else (h.put('bench', w, x, g, K.bench, base=max(0, y), box=(x - 31, x + 31, g - 6, g + 22)), h.solid(w, x - 29, x + 29, max(0, y) + 17, 17.4, 'bench'), h.snow(w, x - 28, x + 28, 1.5, 16, g + 17.4)), 3.0, order=lambda x: abs(x - (D[0][0] + D[0][1]) / 2))
    if h.kind in ('barn', 'smith', 'manor', 'mason', 'shed', 'store') and not F.near(h, 'wheel', r=900) and pairs_ok(F, h, 'wheel'):
        for w in sorted(h.W, key=lambda w: not w.front):
            if not w.party and spot(F, h, w, 'wheel', 46, 11, 44, 0, lambda x, g, y: (h.put('wheel', w, x, g, K.cartwheel, base=max(0, y), box=(x - 23, x + 23, g - 6, g + 46)), h.solid(w, x - 21, x + 21, max(0, y) + 10, 42, 'wheel', hull=False)), 3.0): break
    if h.id in ('A_stable', 'M1e'):
        for w in sorted(h.W, key=lambda w: w is not h.main):
            if not w.party and spot(F, h, w, 'churns', 48, 17, 28, 0, lambda x, g, y: (churns(h, w, x, g, max(0, y)), h.solid(w, x - 23, x + 23, max(0, y) + 16, 25, 'churns'), [q.update(solid=True, top=25.0) for q in h.done[-3:]]), 3.0): break
    for w in h.W:                                                # guard stones at the corners of gateways and lanes
        if h.homey or h.kind in ('barn', 'smith', 'works', 'store', 'mill'):
            for s, o in ((-3.0, -1), (w.L + 3.0, 1)):
                p = w.sd.at(s, 3.0)
                if sum(1 for q in F.guards if math.dist(q, p) < 260) or not lane(F, h, p, w, o): continue
                if any(math.dist(c['at'], p) < math.hypot(*c['size']) / 2 + 92 for c in F.cover): continue        # a shed or a store stands there already: 80 u stay free
                g = F.C.surf(*p) - h.z; h.put('guard', w, s, g, K.guard, base=3.0); F.guards.append(p); a = [w.sd.P(s + i * 8, 3 + j * 8, 0)[:2] for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; F.C.solid(S.ccw(a), h.z + g - 4, h.z + g + 26, h.id + ' front guard', 'detail'); h.done[-1].update(solid=True, top=26.0)
                T.mesh(F.C, cone(p, h.z + g - 4, h.z + g + 46, 9.0), 'clip', 'front/%s/guard%d' % (h.name, len(h.done)))


def cone(p, z0, z1, r):
    """clip on a guard stone: a tall pyramid, nothing to stand on"""
    v = [(p[0] + r * math.cos(a), p[1] + r * math.sin(a), z0) for a in [math.pi / 3 * i for i in range(6)]] + [(p[0], p[1], z1)]; return T.hull(v, [list(range(6))] + [[i, (i + 1) % 6, 6] for i in range(6)], ['clip'] * 7)


def lane(F, h, p, w, o):
    """is this corner at a passage 90 to 200 u wide between two houses, where a cart has to turn in?"""
    C = F.C
    if C.hit(p[0], p[1], h.z + 4 + w.g(0), h.z + 60, 9, kinds=('detail', 'clip')) or [t for t in C.hits(S.ngon(p, 10, 6), h.z + w.g(0) + 6, h.z + 60) if t not in h.own] or C.may_dress(S.ngon(p, 9, 6), 40) not in (None, *h.own): return False
    if any(S.touch(q[0], S.ngon(p, 12, 6)) for q in F.doors + F.stairs): return False
    n = w.sd.n; m = (p[0] + (w.sd.u[0] * o + n[0]) * 7, p[1] + (w.sd.u[1] * o + n[1]) * 7)
    if any([t for t in C.hits(S.ccw(S.strip(m, (m[0] + v[0] * 82, m[1] + v[1] * 82), 14)), h.z + w.g(0) + 24, h.z + w.g(0) + 70) if t not in h.own] for v in ((n[0], n[1]), (w.sd.u[0] * o, w.sd.u[1] * o))): return False      # 80 stay free at the stone
    u = (w.sd.u[0] * o, w.sd.u[1] * o)
    for d in range(16, 216, 8):
        q = (p[0] + u[0] * d, p[1] + u[1] * d); t = C.hit(*q, h.z + w.level + 20, h.z + w.level + 60, 4)
        if t: return d > 92 and t.split(' ')[0] in F.ids
    return False


def churns(h, w, x, g, y):
    K = kit(); [h.put('churns', w, x + (i - 1) * 15.5, w.g(x + (i - 1) * 15.5), K.churn, base=y + 8.2 + (i % 2) * .8, box=(x + (i - 1) * 15.5 - 8, x + (i - 1) * 15.5 + 8, g - 4, g + 28)) for i in range(3)]


STOCK = {'snow': 'models/de_cbble/cbble_snow_shovel/cbble_snow_shovel.vmdl', 'broom': 'models/cs_italy/props/broom/italy_broom_1.vmdl', 'shovel': 'models/generic/gardening_tools_kit_01/gardening_tools_shovel.vmdl', 'bike': 'models/props/de_dust/hr_dust/dust_bicycle/dust_bicycle_wall.vmdl'}


# ---------------------------------------------------------------- under the outside stairs
WHY = dict(up_N1='the inn heats the stoves of its guest rooms: beech wood, dry and at hand, a third of it used', up_S1="the doctor's glass and the sledge for his winter visits, locked in", up_B1='what the bailiff seized, behind an iron-bound gate that stands open; the ash of burnt files', up_E_hall='coke for the barracks boiler, grit for the ice', up_A_house='roots under sacking, clogs and the wash boiler of the manor kitchen', up_B_mill='spare paddles of the wheel, sack barrow, ice poles')
HATCH = dict(up_N1=60.0, up_S1=66.0, up_B1=44.0, up_E_hall=36.0, up_A_house=72.0, up_B_mill=52.0)      # where the hatch sits in the board front, from the landing post on: elsewhere at every house
STREWN = dict(up_N1='steel', up_S1='split', up_B1='steel', up_E_hall='concrete', up_A_house='split', up_B_mill='burlap')      # wood ash, sand, ash, grit, sand, bran


def stack(K, w, d, h, sd, top, r=4.3):
    """K.logs without posts and roof, and its two ends as they are: the split logs seen from the side, one beside the other over the whole depth (a flat board of one stretched colour before)"""
    kt = kit(); f_ = kt.f; kt.logs(K, w, d, h, sd, False, False, top, r); g = np.random.default_rng(sd + 90)
    if K.lod == 2: return
    for s in (-1, 1):
        x = s * (w / 2 - .4); hi = min(h, max(1.0, top(x))) - 2.0; z = .3; k = 0
        while z < hi - 2.0:
            q = min(r * float(g.choice((.72, .9, 1.05, 1.2))), (hi - z) / 2 + .4); bark = g.random() < .5; m = f_('bark') if bark else f_('split'); y0, y1 = -d + 1.7 + float(g.uniform(0, 1.1)), 0.0; o = q * (.62 if bark else .8); zc = z + q
            ring = [(0, zc - q), (o * .74, zc - q * .66), (o, zc), (o * .74, zc + q * .66), (0, zc + q)] if bark else [(0, zc - q), (o * (.35 if k % 2 else 1), zc - q * .25), (o * (1 if k % 2 else .55), zc + q * .4), (0, zc + q)]
            if K.lod: ring = [ring[0], ring[len(ring) // 2], ring[-1]]
            for j, (a, b) in enumerate(zip(ring, ring[1:])): K.face([(x + s * a[0], y0, a[1]), (x + s * b[0], y0, b[1]), (x + s * b[0], y1, b[1]), (x + s * a[0], y1, a[1])], m if j or bark else f_('bark'), (0, 1, 0), (s * (abs(b[1] - a[1]) + .1), 0, -(b[0] - a[0])), u0=float(37 * k + 11 * sd), v0=3.0 * j)
            c = f_('log%d' % int(g.integers(0, 7))); ys = min(a[1] for a in ring), max(a[1] for a in ring); K.add([(x + s * a, y0, c_) for a, c_ in (ring if s > 0 else ring[::-1])], [kt.cuv(c, .5 + s * .45 * a / max(o, .1), (c_ - ys[0]) / (ys[1] - ys[0]) * .9 + .05) for a, c_ in (ring if s > 0 else ring[::-1])], c)
            z += 2 * q * .93; k += 1


def boiler_down(K, r=13.0, h=19.0):
    """the copper wash boiler of the manor kitchen, bottom up on the floor for the winter (on its hook it seemed to float); two handles"""
    kt = kit(); K.lathe([(r + 1.4, 0), (r + 1.4, 1.2), (r, 1.4), (r * .97, h * .75), (r * .72, h * .95), (0, h)], kt.f('brass'), 18)
    for s in (-1, 1): K.tube([(s * (r - .4), -3.4, 5.4), (s * (r + 2.0), -3.0, 5.0), (s * (r + 2.0), 3.0, 5.0), (s * (r - .4), 3.4, 5.4)], .55, kt.IRON, 6)


def under(F, h):
    """the outside stair: hatch, shoes and braces, what the house strews on it, and the store in the dry bay under the landing. Every house by its trade (WHY). All of it stays inside the posts"""
    C, K = F.C, kit(); sp, f_ = K.sp, K.f
    for o in C.d.get('outer_stairs', ()):
        if o['house'] != h.id: continue
        e, s, f, wd, d = WAY.frame(C, o); mid, run = WAY.LAND / 2, WAY.RUN; w = min(h.W, key=lambda w: math.dist(w.sd.at(w.sd.s_of(e.P(s, 0, 0)), 0), e.P(s, 0, 0)[:2])); x = lambda a: w.sd.s_of(e.P(s + d * a, 0, 0)); up = 1 if x(1) > x(0) else -1; g = WAY.ends(C, e, s, f, wd, d)[2] - h.z; fl = f - h.z; gl = max(w.g(x(-20), 20), w.g(x(20), 20), w.g(x(0), 40)); oid = o['id']; keep = len(h.done)
        P = lambda a, b, fn, *q, z=0.0, name='', **kw: h.put('under', w, x(a), gl + z, fn, *q, base=b, name=name or fn.__name__, **kw)      # a from the landing's middle towards the flight, b from the wall
        turn = lambda fn, yaw, *q, **kw: (lambda k: fn(k.at(0, 0, 0, yaw=yaw), *q, **kw))
        # the stair's own ironwork
        c = mid + HATCH[oid]; hh = min(58.0, WAY.string_low(fl, g, c + 19) - 5 - gl); oid in WAY.CLOSED and h.put('stair', w, x(c), max(gl, g) + 1.5, sp.hatch, 38.0, hh, base=wd - 4.0, name='hatch')
        for a, ground, high in WAY.posts(C, o):
            q = -1 if a < 0 else 1
            if ground: h.put('stair', w, x(a), min(g, w.g(x(a), wd - 4)), sp.pad, base=wd - 6, name='pad'); h.put('stair', w, x(a - q * 4), fl - 12, sp.brace, 22.0, base=wd - 4, name='brace') if q * up < 0 else h.put('stair', w, x(a - q * 4), fl - 12, turn(sp.brace, 180, 22.0), base=wd - 4, name='brace')
        tread = run / WAY.STEPS; rise = (fl - g) / WAY.STEPS
        for k in range(WAY.STEPS): h.put('stair', w, x(mid + run - (k + .5) * tread + 1), g + rise * (k + 1), sp.trodden, tread - 2.6, 34.0, f_(STREWN[oid]), base=wd / 2 - 3, name='trodden')
        h.put('stair', w, x(0), fl, sp.trodden, 50.0, 40.0, f_(STREWN[oid]), base=wd / 2, name='trodden')
        import winter                                            # snow where nobody treads: both ends of every step, the landing's edges, the rails
        pl_ = lambda a0, a1, b0, b1: S.ccw([e.at(s + d * a, b) for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))])
        for k in range(1, WAY.STEPS):
            a = mid + run - k * tread; q = 9.0 + 5.0 * (seed(oid, k) % 100) / 100
            for b0, b1 in ((3.4, 3.4 + q), (wd - 3.6 - q * .8, wd - 3.6)): winter.top(C, pl_(a - tread + 1.6, a + 1.4, b0, b1), g + h.z + rise * (k + 1), 2.6)
        winter.top(C, pl_(-mid + 4, mid - 1, wd - 14, wd - 4), f, 3.2); winter.top(C, pl_(-mid, mid, wd - 4.5, wd), f + 42, 3.6); winter.top(C, pl_(-mid, -mid + 4.5, 2, wd - 5), f + 42, 3.6); rail_ = lambda x, y, o=e.at(s, 0), u_=np.subtract(e.at(s + 1, 0), e.at(s, 0)): f + 42 - (f - g - h.z - rise) / run * max(0.0, float(np.dot((x - o[0], y - o[1]), u_[:2])) * d - mid)      # along the slope of the rail
        winter.on(C) and C.__dict__.setdefault('winter', []).append(('top', pl_(mid + 1, mid + run - 6, wd - 4.9, wd + .4), rail_, 2.8))
        if oid == 'up_N1': P(-14, wd - 9, sp.stormlamp, z=fl - 12.5 - gl)
        # below the flight, behind the open slats: what fits under the slope, highest at the landing
        end = mid + run - WAY.FRONT; room = lambda a: WAY.string_low(fl, g, a) - 12 - gl
        def wedge(a0, a1, dep, sd, r_=4.3): c_ = (a0 + a1) / 2; P(c_, 1, stack, a1 - a0, dep, 108.0, sd, lambda u_: max(4.0, min(100.0, room(c_ + u_ * up))), r_, name='wedge')
        if oid == 'up_N1': wedge(mid + 5, end - 10, 46.0, 21)
        elif oid == 'up_S1': wedge(mid + 34, end - 22, 40.0, 22, 3.9); P(mid + 18, 30, sp.basket); P(mid + 17, 50, sp.basket)
        elif oid == 'up_B1': [P(a, b_, K.crate, 24.0, 17.0, 13.0, False, z=13.4 * i) for a, b_, i in ((mid + 18, 36, 0), (mid + 18, 36, 1), (mid + 19, 34, 2), (mid + 45, 36, 0), (mid + 44, 34, 1), (mid + 72, 36, 0))]; wedge(mid + 88, end - 16, 38.0, 23)
        elif oid == 'up_A_house': wedge(mid + 5, end - 12, 42.0, 24, 4.6)
        elif oid == 'up_B_mill': [P(mid + 22 + 26 * i, 34, sp.folded, n_) for i, n_ in enumerate((9, 6, 4))]; wedge(mid + 92, end - 18, 40.0, 25)
        # the store. The bay is 56 wide between the posts and 56 deep; its open side is the street, only the gates close it
        top, B = 40.0, wd - 8.0; F.store = getattr(F, 'store', {})
        if oid == 'up_N1':
            P(4, 1, stack, 46.0, 28.0, 104.0, 7, lambda u: max(30.0, 104.0 - 74.0 * max(0.0, min(1.0, (u * up + 23) / 46.0))), name='logs'); P(-16, 44, sp.block); P(16, 42, sp.basket); top = 100.0
        elif oid == 'up_S1':
            P(0, B - 1.0, sp.slats, 51.0, 112.0); [P(a, b, sp.carboy, z=0.0) for a, b in ((-16, 14), (4, 16), (-8, 33))]; [P(17, 40, K.crate, 23.0, 17.0, 13.0, True, z=13.4 * i) for i in range(3)]; P(18, 2, sp.sledge); top = 100.0
        elif oid == 'up_B1':
            P(-25 if up > 0 else 25, B - 2.0, sp.gate, 50.0, 106.0, 82.0); P(-4, 2, sp.cases); P(12, 26, sp.wheels); P(-14, 38, K.sack); top = 100.0
            h.put('under', w, x(17), gl, sp.ashcan, papers=True, base=wd - 16.0, name='ashcan')
        elif oid == 'up_E_hall':
            P(0, 2, sp.coke, 54.0, 46.0, 34.0); [P(a, 51, sp.scuttle) for a in (15, 1)]; P(-18, 50, sp.ashcan); top = 52.0
        elif oid == 'up_A_house':
            [P(a, 13, sp.roots, z=z) for a, z in ((-15, 0), (-14, 15.6), (-15, 31.2))]; P(0, 34, sp.bench_low, 50.0); P(0, 38, sp.clogs, z=16.0); P(12, 16.5, boiler_down); [P(a, 50, sp.pots, n) for a, n in ((20, 4), (9, 2))]; top = 46.0
        elif oid == 'up_B_mill':
            [P(-20 + i * 11.0, 4 + i * 2.4, sp.paddle) for i in range(4)]; P(12, 24, sp.trolley); [P(a, 38, sp.folded, n) for a, n in ((-14, 7), (8, 4))]; [h.put('under', w, x(mid + 40), gl + z, sp.icepole, base=1.0, name='icepole') for z in (58.0, 50.0) if x(mid + 95) > 4 and x(mid + 95) < w.L - 4]; top = 46.0
        for q in h.done[keep:]: q['why'] = WHY[oid]
        s0, s1 = sorted((x(-mid + 9), x(mid - 2))); a0 = wd - (6.0 if oid in ('up_S1', 'up_B1') else 9.0); h.solid(w, s0, s1, a0, top, 'store', clip=False, hull=False); h.done[-1]['inside'] = True
        q = w.strip(s0, s1, 0, a0); T.mesh(C, S.prism(q, h.z + gl - 4, f - 12, 'clip'), 'clip', 'front/%s/store' % h.name)      # up to the landing: nobody hops into the bay and sticks there
        a, t = np.array(h.c[w.w]), np.array(h.c[(w.w + 1) % 4], float) - h.c[w.w]; t /= np.linalg.norm(t); n = np.array([t[1], -t[0]]); h.hulls.append([(*(a + t * s_ + n * b), z) for z in (gl - 2, gl + top * .8) for s_, b in ((s0 + 2, 1), (s1 - 2, 1), (s1 - 2, a0 - 8), (s0 + 2, a0 - 8))])
        if h.id == 'S1': h.put('nightbell', w, x(mid + run - 2 + 3.6), g + 46, turn(sp.night_bell, 90 if up > 0 else -90), base=wd - 3.5, name='nightbell')


# ---------------------------------------------------------------- things that belong to one place
def hoods(F):
    """door roofs of three local kinds (HOOD), west and east in step"""
    H = {h.id: h for h in F.H}
    for a, b, ka, kb in HOOD:
        if a and a in H: big_porch(F, H[a], False, ka)
        if b in H: big_porch(F, H[b], False, kb)


def wall_at(F, id_, p):
    """(house, wall, s) nearest to a point of the map"""
    for h in F.H:
        if h.id == id_: w = min(h.W, key=lambda w: abs((p[0] - w.a[0]) * w.sd.n[0] + (p[1] - w.a[1]) * w.sd.n[1]) + max(0, -w.sd.s_of((*p, 0)), w.sd.s_of((*p, 0)) - w.L)); return h, w, w.sd.s_of((*p, 0))
    return None


def places(F):
    C, K = F.C, kit(); sp = K.sp; H = {h.id: h for h in F.H}
    # the back of the bakery's oven
    t = wall_at(F, 'E1', (956, -250))
    if t:
        h, w, s = t
        for x, u in [(s + o, u) for u in (66.0, 52.0, 40.0) for o in range(0, 80, 6)]:
            g = w.g(x); a, b = x - u / 2, x + u / 2
            if not w.free(a - 2, b + 2, g, g + 60) or any(q['rule'] == 'oven' for q in h.done): continue
            y = w.flat(a, b, max(g + 2, w.plinth + 1), g + 58, 3.0)
            if y is not None and b < w.L - 3: h.put('oven', w, x, g, sp.oven_wall, u - 4, base=max(y, float(w.depth(a, b, g + 2, g + 56).max())), box=(a - 2, b + 2, g - 6, g + 64), name='oven_wall')
    # entrance of the customs hall: raised frame, joints of the panels
    t = wall_at(F, 'E_hall', (2080, 1480))
    if t:
        h, w, s = t; d = min(w.doors, key=lambda q: abs((q[0] + q[1]) / 2 - s)); m = (d[0] + d[1]) / 2; g = w.g(m); u = d[1] - d[0] + 22
        y = float(np.median(w.depth(m - u / 2, m + u / 2, d[3] + 12, d[3] + 20))); h.put('hall', w, m, g, sp.pilasters, u, d[3] - g + 11, 4.0, base=max(0.0, y), box=(m - u / 2 - 4, m + u / 2 + 4, g - 6, d[3] + 30), name='pilasters')
        for w in h.W:
            if w.party: continue
            for i in range(1, int(w.L // 120) + 1):
                st = [max(w.plinth, w.level + 2)] + h.info['storeys'][1:] + [w.eave - 16]
                for lo, hi in zip(st, st[1:]):
                    lo, hi = lo + 14, hi - 14
                    for x in (i * 120.0, i * 120.0 + 14, i * 120.0 - 14, i * 120.0 + 26, i * 120.0 - 26):
                        y = w.flat(x - 3, x + 3, lo, hi, 1.6) if hi - lo > 40 and 8 < x < w.L - 8 and w.free(x - 4, x + 4, lo, hi) else None
                        if y is not None and w is h.main and not w.room(x - 3, x + 3, lo, hi, 3): h.put('hall', w, x, lo, sp.groove, hi - lo, base=y, box=(x - 3, x + 3, lo, hi), name='joint'); break
    # scrapes of hulls, on walls that a tank passes within 180, broken stones below
    R = [tuple(p) for q in C.d['tank_routes'] for p in q['line']]
    for i, p in SCAR.items():
        if i not in H: continue
        h = H[i]; best = []
        for w in h.W:
            if w.party: continue
            for L in (88.0, 64.0, 46.0):
                for x in np.arange(L / 2 + 6, w.L - L / 2 - 5, 6.0):
                    m = w.sd.at(x, 0); n = min(R, key=lambda q: math.dist(m, q)); dd = math.dist(m, n); side = (n[0] - m[0]) * w.sd.n[0] + (n[1] - m[1]) * w.sd.n[1]
                    if side < 20 or dd > 330: continue
                    g = w.g(x); z = max(g + 34, w.plinth + 2) if w.plinth < 40 else g + 28; y = w.flat(x - L / 2, x + L / 2, z, z + 24, 2.0) if w.free(x - L / 2 - 2, x + L / 2 + 2, z - 2, z + 26) and z - g < 44 else None
                    if y is not None: best.append((-L, math.dist(m, p) if p else dd, x, w, g, y, z))
        if best: L, _, x, w, g, y, z = min(best, key=lambda q: q[:2]); L = -L; h.put('scar', w, x - L / 2, z + 15, sp.scar, L, 4.4, 5.0, seed(i) % 999, base=y, box=(x - L / 2 - 2, x + L / 2 + 2, z - 2, z + 26), name='tank'); h.put('scar', w, x + L * .2, g, sp.rubble, 4, 30.0, 4.4, seed(i, 1) % 999, base=max(0, y), name='rubble')
    # shell splinters: only on walls that look north-north-east, one spray each
    for i in ('S2b', 'S1', 'B1'):
        h = H.get(i); done = False
        for w in sorted(h.W if h else [], key=lambda w: -(w.sd.n[0] * .38 + w.sd.n[1] * .92)):
            if done or w.party or w.sd.n[0] * .38 + w.sd.n[1] * .92 < .6: continue
            c = [w.L * float(h.rng.uniform(.35, .65)), w.g(w.L / 2) + float(h.rng.uniform(96, 150))]; n = 0
            for k in range(60):
                a, d_ = float(h.rng.uniform(0, 6.28)), float(h.rng.uniform(0, 1)) ** .6 * 64; x, z = c[0] + math.cos(a) * d_, c[1] + math.sin(a) * d_; q = (6.4, 4.0, 2.6, 2.6)[min(3, n // 2)]
                if n < 13 and 12 < x < w.L - 12 and z > w.g(x) + 40 and w.free(x - q * 1.4, x + q * 1.4, z - q * 1.4, z + q * 1.4) and w.stone(x, z) and (y := w.flat(x - q * 1.2 - 1, x + q * 1.2 + 1, z - q * 1.2 - 1, z + q * 1.2 + 1, .8)) is not None: h.put('splinter', w, x, z, sp.spall, q, k, base=y, box=(x - q * 1.6, x + q * 1.6, z - q * 1.6, z + q * 1.6)); n += 1
            done = n > 4
    # windows shut with what the owner had, on the ground floor of closed houses
    for i, k in BOARDED.items():
        h = H.get(i); n = 0
        for w in sorted(h.W if h else [], key=lambda w: (not w.front, -w.L)):
            for q in w.windows:
                if n < 2 and q[6] == 0 and not q[4] and not w.party and q[5] != 'open' and (q[5] != 'shut' or not n) and w.front: h.put('boarded', w, (q[0] + q[1]) / 2, (q[2] + q[3]) / 2, sp.boards, q[1] - q[0] + 6, q[3] - q[2] + 4, (k + n) % 3, base=float(w.depth(q[0] + 2, q[1] - 2, q[2] + 2, q[3] - 2).max()), name='boards'); w.taken = getattr(w, 'taken', set()) | {q[:4]}; n += 1
    # above used doors, on the tiles: poles that hold the snow back
    for i in ('N1', 'S1', 'B1', 'E1', 'O1', 'O1e', 'A_house'):
        h = H.get(i)
        for w in h.W if h else []:
            if not w.gutter or not [d for d in w.doors if d[2] < 40]: continue
            tn = slope(h, w)
            if tn is None: continue
            d = [d for d in w.doors if d[2] < 40][0]; m = (d[0] + d[1]) / 2; l = min(150.0, 2 * min(m, w.L - m) - 16)
            if l > 60: h.put('snowguard', w, m, tn[1], pitched(sp.snow_guard, tn[0]), l, 2 if tn[0] > 42 else 1, base=tn[2], name='snowguard')
    # sweep's ladder on one slope
    for i in ('N1', 'S1', 'W1', 'B_mill', 'O2', 'O2e'):
        h = H.get(i); w = next((w for w in h.W if w.gutter and not [d for d in w.doors if d[2] < 40]), None) if h else None; tn = slope(h, w) if w else None
        if tn: a = math.radians(tn[0]); l = min(150.0, (h.info['ridge'] or 0) / math.sin(a) - 26); l > 50 and h.put('sweep', w, w.L * .62, tn[1] + 8, pitched(sp.ladder_boards, tn[0] - 90), l, base=tn[2] - 8 / math.tan(a), name='roof_ladder')
    # warning laths under steep eaves without a snow guard
    for i in ('W2', 'NW2', 'E2', 'S2a'):
        h = H.get(i)
        for w in sorted(h.W if h else [], key=lambda w: not w.front):
            if w.gutter and not w.party and spot(F, h, w, 'laths', 28, 6, 86, 0, lambda x, g, y: h.put('laths', w, x, g, sp.lath_sign, base=max(0, y), box=(x - 15, x + 15, g - 4, g + 88)), 3.0): break
    bridges(F, H)


def pitched(fn, a): return lambda K, *q, **kw: fn(K.at(0, 0, 0, pitch=a), *q, **kw)


def slope(h, w):
    """(degrees, z, how far out) of the tiles a little above an eave, read off the wall's picture"""
    s0, s1 = int(w.L * .3 // 2), int(w.L * .7 // 2); P = []
    for z in np.arange(w.eave - 24, w.eave + 40, 2.0):
        j = int((z + 40) // 2)
        if j < w.D.shape[1]:
            d = float(np.median(w.D[s0:s1, j]))
            if d > -8.5: P.append((z, d))
    P = [q for q in P if q[0] > w.eave - 4 and q[1] < 14]
    P = [q for a, q in zip(P, P[1:]) if a[1] - q[1] > .4]
    if len(P) < 3: return None
    z, d = np.array(P).T; k = np.polyfit(d, z, 1); a = math.degrees(math.atan(-k[0]))
    return (a, float(np.polyval(k, 2.0)), 2.0) if 18 < a < 68 else None


def bridges(F, H):
    """the two footbridges: dressed corbels and struts under both ends, height board and field cable below, goods along the closed bays"""
    C, K = F.C, kit(); sp = K.sp
    for w_ in C.d.get('sky_ways', []):
        a, b = np.array(w_['from'][:2], float), np.array(w_['to'][:2], float); L = float(np.linalg.norm(b - a)); u = (b - a) / L; v = np.array([-u[1], u[0]]); f, half = float(w_['floor']), float(w_['w']) / 2; west = b[0] < 0
        for at, n, nm in ((a, u, 'a'), (b, -u, 'b')):              # the two walls it rests on, seen from the road
            r = np.array([-n[1], n[0]]); p, q = at - r * (half + 24), at + r * (half + 24)
            if np.cross(q - p, n) > 0: p, q = q, p
            g = min(C.surf(*(at + n * 30)), C.surf(*(at + n * 10 + r * 40))); h = Loose(F, w_['house'] if nm == 'a' else 'gate_w' if west else 'gate_e', w_['id'] + '_' + nm, tuple(p), tuple(q), f, west)
            w = h.W[0]
            for s in (31.0, w.L - 31.0): h.put('bridge', w, s, -16.0, sp.corbel, 22.0, 14.0, 18.0, name='corbel')
            if f - g - 60 > HEAD:
                for s in (31.0, w.L - 31.0): h.put('bridge', w, s, -16.0 - 6, sp.strut, 34.0, 32.0, name='strut')
        for sg in (1, -1):                                        # the two long sides, seen from inside: the wall is at half - 5.5
            p, q = a + v * sg * (half - 5.5), b + v * sg * (half - 5.5)
            if np.cross(q - p, -v * sg) > 0: p, q = q, p
            h = Loose(F, w_['id'], '%s_%s' % (w_['id'], 'n' if (v * sg)[1] > 0 else 's'), tuple(p), tuple(q), f, west); w = h.W[0]; n = max(4, round(L / 54)); step = L / n
            for k in range(n):
                out = v * sg; closed = (k + (out[1] > 0)) % 4 == 2; m = a + u * (k + .5) * step + out * (half - 5.5); s = w.sd.s_of((*m, 0))
                if closed and 1 < k < n - 2: h.put('goods', w, s, 98.0 if west else 26.0, sp.yarn if west else sp.parcels, *((7, 42.0) if west else (42.0,)), name='yarn' if west else 'parcels')
            if sg > 0:                                             # board on the bearer over the lane, both ways; the scraped beam; the cable
                for k in (0, 1):
                    m, r = (a + b) / 2 + v * (half + 1.6) * (1 if k else -1), v * (1 if k else -1); p2, q2 = m - u * 40, m + u * 40
                    if np.cross(q2 - p2, r) > 0: p2, q2 = q2, p2
                    hb = Loose(F, w_['id'], '%s_board%d' % (w_['id'], k), tuple(p2), tuple(q2), f, west); hb.put('bridge', hb.W[0], 26.0, -13.0, sp.board_height, base=-1.0 + 2.2, name='height'); k and hb.put('bridge', hb.W[0], 4.0, -14.0, sp.scar, 62.0, 2.6, 1.0, 5, base=-.7, name='scraped')
                n_ = 9; h.put('bridge', w, 0.0, 0.0, sp.field_wire, [(L * i / n_, -1.2, 100.5 - (2.6 if i % 2 else 0)) for i in range(n_ + 1)], base=3.0, name='wire')
    t = wall_at(F, 'O1', (-1662, -149))
    if t:
        h, w, s = t; g = w.g(s); y = w.flat(s - 31, s + 31, g + 2, g + 24, 3.0)
        if w.free(s - 31, s + 31, g, g + 30) and y is not None and not w.room(s - 30, s + 30, g + 1, g + 18, 15): h.put('bench', w, s, g, K.bench, base=max(0, y), box=(s - 31, s + 31, g - 6, g + 22)); h.solid(w, s - 29, s + 29, max(0, y) + 17, 17.4, 'bench')
        case(F, h, w, s)
    t = wall_at(F, 'O1e', (1662, 95))
    if t: case(F, *t)


def case(F, h, w, s):
    for x in (s, s + 16, s - 16, s + 30, s - 30):
        g = w.g(x); y = w.flat(x - 14, x + 14, g + 36, g + 74, 2.0) if w.free(x - 15, x + 15, g + 36, g + 74) else None
        if y is not None and not w.room(x - 14, x + 14, g + 36, g + 74, 5): h.put('timetable', w, x, g + 55, kit().sp.case_, base=y, box=(x - 15, x + 15, g + 36, g + 74), name='case'); return True


def openings(F, h):
    """a sill under every window that has none, and shutters folded back beside the windows of homes with a smooth wall. They only cover blind wall, never an opening"""
    K = kit(); sp = K.sp; near = math.hypot(*h.at) < 2600; hung = 0
    if h.kind in ('shed', 'signal') or not near: return
    for w in h.W:
        if w.party: continue
        for q in w.windows:
            a, b, lo, hi, used, cell, st = q; m = (a + b) / 2; skin_ = w.depth(a, b, lo - 14, lo - 8); led = w.depth(a, b, lo - 5, lo + .9)
            if not skin_.size or not led.size or skin_.min() < -8: continue
            y, e = float(np.median(skin_)), float(led.max())
            if e > y + 5 or y > 30: continue
            timber = w.M[int(m // 2), min(w.M.shape[1] - 1, int((lo - 10 + 40) // 2))] == 6 or h.info['facade'] in ('timber', 'slate')
            if any(o[4] not in ('window', 'pipe') and o[0] < b + 5 and o[1] > a - 5 and o[2] < lo + 1 and o[3] > lo - 5 for o in w.rects): continue
            u = b - a + (6 if timber else 12); o = max(e - y, 0) + 4.2; h.put('sill', w, m, lo, sp.window_sill, u, o, 0 if not timber else 1, base=y, name='sill'); k = seed(h.name, w.w, round(a), round(lo)) % 12
            if k < 10: stain(h, w, 'runs', 'sill%d' % (k % 2), m, lo - 5 - (30 + 3.4 * k), lo - (4.4 if not timber else 3.0), u + 2, k % 3 == 0, 1.4, .3)
            if k % 4 == 0 and w.front and lo - w.g(m) < 260: h.put('drips', w, m, lo - (3.6 if not timber else 2.2), sp.drips, u - 4, 5, 9.0, base=y + o - .8, name='drips')
            if not h.homey or st > 1 or cell == 'shut' or h.info['facade'] in ('brick', 'sixties', 'east') or q[:4] in getattr(w, 'taken', ()) or w.w != h.main.w and not w.front and st > 0: continue
            u = (b - a) / 2; P = [(a - 8 - u, a - 8), (b + 8, b + 8 + u)]; Y = []
            for c0, c1 in P:
                M = w.M[max(0, int(c0 // 2)):int(c1 // 2) + 1, int((lo + 40) // 2):int((hi + 40) // 2)]; oak = h.info['facade'] == 'timber' and st > 0; v = w.flat(c0, c1, lo - 1, hi + 1, 3.8 if oak else 1.6) if c0 > 6 and c1 < w.L - 6 and (oak or not (M == 6).mean() > .1) and w.free(c0 - 1, c1 + 1, lo - 2, hi + 2, but=[o[:4] for o in w.rects if o[4] == 'window' and abs((o[0] + o[1]) / 2 - m) < 1]) else None
                Y.append(None if v is None or w.room(c0, c1, lo - 1, hi + 1, 3.5) else v)
            if None in Y: continue
            hung += 1
            for k, ((c0, c1), v) in enumerate(zip(P, Y)): h.put('shutter', w, (c0 + c1) / 2, lo - 1, sp.shutter, c1 - c0, hi - lo + 2, k, 5.0 if hung % 8 == 5 and k else 0.0, base=float(w.depth(c0, c1, lo, hi).max()), box=(c0, c1, lo - 2, hi + 2), name='shutter')


# ---------------------------------------------------------------- run
def houses(C):
    st = TO.state(C); rows = dict(st['models']); F = Front(C); F.guards = []
    for i, b in enumerate(C.d['buildings']):
        if b['id'] in SPECIAL or b.get('state') == 'ruin': continue
        for n, q in enumerate(st['plan'].get(b['id'], [])):
            name = ('cf_house_%s%s' % (b['id'], '_%d' % n if n else '')).lower()
            if name in rows and rows[name]['info']['roof'] != 'none': F.H.append(House(C, F, b, i, n, q, name[9:], rows[name]))
    F.ids = {b['id'] for b in C.d['buildings']}
    for h in F.H:
        for w in h.W:
            for a, b, lo, hi, open_, steps in w.doors: F.doors.append((w.strip(a - 16, b + 16, 0, 100), h.z + lo - 4, h.z + hi, 'door of ' + h.id))
    for g in getattr(C, 'gate_doors', None) or ():               # the gates' own doors are not in the kit
        if isinstance(g, dict) and 'x' in g: F.doors.append((S.ngon((g['x'], g['y']), 70, 8), float(g.get('floor', 0)) - 4, float(g.get('floor', 0)) + 110, 'gate door'))
    for o in C.d.get('outer_stairs', ()):
        e, s, f, wd, d = WAY.frame(C, o); a, b = -WAY.LAND / 2 - 30, WAY.LAND / 2 + WAY.RUN + 70; q = S.ccw([e.at(s + d * x, y) for x, y in ((a, 0), (b, 0), (b, wd + 12), (a, wd + 12))]); F.stairs.append((q, min(C.surf(*p) for p in q) - 10, f + 126, 'stair ' + o['id']))
    F.men = [(p, z, tag) for p, z, tag in C.floors if not callable(z) and str(tag) not in F.ids]
    order = sorted({h.id: h for h in F.H}.values(), key=lambda h: math.atan2(h.at[1], h.at[0])); F.number = {h.id: 1 + k for k, h in enumerate(order)}; return F      # numbers go through the place, as in a small town: one after the other round the church
def build(C):
    """the one call from town.py"""
    if not C.own: return
    F = houses(C)
    for h in F.H: under(F, h)
    for h in F.H: water(F, h)
    breakers(F); hoods(F); places(F)
    for h in F.H:
        for w in h.W:
            for d in w.doors:
                if d[2] < 40 and not w.party: door(F, h, w, d)
        signs(F, h); foot_of_wall(F, h); on_wall(F, h); about(F, h)
    for h in F.H: openings(F, h)
    lines(F); washing(F); leads(F)
    for h in F.H: wear(F, h); splash_zone(F, h)
    caps(F); tools_(F); write(C, F); C.front = F


def caps(F):
    """level tops that winter.py puts its snow on: rounded, 4 to 7 thick where the thing is deep enough to carry that"""
    import winter
    for h in F.H:
        for q in h.done:
            w = h.W[q['wall']]
            if not q['size']: continue
            s0, s1, d0, d1, z0, z1, _ = q['size']; top = lambda a, b, c, d, z, t: winter.top(F.C, w.strip(a, b, c, d), h.z + z, round(t, 2)); f = .85 + .3 * (seed(h.name, q['rule'], round(q['s'])) % 100) / 100
            if q['rule'] == 'porch':
                lip = {0: (1.6, .59), 1: (0.0, .37), 2: (0.0, .25)}[HOOD_KIND.get(h.id, 0)]; a, b = w.sd.P(s0 + 1, d1 - .5, 0), w.sd.P(s1 - 1, d1 - .5, 0); z = h.z + q['z'] + lip[0]; winter.edge(F.C, (a[0], a[1], z), (b[0], b[1], z), tuple(w.sd.n[:2]), lip[1], 5.5 * f); h.put('drips', w, (s0 + s1) / 2, q['z'] - .2, kit().sp.drips, s1 - s0 - 8, 9, 11.0, base=d1 - 1.0, name='drips')
            elif q['rule'] == 'letter': top(s0, s1, d0, d1, z1, 3.4 * f)
            elif q['rule'] == 'meter': top(q['s'] - 7.4, q['s'] + 7.4, d1 - 5.0, d1, q['z'] + 10, 3.6 * f)
            elif q['rule'] == 'box': top(s0 + 1, s1 - 1, max(d0, d1 - 8), d1 - .5, z1 - 3.0, 4.2 * f)
            elif q['rule'] == 'sign' and BODY.get(h.id) == 'barrel': top(q['s'] - 5, q['s'] + 5, d1 - 21, d1 - 5, q['z'] - 4.6, 4.4 * f)
            elif q['rule'] == 'board': top(s0, s1, d0, d1 - .4, z1 - 2, 4.6 * f)
            elif q['rule'] == 'oriel': u = (s1 - s0) / 2 - 16.5; top(q['s'] - u, q['s'] + u, d1 - 21.0, d1 - 15.9, z1, 4.6 * f)      # the little flat top of its roof; the rest is too steep
            elif q['rule'] == 'sill' and w.front and z0 - w.g(q['s']) < 260 and not any(v[4] and v[0] < q['s'] < v[1] and abs(v[2] - q['z']) < 3 for v in w.windows): top(s0 + 1, s1 - 1, d0 + .4, d1 - .3, q['z'] - .6, 4.6 * f)


HOOD_KIND = {i: k for a, b, ka, kb in HOOD for i, k in ((a, ka), (b, kb)) if i}


def tools_(F):
    """a few stock tools beside doors, leaning on the wall: foot out, head on the plaster (28 Dec 2026: they stood free and bolt upright, one before the door). poses in leaning.py"""
    import leaning
    n = {}
    for h in F.H:
        w = h.main; D = [q for q in w.doors if q[2] < 40]; k = {'inn': 'broom', 'baker': 'shovel', 'home': 'shovel', 'barn': 'shovel', 'office': 'broom', 'customs': 'snow'}.get(h.kind); half = 11.5 if k == 'snow' else 9.0
        if not D or not k or n.get((k, h.west), 0) > 1 or F.near(h, 'stock', k): continue
        r = F.C.rng('front/tools/' + h.name); q = leaning.pose(k, 7.0 if k == 'snow' else r.uniform(8.0, 10.0), r.uniform(-2.5, 2.5)); deep = q['foot'] + (3 if k == 'snow' else 5); v = w.level; spot_ = None
        for d in D[:1]:
            for g in (1, -1):
                for far in range(8, 62, 2):
                    x = (d[1] if g > 0 else d[0]) + g * (far + half + 5.0)
                    if spot_ or not (w.free(x - half - 1, x + half + 1, v + 1, v + 24) and w.free(x - 5, x + 5, v + 1, v + 80)): continue
                    b, low = w.flat(x - 4, x + 4, v + 48, v + 79, .6), w.flat(x - 4, x + 4, v + 3, v + 24, 2.4)
                    if b is None or low is None or low > b + 4 or w.room(x - half, x + half, v + 2, v + 74, b + deep, start=b + 2.5): continue
                    spot_ = (x, b)
        if not spot_: continue
        x, b = spot_; p = w.sd.P(x, b + q['out'], 0); foot = w.sd.at(x, b + q['foot'])
        F.C.prop(STOCK[k], (p[0], p[1], F.C.surf(*foot) + q['up']), math.degrees(math.atan2(w.sd.n[1], w.sd.n[0])) + q['yaw'], key='front/%s/%s' % (h.name, k), solid='0', tilt=q['tilt'])
        w.rects.append((x - half - 1, x + half + 1, w.level, w.level + 78, 'stock')); n[k, h.west] = n.get((k, h.west), 0) + 1; F.count['stock'] = F.count.get('stock', 0) + 1; F.where.setdefault('stock', []).append((h.at, h.id, k))


def smd(path, m):
    """axes as in models/houses/export.py smd(): (y, -x, z), v turned over"""
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']; V, U, N, idx = m.triangles()
    for k in range(len(V)):
        L.append({'b': 'cf_house_trim', 'f': 'cf_front', 's': 'cf_stain'}[m.mat[idx[k]]])
        for j in range(3): (x, y, z), (a, b, c), (u, v) = V[k, j], N[k, j], U[k, j]; L.append('0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (y, -x, z, b, -a, c, u, 1 - v))
    open(path, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')


def write(C, F):
    """props into the map; models, materials and lists into OUT"""
    rows, want = [], []; X = TO.load()['export']; d = '%s/%s' % (OUT, REL)
    for h in F.H + F.L:
        if not h.K[0].m.P: continue
        name = 'cf_front_' + h.name; kv = dict(rendercolor='%d %d %d' % h.paint)      # no fade keys: prop_static has none, and a prop with a fade leaves the merged batch (DESIGN 13)
        C.prop('%s/%s.vmdl' % (REL, name), (*h.at, h.z), h.q['yaw'], key='front/' + h.name, solid='6' if h.hulls else '0', **kv); tr = [k.m.tris() for k in h.K]; dc = [len(set(k.m.mat)) for k in h.K]; rows.append(dict(id=h.id, model=name, west=h.west, triangles=tr, draws=dc, hulls=len(h.hulls), pieces=len(h.done))); C._count('front/triangles', tr[0]); C._count('front/draws', dc[0]); want.append((name, h))
    C._count('front/models', len(rows)); [C._count('front/' + k, n) for k, n in sorted(F.count.items())]
    if C.quick: return
    os.makedirs(d, exist_ok=True); keep = set()
    for name, h in want:
        meshes, hs = [], []
        for i, k in enumerate(h.K):
            if k.m.P: smd('%s/%s_lod%d.smd' % (d, name, i), k.m); meshes.append('%s_lod%d' % (name, i))
        for i, p in enumerate(h.hulls): X.modelio.write_hull_smd('%s/%s_hull%d.smd' % (d, name, i), [np.array(p, float)]); hs.append('%s_hull%d' % (name, i))
        M = {m for k in h.K for m in k.m.mat}; remap = [('cf_house_trim.vmat', X.MREL + '/cf_house_trim.vmat')] * ('b' in M) + [('cf_front.vmat', kit().SH.REL + '/cf_front.vmat')] * ('f' in M) + [('cf_stain.vmat', kit().SH.REL + '/cf_stain.vmat')] * ('s' in M)
        open('%s/%s.vmdl' % (d, name), 'w', newline='\n').write(X.modelio.vmdl_text(name, REL, meshes, remap, hs, surface='wood', lod_thresholds=[t / X.modelio.LOD_SCALE for t in SWITCH[:len(meshes)]])); keep |= {name + '.vmdl'} | {q + '.smd' for q in meshes + hs}
    [os.remove(d + '/' + f) for f in os.listdir(d) if f.startswith('cf_front_') and f not in keep]
    if not os.path.exists('%s/%s/cf_front_color.png' % (OUT, kit().SH.REL)): kit().SH.build(OUT)
    if not os.path.exists('%s/%s/cf_stain_color.png' % (OUT, kit().SH.REL)): kit().ST.build(OUT)
    open(OUT + '/compile_list.txt', 'w', newline='\n').write('\n'.join([kit().SH.REL + '/cf_front.vmat', kit().SH.REL + '/cf_stain.vmat'] + sorted('%s/%s.vmdl' % (REL, n) for n, h in want)) + '\n'); report(F, rows, OUT + '/front.json')


def report(F, rows, path):
    json.dump(dict(rules=RULES, count=F.count, houses=rows, cover=F.cover, pieces=[q for h in F.H + F.L for q in h.done], wires=F.count.get('wires', 0)), open(path, 'w'), indent=0, default=float)
