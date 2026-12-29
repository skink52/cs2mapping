"""feet.py: the foot and the face of free-standing walls. build(C) runs late (extras.PARTS), after everything that stands in the streets:

dress    30 to 40 spots along the streets: torn posters and a notice board, painted words, a pipe, a cable, planks, pallets, wire, bricks (no ladder: the stock one is modern aluminium). Papers and paint only on wall faces that are really flat (litter.plain reads them
         from the meshes), the rest against any wall. Between two spots of one side at least GAP units stay bare.
drifts   snow with dead grass blown against the walls, on the lee side (wind from the west, as in winter.py) more often and deeper; not in gaps, doors, wheel tracks or steps.
blocks   the stock concrete weights become worn ones (same frame, same solid): level, sunk until no corner hangs, courses a little out of line, snow on the top one.
trees    the stock conifers become the same trees with snow on their branches.
Nothing placed here is solid. Models: tools/make_feet.py. AI-generated (Claude) for skink52."""
import json, math, os
from collections import Counter
import numpy as np
import ctx as X
S = X.S; WORK = os.environ.get('COLDFRONT_EXTRAS', 'F:/CS2Offload/coldfront_extras_20261229') + '/feet'; REL = 'models/coldfront/feet/cf_f_%s.vmdl'
BUDGET = 150; SPOTS = 40; GAP = 200.0; NUKE = 'models/props/de_nuke/hr_nuke/'; BLOCK = NUKE + 'nuke_concrete_barrier/nuke_concrete_block128.vmdl'; SPRUCE = {NUKE + 'foliage/cedar_tree_small_03.vmdl': 'spruce', NUKE + 'foliage/cedar_tree_card_01.vmdl': 'spruce_far'}
STREETS = ('chapel_lane', 'north_road', 'east_road', 'patrol_road')
# how many of each at most, room along the wall, depth, least height of the wall
THINGS = {'planks': (5, 88, 38, 104), 'pallets': (4, 106, 48, 60), 'wire': (4, 80, 42, 96), 'bricks': (4, 70, 28, 50), 'cable': (4, 172, 10, 96), 'pipe': (4, 172, 11, 112), 'board': (4, 74, 6, 126)}
PAPERS = {'bills_a': (4, 80, 44), 'bills_b': (4, 54, 42), 'bills_c': (4, 56, 42), 'p_nobill': (3, 86, 22), 'p_depot': (2, 90, 23), 'p_nr': (3, 36, 18), 'p_nr2': (2, 36, 18), 'p_club': (1, 94, 36), 'p_stay': (1, 114, 43), 'p_noshot': (1, 106, 40), 'p_gate': (2, 100, 25)}
DARK = ('p_nobill', 'p_nr2', 'p_gate'); DRIFTS = {'drift_a': (236, 48), 'drift_e': (116, 42), 'drift_b': (150, 38), 'drift_c': (92, 30), 'drift_d': (168, 23)}; NO_DRIFT = {'bank', 'mound', 'bags', 'logs', 'basin', 'sleepers', 'cords', 'blocks', 'bales', 'piers', 'shed', 'slalom', 'grid', 'splint'}


def seg(p, a, b): u = ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / max(1e-6, (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2); u = min(1, max(0, u)); return math.dist(p, (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))


class Face:
    """one side of one straight piece of a wall: s runs to the left when one looks at it (+x of the models), out(s, d) = d before its surface"""
    def __init__(self, w, a, b, side, t):
        L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); n = (u[1], -u[0])                                     # n is on the right of a -> b
        if side < 0: a, b = b, a; u = (-u[0], -u[1]); n = (-n[0], -n[1])
        self.w, self.L, self.n, self.x = w, L, n, (n[1], -n[0]); self.o = (b[0] + n[0] * t / 2, b[1] + n[1] * t / 2); self.t = t; self.lee = n[0]; self.used = []
        if (b[0] - a[0]) * self.x[0] + (b[1] - a[1]) * self.x[1] > 0: self.o = (a[0] + n[0] * t / 2, a[1] + n[1] * t / 2)
        self.yaw = math.degrees(math.atan2(self.x[1], self.x[0]))

    def at(self, s, d=0.0): return self.o[0] + self.x[0] * s + self.n[0] * d, self.o[1] + self.x[1] * s + self.n[1] * d
    def rect(self, s0, s1, d0, d1): return S.ccw([self.at(s0, d0), self.at(s1, d0), self.at(s1, d1), self.at(s0, d1)])
    def free(self, s0, s1): return not any(s0 < b and s1 > a for a, b in self.used)


