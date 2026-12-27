"""props_in.py: joinery inside the houses of mg_coldfront, built of single boards: stairs (treads with nosings, risers, strings, newels, balusters, a boarded side with a small door)
and the boarded rail round a stair hole. AI-generated (Claude) for skink52.

Material: the stock atlas of the wooden stair in de_train (models/props/de_train/hr_train_s2/train_stairs/train_stair_old_wood_*). The regions below were read off its picture; the u, v of
one unit is the one those models have on their own planks (u 0.0040, v 0.0046 a unit).
A stair is shapes.stair_plan(st, z0, z1); what stops a man is the same mesh plus the ramps of play_clips.py."""
import json, math, os, random
import shapes as S

WOOD = 'materials/models/props/de_train/hr_train_s2/train_stairs/train_stair_old_wood_01.vmat'
# (u0, v0, u1, v1, grain along 'u' or 'v') in 1/1024 of the picture
AREA = {'tread': [(4, 160, 466, 230, 'u'), (4, 238, 466, 305, 'u'), (4, 315, 466, 383, 'u'), (4, 392, 466, 456, 'u')], 'deck': [(712, 74, 1006, 350, 'v')], 'riser': [(4, 4, 700, 74, 'u')],
        'string': [(4, 514, 700, 584, 'u'), (4, 646, 700, 714, 'u'), (4, 792, 700, 858, 'u')], 'board': [(4, 886, 480, 1018, 'u')], 'panel': [(750, 368, 800, 594, 'v'), (834, 368, 868, 594, 'v'), (874, 368, 916, 594, 'v'),
        (962, 368, 1018, 594, 'v')], 'post': [(490, 884, 540, 1018, 'v')], 'grey': [(716, 606, 750, 876, 'v'), (888, 606, 912, 876, 'v')]}
PX = 1 / 1024.0; K = 4.4                           # picture points of one unit
RAIL, POST = 38.0, 4.4                             # handrail over the line of the noses; newel thickness


