"""green.py: what grows in mg_coldfront besides the trees, in December: kitchen gardens behind the houses, box hedges and roses at their walls, spruce twigs in the window boxes, yews at the church,
ivy on old walls and ruins, thorns on the field banks, reeds along the river, thistles and dry grass on the railway land.

  build(C)      one part of the last pass (extras.py); models of tools/make_green.py
Rules: every plant asks C.may_dress first (doors, walkways, tank ways, spawns, stairs) and keeps off the road, the foot routes and the tank ways. What a man could hide in stays under 48 u or
stands against a wall, away from flags and spawns. Hedges, beds, yews and fruit trees are solid, the rest is not. No fade keys: a prop with one leaves the merged batch, the far meshes do that work.
AI-generated (Claude) for skink52."""
import json, math, os
import numpy as np
import shapes as S, town_walls as TW

REL = 'models/coldfront/green/cf_g_%s.vmdl'; DATA = os.environ.get('COLDFRONT_GREEN', 'F:/CS2Offload/coldfront_extras_20261229/green') + '/green.json'
MOST = 450
CAP = dict(church=10, box=36, garden=78, foot=46, ivy=62, reed=62, bank=88, rail=40, edge=60, corner=150)         # props a group may use; together less than MOST or the last group gets what is left
SOLID = {'hedge', 'hedge_long', 'yew', 'bed_kale', 'bed_sprouts', 'beans', 'fruit'}
LONG = dict(weeds=52.0, reed_belt=58.0)                                                       # long ones follow the ground: half the length over which its slope is taken
YARD = [((-372, 1840), 270), ((60, 1735), 230), ((2690, 40), 240), ((2675, -212), 150), ((1900, -380), 170), ((868, 672), 160), ((1862, 629), 150), ((745, -1352), 150), ((1302, 778), 140), ((1180, 905), 90), ((-1180, -905), 90), ((868, 1262), 90),
        ((-1428, -1456), 270), ((-430, 1447), 150), ((885, -2453), 150), ((1536, 592), 50), ((-1500, -598), 50), ((-1428, 2290), 50), ((1424, -2281), 50)]      # places of yard.py: the second line is the playground, the bus stops and the signposts


try: from walls_extra import LOOK as OTHER                                                        # walls that became stacks, fences, hoardings: nothing climbs or roots there
except ImportError: OTHER = {}


def turned(p, yaw, x, y): c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); return p[0] + c * x - s * y, p[1] + s * x + c * y
def facing(n): return math.degrees(math.atan2(n[1], n[0])) - 90.0                                    # yaw that turns a model's +y to n