def corners(L):
    """[n, 4, 3]: the first four corners of every upright face of the walls, to see what stands out before a flat one (piers, plinths, posts)"""
    out = [p[[q[0], q[1], q[2], q[-1]]] for k, p, F, M in L for q in F if len(q) > 2]
    A = np.array(out, float).reshape(-1, 4, 3); return A[np.ptp(A[..., 2], 1) > 4]


class Feet:
    def __init__(self, C, props, front=None):
        self.front = np.zeros((0, 4, 3)) if front is None else front
        self.C, self.r, self.d = C, C.rng('feet'), C.d; self.n = Counter(); self.why = Counter(); self.left = BUDGET; self.P = np.array([q[:2] for q in props] or [(1e9, 1e9)]); self.spots = []; self.rows = []
        self.roads = {r['id']: ([tuple(q[:2]) for q in r['line']], r['w']) for r in self.d['roads']}; self.gaps = [g for w in self.d['walls'] for g in w.get('gaps', ())]; self.spawn = [q['at'] if isinstance(q, dict) else q for f in self.d['flags'] for q in f.get('spawns', ())]; self.F = self.faces()

    def faces(self):
        import town_walls as TW; out = []
        for w in self.d['walls']:
            look = TW.style(self.C, w)[0]; q = [tuple(p[:2]) for p in w['line']]
            for a, b in zip(q, q[1:]):
                if math.dist(a, b) > 60:
                    for g in (1, -1): f = Face(w, a, b, g, w['t']); f.look = look; out.append(f)
        return out

    def road(self, p):
        """(name, distance to its middle, half its width) of the nearest road"""
        return min(((k, min(seg(p, a, b) for a, b in zip(l, l[1:])), w / 2) for k, (l, w) in self.roads.items()), key=lambda q: q[1] - q[2])

    def ras(self, k, p): L = self.C.gl; return float(L.at(getattr(L, k), *p))

    def bad(self, f, s0, s1, depth, h, soft):
        """None when something may stand at this piece of the wall's foot. soft = snow: may run beside a foot path, not on it"""
        C = self.C; mid = (s0 + s1) / 2
        if s0 < 7 or s1 > f.L - 7: return 'end of the wall'
        for g in self.gaps:
            if math.dist(f.at(mid), g[:2]) < g[2] / 2 + (s1 - s0) / 2 + (10 if soft else 22): return 'opening'
        for s in np.linspace(s0, s1, 5):
            for e in (0, depth):
                p = f.at(s, e)
                if not S.inside(*p, self.d['boundary']): return 'outside'
                if self.ras('track', p) < (92 if soft else 112): return 'wheels'
                k, m, w = self.road(p)
                if m < (.52 if soft else .72) * w: return 'road'
                if self.ras('foot', p) < (22 if soft else 40): return 'path'
        if any(math.dist(f.at(mid, depth / 2), q[:2]) < 100 for q in self.spawn): return 'spawn'
        q = f.rect(s0, s1, 7 if soft else 4.5, depth); z = [C.surf(*p) for p in q]
        for k in C._near(C._khash, S.bounds(q)):
            if S.touch(q, C.keep[k][0]) and not (soft and C.keep[k][1] == 'walk'): return 'reserved ' + C.keep[k][1].split()[0]
        if any(S.touch(q, h_) for h_ in C.holes): return 'hole'
        t = C.hits(q, min(z) + (2 if soft else 1), max(z) + h, skip=(f.w['id'],))
        if t: return 'solid'
        if any(S.touch(q, fl[0]) for fl in C.floors): return 'floor'
        return None

    def put(self, kind, p, z, yaw, tilt=(0.0, 0.0), k=1.0, model=None, **kw):
        i = sum(self.n.values()); c = int(self.r.uniform(232, 255)); self.C.prop(model or REL % kind, (p[0], p[1], z), yaw % 360, k, 'feet/%s%d' % (kind, i), '0', tilt=tilt, rendercolor='%d %d %d' % (c, c, c), disableshadows='0' if kind in ('planks', 'pallets', 'bricks') else '1', **kw)
        self.n[kind] += 1; self.left -= 1; self.rows.append((kind, tuple(p), z, yaw % 360))

    # ------------------------------------------------ things and papers
    def near_street(self, p): k, m, w = self.road(p); return (1.6 if k in STREETS else 1.0) * (1.0 if m < w + 90 else .45 if m < w + 260 else 0)

    def lonely(self, p, r=GAP): return all(math.dist(p, q) > r for q in self.spots)

    def covered(self, p, u, n, w, z0, z1):
        """does any part of the wall stand out before this piece of its face?"""
        A = self.front; A = A[(np.abs(A[..., 0] - p[0]).min(1) < 160) & (np.abs(A[..., 1] - p[1]).min(1) < 160)]; d = (A[..., 0] - p[0]) * n[0] + (A[..., 1] - p[1]) * n[1]; s = (A[..., 0] - p[0]) * u[0] + (A[..., 1] - p[1]) * u[1]
        return bool(((d.max(1) > .5) & (d.min(1) < 14) & (s.min(1) < w / 2 + 1) & (s.max(1) > -w / 2 - 1) & (A[..., 2].min(1) < z1) & (A[..., 2].max(1) > z0)).any())

    def dress(self, plain):
        """papers first (few faces are flat enough), then things; both by chance, streets of the task before the others"""
        r = self.r; C = self.C; J = []
        relief = [f for f in self.F if f.look in ('panel', 'slalom')]                             # there the flat face is the core behind the shaped panels
        for k, m, (o, u, n, L, H, top) in plain:
            c = (o[0] + u[0] * L / 2, o[1] + u[1] * L / 2)
            if any(seg(c, f.at(0, -f.t / 2), f.at(f.L, -f.t / 2)) < f.t / 2 + 8 for f in relief): continue
            p = (o[0] + u[0] * L / 2 + n[0] * 60, o[1] + u[1] * L / 2 + n[1] * 60); q = self.near_street(p)
            if q and L > 60 and H > 60: J.append((r.random() ** (1 / q), k, m, (o, u, n, L, H, top)))
        J.sort(key=lambda q: -q[0]); papers = 0
        for _, k, m, (o, u, n, L, H, top) in J:
            if papers >= 17: break
            dark = 'brick' in m and 'brick_w' not in m; names = sorted(PAPERS, key=lambda a: (self.n[a] / PAPERS[a][0], r.random()))
            for a in names:
                cap, w, h = PAPERS[a]; e = w / 2 + 4
                if self.n[a] >= cap or L < w + 9 or a in DARK and dark or a.startswith('p_') and a not in DARK and not dark and a != 'p_noshot': continue
                for _ in range(8):
                    s = r.uniform(e, L - e); p = (o[0] + u[0] * s, o[1] + u[1] * s)
                    if not self.covered(p, u, n, w, C.surf(*p) + 50, C.surf(*p) + 95): break
                g = max(C.surf(p[0] + n[0] * 6 + u[0] * i * w / 2, p[1] + n[1] * 6 + u[1] * i * w / 2) for i in (-1, 0, 1)); z = g + r.uniform(60, 72) if a[0] == 'b' else g + r.uniform(58, 84)
                if z + h / 2 > o[2] + H - 5 or z - h / 2 < o[2] + 2: self.why['paper: height'] += 1; continue
                if a == 'p_gate' and not any(math.dist(p, q_[:2]) < q_[2] / 2 + 150 for q_ in self.gaps): continue
                q = S.ccw([(p[0] + u[0] * i * w / 2 + n[0] * d, p[1] + u[1] * i * w / 2 + n[1] * d) for i, d in ((-1, 3), (1, 3), (1, 30), (-1, 30))])
                if self.covered(p, u, n, w, z - h / 2, z + h / 2): self.why['paper: pier'] += 1; continue
                if C.hits(S.ccw([(p[0] + u[0] * i * 30 + n[0] * d, p[1] + u[1] * i * 30 + n[1] * d) for i, d in ((-1, 28), (1, 28), (1, 145), (-1, 145))]), z - 20, z + 30): self.why['paper: hidden'] += 1; continue
                if C.hits(q, z - h / 2, z + h / 2) or not S.inside(*q[2], self.d['boundary']) or not self.lonely(p): self.why['paper: taken'] += 1; continue
                if (np.hypot(self.P[:, 0] - p[0] - n[0] * 12, self.P[:, 1] - p[1] - n[1] * 12) < w * .5 + 14).any(): self.why['paper: a thing'] += 1; continue
                self.put(a, (p[0] + n[0] * .1, p[1] + n[1] * .1), z, math.degrees(math.atan2(-n[0], n[1])), tilt=(0.0, 0.0)); self.spots.append(p); papers += 1; break
        F = [(r.random() ** (1 / q), f, s) for f in self.F for s in np.arange(60, f.L - 50, 45) for q in [self.near_street(f.at(s, 50))] if q and f.look not in ('mound', 'bank', 'bags', 'logs', 'basin', 'bales', 'cords', 'grid', 'sleepers', 'slalom', 'blocks', 'splint', 'piers', 'shed')]; F.sort(key=lambda q: -q[0])
        for _, f, s in F:
            if len(self.spots) >= SPOTS: break
            p = f.at(s)
            if not self.lonely(p): continue
            for a in sorted(THINGS, key=lambda a: (self.n[a] / THINGS[a][0], r.random())):
                cap, w, deep, least = THINGS[a]; h = f.w['h']
                if self.n[a] >= cap or h < least or a == 'board' and h > 158 or a in ('board', 'pipe') and f.look not in ('panel', 'plain', 'brick', 'stone', 'border') or a == 'cable' and f.look not in ('panel', 'plain', 'brick', 'border', 'corr'): continue
                t = 'thick' if f.look == 'stone' and f.w['t'] > 30 else 'hidden' if C.hits(f.rect(s - 30, s + 30, 50, 120), C.surf(*f.at(s, 80)) + 40, C.surf(*f.at(s, 80)) + 90) else self.bad(f, s - w / 2, s + w / 2, deep, 90, False)
                if t: self.why[a[:3] + ' ' + t] += 1; continue
                g = [C.surf(*f.at(s + i * w / 2, d)) for i in (-1, 0, 1) for d in (4, deep)]
                if max(g) - min(g) > (6 if a in ('cable', 'pipe', 'board') else 4.5): self.why[a[:3] + ' slope'] += 1; continue
                if (np.hypot(self.P[:, 0] - f.at(s, 16)[0], self.P[:, 1] - f.at(s, 16)[1]) < w * .5 + 16).any(): self.why[a[:3] + ' a thing'] += 1; continue
                top = f.w['h'] + C.surf(*f.at(s, 0)) if a == 'board' else 0; z = min(g) + (max(g) - min(g)) * .3 - .4
                if a == 'board' and self.covered(f.at(s), f.x, f.n, w, top - 82, top - 35): self.why['boa pier'] += 1; continue
                if a == 'board': self.put(a, f.at(s, .3), top - 58, f.yaw)
                elif a == 'pipe': self.put(a, f.at(s, .2), max(g) + 82, f.yaw)
                else: self.put(a, f.at(s, .2), z, f.yaw)
                f.used.append((s - w / 2 + 6, s + w / 2 - 6)) if a not in ('board', 'pipe') else None; self.spots.append(p); break
        C.note('feet: %d dressed spots: %s' % (len(self.spots), ', '.join('%s %d' % q for q in sorted(self.n.items()))))

    # ------------------------------------------------ snow
    def drifts(self):
        r = self.r; C = self.C; J = []; before = sum(self.n.values())
        for f in self.F:
            if f.look in NO_DRIFT or f.look == 'stone' and f.w['t'] > 30: continue
            q = self.near_street(f.at(f.L / 2, 60)); lee = .55 + .45 * f.lee; s = r.uniform(10, 60)
            while s < f.L - 50:
                if r.random() < (1.0 if f.lee > .1 else .55 if f.lee > -.4 else .38): J.append((r.random() ** (1 / ((.25 + q) * lee + .02)), f, s))
                s += r.uniform(90, 190)
        J.sort(key=lambda q: -q[0]); full = {k: 0 for k in DRIFTS}
        for _, f, s in J:
            if self.left <= 0: break
            deep = f.lee > .25; names = ['drift_a', 'drift_e', 'drift_b', 'drift_c', 'drift_d'] if deep else ['drift_b', 'drift_c', 'drift_d'] if f.lee > -.4 else ['drift_d', 'drift_c']; names.sort(key=lambda a: full[a] / {'drift_a': 1.6, 'drift_b': 1.3}.get(a, 1.0) + r.random() * 3); done = False
            for a in names:
                L, D = DRIFTS[a]; k = r.uniform(.84, 1.12); l = L * k
                for c in sorted({min(max(s + l / 2, l / 2 + 8), f.L - l / 2 - 8), f.L / 2}, key=lambda c: abs(c - s - l / 2)):
                    e0, e1 = c - l / 2, c + l / 2
                    if not f.free(e0 + 8, e1 - 8): t = 'taken'
                    else: t = self.bad(f, e0, e1, D * k * .92, 12, True)
                    if t: self.why['drift ' + t] += 1; continue
                    H = [C.surf(*f.at(c + i * l * .42, 1)) for i in (-1, -.5, 0, .5, 1)]; far = [C.surf(*f.at(c + i * l * .3, D * k * .8)) for i in (-1, 0, 1)]; pitch = math.atan2(H[0] - H[4], l * .84); z = (H[0] + H[4]) / 2; roll = math.atan2(sum(far) / 3 - sum(H[1:4]) / 3, D * k * .8)
                    if max(abs(H[i] - (H[0] + (H[4] - H[0]) * i / 4)) for i in (1, 2, 3)) > 3.2 or abs(roll) > .30 or abs(pitch) > .22 or max(far) - min(far) > abs(H[4] - H[0]) + 6: self.why['drift ground'] += 1; continue
                    self.put(a, f.at(c), max(z, H[2] - 1.5) - .2, f.yaw, (math.degrees(pitch), math.degrees(roll)), (k, k, r.uniform(.8, 1.1) * (1.0 if deep else .8))); f.used.append((e0 - 14, e1 + 14)); full[a] += 1; done = True; break
                if done: break
        lee = sum(1 for k, p, z, y in self.rows if k.startswith('drift') and math.cos(math.radians(y + 90)) > .1); n = sum(self.n.values()) - before; C.note('feet: %d drifts, %d on lee sides: %s' % (n, lee, ', '.join('%s %d' % q for q in full.items())))


