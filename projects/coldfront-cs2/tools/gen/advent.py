"""advent.py: December in the town, as it was left when the people were taken away: the spruce on the market with its electric candles (a third are dead), closed wooden stalls on both sides of the border wall, bulbs and fir garland
over the streets that lead in, the tree seller's rail, wreaths by the doors, candle arches and paper stars before panes that are lit anyway. Runs from extras.py after everything else stands.

Models: tools/make_advent.py (own_addon.py source 'advent'). The finding of places on walls is that of shops.py (Town.hang, .beside); what stands on the ground asks C.may_dress and keeps WAY free or touches what is behind it.
Only props: no lights, nothing on the network. Environment ADVENT_DUMP=<file> writes the solids round the market for trying places offline. AI-generated (Claude) for skink52. Not compiled."""
import json, math, os
import numpy as np
import shapes as S, shops as SH
OUT = os.environ.get('COLDFRONT_ADVENT', 'F:/CS2Offload/coldfront_extras_20261229/advent'); REL = 'models/coldfront/advent/cf_adv_%s.vmdl'; WAY = 96.0
# wished places, the best first: (x, y, where its front looks in degrees). The market is cut in two by what is left of the border wall (grenzmauer_wb, grenzmauer_e): stalls have it at their backs
TREE = [(452, -4), (440, -10), (455, 10), (430, 0), (470, 0)]
STALLS = (('stall_b', [(-344, 93, 248.7), (-366, 101, 248.7), (-322, 84, 248.7)]), ('stall_a', [(741, 10, 340), (747, 28, 340), (735, -8, 340), (752, -40, 330)]), ('stall_c', [(-722, 34, 152), (-714, 50, 152), (-736, 56, 152), (-730, 18, 152)]))     # two more with their backs to the lorry and the bus, looking up the streets
SELLER = [(-562, -52, -28), (-570, -68, -28), (-555, -38, -28), (-520, -40, 300)]
WREATHS = ('N1', 'S1', 'B1', 'E1', 'O1', 'A_house', 'M1', 'O1e')
SPANS = dict(line_s=280.0, line_m=340.0, line_l=410.0)