class Green:
    def __init__(self, C):
        self.C, self.d, self.L = C, C.d, C.gl; YARD.extend((tuple(q), 130) for b in C.d['bridges'] if b['kind'] == 'foot' for q in (b['line'][0], b['line'][-1]) if (tuple(q), 130) not in YARD); self.J = json.load(open(DATA)); self.n, self.kinds, self.group, self.at, self.why = {}, {}, '', [], {}
        self.flags = [(f['at'], f['r']) for f in self.d['flags']]; self.spawns = [s['at'] for f in self.d['flags'] for s in f['spawns']]; self.bases = [b['poly'] for b in self.d['bases'].values()]; self.inn = [S.ccw(C.core.poly_of(b)) for b in self.d['buildings'] if b.get('state') != 'ruin']

    def r(self, k): return self.C.rng('green/' + k)
    def ras(self, k, x, y): return float(self.L.at(getattr(self.L, k), x, y))

    def water(self, x, y):
        """height of the water over the ground here, or None"""
        R = self.C.R; i, j = int((x - R.x0) / R.cell), int((y - R.y0) / R.cell)
        if not (0 <= i < R.nx and 0 <= j < R.ny): return None
        w = float(R.water[j, i]); return w - self.C.surf(x, y) if w > -900 else None

    def left(self): return min(CAP[self.group] - self.n.get(self.group, 0), MOST - sum(self.n.values()))

    def foot(self, kind, p, yaw, k=1.0, pad=0.0):
        """the ground the plant takes: its solid part, or most of its spread"""
        v = self.J[kind]; a, b = (v['solid'] if kind in SOLID else (v['min'], v['max'])); m = 1.0 if kind in SOLID else .74; x0, y0, x1, y1 = a[0] * k * m - pad, a[1] * k * m - pad, b[0] * k * m + pad, b[1] * k * m + pad
        return S.ccw([turned(p, yaw, x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])

    def bad(self, kind, p, yaw, k=1.0, road=20, foot=44, track=110, pad=2.0, wall=False, wet=False, slope=14.0, near=0.0, soft=True):
        """None when the plant may stand here, else why not"""
        C = self.C; q = self.foot(kind, p, yaw, k, pad); h = self.J[kind]['max'][2] * k
        if not all(S.inside(*c, self.d['boundary']) for c in q): return 'outside'
        if any(S.inside(*p, b) for b in self.bases + self.inn): return 'inside'
        for c in q + [p]:
            if self.ras('road', *c) < road: return 'road'
            if self.ras('foot', *c) < foot: return 'foot route'
            if self.ras('track', *c) < track: return 'tank way'
            w = self.water(*c)
            if not wet and w is not None and w > -2: return 'water'
        if soft and self.ras('rim', *p) <= 0: return 'paved'
        if any(math.dist(p, a) < r for a, r in YARD): return 'yard'
        if any(math.dist(p, b[:2]) < b[2] / 2 + 30 for w in self.d['walls'] for b in w.get('breach') or ()): return 'breach'
        if any(math.dist(p, a) < 130 for a in self.spawns): return 'spawn'
        if h > 30 and not wall and any(math.dist(p, a) < r * .9 for a, r in self.flags): return 'flag'
        if near and any(math.dist(p, a) < near for a, _ in self.at): return 'near'
        z = [C.surf(*c) for c in q]
        if max(z) - min(z) > slope: return 'slope'
        t = C.may_dress(q, max(24.0, h)); return 'taken: ' + t.split(':')[0].split()[0] if t else None

    def put(self, kind, p, yaw, k=1.0, z=None, dark=None, reserve=True, tilt=(0.0, 0.0)):
        """place it without asking. It stands on the lowest corner of its ground"""
        if self.left() <= 0: return False
        C = self.C; q = self.foot(kind, p, yaw, k); r = self.r('tone%d' % sum(self.n.values())); solid = kind in SOLID
        if z is None: z = min(C.surf(*c) for c in q + [p]); z = max(z, C.surf(*p) - (6 if solid else 8))
        g = (r.uniform(.84, 1.0) if dark is None else dark) * 255; c = [int(min(255, g * f)) for f in (1, r.uniform(.96, 1.0), r.uniform(.92, 1.0))]; i = sum(self.n.values()); small = self.J[kind]['max'][2] * k < 30 or kind == 'sprigs'
        C.prop(REL % kind, (p[0], p[1], z), yaw % 360, k, 'green/%s%d' % (kind, i), '6' if solid else '0', tilt=tilt, rendercolor='%d %d %d' % tuple(c), **(dict(disableshadows='1') if small else {}))
        self.n[self.group] = self.n.get(self.group, 0) + 1; self.kinds[kind] = self.kinds.get(kind, 0) + 1; self.at.append((p, kind))
        if solid: v = self.J[kind]; C.solid(q, z + v['solid'][0][2] * k, z + v['solid'][1][2] * k, 'green/%s%d' % (kind, i), 'detail')
        elif reserve: C.reserve(self.foot(kind, p, yaw, k * .8), 'green')
        return True

    def ask(self, kind, p, yaw, k=1.0, **kw):
        extra = {a: kw.pop(a) for a in ('dark', 'z', 'reserve', 'tilt') if a in kw}
        if self.left() <= 0: return False
        if kind.startswith('spruce') and not 12 < self.ras('solid', *p) < 46: kind, k = 'spruce_b', min(k, 47.0 / self.J['spruce_b']['max'][2])      # taller than a crouching man only against a wall or a fence
        t = self.bad(kind, p, yaw, k, **kw)
        if kind in LONG and 'tilt' not in extra: e = LONG[kind] * k; a, b = turned(p, yaw, -e, 0), turned(p, yaw, e, 0); za, zb = self.C.surf(*a), self.C.surf(*b); extra['tilt'] = (math.degrees(math.atan2(za - zb, 2 * e)), 0.0); extra.setdefault('z', min(self.C.surf(*p), (za + zb) / 2) - 1.5)
        if t: self.why[self.group + ' ' + t] = self.why.get(self.group + ' ' + t, 0) + 1; return False
        return self.put(kind, p, yaw, k, **extra)

    def note(self): c = self.C; c.note('green: %d props: %s' % (sum(self.n.values()), ', '.join('%s %d/%d' % (k, v, CAP[k]) for k, v in self.n.items()))); c.note('green models: ' + ', '.join('%s %d' % q for q in sorted(self.kinds.items(), key=lambda q: -q[1])))


# ---------------------------------------------------------------- church
def church(G):
    """a pair of clipped yews at the ways into the church and at the gate of the cemetery; ivy on the old masonry between the buttresses"""
    G.group = 'church'; C = G.C; keep = [(S.centre(p), t) for p, t in C.keep if t.startswith('door') and 'church' in t]
    b = {q['id']: S.ccw(C.core.poly_of(q)) for q in G.d['buildings'] if q['id'] in ('church', 'church_tower')}; done = []
    for m, t in keep:
        w, e = min(((id_, i) for id_, p in b.items() for i in range(len(p))), key=lambda q: TW._seg(m, b[q[0]][q[1] - 1], b[q[0]][q[1]])); p = b[w]; u, v = p[e - 1], p[e]; L = math.dist(u, v); n = ((v[1] - u[1]) / L, -(v[0] - u[0]) / L); s = ((m[0] - u[0]) * (v[0] - u[0]) + (m[1] - u[1]) * (v[1] - u[1])) / L
        if any(math.dist(m, a) < 260 for a in done): continue
        for out in (46, 60, 78):
            for half in (62, 74, 88, 104, 124):
                q = [(u[0] + (v[0] - u[0]) * (s + e_ * half) / L + n[0] * out, u[1] + (v[1] - u[1]) * (s + e_ * half) / L + n[1] * out) for e_ in (-1, 1)]
                if all(G.bad('yew', c, 0, .92, road=0, foot=26, track=80, wall=True, soft=False) is None for c in q): break
            else: continue
            [G.put('yew', c, 37 * i, .92 + .05 * i, dark=.92) for i, c in enumerate(q)]; done.append(m); break
    if not done:                                                                                     # men start at the doors of the layout: then in front of a blind wall, even from its middle
        P = []
        for id_, p in b.items():
            for i in range(len(p)):
                a, c = p[i - 1], p[i]; L = math.dist(a, c); u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L); n = (u[1], -u[0])
                if L >= 130: P += [(abs(o) / 3 + abs(half - L * .27), [(a[0] + u[0] * (L / 2 + o + e * half) + n[0] * 36, a[1] + u[1] * (L / 2 + o + e * half) + n[1] * 36) for e in (-1, 1)]) for half in range(34, 100, 4) for o in range(-int(L / 2 - half), int(L / 2 - half) + 1, 6) if half < L / 2 - 24]
        for _, q in sorted(P):
            if all(G.bad('yew', c, 0, .97, road=0, foot=30, track=80, wall=True, soft=False) is None for c in q): [G.put('yew', c, 37 * i, .92 + .05 * i, dark=.92) for i, c in enumerate(q)]; break
    for id_, p in b.items():
        for i in range(len(p)):
            a, c = p[i - 1], p[i]; L = math.dist(a, c)
            if L < 100: continue
            u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L); n = (u[1], -u[0]); spots = [s for s in np.arange(56, L - 55, 9) if on_wall(G, (a[0] + u[0] * s, a[1] + u[1] * s), u, n, 34, 86)]
            if spots and len([1 for _, k in G.at if k.startswith('ivy')]) < 4: s = G.r('church%d' % i).choice(spots); G.put('ivy_b', (a[0] + u[0] * s + n[0], a[1] + u[1] * s + n[1]), facing(n), 1.0, z=min(C.surf(a[0] + u[0] * (s + o) + n[0] * 9, a[1] + u[1] * (s + o) + n[1] * 9) for o in (-28, 0, 28)))
    for x, y0, y1 in ((-886, -2995, -3108),):                                                        # gap in the cemetery wall
        for y in (y0 + 34, y1 - 34): any(G.ask('yew', (x + o, y), 20, .95, wall=True, foot=30, dark=.92) for o in (44, 58, 72))