class Joinery:
    """faces with their own piece of the atlas"""
    def __init__(self, seed): self.v, self.f, self.uv, self.r = [], [], [], random.Random(seed)

    def face(self, pts, uv):
        o = len(self.v); self.v += [tuple(round(float(c), 4) for c in p) for p in pts]; self.f.append(list(range(o, o + len(pts)))); self.uv.append([(round(a * PX, 5), round(b * PX, 5)) for a, b in uv])

    def patch(self, area, L, W):
        """-> function (along the grain, across it) -> picture point, at a random place of the area; a longer board than the area is squeezed"""
        u0, v0, u1, v1, g = self.r.choice(AREA[area]); A, B = (u1 - u0, v1 - v0) if g == 'u' else (v1 - v0, u1 - u0); a, b = min(K, A / max(L, .1)), min(K, B / max(W, .1)); oa, ob = self.r.uniform(0, A - a * L), self.r.uniform(0, B - b * W)
        return (lambda s, t: (u0 + oa + a * s, v0 + ob + b * t)) if g == 'u' else (lambda s, t: (u0 + ob + b * t, v0 + oa + a * s))

    def bar(self, p, q, side, w, h, area='string', ch=.35, ends=(True, True), flat=False):
        """board or post from p to q (middle of its section): w along `side`, h across both, long edges chamfered by ch"""
        d = [q[i] - p[i] for i in range(3)]; L = math.sqrt(sum(c * c for c in d)); d = [c / L for c in d]; k = sum(a * b for a, b in zip(side, d)); s = [a - k * b for a, b in zip(side, d)]; n = math.sqrt(sum(c * c for c in s)); s = [c / n for c in s]
        t = [d[1] * s[2] - d[2] * s[1], d[2] * s[0] - d[0] * s[2], d[0] * s[1] - d[1] * s[0]]; a, b = w / 2, h / 2; ch = min(ch, a * .7, b * .7)
        sec = [(-a + ch, -b), (a - ch, -b), (a, -b + ch), (a, b - ch), (a - ch, b), (-a + ch, b), (-a, b - ch), (-a, -b + ch)] if ch > .02 else [(-a, -b), (a, -b), (a, b), (-a, b)]; sec = [(-a, -b), *sec[1:5], (-a, b)] if flat and ch > .02 else sec      # flat: lies on another board, nobody sees that side
        P = lambda o, c: tuple(o[i] + s[i] * c[0] + t[i] * c[1] for i in range(3)); n = len(sec); F = [self.patch(area, L, max(w, h)) for _ in range(2)]
        for i in range(n - bool(flat)):
            c, e = sec[i], sec[(i + 1) % n]; wide = abs(e[0] - c[0]) >= abs(e[1] - c[1]); f = F[0 if (c[1] + e[1] if wide else c[0] + e[0]) < 0 else 1]; x = (c[0] + a, e[0] + a) if wide else (c[1] + b, e[1] + b)
            self.face([P(p, c), P(p, e), P(q, e), P(q, c)], [f(0, x[0]), f(0, x[1]), f(L, x[1]), f(L, x[0])])
        for on, o, l in ((ends[0], p, sec[::-1]), (ends[1], q, sec)):
            if on: f = self.patch('post', h, w); self.face([P(o, c) for c in l], [f(c[1] + b, c[0] + a) for c in l])

    def slab(self, poly, z0, z1, u, area='tread', bev=.45, under=True):
        """bevelled board of any convex plan; the grain runs along u"""
        p = S.ccw(poly); n = (-u[1], u[0]); A = [q[0] * u[0] + q[1] * u[1] for q in p]; B = [q[0] * n[0] + q[1] * n[1] for q in p]; f = self.patch(area, max(A) - min(A), max(B) - min(B)); at = lambda q: f(q[0] * u[0] + q[1] * u[1] - min(A), q[0] * n[0] + q[1] * n[1] - min(B))
        i = S.grow(p, -bev); self.face([(*q, z1) for q in i], [at(q) for q in i])
        if under: self.face([(*q, z0) for q in p[::-1]], [at(q) for q in p[::-1]])
        for k in range(len(p)):
            a, b, c, d = p[k - 1], p[k], i[k], i[k - 1]; L = math.dist(a, b)
            if L < .05: continue
            g = self.patch('riser', L, z1 - z0); self.face([(*a, z0), (*b, z0), (*b, z1 - bev), (*a, z1 - bev)], [g(0, z1 - z0), g(L, z1 - z0), g(L, 0), g(0, 0)]); self.face([(*a, z1 - bev), (*b, z1 - bev), (*c, z1), (*d, z1)], [at(q) for q in (a, b, c, d)])

    def wall(self, a, b, z0, za, zb, t, side, area='panel', board=7.4, gap=.35, cheeks=True):
        """upright boards from a to b (plan), feet at z0, heads on the slope za -> zb; side = plan normal of the seen face, t = thickness; gaps are grooves of real depth"""
        L = math.dist(a, b)
        if L < .5: return
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); n = max(1, round(L / board)); w = L / n; flip = u[0] * side[1] - u[1] * side[0] > 0; at = lambda s, d, z: (a[0] + u[0] * s - side[0] * d, a[1] + u[1] * s - side[1] * d, z)
        for i in range(n):
            s0, s1 = w * i + gap / 2, w * (i + 1) - gap / 2; h = [za + (zb - za) * s / L for s in (s0, s1)]
            if min(h) - z0 < .3: continue
            f = self.patch(area, max(h) - z0, w); e = .3; o = self.r.uniform(0, .18)
            for pts, q in (([(s0 + e, o, z0), (s1 - e, o, z0), (s1 - e, o, h[1]), (s0 + e, o, h[0])], None), ([(s0, o + e, z0), (s0 + e, o, z0), (s0 + e, o, h[0]), (s0, o + e, h[0])], None), ([(s1 - e, o, z0), (s1, o + e, z0), (s1, o + e, h[1]), (s1 - e, o, h[1])], None),
                           ([(s1, o + e, z0), (s1, t, z0), (s1, t, h[1]), (s1, o + e, h[1])], 1), ([(s0, t, z0), (s0, o + e, z0), (s0, o + e, h[0]), (s0, t, h[0])], 1))[:5 if cheeks else 3]:
                c = [at(*p) for p in pts]; uv = [f(p[2] - z0, (p[1] if q else p[0] - s0) % w) for p in pts]
                self.face(c[::-1] if flip else c, uv[::-1] if flip else uv)

    def sheet(self, a, b, z0, za, zb, d, side):
        """what one sees in the grooves"""
        L = math.dist(a, b); p = [(a[0] - side[0] * d, a[1] - side[1] * d, z0), (b[0] - side[0] * d, b[1] - side[1] * d, z0), (b[0] - side[0] * d, b[1] - side[1] * d, zb), (a[0] - side[0] * d, a[1] - side[1] * d, za)]; uv = [(10, 84), (460, 84), (460, 80), (10, 80)]
        if L > .5 and max(za, zb) - z0 > .3:
            if min(za, zb) - z0 < .05: k = 3 if za < zb else 2; p.pop(k); uv.pop(k)
            flip = (b[0] - a[0]) * side[1] - (b[1] - a[1]) * side[0] > 0; self.face(p[::-1] if flip else p, uv[::-1] if flip else uv)

    def newel(self, at, z0, z1, side=(1.0, 0.0), w=POST):
        self.bar((*at, z0), (*at, z1), (*side, 0.0), w, w, 'post', .5, (False, False)); u = side; n = (-u[1], u[0])
        for z, k, h in ((z1, w + 1.8, 1.2), (z1 + 1.2, w + .2, 1.0)): self.slab([(at[0] + u[0] * a * k / 2 + n[0] * b * k / 2, at[1] + u[1] * a * k / 2 + n[1] * b * k / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], z, z + h, u, 'board', .4)

    def write(self, C, layer, key):
        if not self.f: return None
        import vmesh
        import ctx as X
        assert WOOD in C.pak, WOOD; vmesh.TEX_SIZE[WOOD] = (2048, 2048); C._count('mesh/' + layer); C._count('faces/' + layer, len(self.f)); C._count('joinery triangles', self.tris())
        return vmesh.mesh_node(vmesh.polymesh_open(self.v, self.f, [WOOD] * len(self.f), uvs=self.uv), X.GROUP, key=C.key(key), **X.LAYERS[layer])

    def tris(self): return sum(len(f) - 2 for f in self.f)


def stairs(J, pl, q, z0):
    """one stair as shapes.stair_plan gives it, inside the room q (sides on a wall get a skirting instead of a rail)"""
    n = len(pl['treads'])
    for i, (p, z, a, b) in enumerate(pl['treads']):                     # a -> b = front edge, from the left hand of a climbing man to the right
        L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); back = (u[1], -u[0]); low = pl['treads'][i - 1][1] if i else z0                      # `back` points down the stair
        front = [(c[0] + back[0] * 1.2, c[1] + back[1] * 1.2) for c in (a, b)]; poly = hull([*p, *front]); J.slab(poly, z - 1.7, z, u, 'deck' if pl['wedge'][i] else 'tread')
        J.wall_riser(a, b, low, z - 1.7)
    if pl['last']: J.wall_riser(*pl['last'], pl['treads'][-1][1], pl['z1'] - .2)
    lid = pl['z1'] - 11.0                                               # under the upper floor
    if pl['last']:                                                      # the high end is boarded too
        a, b = pl['last']; L = math.dist(a, b); m = (-(b[1] - a[1]) / L, (b[0] - a[0]) / L)
        if S.inside((a[0] + b[0]) / 2 + m[0] * 10, (a[1] + b[1]) / 2 + m[1] * 10, q): J.wall(a, b, z0, lid, lid, 1.2, m, cheeks=False); J.sheet(a, b, z0, lid, lid, .8, m); J.bar((*[a[k] + m[k] * .3 for k in (0, 1)], z0 + 2.4), (*[b[k] + m[k] * .3 for k in (0, 1)], z0 + 2.4), (*m, 0.0), 1.4, 4.8, 'board', .3, flat=True)
    seen = lambda a, b, m: S.inside((a[0] + b[0]) / 2 + m[0] * 10, (a[1] + b[1]) / 2 + m[1] * 10, q); posts = {}; best = None
    def post(at, lo, hi, u): k = next((k for k in posts if math.dist(k, at) < 5), None); posts[k or at] = (min(lo, posts[k][0]), max(hi, posts[k][1]), u) if k else (lo, hi, u)
    for a, b, za, zb, m in pl['sides']:                                 # sloping sides: za, zb = line of the noses at a and b; m = outward normal
        L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); h = (zb - za) / L; at = lambda s, o, z: (a[0] + u[0] * s + m[0] * o, a[1] + u[1] * s + m[1] * o, z); wall = not seen(a, b, m); sq = math.sqrt(1 + h * h)
        if wall: J.bar(at(0, -.55, za + 1.5), at(L, -.55, zb + 1.5), (*m, 0.0), 1.1, 8.0, 'string', .3, flat=True); continue
        w = 12.0; lo = lambda s: max(z0, za + h * s + 3.0 - w); J.bar(at(0, -.2, za + 3 - w / 2), at(L, -.2, zb + 3 - w / 2), (*m, 0.0), 2.4, w / sq, 'string', .4)
        s0 = max(0.0, (z0 - (za + 3 - w)) / h); J.wall(at(s0, 0, 0)[:2], at(L, 0, 0)[:2], z0, lo(s0), lo(L), 1.2, m, cheeks=False); J.sheet(at(s0, 0, 0)[:2], at(L, 0, 0)[:2], z0, lo(s0), lo(L), .8, m); J.bar(at(max(s0, 3), .3, z0 + 2.4), at(L, .3, z0 + 2.4), (*m, 0.0), 1.4, 4.8, 'board', .3, flat=True)
        if best is None or lo(L) > best[0]: best = (lo(L), a, u, m, L, lo, s0)
        top = lambda s: za + h * s + RAIL; hi = min(L, max(0.0, (lid - 1 - RAIL - za) / h)); k = max(1, round(L / 5.6))      # the rail ends at the edge of the upper floor, the balusters go on to it
        if hi > 3: J.bar(at(0, -1.4, top(0)), at(hi, -1.4, top(hi)), (*m, 0.0), 2.9, 2.5, 'string', .7)
        for i in range(k):
            s = L * (i + .5) / k; z = za + h * s + 2.4; t = top(s) - 1.0 if s < hi else lid + 1
            if t - z > 3: J.bar(at(s, -1.4, z), at(s, -1.4, t), (*u, 0.0), 1.35, 1.35, 'post', 0, (False, False))
        post(at(0, -1.4, 0)[:2], z0, top(0) + 5, u); post(at(L, -1.4, 0)[:2], max(z0, zb - 22), min(top(L) + 3, pl['z1'] + 46) if zb < pl['z1'] - 1 else pl['z1'] + 46, u)
    for a, b, zt, m in pl['steps']:                                     # outer sides of the wedge steps
        L = math.dist(a, b)
        if not seen(a, b, m):
            if L > 1: J.bar((a[0] - m[0] * .55, a[1] - m[1] * .55, zt + 2), (b[0] - m[0] * .55, b[1] - m[1] * .55, zt + 2), (*m, 0.0), 1.1, 8.0, 'string', .3, flat=True)
            continue
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); J.wall(a, b, z0, zt - 7, zt - 7, 1.2, m, cheeks=False); J.sheet(a, b, z0, zt - 7, zt - 7, .8, m); c = lambda s, o, z: (a[0] + u[0] * s + m[0] * o, a[1] + u[1] * s + m[1] * o, z); J.bar(c(0, -.2, zt - 3), c(L, -.2, zt - 3), (*m, 0.0), 2.4, 10.0, 'string', .4)
        t = min(zt + RAIL + 2, lid + 1); k = max(1, round(L / 5.6))
        if t < lid: J.bar(c(0, -1.4, t), c(L, -1.4, t), (*m, 0.0), 2.9, 2.5, 'string', .7)
        for i in range(k if t - zt > 5 else 0): s = L * (i + .5) / k; J.bar(c(s, -1.4, zt + 1.8), c(s, -1.4, t - 1 if t < lid else t), (*u, 0.0), 1.35, 1.35, 'post', 0, (False, False))
        for s in (0, L): post(c(s, -1.4, 0)[:2], max(z0, zt - 14), t + 4 if t < lid else t, u)
    for c, z, u in pl['newels']: post(c, z0, z, u)
    for c, (lo, hi, u) in posts.items(): J.newel(c, lo, hi, u)
    if best and best[0] - z0 > 84:                                      # the cupboard under the stair
        _, a, u, m, L, lo, s0 = best; w, hh = 27.0, 60.0; s = next((s for s in range(int(s0), int(L - w - 5), 2) if lo(s) - z0 > hh + 9), None)
        if s is not None: door(J, (a[0] + u[0] * s, a[1] + u[1] * s), u, m, w, hh, z0)


