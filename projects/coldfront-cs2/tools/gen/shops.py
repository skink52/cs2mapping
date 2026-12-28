"""AI-generated (Claude) for skink52. shops.py: the trade of the town. Every business can be told from the street: its name over the shop, a sign over the pavement, something in the window, its hours by the door, and
the things of the trade outside. Models and pictures: tools/make_shops.py (own_addon.py source 'shops'). Runs from extras.py after everything else stands.

What hangs on a wall is looked for: along the wall from the wished place, on an even field with nothing on it (Wall.free, .flat, .room of town_front.py), and it is left out when there is none. What stands on the ground asks
C.may_dress. Nothing here is solid but the big things in the open: poster column, pumps, stacks of the works. All lettering is invented; December 1987."""
import json, math, os
import numpy as np
import shapes as S, ctx as X
OUT = os.environ.get('COLDFRONT_SHOPS', 'F:/CS2Offload/coldfront_extras_20261229/shops'); REL = 'models/coldfront/shops'; PAINT = REL + '/cf_shop_paint.vmat'
# lettering straight on the wall: place on the sheet of 2048 as in make_shops.py PAINT
INK = {'w_inn': (0, 0, 2048, 230), 'w_brick': (0, 232, 2048, 260), 'w_mason': (0, 496, 2048, 230), 'w_garage': (0, 730, 2048, 200), 'w_seed': (0, 934, 1020, 300), 'w_coffee': (1026, 934, 1020, 300), 'w_smith': (0, 1238, 1020, 200), 'w_goods': (1026, 1238, 1020, 200),
       'w_weigh': (0, 1442, 1020, 200), 'w_fuel': (1026, 1442, 1020, 200), 'v_inn': (1368, 1850, 680, 196), 'v_pharm': (684, 1850, 680, 196)}
OTHER = {'phone': ('models/coldfront/out/cf_out_phone.vmdl', dict(min=(-32, -31, 0), max=(32, 31, 124), tris=[1492]))}
STOCK = {'bike': 'models/props/de_dust/hr_dust/dust_bicycle/dust_bicycle_wall.vmdl'}


def ang(v): return math.degrees(math.atan2(v[1], v[0]))