def on_wall(G, p, u, n, half, h, tag=None, back=9, skip=()):
    """True when the wall behind p stands there over the whole width and height, and nothing is in front of it"""
    C = G.C; z = min(C.surf(p[0] + u[0] * o + n[0] * 8, p[1] + u[1] * o + n[1] * 8) for o in (-half, 0, half)); q = lambda d0, d1, a=-half, b=half: S.ccw([(p[0] + u[0] * s + n[0] * d, p[1] + u[1] * s + n[1] * d) for s, d in ((a, d0), (b, d0), (b, d1), (a, d1))])
    for o in np.linspace(-half, half, 5):
        t = C.hits(q(-back, -back + 3, o - 1, o + 1), z + h - 4, z + h)
        if not t or tag and not any(tag in v for v in t): return False
    f = q(5, 17); return not C.hits(f, z + 2, z + h, skip=skip) and not C.may_dress(f, 24) and all(S.inside(*c, G.d['boundary']) for c in f)


# ---------------------------------------------------------------- houses
def boxes(G):
    """spruce and box twigs in the window boxes that hang there already (town_front.py)"""
    G.group = 'box'; F = getattr(G.C, 'front', None)
    for h in F.H if F else ():
        for q in h.done:
            if q['rule'] != 'box' or not q.get('size') or G.left() <= 0: continue
            s0, s1, d0, d1, z0, z1 = q['size'][:6]; w = h.W[q['wall']]; n = w.sd.n; k = min(1.15, max(.6, (s1 - s0 - 2) / 40.0)); G.put('sprigs', w.sd.at((s0 + s1) / 2, d0), facing(n), k, z=h.z + q['z'] + 6.4, reserve=False)


def at_houses(G):
    """at the foot of the walls of homes, where the ground is soft: a box ball each side of the door, a low hedge, dead border flowers, roses tied up; pears trained on a sunny wall"""
    F = getattr(G.C, 'front', None); r = G.r('houses')
    if not F: return
    for h in sorted(F.H, key=lambda h: -h.homey):
        for w in sorted(h.W, key=lambda w: not w.front):
            if w.party or not (h.homey or h.kind in ('quarters', 'customs', 'mill', 'signal', 'home')): continue
            sd = w.sd; yaw = facing(sd.n); took = []
            def spot(kind, s, out, k=1.0, high=None):
                v = G.J[kind]; a, b, top = v['min'][0] * k * .85, v['max'][0] * k * .85, high or v['max'][2] * k; g = w.g(s, out)
                if s + a < 3 or s + b > w.L - 3 or any(s + a < y and s + b > x for x, y in took) or not w.free(s + a, s + b, g + 1, g + top - 2): return False
                if abs(w.g(s + a, out) - w.g(s + b, out)) > 7 or w.room(s + a, s + b, g, g + top, out + v['max'][1] * k * .8): return False
                p = sd.at(s, out)
                if G.ras('rim', *sd.at(s, out + 10)) <= 0 or G.ras('road', *p) < 12 or any(math.dist(p, c) < q for c, q in YARD) or any(math.dist(p, c) < 110 for c in G.spawns) or not G.put(kind, p, yaw + (r.uniform(0, 360) if kind.startswith(('ball', 'rose')) else 0), k): return False
                took.append((s + a - 3, s + b + 3)); return True
            G.group = 'foot'
            for d in [d for d in w.doors if d[2] < 30][:2]:
                for off in (17, 22, 28):
                    if spot('ball_b', d[0] - off, 14): break
                for off in (17, 22, 28):
                    if spot('ball_b', d[1] + off, 14): break
            if sd.n[1] < .3 and G.kinds.get('espalier', 0) < 7:                                          # not on the north side
                any(spot('espalier', s, 1.2, 1.0, 84) for s in np.arange(60, w.L - 58, 8))
            kinds = ['hedge_long', 'border', 'hedge', 'rose', 'shrub_low'] if w.front or r.random() < .5 else ['border', 'rose', 'hedge', 'shrub_low']; s = r.uniform(18, 40); k = 0
            while s < w.L - 20 and k < 4:
                m = kinds[r.randrange(len(kinds))]
                if spot(m, s + G.J[m]['max'][0] * .85, 17 if m.startswith('hedge') else 14): k += 1; s += 2 * G.J[m]['max'][0] * .85 + r.uniform(6, 60)
                else: s += 14