def door(J, a, u, m, w, h, z):
    """boarded cupboard door that lies on the boards: frame, three ledges, a turned wooden latch"""
    c = lambda s, o, k: (a[0] + u[0] * s + m[0] * o, a[1] + u[1] * s + m[1] * o, z + k); n = (*m, 0.0)
    for s in (0, w): J.bar(c(s, .6, 0), c(s, .6, h + 2), n, 1.6, 3.2, 'string', .3)
    J.bar(c(-1.6, .6, h + 3), c(w + 1.6, .6, h + 3), n, 1.6, 3.2, 'string', .3); J.wall(c(1.8, 1.0, 0)[:2], c(w - 1.8, 1.0, 0)[:2], z + 1.2, z + h + 1, z + h + 1, 1.0, m, 'grey', 5.4)
    for k in (9, h - 9): J.bar(c(2.2, 1.6, k), c(w - 2.2, 1.6, k), n, 1.2, 4.2, 'string', .35)
    J.bar(c(w - 5, 2.0, 33), c(w + 1.4, 2.0, 33), n, 1.0, 1.7, 'post', .3); J.bar(c(w - 4.4, 1.2, 35.5), c(w - 4.4, 3.0, 35.5), (*u, 0.0), 1.2, 1.2, 'post', .3)


def rail(J, a, b, z, m, ends=(True, True), high=44.0):
    """boarded rail round a stair hole, from a to b (plan) on the floor z; m = normal to the hole. Nobody sees or shoots through it: as closed as the slab it takes the place of"""
    L = math.dist(a, b)
    if L < 4: return
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); c = lambda s, o, k: (a[0] + u[0] * s + m[0] * o, a[1] + u[1] * s + m[1] * o, z + k); n = (*m, 0.0); back = (-m[0], -m[1]); k = max(1, round(L / 52)); x0 = 0.0
    for i in range(k + 1):
        if 0 < i < k or i == 0 and ends[0] or i == k and ends[1]: J.newel(c(L * i / k, 0, 0)[:2], z - 1, z + high + 2.4, u, 4.0)
    J.bar(c(0, 0, high + .2), c(L, 0, high + .2), n, 4.6, 2.2, 'string', .7, (False, False))
    for g in (m, back): o = 1 if g is m else -1; p, q = c(0, .75 * o, 0)[:2], c(L, .75 * o, 0)[:2]; J.wall(p, q, z + 2.2, z + high - .8, z + high - .8, .6, g, 'panel', 6.6, cheeks=False); J.sheet(p, q, z + 2.2, z + high - .8, z + high - .8, .45, g)
    J.bar(c(0, 0, 2.2), c(L, 0, 2.2), n, 2.6, 4.4, 'string', .4, (False, False)); J.bar(c(0, 0, high - 3.6), c(L, 0, high - 3.6), n, 2.6, 3.4, 'string', .4, (False, False))