class Town:
    def __init__(self, C):
        self.C, self.F = C, C.front; self.J = json.load(open(OUT + '/shops.json')); self.J.update({k: v[1] for k, v in OTHER.items()}); self.H = {}; self.n = {}; self.mine = []; self.miss = []; self.ink = ([], [], []); self.tris = 0
        for h in self.F.H: self.H.setdefault(h.id, h)

    # ---------------------------------------------------------------- on a wall
    def wall(self, id_, d=None):
        """the wall of a house that looks in direction d (x, y); none given: the one with the door"""
        h = self.H.get(id_); return None if h is None else h.main if d is None else max(h.W, key=lambda w: w.sd.n[0] * d[0] + w.sd.n[1] * d[1])

    def prop(self, name, at, yaw, key, scale=1.0, solid='0', tilt=(0.0, 0.0), **kv):
        m = name if name.startswith('models/') else OTHER[name][0] if name in OTHER else '%s/cf_shop_%s.vmdl' % (REL, name); self.C.prop(m, tuple(round(float(v), 2) for v in at), yaw % 360, scale, 'shops/' + key, solid, tilt=tilt, **kv); k = name.split('/')[-1]; self.n[k] = self.n.get(k, 0) + 1; self.tris += self.J[name]['tris'][0] if name in self.J else 0

    def seek(self, w, xs, zs, e, lo, hi, out, tol=2.2, but=(), pad=1.5, low=None, glass=False):
        """the first even place: (s, z, how far the wall stands out). glass: may come close to doors and windows, never over them. e = half its width, lo and hi = its lower and upper edge from z; z counts from the ground at the wall"""
        for z0 in zs:
            for x in xs:
                g = w.g(x); z = g + z0
                if x - e < 4 or x + e > w.L - 4 or not w.free(x - e - pad, x + e + pad, z + lo - pad, z + hi + pad, but): continue
                if glass and any(x - e < q[1] + 7 and x + e > q[0] - 7 and z + lo < q[3] + 3 and z + hi > q[2] - 3 for q in w.windows + w.doors): continue
                b = w.flat(x - e, x + e, z + lo, z + hi, tol)
                if b is None or w.room(x - e, x + e, z + lo if low is None else z + low, z + hi, out + b): continue
                return x, z, float(w.depth(x - e, x + e, z + lo, z + hi).max())
        return None

    def hang(self, id_, name, xs, zs, out=4.0, d=None, tol=2.2, scale=1.0, but=(), gap=.05, box=None, w=None, roll=0.0, pad=1.5, glass=False, quiet=False, **kv):
        """a model of make_shops.py on a wall"""
        w = w or self.wall(id_, d)
        if w is None or w.party: self.miss.append('%s: %s, no wall' % (id_, name)); return None
        q = self.J[name]; e = max(-q['min'][1], q['max'][1]) * scale; lo, hi = q['min'][2] * scale, q['max'][2] * scale; xs = self.spread(w, xs) if not isinstance(xs, (list, tuple)) else [x if x >= 0 else w.L + x for x in xs]; f = self.seek(w, xs, zs, box[0] if box else e, box[1] if box else lo, box[2] if box else hi, out, tol, but, pad, lo if box else None, glass)
        if not f: None if quiet else self.miss.append('%s: no place for %s' % (id_, name)); return None
        x, z, b = f; p = w.sd.P(x, b + gap, 0); self.prop(name, (p[0], p[1], w.h.z + z), ang(w.sd.n), '%s/%s' % (w.h.name, name), scale, tilt=(0.0, roll), **kv); w.rects.append((x - e - 1, x + e + 1, z + lo - 1, z + hi + 1, 'shops')); return w, x, z, b

    def board(self, id_, name, x=None, zs=None, w=None, scales=(1.0, .88, .76, .66, .58), d=None, but=()):
        """the name over the shop: over the door if it fits, close over windows, on the timbers if need be; as large as there is room for"""
        w = w or self.wall(id_, d)
        if w is None: self.miss.append('%s: %s, no wall' % (id_, name)); return None
        for tol in (2.4, 5.5):
            for sc in scales:
                r = self.hang(id_, name, self.door(w)[0] if x is None else x, zs or high(104, 210, 4), 5.0, w=w, scale=sc, tol=tol, but=('window', 'door', *but), glass=True, pad=.5, quiet=True)
                if r: return r
        self.miss.append('%s: no place for %s' % (id_, name)); return None

    @staticmethod
    def spread(w, x, step=5.0, far=400.0):
        """places along the wall, the wished one first"""
        x = w.L / 2 if x is None else x if x >= 0 else w.L + x; return [v for k in range(int(far / step)) for v in ((x + k * step, x - k * step) if k else (x,)) if 4 < v < w.L - 4]

    def door(self, w):
        """middle and half width of its door on the ground"""
        D = [q for q in w.doors if q[2] < 60]; return ((D[0][0] + D[0][1]) / 2, (D[0][1] - D[0][0]) / 2) if D else (w.L / 2, 20.0)

    def beside(self, w, e, gap=10.0, step=4.0, n=20):
        """places left and right of the door for a thing of half width e"""
        c, q = self.door(w); return [c + g * (q + gap + e + k * step) for k in range(n) for g in (1, -1)]

    def stand(self, id_, name, xs, d=None, gap=.6, solid='0', scale=1.0, yaw=0.0, w=None, tint=None, half=None, deep=None, tilt=(0.0, 0.0), but=(), quiet=False, low=None):
        """a thing on the ground with its back to the wall"""
        w = w or self.wall(id_, d)
        if w is None or w.party: self.miss.append('%s: %s, no wall' % (id_, name)); return None
        q = self.J.get(name) or dict(min=(-24.1, -38.5, 0), max=(17.5, 30.2, 48.5)); turn = abs(yaw) % 180 == 90; i, j = (0, 1) if turn else (1, 0); off = 0.0 if yaw or half else (q['min'][1] + q['max'][1]) / 2 * scale; e = half or max(off - q['min'][i] * scale, q['max'][i] * scale - off); back = (max(-q['min'][j], q['max'][j]) if turn else -q['min'][j]) * scale; front = (max(-q['min'][j], q['max'][j]) if turn else q['max'][j]) * scale; top = q['max'][2] * scale
        for x in self.spread(w, xs) if not isinstance(xs, (list, tuple)) else [v if v >= 0 else w.L + v for v in xs]:
            if x - e < 4 or x + e > w.L - 4: continue
            g = w.g(x); G = [w.g(x + k * e * .9, 4 + back) for k in (-1, 0, 1)]
            if max(G) - min(G) > 3.5 or not w.free(x - e - 1, x + e + 1, g + 3, g + top + 2, ('plinth', 'splash', 'window', 'vent', 'patch', *but)): continue
            if any(v[0] - 2 < x + e and v[1] + 2 > x - e and v[2] < g + (low or top) - 6 for v in w.windows): continue                    # nor so high that it hides a shut one
            if any(v[4] and v[0] < x + e and v[1] > x - e and v[2] < g + top + 4 for v in w.windows): continue            # not before a window somebody looks out of
            D = w.depth(x - e, x + e, g + 3, g + top); b = max(0.0, float(D.max())) if D.size else 0.0
            if b > 9 or w.room(x - e, x + e, g + 2, g + max(top, 30), b + gap + back + front, start=b + 2.5): continue
            p = w.sd.at(x - off, b + gap + back); z = w.h.z + min(G) - .2; self.prop(name, (*p, z), ang(w.sd.n) + yaw, '%s/%s' % (w.h.name, name), scale, solid, tilt, **(dict(rendercolor=tint) if tint else {})); w.rects.append((x - e - 1, x + e + 1, g, g + top + 1, 'shops'))
            self.C.solid(w.strip(x - e, x + e, 0, b + gap + back + front), z, z + top, 'shops/' + name, 'dress') if solid == '6' else self.C.reserve(w.strip(x - e, x + e, 0, b + gap + back + front), 'shops'); return w, x, z, b
        None if quiet else self.miss.append('%s: no place on the ground for %s' % (id_, name)); return None

    def crates(self, w, t, names, z=20.6, d=15.5, lean=-24.0):
        """crates side by side on the sloping stand of the greengrocer, tipped towards the buyer"""
        _, x, g, b = t; n = len(names)
        for k, name in enumerate(names): p = w.sd.at(x + (k - (n - 1) / 2) * 19.2, b + d); self.prop(name, (*p, w.h.z + w.g(x) + z), ang(w.sd.n) + 0.0, '%s/%s%d' % (w.h.name, name, k), .98, tilt=(-lean, 0.0))

    def paint(self, id_, cell, xs, zs, width, d=None, tol=2.6, w=None, but=(), lift=.22, quiet=False):
        """old lettering straight on the plaster"""
        w = w or self.wall(id_, d)
        if w is None: return None
        u, v, a, b_ = INK[cell]; h = width * b_ / a; f = self.seek(w, self.spread(w, xs) if not isinstance(xs, (list, tuple)) else xs, zs, width / 2, -h / 2, h / 2, 1.0, tol, but)
        if not f: None if quiet else self.miss.append('%s: no place for %s' % (id_, cell)); return None
        x, z, b = f; self.quad([w.sd.P(s, b + lift, q) for s, q in ((x - width / 2, z - h / 2), (x + width / 2, z - h / 2), (x + width / 2, z + h / 2), (x - width / 2, z + h / 2))], cell); w.rects.append((x - width / 2, x + width / 2, z - h / 2, z + h / 2, 'shops')); return w, x, z, b

    def quad(self, p, cell):
        """corners against the clock as seen, the lower left one first"""
        u, v, a, b = INK[cell]; V, F_, U = self.ink; o = len(V); u0, v0, u1, v1 = (u + 1) / 2048, (v + 1) / 2048, (u + a - 1) / 2048, (v + b - 1) / 2048; V += [tuple(round(float(c), 4) for c in q) for q in p]; F_.append([o, o + 1, o + 2, o + 3]); U.append([(u0, v1), (u1, v1), (u1, v0), (u0, v0)]); self.n[cell] = self.n.get(cell, 0) + 1

    # ---------------------------------------------------------------- in the open
    def open(self, name, at, yaw, r=90.0, clear=26.0, solid='6', far=None, tint=None, slope=6.0, scale=1.0, key=None):
        """in the open round `at`: the nearest place with room to walk round it"""
        C = self.C; q = self.J[name]; x0, y0, x1, y1 = (v * scale for v in (q['min'][0], q['min'][1], q['max'][0], q['max'][1])); top = q['max'][2] * scale; a = math.radians(yaw); c, s = math.cos(a), math.sin(a); m = ((x0 + x1) / 2, (y0 + y1) / 2)
        for k in range(int(r / 6) * 12 + 1):
            rad = 0.0 if not k else 6.0 * ((k - 1) // 12 + 1); t = 2 * math.pi * (k % 12) / 12; x, y = at[0] + rad * math.cos(t), at[1] + rad * math.sin(t); o = (x + m[0] * c - m[1] * s, y + m[0] * s + m[1] * c); Q = S.rect(o, (x1 - x0, y1 - y0), yaw)
            zs = [C.surf(*p) for p in Q] + [C.surf(x, y)]
            if max(zs) - min(zs) > slope or any(S.touch(Q, m_) for m_ in self.mine) or C.may_dress(Q, top) or C.may_dress(S.rect(o, (x1 - x0 + 2 * clear, y1 - y0 + 2 * clear), yaw), 90.0): continue
            self.mine.append(Q); z = min(zs) + .3 * (max(zs) - min(zs)); self.prop(name, (x, y, z), yaw, key or 'open/' + name, scale, solid, **(dict(rendercolor=tint) if tint else {})); C.solid(Q, z - 2, z + top, 'shops/' + name, 'detail') if solid == '6' else C.reserve(Q, 'shops'); self.over(Q, z + top) if solid == '6' and z + top - max(zs) > 90 else None; return x, y, z
        self.miss.append('open: no place for %s near %d, %d' % (name, *at)); return None

    def over(self, q, z):
        """player clip over a top nobody may stand on (play_clips.py tops() has run before this)"""
        C = self.C; q = S.ccw(list(q)); C.mesh(S.prism(q, z, z + 260, 'clip'), 'clip', 'clip/shops/%d' % len(self.mine)); C.clipped = getattr(C, 'clipped', []) + [(q, z, z + 260, 'shops')]

    def ruin(self, id_, k, name, u=.5, z=84.0, roll=9.0, scale=1.0, out=1.2):
        """a board that still hangs, crooked, on what is left of a burnt house: wall k, u along it"""
        C = self.C; b = next(q for q in C.d['buildings'] if q['id'] == id_); q = b['ruin']['walls'][k]; (ax, ay), (bx, by) = q['line']; P = [p for v in b['ruin']['walls'] if 'note' not in v for p in v['line']]; c = np.mean(P, 0); L = math.dist((ax, ay), (bx, by)); n = np.array((by - ay, ax - bx)) / L; m = np.array((ax + (bx - ax) * u, ay + (by - ay) * u)); n = n if n @ (m - c) > 0 else -n
        p = m + n * out; self.prop(name, (*p, C.surf(*(m + n * 20)) + min(z, q['h'] - 12)), ang(n), '%s/%s' % (id_, name), scale, tilt=(0.0, roll)); return m, n

    def write(self):
        V, F_, U = self.ink
        if F_: X.vmesh.TEX_SIZE[PAINT] = (2048, 2048); X.vmesh.mesh_node(X.vmesh.polymesh_open(V, F_, [PAINT] * len(F_), uvs=U), X.GROUP, key=self.C.key('shops/lettering'), **X.LAYERS['deco']); self.C._count('mesh/deco')


# ================================================================ the businesses
def high(a, b, step=5): return list(range(a, b, step))


def shopfronts(T):
    """the panes of the three shut shops get their goods and their gold lettering, the faded board over them its name (front of the house kit: pane 9 behind the wall, board 3.4 before it, both between the pilasters)"""
    for id_, k in (('S2a', 'grocer'), ('S2b', 'hats'), ('E2', 'saddler')):
        h = T.H.get(id_)
        for w in h.W if h else ():
            for a, b, lo, hi in w.shops[:1]:
                a, b, hi = a + 12, b - 12, hi - 23; m = (a + b) / 2
                for name, d, z in (('win_' + k, -8.35, hi - T.J['win_' + k]['max'][2]), ('name_' + k, 3.4 if id_ == 'S2b' else 3.95, hi + .5)): p = w.sd.P(m, d, 0); T.prop(name, (p[0], p[1], h.z + z), ang(w.sd.n), '%s/%s' % (h.name, name))
                w.shopat = (a, b, hi)


def town(T):
    H = T.hang; ST = T.stand; B = T.board; P = lambda id_: [v for v in T.H[id_].W if not v.party] if id_ in T.H else []
    # ---- the inn: its name on the front and on the yard side, bill of fare in its box, empties and kegs by the yard door
    w = T.wall('N1')
    if w:
        B('N1', 'b_inn', 56); back = max(P('N1'), key=lambda v: -(v.sd.n[0] * w.sd.n[0] + v.sd.n[1] * w.sd.n[1])); B('N1', 'b_inn', None, w=back)
        H('N1', 'menubox', [120, 121, 119, 118, 122], high(44, 60, 4), 6.0, scale=.56, but=('window', 'door'), pad=.3); any(H('N1', 'hours4', T.beside(v, 8, 6), high(56, 96, 4), 2.0, w=v, but=('window', 'door', 'splinter'), glass=True, quiet=True) for v in (w, back)); ST('N1', 'chalk_inn', T.beside(w, 12, 20), yaw=38)
        T.open('beercrates', (-838, 575), 116, 150, 4, solid='0'); T.open('keg', (-800, 600), 116, 150, 4, solid='0', key='open/keg_a'); T.open('keg', (-770, 610), 60, 150, 4, solid='0', key='open/keg_b')
    # ---- the baker: over both his doors, sacks at the yard side, the cart
    w = T.wall('E1')
    if w:
        for v in [q for q in P('E1') if [d for d in q.doors if d[2] < 60]][:2]: B('E1', 'b_baker', None, high(108, 236, 4), w=v)
        H('E1', 'hours0', T.beside(w, 8, 6), high(56, 96, 4), 2.0, but=('door',), glass=True); ST('E1', 'chalk_bread', T.beside(w, 12, 20), yaw=-35); [ST('E1', 'floursacks', None, w=v, tint='238 234 224', quiet=True) for v in P('E1')[:1] + P('E1')[3:]]
        T.open('breadcart', (1285, -120), 80, 200, 8); any(ST('E1', STOCK['bike'], None, w=v, gap=.4, quiet=True) for v in P('E1') + P('S1') + P('O1e'))
        any(H('E1', 'ad_coffee', None, high(66, 130), 3.0, w=v, quiet=True) for v in P('E1')[3:] + P('E1'))
        for v in P('E1'):                                             # rolled blinds with their snow over the shut windows
            for q in v.windows: q[4] or q[3] > 130 or H('E1', 'awning', [(q[0] + q[1]) / 2], high(int(q[3]) + 13, int(q[3]) + 26, 3), 5.0, w=v, scale=.58, box=(28, -2, 9), but=('window',), quiet=True)
    # ---- the chemist, and the doctor over him
    w = T.wall('S1')
    if w: B('S1', 'b_pharmacy', 60, high(100, 142, 4), but=('splinter',)) or B('S1', 'b_pharmacy', None, w=P('S1')[-1]); H('S1', 'hours2', T.beside(w, 8, 6), high(56, 100, 4), 2.0, but=('window', 'door', 'splinter'), glass=True); H('S1', 'hours5', T.beside(w, 8, 6), high(56, 100, 4), 2.0, but=('window', 'door', 'splinter'), glass=True)
    # ---- the shut shops: grocer and hatter on the market, saddler in the east
    for id_, k, sign in (('S2a', 'grocer', 'hang_cup'), ('S2b', 'hats', 'hang_hat'), ('E2', 'saddler', 'hang_boot')):
        h = T.H.get(id_); w = next((q for q in h.W if q.shops), None) if h else None
        if not w: continue
        a, b, hi = w.shopat; H(id_, sign, [a - 22, b + 22, a - 30, b + 30, a - 40, b + 40, b + 55, b + 70], high(136, 176, 4), 33.0, w=w, box=(2.2, -15, 5), tol=6.0)
        if k == 'grocer':
            t = ST(id_, 'trestle', (a + b) / 2, w=w, gap=1.0, but=('shop',), solid='6')
            if t: T.crates(w, t, ('veg_potato', 'veg_cabbage', 'veg_onion')); T.open('chalk_grocer', (-104, -366), 75, 40, 0, solid='0')
            H(id_, 'hours1', T.beside(w, 8, 6), high(56, 96, 4), 2.0, w=w, but=('window', 'door'), glass=True); any(H(id_, 'ad_soap', None, high(60, 130), 3.0, w=v, quiet=True) for v in [w] + P(id_))
        if k == 'hats': any(H(id_, 'ad_polish', None, high(60, 130), 3.0, w=v, quiet=True) for v in [w] + P(id_))
        if k == 'saddler': H(id_, 'collar', [a - 18, b + 18, a - 24, b + 24, b + 32], high(78, 96, 4), 7.0, w=w, tol=6.0); H(id_, 'hours3', T.beside(w, 8, 6), high(56, 96, 4), 2.0, w=w, but=('window', 'door'), glass=True)
    # ---- the smith by the west gate
    w = T.wall('W1')
    if w: B('W1', 'b_smith', 62); ST('W1', 'smithware', [104, 108, 100, 112, 96, 92], w=T.H['W1'].W[1], low=46, quiet=True) or T.miss.append('W1: no place for smithware'); ST('W1', 'chalk_smith', T.beside(w, 12, 20), yaw=32); any(T.paint('W1', 'w_smith', None, high(110, 230), wd, w=v, quiet=True) for wd in (150, 110) for v in P('W1') if v is not w)
    # ---- weaver and customs agent at the ring road, the works of the outskirts
    for id_, board, hours, x in (('O1', 'b_weaver', None, None), ('O1e', 'b_customs', 'hours7', None), ('O3', 'b_garage', None, None), ('B_mill', 'b_mill', None, None), ('B_tannery', 'b_tannery', None, None), ('D_goods', 'b_goods', None, None)):
        if id_ in T.H: B(id_, board, x); hours and H(id_, hours, T.beside(T.wall(id_), 8, 6), high(56, 96, 4), 2.0, but=('window', 'door'), glass=True)
    w = T.wall('O3')
    if w: any(H('O3', 'timetable', None, high(40, 64, 4), 10.0, w=v, but=('window',), glass=True, quiet=True) for v in [w] + P('O3')); any(H('O3', 'ad_oil', None, high(62, 130), 3.0, w=v, but=('window',), glass=True, quiet=True) for v in P('O3')[1:]); any(T.paint('O3', 'w_garage', None, high(120, 260), wd, w=v, quiet=True) for wd in (220, 180) for v in P('O3')[1:])
    any(T.paint('D_goods', 'w_goods', None, high(130, 220), wd, w=v, quiet=True) for wd in (150, 120) for v in P('D_goods')); any(T.paint(i, 'w_seed', None, high(110, 260), 120, w=v, quiet=True) for i in ('B_mill', 'A_barn', 'NW1', 'O2', 'M1', 'M1e', 'depot') if i in T.H and T.H[i].info['facade'] in ('render', 'east', 'timber', 'sixties') for v in P(i)); any(T.paint(i, 'w_coffee', None, high(150, 330), wd, w=v, quiet=True) for i, wd in (('B1', 170), ('O2', 150), ('M1', 150), ('B1', 130), ('W2', 130)) for v in P(i))
    # ---- plates that people have screwed to walls for sixty years; letters, cigarettes
    for id_, name, z in (('NW1', 'ad_seed', 66), ('NW2', 'ad_match', 66), ('W2', 'ad_soda', 66), ('M1', 'ad_coffee', 66), ('M1e', 'ad_match', 66), ('A_barn', 'ad_seed', 80), ('A_stable', 'ad_soda', 70), ('depot', 'ad_oil', 70), ('O2', 'ad_soap', 66), ('O2e', 'ad_polish', 66), ('forge', 'ad_oil', 70), ('E1', 'ad_soda', 66), ('S1', 'ad_coffee', 66), ('N1', 'ad_beer', 66), ('B1', 'ad_match', 66)):
        any(H(id_, name, v.L * .3, high(z, z + 60), 3.0, w=v, quiet=True) for v in sorted(P(id_), key=lambda q: -q.L)) or T.miss.append('%s: no place for %s' % (id_, name))
    n = 0
    for id_ in ('B1', 'S2b', 'O1', 'O1e', 'M1', 'E2'): n += n < 3 and any(H(id_, 'letterbox', T.beside(v, 11, 14), high(34, 50, 4), 13.0, w=v, but=('window',), glass=True, quiet=True) for v in sorted(P(id_), key=lambda q: not q.front))
    n = 0
    for id_ in ('N1', 'S2b', 'O1e', 'O3', 'NW2', 'M1'): n += n < 3 and any(H(id_, 'cigarettes', T.beside(v, 15, 14), high(34, 46, 4), 10.0, w=v, but=('window',), glass=True, quiet=True) for v in P(id_))


def ruins(T):
    """names left on burnt fronts"""
    # out = half the wall (20) and what the plaster stands proud, measured on the finished walls 28 Dec 2026
    for id_, k, name, u, z, roll, sc, out in (('NEb', 4, 'b_bank', .5, 116, 5.0, .95, 10.9), ('NE2', 4, 'b_drugs', .52, 118, 7.0, .42, 9.75), ('NE1', 7, 'b_school', .3, 118, -5.0, .66, 10.4), ('S2c', 0, 'b_print', .5, 118, 4.0, .66, 9.8)): T.ruin(id_, k, name, u, z, roll, sc, out)


def market(T):
    """the poster column, the notice board of the town, the telephone, crates of the greengrocers at the foot of their stalls"""
    T.open('column', (-90, -290), 20, 90, 16); T.open('townboard', (330, -60), 170, 200, 8); T.open('phone', (-470, -40), 60, 150, 16, tint='196 160 52')
    for name, at, yaw in (('veg_apple', (60, -290), 98), ('veg_cabbage', (90, -285), 104), ('veg_potato', (-250, -290), 95), ('veg_apple', (265, -300), 10)): T.open(name, at, yaw, 48, 0, solid='0', key='open/%s_%d' % (name, at[0]))


def works(T):
    """what the works of the outskirts have standing outside, the pumps and the prices of the filling station, the scales"""
    H = T.hang; ST = T.stand; B = T.board; P = lambda id_: T.H[id_].W if id_ in T.H else []; any_ = lambda id_, name, zs, out=3.0: any(H(id_, name, None, zs, out, w=v, but=('window',), glass=True, quiet=True) for v in P(id_)) or T.miss.append('%s: no place for %s' % (id_, name))
    if 'fork_e' in T.H:
        [B('fork_e', 'b_fuel', None, w=v) for v in (T.wall('fork_e'), T.wall('fork_e', (0, 1)))]; T.paint('fork_e', 'w_fuel', None, high(112, 180), 150, (0, -1)); any_('fork_e', 'hours6', high(56, 96, 4), 2.0); any_('fork_e', 'ad_oil', high(62, 130))
        for x, y in ((2690, 2370), (2690, 2170)): T.open('pump', (x, y), 180, 90, 26, key='open/pump_%d' % y)
        T.open('pricemast', (2630, 2410), 200, 110, 10); any(ST('fork_e', 'oilrack', None, w=v, quiet=True) for v in P('fork_e')) or T.miss.append('no place for the oil rack')
    if 'fork_w' in T.H: B('fork_w', 'b_scales'); any(T.paint('fork_w', 'w_weigh', None, high(112, 180), 150, w=v, quiet=True) for v in P('fork_w')[::-1]); any_('fork_w', 'chalk_scales', high(56, 90, 4))
    if 'works_s' in T.H:
        B('works_s', 'b_mason'); any(T.paint('works_s', 'w_mason', None, high(120, 190), wd, w=v, quiet=True) for wd in (220, 180) for v in [P('works_s')[k] for k in (3, 1, 2, 0)]); any_('works_s', 'stone_samples', high(56, 90, 4))
        for name, at, yaw in (('slabrack', (-235, -1870), 180), ('blanks', (-60, -2150), 90)): T.open(name, at, yaw, 80, 14, key='open/%s_%d' % (name, at[0]))
    if 'works_n' in T.H:
        B('works_n', 'b_brick'); B('works_n', 'b_brick', None, w=T.wall('works_n', (0, -1))); any(T.paint('works_n', 'w_brick', None, high(126, 190), wd, w=v, quiet=True) for wd in (220, 180) for v in P('works_n'))
        for name, at, yaw in (('brickstack', (80, 1785), 2), ('brickstack', (124, 1787), -3), ('brickstack', (168, 1783), 1), ('brickstack', (124, 1735), 4), ('claypipes', (-225, 1880), 80), ('claypipes', (60, 2170), 5)): T.open(name, at, yaw, 60, 2 if name == 'brickstack' else 12, key='open/%s_%d_%d' % (name, *at))
    for at, yaw, tag in (((-1215, -760), 48, 'w'), ((1560, 1200), 0, 'e')): T.open('busstop', at, yaw, 120, 14, solid='0', key='open/busstop_' + tag)


def build(C):
    if not (C.look == 'full' and C.own and getattr(C, 'front', None) and os.path.exists(OUT + '/shops.json')): C.note('shops: the houses or the models of make_shops.py are missing, nothing placed'); return
    T = Town(C); C._shops = T; shopfronts(T); town(T); works(T); market(T); ruins(T); T.write()
    C.note('shops: %d props, %d models, %d triangles near; not placed: %s' % (sum(T.n.values()), len(T.n), T.tris, '; '.join(T.miss) or 'nothing'))