def gardens(G):
    """kitchen gardens: beds side by side along a house or a garden wall, bean poles, a young fruit tree, roses, a hedge towards the way"""
    G.group = 'garden'; C = G.C; F = getattr(C, 'front', None); r = G.r('gardens'); A = []
    for h in F.H if F else ():
        if h.homey or h.kind in ('quarters', 'shed', 'mill'): A += [(w.sd.at(s, 0), tuple(w.sd.n), 2 if h.homey else 1, h.id) for w in h.W if not w.party for s in np.arange(60, max(61, w.L - 40), 70)]
    for w in G.d['walls']:
        if not any(k in w.get('note', '') for k in ('garden', 'orchard', 'estate', 'cemetery')) and not w['id'].startswith(('A_w', 'ring_out')) or 'cemetery' in w.get('note', ''): continue
        ln = [tuple(q[:2]) for q in w['line']]; T = S.cum(ln)[-1]
        for s in np.arange(70, max(71, T - 60), 80):
            (x, y), (x2, y2) = S.at_s(ln, s), S.at_s(ln, min(T, s + 5)); a = math.atan2(y2 - y, x2 - x)
            for e in (-1, 1): n = (-math.sin(a) * e, math.cos(a) * e); A.append(((x + n[0] * w['t'] / 2, y + n[1] * w['t'] / 2), n, 2, w['id']))
    SET = [('bed_kale', 0, 46), ('bed_sprouts', 0, 100), ('beans', 104, 48), ('bed_kale', 104, 100), ('fruit', -92, 60), ('rose', -62, 100), ('rose', -62, 128), ('rose', -90, 114), ('hedge_long', 2, 158), ('hedge_long', 112, 158), ('ball_a', 60, 158), ('border', 104, 16), ('border', -4, 14), ('litter', 16, 186), ('litter', 98, 185), ('litter', 176, 104), ('fruit', 176, 76)]; score = []
    for p, n, base, id_ in A:
        yaw = facing(n); q = lambda x, y: turned(p, yaw, x, y); ok = [i for i, (k, x, y) in enumerate(SET) if G.bad(k, q(x, y), yaw, near=0, foot=36) is None]
        if len([i for i in ok if i < 5]) >= 2 and len(ok) >= 7: score.append((len(ok) + base + r.random(), p, yaw, id_))
    score.sort(key=lambda q: -q[0]); got = []; C.note('green gardens: %d places tried, %d fit' % (len(A), len(score)))
    for c, p, yaw, id_ in score:
        if len([1 for a, _ in got if (a[0] < 0) == (p[0] < 0)]) >= 3 or any(math.dist(p, a) < 620 for a, _ in got): continue
        if G.left() < 9: break
        n = sum(G.ask(k, turned(p, yaw, x + r.uniform(-3, 3), y + r.uniform(-2, 2)), yaw + (r.uniform(0, 360) if k in ('rose', 'fruit', 'ball_a', 'litter') else r.uniform(-1.5, 1.5)), foot=36) for k, x, y in SET)
        if n > 4: got.append((p, '%s %d,%d: %d' % (id_, *p, n)))
    walls = [w for w in G.d['walls'] if TW.style(C, w)[0] in ('brick', 'stone') and w['h'] >= 88 and w['id'] not in OTHER and 'cemetery' not in w.get('note', '') and not w['id'].startswith(('cem', 'dep_', 'E_', 'lot_', 'view_', 'b_'))]; P = [(r.random() + min(math.dist(p, a) for a, _ in got) / 500, p, u, n) for w in walls for p, u, n, _ in faces(G, w, 30, r)] if got else []; done = []
    for _, p, u, n in sorted(P):                                                                         # pears on wires at bare garden walls that see the sun, the ones by the beds first
        if len(done) >= 6: break
        if n[1] > .35 or any(math.dist(p, a) < 420 for a in done) or not on_wall(G, p, u, n, 58, 84): continue
        q = (p[0] + n[0] * 2.4, p[1] + n[1] * 2.4)
        if G.ras('road', *q) < 34 or G.ras('foot', *q) < 40 or G.ras('track', *q) < 118 or any(math.dist(q, a) < 120 for a in G.spawns) or any(math.dist(q, c) < d for c, d in YARD): continue
        if G.put('espalier', q, facing(n)): done.append(p)
    C.note('green gardens at ' + '; '.join(q for _, q in got))