def fascia(J, a, b, z0, z1, m):
    """board before the cut edge of the floor, with the nosing the floor ends in; m = normal into the hole"""
    L = math.dist(a, b)
    if L > 2: J.bar((a[0] + m[0] * .4, a[1] + m[1] * .4, (z0 + z1) / 2 - .4), (b[0] + m[0] * .4, b[1] + m[1] * .4, (z0 + z1) / 2 - .4), (*m, 0.0), .9, z1 - z0 - .6, 'string', .25, flat=True)


def hull(p):
    p = sorted(set((round(q[0], 4), round(q[1], 4)) for q in p)); out = []
    for l in (p, p[::-1]):
        h = []
        for q in l:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 1e-6: h.pop()
            h.append(q)
        out += h[:-1]
    return out


def wall_riser(J, a, b, z0, z1):
    """board under a nosing; a is on the left of a climbing man"""
    f = J.patch('riser', math.dist(a, b), z1 - z0); L = math.dist(a, b); J.face([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], [f(0, z1 - z0), f(L, z1 - z0), f(L, 0), f(0, 0)])


Joinery.wall_riser = wall_riser


class Cloth(Joinery):
    """things of cloth made for their place (the web on the loom, yarn, draught rolls), out of the sheet of our furniture models; seen from both sides, nobody bumps into them"""
    PATH = 'models/coldfront/in/cf_in.vmat'; CH = {}

    def __init__(self, seed):
        super().__init__(seed)
        if not Cloth.CH and os.path.exists(BASE + '/charts_in.json'): Cloth.CH.update(json.load(open(BASE + '/charts_in.json')))

    def grid(self, G, chart, both=True, box=(0.0, 0.0, 1.0, 1.0)):
        """G[i][j] = points, i across, j down"""
        _, x, y, w, h = self.CH[chart]; n, m = len(G) - 1, len(G[0]) - 1; T_ = lambda i, j: ((x + w * (box[0] + (box[2] - box[0]) * i / n)) / 2, (y + h * (box[1] + (box[3] - box[1]) * j / m)) / 2)
        for i in range(n):
            for j in range(m):
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]; P = [G[a][b] for a, b in q]; U = [T_(*k) for k in q]; self.face(P, U)
                if both: self.face(P[::-1], U[::-1])

    def write(self, C, layer, key):
        import vmesh
        import ctx as X
        if not self.f: return None
        vmesh.TEX_SIZE[self.PATH] = (2048, 2048); C._count('mesh/' + layer); C._count('faces/' + layer, len(self.f)); C._count('cloth triangles', self.tris()); return vmesh.mesh_node(vmesh.polymesh_open(self.v, self.f, [self.PATH] * len(self.f), uvs=self.uv), X.GROUP, key=C.key(key), **X.LAYERS[layer])