class Advent(SH.Town):
    def __init__(self, C):
        self.C, self.F = C, C.front; self.J = json.load(open(OUT + '/advent.json')); self.H = {}; self.n = {}; self.mine = []; self.miss = []; self.tris = 0; self.at = {}
        for h in self.F.H: self.H.setdefault(h.id, h)

    def prop(self, name, at, yaw, key, scale=1.0, solid='0', tilt=(0.0, 0.0), **kv):
        if solid == '0': kv.setdefault('disableshadows', '1')          # small or high up: no shadow map work for it
        self.C.prop(REL % name, tuple(round(float(v), 2) for v in at), yaw % 360, scale, 'advent/' + key, solid, tilt=tilt, **kv); self.n[name] = self.n.get(name, 0) + 1; self.tris += self.J[name]['tris'][0]; self.at.setdefault(name, []).append(tuple(round(float(v)) for v in at))

    # ---------------------------------------------------------------- on the ground
    def gap(self, p, look, yaw_w, d0, name):
        """how far one gets from the edge of a thing: p = its middle, look = direction (degrees), yaw_w = width of what must pass, d0 = from the middle to the edge"""
        a = math.radians(look)
        for k in range(4, int(WAY) + 1, 4):
            c = (p[0] + math.cos(a) * (d0 + k - 1), p[1] + math.sin(a) * (d0 + k - 1)); q = S.rect(c, (2, yaw_w), look); z = self.C.surf(*c); t = self.C.hits(q, z + 19, z + 72)
            if t: return k - 4, t[0]
        return WAY, None

    def fits(self, p, look, w, d, h, off=0.0):
        """None when a thing w wide and d deep (its front looks to `look`) may stand at p: free ground, WAY in front, at its sides and back either WAY or something it leans on"""
        C = self.C; q = S.rect(p, (d, w), look); z = [C.surf(*v) for v in q]
        if max(z) - min(z) > 7: return 'slope %.0f' % (max(z) - min(z))
        t = C.may_dress(q, h) or next((k for m, k in self.mine if S.touch(q, m)), None)
        if t: return t
        for side, a, wd, e in (('front', 0, w, d / 2), ('back', 180, w, d / 2), ('left', 90, d, w / 2), ('right', -90, d, w / 2)):
            g, t = self.gap(p, look + a, wd * .92, e, side)
            if g < WAY and (side == 'front' or g > 16): return '%s: only %d to %s' % (side, g, t)
        z = C.surf(*p); near = set(C.hits(S.rect(p, (d + 34, w + 34), look), z + 19, z + 72)); far = [k for k in C.hits(S.rect(p, (d + 2 * WAY - 12, w + 2 * WAY - 12), look), z + 19, z + 72) if k not in near]
        return 'corner: %s' % far[0] if far else None

    def put(self, name, places, w, d, h, near=48):
        why = None
        for x, y, look in places:
            for k in range(1 + 12 * (near // 8)):
                r = 0 if not k else 8.0 * ((k - 1) // 12 + 1); a = math.pi * (k % 12) / 6; p = (x + r * math.cos(a), y + r * math.sin(a)); t = self.fits(p, look, w, d, h)
                if t is None:
                    q = S.rect(p, (d, w), look); z = [self.C.surf(*v) for v in q]; z = min(z) + .35 * (max(z) - min(z)); self.prop(name, (*p, z), look + 90, name, solid='6'); self.mine.append((S.rect(p, (d + 8, w + 8), look), name)); return p, z, q, look
                why = why or '%s at %d %d: %s' % (name, x, y, t)
        self.miss.append(why); return None

    def spruce(self):
        """on open ground: the stand's braces have WAY all round, nothing reaches into the crown"""
        C = self.C; why = None
        for x, y in TREE:
            for k in range(1 + 12 * 5):
                r = 0 if not k else 8.0 * ((k - 1) // 12 + 1); a = math.pi * (k % 12) / 6; p = (x + r * math.cos(a), y + r * math.sin(a)); z = C.surf(*p); t = C.may_dress(S.ngon(p, 52, 12), 80.0) or next(iter(C.hits(S.ngon(p, 40 + WAY, 20), z + 19, z + 72)), None) or next(iter(C.hits(S.ngon(p, 112, 16), z + 74, z + 440)), None)
                if t: why = why or 'tree at %d %d: %s' % (x, y, t); continue
                yaw = 24.0; self.prop('tree', (*p, z - .3), yaw, 'tree', solid='6'); [C.solid(S.rect(p, s, yaw), z - 2, z + h, 'advent/stand', 'detail') for s, h in (((96, 9), 7.6), ((9, 96), 15.6))]; C.solid(S.ngon(p, 9, 8), z, z + 22, 'advent/trunk', 'detail'); C.solid(S.ngon(p, 56, 8), z + 22, z + 200, 'advent/boughs', 'detail'); import solids; solids.lid(C, S.ngon(p, 56, 8), z + 200); self.mine.append((S.ngon(p, 60, 12), 'tree')); return p
        self.miss.append(why); return None

    def stalls(self):
        for name, places in STALLS:
            t = self.put(name, places, 112, 66, 112)
            if t: p, z, q, look = t; f = lambda w, d, o=0.0: S.rect((p[0] + math.cos(math.radians(look)) * o, p[1] + math.sin(math.radians(look)) * o), (d, w), look); self.C.solid(f(108, 60), z - 4, z + 88, 'advent/stall', 'detail'); self.C.solid(f(116, 76, 5), z + 88, z + 112, 'advent/stall roof', 'detail'); self.over(f(116, 76, 5), z + 112)

    def seller(self):
        t = self.put('seller', SELLER, 150, 56, 80, 72)
        if not t: return
        p, z, q, look = t; self.C.solid(S.rect(p, (18, 144), look), z - 2, z + 49, 'advent/seller', 'detail'); self.C.reserve(q, 'advent'); a = math.radians(look)
        for u, d, t in sorted(((u, d, t) for u in range(-150, 151, 15) for d in range(-30, 131, 16) for t in (100, 78, 20)), key=lambda q: math.hypot(q[0], q[1]) + abs(q[2] - 89) * .2):
            c = (p[0] + math.cos(a) * d - math.sin(a) * u, p[1] + math.sin(a) * d + math.cos(a) * u); q = S.rect(c, (100, 34), look + t); g = [self.C.surf(*v) for v in q]
            if max(g) - min(g) < 4 and self.C.may_dress(q, 14) is None and not any(S.touch(q, m) for m, k in self.mine if k != 'seller'): self.prop('fallen', (*c, sum(g) / 4 - .4), look + t, 'fallen', .92); self.C.reserve(q, 'advent'); return
        self.miss.append('fallen trees by the seller')

    # ---------------------------------------------------------------- over the streets
    def lines(self, most=3):
        """from house to house across a street that leads to the market: even wall at both ends, nothing between, the star's point 190 over the ground"""
        W = [w for h in self.F.H for w in h.W if not w.party and w.L > 60 and math.hypot(*w.sd.at(w.L / 2, 0)) < 1400]; found = []
        for i, A in enumerate(W):
            for B in W[i + 1:]:
                if A.h is B.h or A.sd.n[0] * B.sd.n[0] + A.sd.n[1] * B.sd.n[1] > -.80: continue
                for sa in np.arange(10, A.L - 9, 7):
                    a = A.sd.at(sa, 0); m = B.sd.s_of(a)
                    for sb in (m, m - 14, m + 14, m - 28, m + 28, m - 42, m + 42):
                        if not 10 < sb < B.L - 10: continue
                        b = B.sd.at(sb, 0); L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                        if not 235 < L < 480 or u[0] * A.sd.n[0] + u[1] * A.sd.n[1] < .90 or -(u[0] * B.sd.n[0] + u[1] * B.sd.n[1]) < .90: continue
                        c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); r = math.hypot(*c)
                        if not 330 < r < 1300: continue
                        across = abs(u[0] * c[0] + u[1] * c[1]) / r; g = self.C.surf(*c); lo = g + 190 + .09 * L + 35
                        for z in np.arange(lo, lo + 100, 10): found.append((across * 260 + abs(L - 330) * .25 + (z - lo) * .5 + abs(r - 750) * .12, L, z, sa, sb, A, B, c, u))
        done = []; found.sort(key=lambda q: q[0]); no = {}
        for s, L, z, sa, sb, A, B, c, u in found:
            if len(done) >= most: break
            if any(math.dist(c, q) < 620 for q in done): continue
            E = []; id_ = A.h.id + ' ' + B.h.id
            for w, x in ((A, sa), (B, sb)):
                k = z - w.h.z; f = w.flat(x - 3, x + 3, k - 3, k + 3, 2.5) if k < w.eave - 6 else None
                if f is None or not w.free(x - 3, x + 3, k - 3, k + 3): no.setdefault(id_, {}).setdefault('wall %s' % w.h.id, []).append(round(z)); break
                E.append(w.sd.at(x, f + .1))
            if len(E) < 2: continue
            L = math.dist(*E); N = max(6, int(L / 24)); clear = True
            for k in range(1, N):
                t = k / N; p = (E[0][0] + (E[1][0] - E[0][0]) * t, E[0][1] + (E[1][1] - E[0][1]) * t); y = z + .36 * L * ((t - .5) ** 2 - .25)
                tag = self.C.hit(*p, y - (38 if abs(t - .5) < .08 else 9), y + 8, 6.0) or (.15 < t < .85 and self.C.hit(*p, y + 8, y + 500, 2.0))      # nothing in its way, and the sky above: not inside the gatehouse
                if tag: clear = False; no.setdefault(id_, {}).setdefault(tag, []).append(round(z)); break
            if not clear: continue
            name = min(SPANS, key=lambda q: abs(math.log(L / SPANS[q]))); self.prop(name, ((E[0][0] + E[1][0]) / 2, (E[0][1] + E[1][1]) / 2, z), math.degrees(math.atan2(E[1][1] - E[0][1], E[1][0] - E[0][0])), 'line_%s_%s' % (A.h.id, B.h.id), L / SPANS[name]); done.append(c)
            self.C.note('advent: line %s - %s, %.0f long at %d %d, ends %.0f over the ground' % (A.h.id, B.h.id, L, *c, z - self.C.surf(*c)))
        self.C.note('advent: lines refused: ' + '; '.join('%s: %s' % (k, ', '.join('%s %d' % (t, len(z)) for t, z in v.items())) for k, v in list(no.items())[:8]))
        if len(done) < 2: self.miss.append('lines over the streets: %d of %d (%d tried)' % (len(done), most, len(found)))

    # ---------------------------------------------------------------- at the houses
    def wreaths(self, most=7):
        n = 0
        for id_ in WREATHS:
            if n >= most or id_ not in self.H: continue
            for w in sorted((v for v in self.H[id_].W if not v.party and v.doors), key=lambda v: (not v.front, math.hypot(*v.sd.at(v.L / 2, 0)))):
                ok = None
                for d in w.doors:                                   # on the leaf when it is shut
                    if d[2] > 24 or d[4]: continue
                    x = (d[0] + d[1]) / 2; x = x if d[1] - d[0] < 60 else x - (d[1] - d[0]) / 4; z = d[2] + .62 * (d[3] - d[2]); f = w.depth(x - 8, x + 8, z - 8, z + 8)
                    if f.size and f.min() > -16 and f.max() - f.min() < 3.2 and w.free(x - 9, x + 9, z - 9, z + 9, ('door',)): p = w.sd.P(x, float(f.max()) + .1, 0); self.prop('wreath', (p[0], p[1], w.h.z + z), SH.ang(w.sd.n), 'wreath_' + id_, .92); ok = 1; break
                ok = ok or self.hang(id_, 'wreath', self.beside(w, 10, 7), SH.high(64, 88, 4), 5.0, w=w, but=('door',), glass=True, quiet=True, tol=2.6)
                if ok: n += 1; break
            else: self.miss.append('wreath at ' + id_)

    def shift(self, w, a, b, lo, hi):
        """an upper storey that juts out counts its windows from its own corner, not from the house's: how far left the pane really is, read from the picture of the wall (the pane lies deeper than what is left and right of it)"""
        def at(k):
            g, l, r = (w.depth(*q, lo + 4, hi - 4) for q in ((a + 5 - k, b - 5 - k), (a - 8 - k, a - 1 - k), (b + 1 - k, b + 8 - k))); return min(float(np.median(l)), float(np.median(r))) - float(np.mean(g)) if g.size and l.size and r.size else -99.0
        v = {k: at(k) for k in range(-4, 23)}; t = max(v.values()); return float(np.mean([k for k in v if v[k] > t - .25])), t

    def windows(self, most=26):
        """on the pane, behind the bars of the window, so it looks like standing inside, where the generator has a lamp burning (cell 'winlit'); a star in one sash, an arch across both; two lit windows of three"""
        r = self.C.rng('advent/windows'); lit = 0; P = []
        for h in self.F.H:
            for w in h.W:
                if w.party or h.id.startswith(('base', 'A_shed', 'E_hall')) or math.hypot(*w.sd.at(w.L / 2, 0)) > 2700: continue          # not in barracks and sheds
                for a, b, lo, hi, used, cell, st in w.windows:
                    if cell == 'winlit' and not used: lit += 1; P.append((math.hypot(*w.sd.at(w.L / 2, 0)), h.id, a, w, b, lo, hi))
        n = 0
        for i, (_, id_, a, w, b, lo, hi) in enumerate(sorted(P, key=lambda q: q[:3])):
            if n >= most or i % 3 == 2: continue
            k, sure = self.shift(w, a, b, lo, hi); a, b = a - k, b - k
            if sure < 1.0: self.miss.append('a window of %s not found on its wall' % id_); continue
            W, x = b - a, (a + b) / 2 - (b - a) * .235 * ((n + (hi - lo < 34)) % 2); kind = ('arch', 'pstar')[(n + (hi - lo < 34)) % 2]; k = min(1.15, (W - 11) / 30 if kind == 'arch' else (W / 2 - 6) / 19); z = lo + 5.2 if kind == 'arch' else (lo + hi) / 2 + 3; e = 14 * k if kind == 'arch' else 9 * k; D = w.depth(x - e, x + e, z + (3 if kind == 'arch' else -8 * k), z + (12 if kind == 'arch' else 8) * k)
            if W < 22 or not D.size or D.min() < -40 or D.max() - D.min() > 9: self.miss.append('%s in a window of %s (%.0f wide, depth %.0f to %.0f)' % (kind, id_, W, D.min() if D.size else 0, D.max() if D.size else 0)); continue
            p = w.sd.P(x, float(D.min()) + .15, 0); self.prop(kind, (p[0], p[1], w.h.z + z), SH.ang(w.sd.n), '%s_%s' % (kind, id_), k); n += 1
        self.C.note('advent: %d lit windows, %d dressed' % (lit, n))


def dump(C, f):
    import pickle
    near = lambda p: any(math.hypot(q[0], q[1]) < 1500 for q in p); W = [dict(id=h.id, z=h.z, a=w.sd.a, b=w.sd.b, L=w.L, n=w.sd.n, party=w.party, front=w.front, eave=w.eave, windows=w.windows, doors=w.doors, rects=w.rects) for h in C.front.H for w in h.W]
    pickle.dump(dict(solids=[s for s in C.solids if near(s[0])], keep=[k for k in C.keep if near(k[0])], walls=W, surf=[[C.surf(x, y) for x in range(-1504, 1505, 32)] for y in range(-1504, 1505, 32)]), open(f, 'wb'))


def build(C):
    if not (getattr(C, 'own', False) and getattr(C, 'front', None) and os.path.exists(OUT + '/advent.json')): C.note('advent: the houses or the models of make_advent.py are missing, nothing placed'); return
    if os.environ.get('ADVENT_DUMP'): dump(C, os.environ['ADVENT_DUMP'])
    T = Advent(C); T.spruce(); T.stalls(); T.seller(); T.lines(); T.wreaths(); T.windows()
    C.note('advent: %d props of %d models, %d triangles near: %s' % (sum(T.n.values()), len(T.n), T.tris, ', '.join('%s %s' % (k, ' '.join('%d %d' % p[:2] for p in v)) for k, v in sorted(T.at.items())))); C.note('advent: not placed: ' + ('; '.join(m for m in T.miss if m) or 'nothing'))
    if hasattr(C, 'stats'): C.stats['advent/props'] = sum(T.n.values())