# ---------------------------------------------------------------- walls
def faces(G, w, step, r):
    """places along both faces of a layout wall: point on the face, direction, normal"""
    ln = [tuple(q[:2]) for q in w['line']]; T = S.cum(ln)[-1]; out = []
    for e in (-1, 1):
        s = r.uniform(.3, 1) * step
        while s < T - 20: (x, y), (x2, y2) = S.at_s(ln, max(0, s - 4)), S.at_s(ln, min(T, s + 4)); l = math.dist((x, y), (x2, y2)); u = ((x2 - x) / l, (y2 - y) / l); n = (-u[1] * e, u[0] * e); c = S.at_s(ln, s); out.append(((c[0] + n[0] * w['t'] / 2, c[1] + n[1] * w['t'] / 2), (u[0] * e, u[1] * e), n, s)); s += step * r.uniform(.8, 1.3)
    return out


IVY = dict(ivy_a=(46, 108), ivy_c=(68, 100), ivy_d=(38, 112), ivy_b=(30, 80), ivy_e=(33, 74)); OVER = dict(ivy_top=44, ivy_top_b=68, ivy_top_c=30)      # half the width and the height a patch needs behind it


def ivy(G):
    """ivy where masonry is old and left alone: stone banks, garden, cemetery and estate walls, ruins, blind walls of old houses"""
    G.group = 'ivy'; C = G.C; r = G.r('ivy'); far = lambda p, q: all(math.dist(p, a) > q for a, k in G.at if k.startswith('ivy')); L = []
    for w in G.d['walls']:
        look, _ = TW.style(C, w)
        if look not in ('stone', 'brick', 'bank') or w['h'] < 88 or w['id'] in OTHER or w['id'].startswith(('dep_', 'E_', 'lot_')): continue
        for p, u, n, s in faces(G, w, 26, r): L.append((r.random() * (1.0 if look == 'brick' else .8), p, u, n, w))
    L.sort(key=lambda q: q[0])
    for _, p, u, n, w in L:
        if G.left() <= 28: break
        if not far(p, 340) or any(math.dist(p, b[:2]) < b[2] / 2 + 40 for b in w.get('breach') or ()): continue          # where the wall can be broken nothing climbs
        h = w['h']; over = h < 155 and r.random() < .42; bank = w['t'] > 40; T = sorted(OVER if over else IVY, key=lambda q: (G.kinds.get(q, 0) * (1.0 if q in ('ivy_b', 'ivy_e') else .6), q)); half = 0
        for kind in T:
            k = 1.0 if over else min(1.1, (h - 6) / G.J[kind]['max'][2]); half = OVER[kind] if over else IVY[kind][0] * k + 3
            if k > .72 and on_wall(G, p, u, n, half, h * .85, w['id']): break
        else: continue
        e = 5.6 if bank else 0.0; q = (p[0] + n[0] * e, p[1] + n[1] * e)
        if over:                                                                                     # hangs along the slope of the wall's top
            yaw = facing(n); e = half - 6; ground = lambda o: C.surf(*turned((p[0] - n[0] * w['t'] / 2, p[1] - n[1] * w['t'] / 2), yaw, o, 0)); za, z0, zb = ground(-e), ground(0), ground(e)
            if abs(za + zb - 2 * z0) < 9: G.put(kind, q, yaw, 1.0, z=min(z0, (za + zb) / 2) + h, reserve=False, tilt=(math.degrees(math.atan2(za - zb, 2 * e)), 0.0))
        else: G.put(kind, q, facing(n), k, z=min(C.surf(q[0] + u[0] * o + n[0] * 8, q[1] + u[1] * o + n[1] * 8) for o in (-half, 0, half)), reserve=False)
    for b in sorted((b for b in G.d['buildings'] if b.get('state') == 'ruin'), key=lambda b: b['id']):               # ruins: only where a wall still stands behind it
        p = S.ccw(C.core.poly_of(b)); T = []; m = 0
        for i in range(4 if len(p) == 4 else len(p)):
            a, c = p[i - 1], p[i]; l = math.dist(a, c); u = ((c[0] - a[0]) / l, (c[1] - a[1]) / l); n = (u[1], -u[0]); T += [(r.random(), (a[0] + u[0] * s, a[1] + u[1] * s), u, n) for s in np.arange(38, l - 37, 8)]
        for _, q, u, n in sorted(T):
            if m >= 2 or G.left() <= 12: break
            for kind, (half, h) in sorted(IVY.items(), key=lambda q: (G.kinds.get(q[0], 0), q[0])):
                if far(q, 170) and on_wall(G, q, u, n, half, h, b['id'], 6): G.put(kind, q, facing(n), 1.0, z=min(C.surf(q[0] + u[0] * o + n[0] * 8, q[1] + u[1] * o + n[1] * 8) for o in (-half, 0, half)), reserve=False); m += 1; break
    F = getattr(C, 'front', None)
    for h in sorted(F.H if F else (), key=lambda h: h.id):
        if h.kind in ('quarters', 'garage', 'customs', 'guard', 'signal', 'store'): continue
        for w in sorted((w for w in h.W if not w.party and not w.front), key=lambda w: len(w.windows)):
            S_ = [s for s in np.arange(56, w.L - 55, 10) if w.free(s - 50, s + 50, w.g(s) + 1, w.g(s) + 112) and (w.flat(s - 50, s + 50, w.g(s) + 24, w.g(s) + 110, 2.5) is not None) and abs(w.g(s - 46) - w.g(s + 46)) < 9 and not w.room(s - 52, s + 52, w.g(s), w.g(s) + 112, 13)]
            if S_: s = S_[len(S_) // 2]; f = w.flat(s - 50, s + 50, w.g(s) + 24, w.g(s) + 110, 2.5); q = w.sd.at(s, f); far(q, 300) and G.put('ivy_a', q, facing(w.sd.n), 1.0, z=h.z + min(w.g(s - 46), w.g(s), w.g(s + 46)), reserve=False); break


def banks(G):
    """the thorn hedge on the field banks (the layout has it; without it they are bare under the snow), with gaps where it died; brambles and dry weeds at the foot"""
    G.group = 'bank'; C = G.C; r = G.r('banks'); W = [w for w in G.d['walls'] if TW.style(C, w)[0] == 'bank' and w['id'] not in OTHER]; P = []
    stands = lambda w, q: any(w['id'] in t for t in C.hits(S.rect(q, (4, 4)), C.surf(*q) + w['h'] - 12, C.surf(*q) + w['h'] - 4))
    for w in W:
        ln = [tuple(q[:2]) for q in w['line']]; T = S.cum(ln)[-1]; s = r.uniform(64, 84)
        while s < T - 20: P.append((w, ln, s, T)); s += r.uniform(118, 142)
    r.shuffle(P); n0 = 0; own = REL_B % 'hedge_a' in own_built()
    for w, ln, s, T in P:
        if n0 >= 60: break
        for kind, half, k in (('thorn', 66 if own else 62, 1.0), ('thorn', 46, 1.0 if own else .74), ('bramble_b', 22, .85), ('shrub_low', 13, 1.0)):
            if s - half < 4 or s + half > T - 4 or not all(stands(w, S.at_s(ln, s + o)) for o in np.linspace(-half, half, 5)): continue
            a, b, c = S.at_s(ln, s - half), S.at_s(ln, s + half), S.at_s(ln, s); up = C.surf(*c) + w['h']
            if C.hits(S.ccw(S.ribbon_parts([a, c, b], 20)[0]), up + 6, up + 28, skip=(w['id'],)) or C.hits(S.ccw(S.ribbon_parts([a, c, b], 20)[-1]), up + 6, up + 28, skip=(w['id'],)): continue      # a fence or a house stands across the bank
            m = ((a[0] + b[0] + 2 * c[0]) / 4, (a[1] + b[1] + 2 * c[1]) / 4); za, zb = C.surf(*a), C.surf(*b); p = math.degrees(math.atan2(za - zb, 2 * half)); yaw = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
            z = (za + zb + 2 * C.surf(*c)) / 4 + w['h'] + r.uniform(4.0, 7.0)
            if own and kind == 'thorn':                                                 # the bare hedge of make_banks.py
                if G.left() <= 0: break
                turn = 180 * r.randrange(2); q = r.uniform(.84, 1.0) * 255; C.prop(REL_B % ('hedge_c' if half < 60 else ('hedge_a', 'hedge_b')[r.random() < .45]), (*m, z), (yaw + turn + r.uniform(-3, 3)) % 360, r.uniform(.88, 1.08), 'green/bank_hedge%d' % n0, '0', tilt=(-p if turn else p, 0.0), rendercolor='%d %d %d' % (q, q * .98, q * .95))
                G.n[G.group] = G.n.get(G.group, 0) + 1; G.at.append((m, 'thorn')); n0 += 1; break
            n0 += G.put(kind, m, yaw + r.uniform(-3, 3), k * r.uniform(.86, 1.10), z=z, reserve=False, tilt=(p, 0.0)); break
    fringe(G, W, stands)
    for w in sorted(W, key=lambda w: r.random()):
        for p, u, n, s in faces(G, w, 170, r):
            kind = ('weeds', 'bramble_a', 'bramble_b', 'weeds', 'shrub_low')[r.randrange(5)]; o = 7 + G.J[kind]['max'][1] * .6; G.ask(kind, (p[0] + n[0] * o, p[1] + n[1] * o), facing(n) + r.uniform(-4, 4), r.uniform(.84, 1.05), wall=True, foot=56, near=100, slope=20)


def fringe(G, W, stands):
    """dead grass that hangs over both edges of the banks, twigs and canes on their back: models of tools/make_banks.py, two in three lengths have it. Left out while the models are not among own_addon's"""
    C = G.C
    if REL_B % 'fringe_a' not in own_built(): return C.note('green: the grass of the field banks (make_banks.py) is not built or not in own_addon.py')
    r = G.r('fringe'); P = []; n = 0; E = []
    for w in W:                                                                         # free ends first: seen end on they are the largest bare face
        ln = [tuple(q[:2]) for q in w['line']]; T = S.cum(ln)[-1]; cut = [(S.arc(ln, g)[0], g[2] / 2) for g in w.get('gaps', ())]
        for s, e in [(0.0, -1), (T, 1)] + [(c + e * h, -e) for c, h in cut for e in (-1, 1)]:
            p = S.at_s(ln, max(0.0, min(T, s))); q = S.at_s(ln, max(0.0, min(T, s - 8 * e)))
            if not -1 < s < T + 1 or math.dist(p, q) < 6 or not stands(w, q): continue
            u = ((p[0] - q[0]) / 8, (p[1] - q[1]) / 8); o = (p[0] + 16 * u[0], p[1] + 16 * u[1])
            if TW.buried(C, w['id'], p, u) or C.hits(S.rect(o, (24, 44), math.degrees(math.atan2(u[1], u[0]))), C.surf(*o) + w['h'] * .6, C.surf(*o) + w['h'] + 10, skip=(w['id'],)): continue
            E.append((r.random(), p, u, w))
    for _, p, u, w in sorted(E, key=lambda q: q[0])[:ENDS]:
        q = r.uniform(.86, 1.0) * 255; C.prop(REL_B % 'end', (*p, C.surf(*p) + w['h'] + 1.0), math.degrees(math.atan2(u[1], u[0])) % 360, 1.0, 'green/bank_end_%d' % n, '0', rendercolor='%d %d %d' % (q, q * .97, q * .92), disableshadows='1'); n += 1
    ends = n
    for w in W:
        ln = [tuple(q[:2]) for q in w['line']]; T = S.cum(ln)[-1]; s = r.uniform(74, 84)
        while s < T - 40: P.append((w, ln, s, T)); s += r.uniform(110, 134)
    r.shuffle(P)
    for w, ln, s, T in P:
        if n >= FRINGE: break
        for kind, half in ((('fringe_a', 'fringe_b')[n % 2], 74), ('fringe_c', 43)):
            if s - half < 0 or s + half > T or not all(stands(w, S.at_s(ln, s + o)) for o in np.linspace(-half, half, 5)): continue
            a, b, c = S.at_s(ln, s - half), S.at_s(ln, s + half), S.at_s(ln, s); m = ((a[0] + b[0] + 2 * c[0]) / 4, (a[1] + b[1] + 2 * c[1]) / 4)
            if math.dist(m, c) > 4: continue                                            # the bank turns here: one side would hang in the air
            za, zb = C.surf(*a), C.surf(*b); turn = 180 * r.randrange(2); q = r.uniform(.86, 1.0); g = q * 255
            C.prop(REL_B % kind, (*m, (za + zb + 2 * C.surf(*c)) / 4 + w['h'] + 1.0), (math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) + turn) % 360, 1.0, 'green/%s_%d' % (kind, n), '0', tilt=(math.degrees(math.atan2(za - zb, 2 * half)) * (-1 if turn else 1), 0.0),
                rendercolor='%d %d %d' % (g, g * .97, g * .92), disableshadows='1'); n += 1; break
    C.note('green: grass on %d lengths and %d of %d free ends of the field banks' % (n - ends, ends, len(E)))