def behind(b, p, by, z):
    """ground windows the closed body of the inner stair stands before (more than two fifths of their width): the wall stays closed there. -> [(edge, from, to)] as town_way.behind does for the outer stairs"""
    st = (b.get('inside') or {}).get('stair'); out = []
    if not st or not b.get('upper'): return out
    T_ = [q for q in S.stair_plan(st, z + 1, z + 144.0)['treads'] if q[1] - z > 40]
    for k, l in by.items():
        c, d = p[k - 1], p[k]; L = math.dist(c, d); u = ((d[0] - c[0]) / L, (d[1] - c[1]) / L); n = (-u[1], u[0]); n = n if S.inside((c[0] + d[0]) / 2 + n[0] * 20, (c[1] + d[1]) / 2 + n[1] * 20, p) else (u[1], -u[0])
        for o in l:
            if o[4] != 'open' or o[2] > 120: continue
            m = [o[0] + o[1] * ((i + .5) / 12 - .5) for i in range(12)]; hit = [s for s in m if any(S.inside(c[0] + u[0] * s + n[0] * g, c[1] + u[1] * s + n[1] * g, q[0]) for q in T_ for g in (20, 30, 40))]
            if len(hit) > 4: out.append((k, o[0] - o[1] / 2, o[0] + o[1] / 2))
    return out