def props():
    for e in X.vmaplib.new_children:
        if e.type == 'CMapEntity' and e.get('entity_properties').get('classname') == 'prop_static': yield e, e.get('entity_properties')


def set_(p, k, v): p.attr(k)[2] = v


def swap(C):
    """other models on props that stand already: same frame, same size, same solid"""
    r = C.rng('feet/swap'); n = Counter(); B = []
    for e, p in props():
        m = p.get('model')
        if m in SPRUCE: c = int(r.uniform(228, 255)); set_(p, 'model', REL % SPRUCE[m]); set_(p, 'rendercolor', '%d %d %d' % (c, c, c)); n[SPRUCE[m]] += 1
        elif m == BLOCK: B.append((e, p))
    piles = []
    for e, p in B:
        o = e.get('origin'); q = next((q for q in piles if math.dist(q[0][0].get('origin')[:2], o[:2]) < 30), None); q.append((e, p)) if q else piles.append([(e, p)])
    for i, q in enumerate(piles):
        q.sort(key=lambda t: t[0].get('origin')[2]); e, p = q[0]; o = e.get('origin'); s = e.get('scales'); a = math.radians(e.get('angles')[1]); ux, uy = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a)); hx, hy = 20 * s[0], 64 * s[1]
        g = min(C.surf(o[0] + ux[0] * x * hx + uy[0] * y * hy, o[1] + ux[1] * x * hx + uy[1] * y * hy) for x in (-1, 0, 1) for y in (-1, -.5, 0, .5, 1)); top = q[-1][0].get('origin')[2] + 46 * q[-1][0].get('scales')[2]; z0 = max(min(o[2], g - 2.5), o[2] - 20); h = (top - z0) / len(q)
        for j, (e, p) in enumerate(q):
            s = e.get('scales'); w = min(1.0, 40 * s[0] / 46); dx, dy = (r.uniform(-1.6, 1.6) * w, r.uniform(-2.6, 2.6)) if j else (0, 0); an = e.get('angles'); oo = o; e.attr('origin')[2] = (oo[0] + ux[0] * dx + uy[0] * dy, oo[1] + ux[1] * dx + uy[1] * dy, z0 + h * j - (.3 if j else 0)); e.attr('angles')[2] = (0.0, (an[1] + (r.uniform(-2.2, 2.2) if j else 0)) % 360, 0.0); e.attr('scales')[2] = (s[0], s[1], h / 46)
            c = int(r.uniform(205, 250)); set_(p, 'model', REL % ('block_top' if j == len(q) - 1 else 'block_%s' % 'ab'[(i + j) % 2])); set_(p, 'rendercolor', '%d %d %d' % (c, c, int(c * .985))); n['block'] += 1
        C.note('feet: %d blocks at %d %d levelled, foot %.0f u lower' % (len(q), o[0], o[1], o[2] - z0))
    C.note('feet: new models for ' + ', '.join('%s %d' % q for q in n.items()))


def build(C):
    if not C.own or not os.path.exists(WORK + '/feet.json'): C.note('feet: left out: own models not built (tools/make_feet.py)'); return
    import litter; P = [tuple(e.get('origin')) for e, p in props()]; plain = litter.plain(C); front = corners(litter.meshes(litter.FACES)); F = Feet(C, P, front)
    try:
        import pickle; pickle.dump(([(k, m, tuple(f)) for k, m, f in plain], P, front), open(WORK + '/dev/plain.pkl', 'wb'))
    except OSError: pass
    F.dress(plain); F.drifts(); swap(C); C.note('feet: %d props placed; refused: %s' % (sum(F.n.values()), ', '.join('%s %d' % q for q in F.why.most_common(14)))); return F