REL_B = 'models/coldfront/banks/cf_b_%s.vmdl'; FRINGE, ENDS = 64, 24                                                               # props for the grass in all, and of these for free ends


def own_built():
    import ctx; return ctx.own_addon.built()


# ---------------------------------------------------------------- river, railway, edges
def reeds(G):
    """reeds and cattails in beds along the natural banks, where the water is a hand deep; thinner and lower at the ends of a bed"""
    G.group = 'reed'; C = G.C; R = C.R; r = G.r('reeds'); P = []
    for j in range(2, R.ny - 2, 2):
        for i in range(2, R.nx - 2, 2):
            if R.water[j, i] < -900: continue
            x, y = R.x0 + (i + .5) * R.cell, R.y0 + (j + .5) * R.cell; w = G.water(x, y)
            if w is None or not -1 < w < 17 or not S.inside(x, y, G.d['boundary']): continue
            v = math.sin(x * .0062 + 1.3) + math.sin(y * .0071 + .4) + .6 * math.sin((x + y) * .013); P.append((v + r.uniform(-.25, .25), x + r.uniform(-7, 7), y + r.uniform(-7, 7)))
    P.sort(key=lambda q: -q[0]); C.note('green reeds: %d shallow places' % len(P))
    for belts in (True, False):
        for v, x, y in P:
            if G.left() <= (26 if belts else 0): break
            g = math.degrees(math.atan2(C.surf(x, y + 24) - C.surf(x, y - 24), C.surf(x + 24, y) - C.surf(x - 24, y))) + 90; kind = 'reed_belt' if belts else ('reed_a', 'reed_b', 'cattail')[r.randrange(3)]; k = r.uniform(.86, 1.05); wet = [G.water(*turned((x, y), g, o, 0)) for o in (-60, -30, 30, 60)]
            if belts and not all(w is not None and -5 < w < 24 for w in wet): continue
            t = G.bad(kind, (x, y), g, k, wet=True, slope=34, near=126 if belts else 74, foot=66, road=36, track=135, soft=False, pad=0)
            if t: G.why['reed ' + t] = G.why.get('reed ' + t, 0) + 1; continue
            G.put(kind, (x, y), g + 180 * r.randrange(2) + r.uniform(-3, 3), k, z=C.surf(x, y) + max(0.0, (G.water(x, y) or 0.0) - 11.0), reserve=False)