# ---------------------------------------------------------------- our own furniture (tools/make_props_in.py)
BASE = os.environ.get('COLDFRONT_PROPS_IN', 'F:/CS2Offload/coldfront_partb_20261228/inside'); _OWN = {}


def ready(C):
    """our indoor models are wanted and built; else room_sets.py builds its old pieces of blocks"""
    if not getattr(C, 'own_in', C.own): return False
    if not _OWN and os.path.exists(BASE + '/props_in.json'): _OWN.update(json.load(open(BASE + '/props_in.json')))
    if not _OWN and not getattr(C, '_no_in', 0): C._no_in = 1; C.note('indoor models are not built (tools/make_props_in.py): furniture made of blocks stays')
    return bool(_OWN)


def own(P, name, x=0.0, d=0.0, z=0.0, scale=1.0, turn=0.0, solid=True, tint=None):
    """one of our models by its own origin (middle of its back, on the floor); its back to the wall. False = not there"""
    R = P.R
    if not ready(R.C): return False
    q = _OWN[name]; a = P.xy(x, d); R.C.prop(q['model'], (a[0], a[1], R.z + z), (P.yaw + turn - 90) % 360, scale, 'room/%s/in_%s' % (R.key, name), '6' if solid else '0', disableshadows='0' if solid else '1', **(dict(rendercolor=tint) if tint else {}))
    R.C._count('room/props'); R.C._count('room/prop triangles', q['tris']); R.have.append('own ' + name); return True