def thicket(G, p, r, kinds, most, spread, yaw=None, **kw):
    """a small company of plants round p: the tallest first, the low ones at its rim"""
    n = 0
    for i in range(most):
        d = 0 if i == 0 else r.uniform(.5, 1) * spread; a = r.uniform(0, 6.283); kind = kinds[min(i, len(kinds) - 1)]; q = (p[0] + d * math.cos(a), p[1] + d * math.sin(a)); ok = G.ask(kind, q, yaw + 180 * r.randrange(2) if yaw is not None and kind == 'weeds' else r.uniform(0, 360), r.uniform(.82, 1.08), near=30, **kw)
        if i == 0 and not ok: return 0
        n += ok
    return n


def rail(G):
    """railway land that nobody mows: thistles, tall dry grass, brambles on the slopes of the line, round the sidings and at the foot of the panel walls"""
    G.group = 'rail'; r = G.r('rail'); C = G.C; P = []
    for b in G.d['embankments']:
        ln = [tuple(q[:2]) for q in b['line']]; T = S.cum(ln)[-1]
        for s in np.arange(20, T - 20, 14):
            (x, y), (x2, y2) = S.at_s(ln, s), S.at_s(ln, s + 8); a = math.atan2(y2 - y, x2 - x); e = r.choice((-1, 1)) * (b['crest'] / 2 + r.uniform(26, 92)); P.append((x - math.sin(a) * e, y + math.cos(a) * e, math.degrees(a)))
    y = next(g['poly'] for g in G.d['grounds'] if g['id'] == 'rail_yard'); P = [p for p in P if abs(p[0]) < 4300 and abs(p[1]) < 3500]; P += [(r.uniform(y[0][0], y[1][0]), r.uniform(y[0][1], y[2][1]), r.uniform(0, 360)) for _ in range(len(P) // 3)]; r.shuffle(P); got = []
    for p in P:
        if G.left() <= 0: break
        if any(math.dist(p[:2], q[:2]) < 175 for q in got): continue
        k = [('bramble_a', 'weeds', 'grass_a'), ('weeds', 'thistle', 'grass_a'), ('shrub_b', 'weeds', 'thistle'), ('weeds', 'bramble_b', 'grass_a')][r.randrange(4)]
        if thicket(G, p[:2], r, k, r.choice((1, 2, 2, 3)), 84, yaw=p[2], slope=34, foot=64, track=125): got.append(p)


def edges(G):
    """hawthorn and hazel left standing on the strip between two fields, small spruces at the wood's edge, weeds behind the fences"""
    G.group = 'edge'; r = G.r('edges'); C = G.C; P = []; got = []
    for w in G.d['woods']:
        p = w.get('poly') or w.get('line')
        if not p: continue
        for a, b in zip(p, p[1:] + p[:1]): P += [(('spruce_a', 'spruce_b', 'shrub_a'), (a[0] + (b[0] - a[0]) * t + r.uniform(-50, 50), a[1] + (b[1] - a[1]) * t + r.uniform(-50, 50)), .5, 0.0) for t in np.arange(0, 1, 90 / max(90, math.dist(a[:2], b[:2])))]
    for p, cls, yaw in C.gl_plots:
        for a, b in zip(p, p[1:] + p[:1]): L = math.dist(a, b); P += [((('weeds', 'shrub_a', 'bramble_b'), ('shrub_b', 'weeds'), ('weeds', 'thistle', 'shrub_low'), ('bramble_a', 'shrub_a', 'weeds'))[r.randrange(4)], (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), 1.0, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))) for t in np.arange(.05, 1, 120 / max(121, L))]
    for w in G.d['walls']:
        if TW.style(C, w)[0] != 'panel' or w['id'].startswith(('b_', 'dep_')): continue
        for p, u, n, s in faces(G, w, 170, r): P.append((('weeds', 'bramble_b') if r.random() < .7 else ('bramble_b', 'weeds'), (p[0] + n[0] * 24, p[1] + n[1] * 24), .9, facing(n)))
    r.shuffle(P); P.sort(key=lambda q: q[2] + r.random() * .8); tall = 0
    for k, p, v, yaw in P:
        if G.left() <= 0: break
        if any(math.dist(p, q) < 205 for q in got): continue
        if k[0].startswith('spruce'):
            if tall >= 12: continue
            m = thicket(G, p, r, k, r.choice((1, 2, 3)), 74, foot=70, slope=22); tall += m
        else: m = thicket(G, p, r, k, r.choice((1, 2, 2, 3)), 84, yaw=yaw, foot=64, slope=22, wall=v == .9)
        if m: got.append(p)


def corners(G):
    """what is left of the budget: weeds and low thorns in the corners nobody clears, close to a wall, a stack or a wreck, all over the map and on both sides alike"""
    G.group = 'corner'; r = G.r('corners'); L = G.L; J, I = np.nonzero((L.solid > 13) & (L.solid < 27) & (L.rim > 24) & (L.road > 30) & (L.foot > 50) & (L.track > 112)); P = [(float(L.xs[i]), float(L.ys[j])) for j, i in zip(J, I)]; r.shuffle(P); got = [a for a, k in G.at]; n = [0, 0]; G.C.note('green corners: %d places' % len(P))
    for x, y in P:
        if G.left() <= 0: break
        e = int(x > 0)
        if n[e] > n[1 - e] + 14 or any(math.dist((x, y), q) < 160 for q in got) or not S.inside(x, y, G.d['boundary']): continue
        gx, gy = G.ras('solid', x + 16, y) - G.ras('solid', x - 16, y), G.ras('solid', x, y + 16) - G.ras('solid', x, y - 16); k = (('weeds', 'thistle', 'grass_a'), ('weeds', 'shrub_low', 'grass_a'), ('bramble_b', 'weeds', 'grass_a'), ('shrub_b', 'thistle', 'grass_a'), ('shrub_a', 'grass_a', 'thistle'), ('bramble_a', 'thistle', 'grass_a'))[r.randrange(6)]
        m = thicket(G, (x, y), r, k, r.choice((2, 3, 3)), 62, yaw=math.degrees(math.atan2(gy, gx)) - 90, foot=50, road=28, track=112, slope=24)
        if m: got.append((x, y)); n[e] += m


def build(C):
    if not os.path.exists(DATA): C.note('green: no models (%s), nothing planted' % DATA); return
    G = Green(C); [f(G) for f in (church, boxes, gardens, at_houses, ivy, banks, reeds, rail, edges, corners)]; G.note(); C.note('green refused: ' + ', '.join('%s %d' % q for q in sorted(G.why.items(), key=lambda q: -q[1])[:24])); return G
