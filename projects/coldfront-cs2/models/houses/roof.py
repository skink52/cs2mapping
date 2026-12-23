"""Roofs of house(): closed roof body (gable, hip, flat) and what sits on it: eave tiles, ridge, verge, gutters, dormers, chimneys, aerial.
Work frame: u along the ridge, y across it, z up; Roof.P turns that into the house frame. AI-generated (Claude) for skink52."""
import math
import numpy as np
from atlas import strip_h, cuv
from house import Frame, Z, SLAB, SPROCKET, key_rng, ring, sill, member, window, peg

PITCH = 14.0        # one tile course


class Roof:
    def __init__(self, rect, h, ridge, axis, kind, ov):
        """rect (x0, y0, x1, y1) of the top storey; ov: overhang over walls 0..3"""
        self.kind, self.axis, self.h, self.ridge = kind, axis, h, ridge; x0, y0, x1, y1 = rect
        if axis == 'x': self.u0, self.u1, v0, v1 = x0, x1, y0, y1; self.ov = {'-u': ov[3], '+u': ov[1], -1: ov[0], 1: ov[2]}; self.wall = {'-u': 3, '+u': 1, -1: 0, 1: 2}
        else: self.u0, self.u1, v0, v1 = y0, y1, -x1, -x0; self.ov = {'-u': ov[0], '+u': ov[2], -1: ov[1], 1: ov[3]}; self.wall = {'-u': 0, '+u': 2, -1: 1, 1: 3}
        self.vc = (v0 + v1) / 2; self.half = (v1 - v0) / 2; self.L = self.u1 - self.u0; S = min(SPROCKET, self.half * .3)
        self.m = (ridge - SLAB) / (self.half - S + .62 * S); self.m2 = .62 * self.m; self.yb = self.half - S; self.zb = h + self.m2 * S; self.zr = h + ridge
        self.sag = min(4.0, self.L * .011) if kind == 'gable' else 0.0

    def P(self, u, y, z):
        v = y + self.vc; return np.array([u, v, z]) if self.axis == 'x' else np.array([-v, u, z])

    def under(self, y):
        y = abs(y); return self.h + self.ridge - SLAB - self.m * y if y < self.yb else self.zb - self.m2 * (y - self.yb)

    def top(self, y): return self.under(y) + SLAB

    def y_at(self, z):
        """distance from the ridge line where the top surface is at z"""
        y = (self.h + self.ridge - z) / self.m
        return y if y < self.yb else self.yb + (self.zb + SLAB - z) / self.m2

    def lim(self, W):
        """for the gable wall frames: z -> (left, right) of the roof's underside"""
        def f(z):
            y = (self.h + self.ridge - SLAB - z) / self.m
            if y > self.yb: y = min(self.half, self.yb + (self.zb - z) / self.m2)
            y = max(y, 0.01); return W / 2 - y, W / 2 + y
        return f

    def edges(self, sd):
        """extent along u of a slope at distance y from the ridge, per kind"""
        if self.kind == 'hip':
            c = (self.u0 + self.u1) / 2; hl = max((self.L - 2 * self.half) / 2, 6.0); k = lambda y: (self.L / 2 - hl) / self.half
            return lambda y: (c - hl - y * k(y), c + hl + y * k(y))
        return lambda y: (self.u0 - self.ov['-u'], self.u1 + self.ov['+u'])

    def body(self, c, strip, tint, u0):
        ov, H = self.ov, strip_h(strip); K = dict(layer='body', tag='roof')
        sides = [(-1, ov[-1]), (1, ov[1])]
        for sd, o in sides:
            ye = self.half + o; ed = self.edges(sd); self.slope(c, strip, tint, u0 + (0 if sd < 0 else 311), ye, ed, lambda u, y, z, sd=sd: self.P(u, sd * y, z), sd > 0)
            # eave board and soffit
            uL, uR = ed(ye); zt, zu = self.top(ye), self.under(ye); uw = ed(self.half)
            q = [self.P(uL, sd * ye, zu), self.P(uR, sd * ye, zu), self.P(uR, sd * ye, zt), self.P(uL, sd * ye, zt)]
            c.strip('timber2', q if sd < 0 else q[::-1], [0, uR - uL, uR - uL, 0], [2, 2, 8, 8] if sd < 0 else [8, 8, 2, 2], layer='body', tag='eave')
            q = [self.P(uw[0] if self.kind == 'hip' else uL, sd * self.half, self.h), self.P(uw[1] if self.kind == 'hip' else uR, sd * self.half, self.h), self.P(uR, sd * ye, zu), self.P(uL, sd * ye, zu)]
            us = [uw[0], uw[1], uR, uL] if self.kind == 'hip' else [0, uR - uL, uR - uL, 0]; c.strip('boards', q if sd < 0 else q[::-1], us if sd < 0 else us[::-1], [0, 0, 20, 20] if sd < 0 else [20, 20, 0, 0], layer='body', tint=(1, 1, 1), tag='soffit')
        for e, sg in (('-u', -1), ('+u', 1)):
            U0 = self.u0 if sg < 0 else self.u1; Ue = U0 + sg * ov[e]
            if self.kind == 'hip':
                cu = (self.u0 + self.u1) / 2; ye = self.half + ov[-1]; rx = lambda y: self.edges(1)(y)[0 if sg < 0 else 1]
                # an end slope: its own distance y runs along u; width is +-y
                self.slope(c, strip, tint, u0 + 150, ye, lambda y: (-y, y), lambda w, y, z: self.P(rx(y), w, z), sg < 0)
                ue = rx(ye); zt, zu = self.top(ye), self.under(ye)
                q = [self.P(ue, -ye, zu), self.P(ue, ye, zu), self.P(ue, ye, zt), self.P(ue, -ye, zt)]
                c.strip('timber2', q if sg > 0 else q[::-1], [0, 2 * ye, 2 * ye, 0], [2, 2, 8, 8] if sg > 0 else [8, 8, 2, 2], layer='body', tag='eave')
                q = [self.P(U0, -self.half, self.h), self.P(U0, self.half, self.h), self.P(ue, ye, zu), self.P(ue, -ye, zu)]
                us = [-self.half, self.half, ye, -ye]; c.strip('boards', q if sg > 0 else q[::-1], us if sg > 0 else us[::-1], [0, 0, 20, 20] if sg > 0 else [20, 20, 0, 0], layer='body', tint=(1, 1, 1), tag='soffit')
                continue
            for sd in (-1, 1):
                ys = [0, self.yb, self.half, self.half + ov[sd]]; d = 0
                for y0, y1 in zip(ys[:-1], ys[1:]):
                    l = math.hypot(y1 - y0, self.top(y1) - self.top(y0)); fl = (sd < 0) == (sg > 0)
                    q = [self.P(Ue, sd * y1, self.under(y1)), self.P(Ue, sd * y0, self.under(y0)), self.P(Ue, sd * y0, self.top(y0)), self.P(Ue, sd * y1, self.top(y1))]
                    c.strip('timber2', q if fl else q[::-1], [d + l, d, d, d + l], [2, 2, 8, 8] if fl else [8, 8, 2, 2], layer='body', tag='eave')
                    if y1 <= self.half + 1e-6:
                        q = [self.P(U0, sd * y0, self.under(y0)), self.P(U0, sd * y1, self.under(y1)), self.P(Ue, sd * y1, self.under(y1)), self.P(Ue, sd * y0, self.under(y0))]
                        c.strip('boards', q[::-1] if fl else q, [d + l, d + l, d, d][::-1] if False else ([d, d + l, d + l, d][::-1] if fl else [d, d + l, d + l, d]), [0, 0, 14, 14] if not fl else [14, 14, 0, 0], layer='body', tint=(1, 1, 1), tag='soffit')
                    d += l

    def slope(self, c, strip, tint, u0, ye, ed, P, flip):
        H = strip_h(strip); s2 = math.hypot(ye - self.yb, self.top(self.yb) - self.top(ye)); s1 = math.hypot(self.yb, self.zr - self.top(self.yb)); tot = s1 + s2
        n = max(1, int(math.ceil(tot / H - .12))); vs = min(1.0, n * H / tot); step = tot / n if vs < 1 else H
        cuts = sorted({0.0, s2, tot} | {step * k for k in range(1, n) if tot - step * k > 6}); y_of = lambda d: ye - (ye - self.yb) * d / s2 if d <= s2 else self.yb * (1 - (d - s2) / s1)
        nu = max(1, int(round(self.L / 80.0))) if self.sag else 1; F = [i / nu for i in range(nu + 1)]
        hole = None; given = getattr(self, 'holes', None)
        if given and self.kind == 'gable':                                  # holes where the layout has them: one a slope
            al, ar = ed(0)
            for x, y, rad in given:
                u, v = (x, y) if self.axis == 'x' else (y, -x); v -= self.vc
                if (v > 0) != flip or hole: continue
                v = abs(v); d = s2 * (ye - v) / (ye - self.yb) if v > self.yb else s2 + s1 * (1 - v / self.yb); rad = min(rad, (ar - al) / 2 - 24); big = min(range(len(cuts) - 1), key=lambda i: (cuts[i + 1] - cuts[i] < 70, abs((cuts[i] + cuts[i + 1]) / 2 - d) - (cuts[i + 1] - cuts[i]) / 2)); u = min(max(u, al + rad + 20), ar - rad - 20); f0, f1 = (u - rad - 8 - al) / (ar - al), (u + rad + 8 - al) / (ar - al)
                F = [f for f in F if f < f0 - .06 or f > f1 + .06] + [f0, f1]; F = sorted({0.0, 1.0, *F}); hole = (cuts[big], F.index(f0), key_rng(self.seed, 'hole', flip), (u, d, rad))
        elif given is None and getattr(self, 'damage', 0) > .3 and self.kind == 'gable':       # a shell hole in one field of the slope
            r = key_rng(self.seed, 'hole', flip); big = max(range(len(cuts) - 1), key=lambda i: cuts[i + 1] - cuts[i])
            if (r.rand() < self.damage or flip) and cuts[big + 1] - cuts[big] > 70 and self.L / nu > 62: hole = (cuts[big], int(r.randint(nu)), r, None)
        for a, b in zip(cuts[:-1], cuts[1:]):
            if b - a < .01: continue
            k = int((a + b) / 2 / step) if n > 1 else 0; va, vb = (a - k * step) * vs, (b - k * step) * vs; ya, yb = y_of(a), y_of(b); (al, ar), (bl, br) = ed(ya), ed(yb)
            for i in range(len(F) - 1):
                f0, f1 = F[i], F[i + 1]; A0, A1, B0, B1 = al + (ar - al) * f0, al + (ar - al) * f1, bl + (br - bl) * f0, bl + (br - bl) * f1
                if hole and hole[0] == a and hole[1] == i: self.hole(c, strip, tint, u0 + k * 173, A0, A1, a, b, y_of, va, vs, P, flip, *hole[2:]); continue
                q = [(A0, ya), (A1, ya), (B1, yb), (B0, yb)]; uv = [(A0, va), (A1, va), (B1, vb), (B0, vb)]
                if abs(B1 - B0) < .02: q, uv = q[:3], uv[:3]
                pts = [P(u, y, self.top(y)) for u, y in q]
                if flip: pts, uv = pts[::-1], uv[::-1]
                c.strip(strip, pts, [t[0] * (-1 if flip else 1) for t in uv], [t[1] for t in uv], u0 + k * 173, 'body', tint, tag='roof')

    def hole(self, c, strip, tint, u0, x0, x1, a, b, y_of, va, vs, P, flip, r, where=None):
        """a hole with a stepped edge along the tile courses; its pit is closed, so the shell still blocks vis. Rafters and laths lie across it"""
        D = 13.0; n = 5; w0 = 8.533; W = min(x1 - x0 - 12, w0 * 2 * n); m = (x0 + x1) / 2 + float(r.uniform(-1, 1)) * (x1 - x0 - W - 8) / 2; X = [m - W / 2 + W * i / n for i in range(n + 1)]; mid = a + (b - a) * float(r.uniform(.40, .55)); lohi = []; Sz = 40.0
        if where: Sz = where[2] * 1.02; W = min(x1 - x0 - 12, 2 * where[2]); m = min(max(where[0], x0 + W / 2 + 6), x1 - W / 2 - 6); X = [m - W / 2 + W * i / n for i in range(n + 1)]; mid = min(max(where[1], a + 34), b - 34)
        for i in range(n):
            e = 1 - abs(i - (n - 1) / 2) / n * 1.3; s = Sz * e; lohi.append((max(a + 8, mid - round((s + float(r.uniform(-8, 8))) / 14) * 14 - 3), min(b - 8, mid + round((s + float(r.uniform(-8, 10))) / 14) * 14 + 4)))
        pt = lambda u, d, dz=0.0: P(u, y_of(d), self.top(y_of(d)) - dz); fx = lambda q: q[::-1] if flip else q; K = dict(layer='body', tag='roof'); sg = -1 if flip else 1
        def face(u, v, d, e): q = [(u, d), (v, d), (v, e), (u, e)]; c.strip(strip, fx([pt(*p) for p in q]), fx([p[0] * sg for p in q]), fx([va + (p[1] - a) * vs for p in q]), u0, 'body', tint, tag='roof')
        face(x0, X[0], a, b); face(X[-1], x1, a, b)
        for i, (lo, hi) in enumerate(lohi):
            u, v = X[i], X[i + 1]; face(u, v, a, lo); face(u, v, hi, b); c.strip('boards', fx([pt(u, lo, D), pt(v, lo, D), pt(v, hi, D), pt(u, hi, D)]), fx([lo, lo, hi, hi]), fx([0, 14, 14, 0]), tint=(.24, .22, .20), **K)
            c.strip('timber2', fx([pt(u, lo), pt(v, lo), pt(v, lo, D), pt(u, lo, D)]), [0, 17, 17, 0], [0, 0, 9, 9], tint=(1, 1, 1), **K); c.strip('timber2', fx([pt(u, hi, D), pt(v, hi, D), pt(v, hi), pt(u, hi)]), [0, 17, 17, 0], [0, 0, 9, 9], tint=(1, 1, 1), **K)
        for i in range(n + 1):                                    # the steps between the columns
            L_, R_ = lohi[i - 1] if i else None, lohi[i] if i < n else None
            for me, ot, left in ((L_, R_, False), (R_, L_, True)):
                if me is None: continue
                for lo, hi in ([me] if ot is None else [(me[0], min(me[1], ot[0])), (max(me[0], ot[1]), me[1])]):
                    if hi - lo < .01: continue
                    q = [pt(X[i], lo), pt(X[i], hi), pt(X[i], hi, D), pt(X[i], lo, D)]; c.strip('timber2', q if left == flip else q[::-1], [0, hi - lo, hi - lo, 0], [0, 0, 9, 9], tint=(1, 1, 1), **K)
        if c.lod == 2: return
        lo, hi = min(q[0] for q in lohi), max(q[1] for q in lohi)
        if c.lod == 0:                                          # tiles knocked loose round the edge
            put = []
            for j in range(40):
                i = int(r.randint(-1, n + 1)); L0, H0 = lohi[min(max(i, 0), n - 1)]; d = float(r.uniform(L0 - 13, L0 + 3)) if r.rand() < .55 else float(r.uniform(H0 - 6, H0 + 6)); u = X[0] + W * (i + float(r.uniform(.1, .9))) / n; an = math.radians(float(r.uniform(-38, 38))); lift = 1.7 + .5 * (j % 4); cs, sn = math.cos(an), math.sin(an)
                if not a + 12 < d < b - 14 or any(math.hypot(u - f, d - g_) < 16.5 for e, f, g_ in put): continue
                put.append((j % 6, u, d))
                q = [pt(u + x * cs - y * sn, d + x * sn + y * cs, -lift - (.8 if y > 0 else 0)) for x, y in ((-4.2, -7), (4.2, -7), (4.2, 7), (-4.2, 7))]; c.strip('ridge', fx(q), fx([0, 0, 14, 14]), fx([0, 8.4, 8.4, 0]), u0=j * 31.0)
        for f in (.12, .42, .72): u = X[0] + W * f; i = min(int(f * n), n - 1); d0, d1 = lohi[i]; g = pt(u, d0, 3.5); c.box(g, pt(u + 4.4, d0, 3.5) - g, pt(u, d1, 3.5) - g, np.array([0, 0, -7.0]), 'timber2', 'xXyYzZ', u0=u % 90)
        d = lo + 7
        while d < hi - 5:
            ii = [i for i, q in enumerate(lohi) if q[0] < d - 1 and q[1] > d + 2]
            if ii and r.rand() < .85:
                u0_, u1_ = X[ii[0]], X[ii[-1] + 1] - (float(r.uniform(0, W * .4)) if r.rand() < .35 else 0); g = pt(u0_, d, 1.8); c.box(g, pt(u1_, d, 1.8) - g, pt(u0_, d + 1.7, 1.8) - g, np.array([0, 0, -1.5]), 'timber2', 'xXyYzZ', u0=d)
            d += 14

    # -------------------------------------------------------- on the roof
    def trims(self, c, H, strip, tint, party, wall_path, lean=(0, 0, 0, 0)):
        self.cap = 'ridge' if strip == 'tile' else 'zinc'; lod = c.lod; ov = self.ov; col = tint if strip == 'tile' else (.42, .40, .40)
        slopes = [(-1, self.wall[-1], None), (1, self.wall[1], None)]
        if self.kind == 'hip': slopes += [(-1, self.wall['+u'], 1), (1, self.wall['-u'], 0)]          # the two end slopes: their own u runs across the house
        for sd, W, end in slopes:
            ye = self.half + (ov[sd] if end is None else ov[1]); uL, uR = self.edges(sd)(ye) if end is None else (-ye, ye); zt = self.top(ye); rx = self.edges(1)
            pt = (lambda u, y, z, sd=sd: self.P(u, sd * y, z)) if end is None else (lambda w, y, z, end=end: self.P(rx(y)[end], w, z))
            order = (lambda q: q) if sd < 0 else (lambda q: q[::-1])
            if strip == 'tile' and lod == 0 and not party[W]:
                n = int((uR - uL) / 8.533); du = (uR - uL) / n; prof = [(0, 0.2), (.45, .5), (.72, 2.3)]
                for i in range(n):
                    xs = [uL + (i + p[0]) * du for p in prof] + [uL + (i + 1) * du]; hs = [p[1] for p in prof] + [.2]
                    for k in range(3):
                        q = [pt(xs[k], ye + .8, zt - 1.4), pt(xs[k + 1], ye + .8, zt - 1.4), pt(xs[k + 1], ye + .8, zt + hs[k + 1]), pt(xs[k], ye + .8, zt + hs[k])]
                        c.strip('ridge', order(q), order([xs[k], xs[k + 1], xs[k + 1], xs[k]]), order([1, 1, 3, 3]), tint=tuple(.8 * t for t in col))
            # rafter ends
            if lod == 0 and not party[W] and (ov[sd] if end is None else ov[1]) > 6:
                n = max(2, int((uR - uL) / 34)); zu = self.under
                for i in range(n):
                    u = uL + 9 + (uR - uL - 18) * i / (n - 1)
                    y0, y1 = self.half - .5, ye - 2.0; a, b = u - 2.6, u + 2.6
                    lo = lambda y: zu(y) - (6.5 if y < ye - 5 else 4.5); up = lambda y: zu(y) + .2
                    T = dict(tint=H['rafter_tint'])
                    c.strip('timber2', order([pt(a, y1, lo(y1)), pt(b, y1, lo(y1)), pt(b, y1, up(y1)), pt(a, y1, up(y1))]), [0, 5, 5, 0], [1, 1, 6, 6], u0=u, **T)
                    c.strip('timber2', order([pt(a, y0, lo(y0)), pt(b, y0, lo(y0)), pt(b, y1, lo(y1)), pt(a, y1, lo(y1))]), order([0, 0, y1 - y0, y1 - y0]), order([1, 6, 6, 1]), u0=u, **T)
                    for x, s in ((a, 0), (b, 1)):
                        q = [pt(x, y0, lo(y0)), pt(x, y1, lo(y1)), pt(x, y1, up(y1)), pt(x, y0, up(y0))]; q = q if s == 0 else q[::-1]
                        q = q if (sd < 0) == True else q[::-1]; q = q[::-1] if False else q
                        c.strip('timber2', q[::-1] if s == 0 and False else q, [0, y1 - y0, y1 - y0, 0], [1, 1, 7, 7] if s == 0 else [7, 7, 1, 1], u0=u, **T)
            # gutter
            if not party[W]:
                R = 3.6; y0, z0 = ye + 3.9, zt - 2.6; n = 4 if lod == 0 else 2; ang = [math.pi + math.pi * k / n for k in range(n + 1)]; a, b = uL + 2, uR - 2
                prof = [(y0 + R * math.cos(t), z0 + R * math.sin(t)) for t in ang]
                if lod < 2:
                    for k in range(n):
                        (p, pz), (q, qz) = prof[k], prof[k + 1]; v0, v1 = 7 * k / n, 7 * (k + 1) / n
                        out = [pt(a, p, pz), pt(b, p, pz), pt(b, q, qz), pt(a, q, qz)]
                        c.strip('zinc', order(out), [a, b, b, a] if sd < 0 else [a, b, b, a], order([v0, v0, v1, v1]), sm=11 + sd)
                        if lod == 0: c.strip('zinc', order(out)[::-1], [a, b, b, a], order([v0, v0, v1, v1])[::-1], sm=21 + sd, tint=(.55, .55, .55))
                    for x, s in ((a, 0), (b, 1)):
                        q = [pt(x, *p) for p in prof]; q = q if s == 0 else q[::-1]; q = q[::-1] if sd < 0 else q
                        c.strip('zinc', q[::-1] if sd < 0 and s == 0 and False else q, [p[0] - y0 for p in (prof if s == 0 else prof[::-1])], [4 + (p[1] - z0) for p in (prof if s == 0 else prof[::-1])])
                else:
                    q = [pt(a, y0 + R, z0 - R), pt(b, y0 + R, z0 - R), pt(b, y0 + R, z0), pt(a, y0 + R, z0)]; c.strip('zinc', order(q), [a, b, b, a], order([1, 1, 5, 5]))
                if lod: q = [pt(a, y0 + R, z0), pt(b, y0 + R, z0), pt(b, ye + .3, z0), pt(a, ye + .3, z0)]; c.strip('zinc', order(q), [a, b, b, a], order([0, 0, 6, 6]))          # seen from above
                if lod < 2 and wall_path and end is None: self.pipe(c, sd, max(a + 8, self.u0 + lean[self.wall['-u']] + 9), y0, z0 - R + .5, wall_path[W])
        n = 6 if lod == 0 else 3
        # ridge and hips
        if self.kind == 'gable':
            a, b = self.u0 - ov['-u'] - 1, self.u1 + ov['+u'] + 1; k = max(1, int((b - a) / 16.0)) if lod == 0 else (max(1, int((b - a) / 80)) if lod == 1 else 0); self.caps(c, self.P(a, 0, self.zr), self.P(b, 0, self.zr), self.P(0, 1, 0) - self.P(0, 0, 0), k, col)
            for e, sg in (('-u', -1), ('+u', 1)):
                if not party[self.wall[e]]: self.verge(c, H, e, sg, col, strip)
        else:
            c_ = (self.u0 + self.u1) / 2; ye = self.half + ov[1]; e0, e1 = self.edges(1)(0), self.edges(1)(ye); eb = self.edges(1)(self.yb)
            self.caps(c, self.P(e0[0], 0, self.zr), self.P(e0[1], 0, self.zr), self.P(0, 1, 0) - self.P(0, 0, 0), max(1, int((e0[1] - e0[0]) / 16)) if lod == 0 else (1 if lod == 1 else 0), col)
            for i in (0, 1):
                for sd in (-1, 1):
                    A, B, C = self.P(e1[i], sd * ye, self.top(ye)), self.P(eb[i], sd * self.yb, self.top(self.yb)), self.P(e0[i], 0, self.zr)
                    for p, q in ((A, B), (B, C)):
                        d = q - p; w = np.cross(Z, d); w /= np.linalg.norm(w); L = np.linalg.norm(d)
                        self.caps(c, p, q, w, max(1, int(L / 16)) if lod == 0 else (1 if lod == 1 else 0), col)

    def caps(self, c, p, q, w, k, col):
        """k overlapping half-round tiles from p to q; w: unit vector across"""
        if k == 0: return
        d = (q - p) / k; L = np.linalg.norm(d); up = np.cross(d / L, w); up = up if up[2] > 0 else -up; R = 5.2
        for i in range(k):
            a, b = p + d * i - d * (.06 if k > 3 and c.lod == 0 else 0), p + d * (i + 1); ra, rb = R + 1.0, R - .25
            pr = lambda o, r: [o + w * r * math.cos(t) + up * (r * .72 * math.sin(t) - 1.6) for t in (0.0, math.pi / 3, 2 * math.pi / 3, math.pi)]
            A, B = pr(a, ra), pr(b, rb)
            for j in range(3):
                Q = [A[j], A[j + 1], B[j + 1], B[j]]; uv = [(0, 3), (0, 3), (L, 3), (L, 3)]
                n = np.cross(Q[1] - Q[0], Q[2] - Q[0]); mid = sum(Q) / 4 - (a + b) / 2
                vs = [j * 2.6, j * 2.6 + 2.6, j * 2.6 + 2.6, j * 2.6]; us = [0, 0, L, L]
                if np.dot(n, mid) < 0: Q = Q[::-1]; vs = vs[::-1]; us = us[::-1]
                c.strip(self.cap, Q, us, vs, u0=i * 37.0, tint=col, sm=0)
            if k > 3 and c.lod == 0:
                Q = [A[0], A[1], A[2], A[3]]
                if np.dot(np.cross(Q[1] - Q[0], Q[2] - Q[0]), d) > 0: Q = Q[::-1]
                c.strip(self.cap, Q, [0, 3, 7, 10], [0, 5, 5, 0], tint=tuple(.55 * t for t in col))

    def verge(self, c, H, e, sg, col, strip):
        lod = c.lod; Ue = (self.u0 - self.ov['-u']) if sg < 0 else (self.u1 + self.ov['+u'])
        for sd in (-1, 1):
            ye = self.half + self.ov[sd]; ys = [0.0, self.yb, ye]; d = 0.0
            for y0, y1 in zip(ys[:-1], ys[1:]):
                l = math.hypot(y1 - y0, self.top(y1) - self.top(y0)); fl = (sd < 0) == (sg > 0); T = dict(tint=H['barge_tint'])
                U = Ue + sg * 1.4; f = lambda u, y, dz: self.P(u, sd * y, self.top(y) + dz)
                q = [f(U, y1, -10.5), f(U, y0, -10.5), f(U, y0, .8), f(U, y1, .8)]
                c.strip('boards', q if fl else q[::-1], [d + l, d, d, d + l] if fl else [d + l, d, d, d + l], [1, 1, 11, 11] if fl else [11, 11, 1, 1], u0=41 * (sd + 2) + 90 * sg, **T)
                if lod == 0:
                    q = [f(Ue - sg * .2, y1, -10.5), f(Ue - sg * .2, y0, -10.5), f(U, y0, -10.5), f(U, y1, -10.5)]; c.strip('boards', q if fl else q[::-1], [d, d + l, d + l, d], [0, 0, 1.4, 1.4], tint=tuple(.6 * t for t in H['barge_tint']))
                if lod < 2 and strip == 'tile':
                    n = max(1, int(round(l / PITCH))) if lod == 0 else 1
                    for i in range(n):
                        a, b = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n; ha, hb = (1.2, 2.9) if lod == 0 else (2.2, 2.2); w0, w1 = Ue + sg * 2.4, Ue - sg * 6.5; D = d + l * i / n; dl = l / n
                        q = [f(w0, b, hb), f(w0, a, ha), f(w1, a, .4), f(w1, b, .4)]; m = [f(w0, b, -2.4), f(w0, a, -2.4), f(w0, a, ha), f(w0, b, hb)]
                        c.strip('ridge', q if fl else q[::-1], [D + dl, D, D, D + dl], [0, 0, 9, 9] if fl else [9, 9, 0, 0], u0=i * 29, tint=col); c.strip('ridge', m if fl else m[::-1], [D + dl, D, D, D + dl], [0, 0, 4, 4] if fl else [4, 4, 0, 0], u0=i * 29, tint=tuple(.85 * t for t in col))
                        if lod == 0 and c.eco < 2:
                            q = [f(w0, b, -1), f(w0, b, hb), f(w1, b, .4), f(w1, b, -1)]; c.strip('ridge', q if fl else q[::-1], [0, 3, 3, 0], [0, 0, 8, 8], tint=tuple(.6 * t for t in col))
                d += l

    def pipe(self, c, sd, u, y, z, path):
        """downpipe: path = [(offset of the wall from the top storey's plane, z)] going down"""
        pts = [(y, z), (y, z - 3)] + [(self.half - o + 5.4, zz) for o, zz in path]; pts[-1:] = [(pts[-1][0], 46.0), (pts[-1][0], 44.0), pts[-1]] if c.lod == 0 and pts[-2][1] > 60 and pts[-1][1] < 10 else pts[-1:]; n = 6 if c.lod == 0 else 4; R = 2.1; sec = []
        for i, p in enumerate(pts):
            R = 2.7 if p[1] < 45 else 2.1; a = np.array(pts[max(i - 1, 0)]); b = np.array(pts[min(i + 1, len(pts) - 1)]); t = b - a; t = t / (np.linalg.norm(t) + 1e-9); nn = np.array([-t[1], t[0]])
            sec.append([self.P(u + R * math.cos(q), sd * (p[0] + nn[0] * R * math.sin(q)), p[1] + nn[1] * R * math.sin(q)) for q in [2 * math.pi * k / n + .5 for k in range(n)]])
        d = 0; sm = 41 + sd
        for i in range(len(pts) - 1):
            l = math.dist(pts[i], pts[i + 1]); ctr = (sum(sec[i]) + sum(sec[i + 1])) / (2 * n)
            for k in range(n):
                Q = [sec[i][k], sec[i][(k + 1) % n], sec[i + 1][(k + 1) % n], sec[i + 1][k]]; us = [d, d, d + l, d + l]; vs = [k * 6 / n, (k + 1) * 6 / n, (k + 1) * 6 / n, k * 6 / n]
                if np.dot(np.cross(Q[1] - Q[0], Q[2] - Q[0]), sum(Q) / 4 - ctr) < 0: Q, us, vs = Q[::-1], us[::-1], vs[::-1]
                c.strip('zinc', Q, us, vs, sm=sm)
            if c.lod == 0 and l > 60 and i > 1 and abs(pts[i][0] - pts[i + 1][0]) < .01:      # clips
                y_, zc = pts[i][0], (pts[i][1] + pts[i + 1][1]) / 2; e = self.P(1, 0, 0) - self.P(0, 0, 0); g = (self.P(0, 1, 0) - self.P(0, 0, 0)) * sd; c.box(self.P(u, sd * (y_ - 5.6), zc) - e * 2.6, e * 5.2, g * 8.1, Z * 1.5, 'zinc', 'xXyYzZ')
            d += l

    def dormer(self, c, H, sd, u, strip, tint, w=46.0, y1=None):
        """a small gabled dormer; False when the roof is too low for it"""
        y1 = min(self.yb - 2, self.half * .74) if y1 is None else y1; z0 = self.top(y1); zw = z0 + 47; zt = zw + 19
        if zt > self.zr - 6 or y1 - self.y_at(zw) < 8: return False
        lod = c.lod; r = key_rng(H['seed'], 'dormer', sd, round(u)); yw, yt = self.y_at(zw), self.y_at(zt); a, b = u - w / 2, u + w / 2
        P = lambda uu, y, z: self.P(uu, sd * y, z); up = [1, 1, 1]; order = (lambda q: q) if sd < 0 else (lambda q: q[::-1])
        fr = Frame(P(a, y1, 0)[:2], P(b, y1, 0)[:2]) if sd < 0 else Frame(P(b, y1, 0)[:2], P(a, y1, 0)[:2])
        # front with its window, cheeks, gable, roof
        o = dict(s0=w / 2 - 14, s1=w / 2 + 14, z0=z0 + 7, z1=z0 + 43); pl = lambda pts: c.strip('timber2', [fr(*p) for p in pts], [p[1] for p in pts], [5 + (p[0] % 6) * .9 for p in pts], tint=H['timber_tint'])
        fb = lambda s0, s1, zz0, zz1: c.strip(H['timber'], [fr(s0, zz0), fr(s1, zz0), fr(s1, zz1), fr(s0, zz1)], [0, 0, zz1 - zz0, zz1 - zz0] if zz1 - zz0 > s1 - s0 else [0, s1 - s0, s1 - s0, 0], [10, 0.5, 0.5, 10] if zz1 - zz0 > s1 - s0 else [.5, .5, 10, 10], u0=u % 97, tint=H['timber_tint'])
        fb(0, o['s0'], z0 - 6, zw); fb(o['s1'], w, z0 - 6, zw); fb(o['s0'], o['s1'], z0 - 6, o['z0']); fb(o['s0'], o['s1'], o['z1'], zw)
        c.cell(['win0', 'win1', 'win2'][r.randint(3)], [fr(o['s0'], o['z0'], -2), fr(o['s1'], o['z0'], -2), fr(o['s1'], o['z1'], -2), fr(o['s0'], o['z1'], -2)])
        if lod == 0:
            t = dict(H); ring(c, fr, o['s0'], o['s1'], o['z0'], o['z1'], 2.2, -1.9, .9, H['wood'], tint=H['white'], u0=u)
            m = w / 2; c.strip(H['wood'], [fr(m - 1.4, o['z0'] + 2.2, .2), fr(m + 1.4, o['z0'] + 2.2, .2), fr(m + 1.4, o['z1'] - 2.2, .2), fr(m - 1.4, o['z1'] - 2.2, .2)], [0, 0, 40, 40], [3, 0, 0, 3], tint=H['white'])
            sill(c, fr, o['s0'], o['s1'], o['z0'], 1.0, H, False)
        c.strip('slate', [fr(-.5, zw), fr(w + .5, zw), fr(w / 2, zt - 1)], [0, w, w / 2], [0, 0, 18], u0=u, tint=(1, 1, 1))
        for x, s in ((a, 0), (b, 1)):
            q = [P(x, y1, z0 - 3), P(x, y1, zw), P(x, yw - 2, zw)]; n = np.cross(q[1] - q[0], q[2] - q[0]); dr = self.P(1, 0, 0) - self.P(0, 0, 0)
            us, vs = [0, 0, y1 - yw], [0, 50, 50]
            if (np.dot(n, dr) > 0) != (s == 1): q, us, vs = q[::-1], us[::-1], vs[::-1]
            c.strip('slate', q, us, vs, u0=u + 50 * s)
        ovf, ovs = 5.0, 5.0; k = (zt - zw) / (w / 2); ze = zw - k * ovs + 2.2; ye_ = self.y_at(ze); zr = zt + 2.2; yr = self.y_at(zr); H_ = strip_h(strip)
        for s in (-1, 1):
            x = u + s * (w / 2 + ovs); L = math.hypot(w / 2 + ovs, zr - ze)
            q = [P(x, y1 + ovf, ze), P(u, y1 + ovf, zr), P(u, yr - 1, zr), P(x, ye_ - 1, ze)]; us = [0, 0, y1 + ovf - yr, y1 + ovf - ye_]; vs = [0, L, L, 0]
            if np.cross(q[1] - q[0], q[2] - q[0])[2] < 0: q, us, vs = q[::-1], us[::-1], vs[::-1]
            c.strip(strip, q, us, vs, u0=u + 60 * s, layer='extra', tint=tint)
            if lod < 2:                                       # front edge and underside
                e = [P(x, y1 + ovf, ze - 3), P(u, y1 + ovf, zr - 3), P(u, y1 + ovf, zr), P(x, y1 + ovf, ze)]; g = np.cross(e[1] - e[0], e[2] - e[0]); out = self.P(0, sd, 0) - self.P(0, 0, 0)
                c.strip('boards', e if np.dot(g, out) > 0 else e[::-1], [0, L, L, 0], [1, 1, 5, 5] if np.dot(g, out) > 0 else [5, 5, 1, 1], tint=H['barge_tint'])
                e = [P(x, y1 + ovf, ze - 3), P(u, y1 + ovf, zr - 3), P(u, y1 - .2, zr - 3), P(x, y1 - .2, ze - 3)]
                c.strip('boards', e if np.cross(e[1] - e[0], e[2] - e[0])[2] < 0 else e[::-1], [0, L, L, 0], [0, 0, 5, 5], tint=(.5, .45, .4))
                e = [P(x, y1 + ovf, ze - 3), P(x, ye_ - 1, ze - 3), P(x, ye_ - 1, ze), P(x, y1 + ovf, ze)]; g = np.cross(e[1] - e[0], e[2] - e[0]); dr = (self.P(1, 0, 0) - self.P(0, 0, 0)) * s
                c.strip('zinc', e if np.dot(g, dr) > 0 else e[::-1], [0, 40, 40, 0], [0, 0, 3, 3])
        self.caps(c, P(u, y1 + ovf + 1, zr), P(u, yr, zr), self.P(1, 0, 0) - self.P(0, 0, 0), 4 if lod == 0 else (1 if lod == 1 else 0), tint if strip == 'tile' else (.42, .4, .4))
        c.parts.append(dict(kind='dormer', at=[float(q) for q in P(u, y1, z0 + 25)]))
        return True

    def chimney(self, c, u, y, sx=24.0, sy=20.0, hgt=38.0, kind='lid'):
        """brick: plain with a slab; lid: a stone lid on piers; slate: clad in slate; pots: a wide stack with two pots; render: plastered"""
        lod = c.lod; zt = self.zr + hgt; z0 = self.top(abs(y) + sy / 2) - 8; ex, ey = self.P(1, 0, 0) - self.P(0, 0, 0), self.P(0, 1, 0) - self.P(0, 0, 0); o = self.P(u - sx / 2, y - sy / 2, 0)
        def bx(g, za, zb, st, F, v0=0.0): c.box(o - ex * g - ey * g + Z * za, ex * (sx + 2 * g), ey * (sy + 2 * g), Z * (zb - za), st, F, v0=v0, u0=u % 200 + (262 if st == 'brick_c' else 0))
        P4 = [o, o + ex * sx, o + ex * sx + ey * sy, o + ey * sy]; st = {'slate': 'slate', 'render': 'stone'}.get(kind, 'brick_c'); H = strip_h(st)      # courses stay level, so the shaft is drawn by hand
        for k in range(4):
            a, b = P4[k], P4[(k + 1) % 4]; l = np.linalg.norm(b - a); zz = zt; hh = 16.0 if st == 'brick_c' else H
            while zz > z0 + .1:                               # brick in lengths of five courses; only the top length is sooty
                zl = max(z0, zz - hh); u_ = (k * 50 + u % 40 + (262 if zz == zt else 0)) if st == 'brick_c' else k * 60 + u % 90; c.strip(st, [a + Z * zl, b + Z * zl, b + Z * zz, a + Z * zz], [0, l, l, 0], [hh - (zz - zl)] * 2 + [hh] * 2, u0=u_); zz = zl
        if kind == 'lid':
            bx(2.2, zt - 9, zt - 4, 'brick_c', 'xXyYzZ', v0=13); bx(3.0, zt, zt + 3.2, 'slate', 'xXyYzZ')
            if lod < 2:
                for i in (0, 1):
                    for k in (0, 1): c.box(o + ex * (1 + i * (sx - 7)) + ey * (1 + k * (sy - 7)) + Z * (zt + 3.2), ex * 5, ey * 5, Z * 6, 'brick_c', 'xXyY', v0=12)
                bx(1.5, zt + 9.2, zt + 11.8, 'slate', 'xXyYzZ')
        elif kind == 'pots':
            bx(1.6, zt - 5, zt, 'brick_c', 'xXyYzZ', v0=13)
            if lod < 2:
                for i in (-1, 1): q = self.P(u + i * 8 - 3, y - 3, zt); c.box(q, ex * 6, ey * 6, Z * 10, 'ridge', 'xXyYZ')
        else: bx(1.8, zt, zt + 3.0, 'zinc' if kind == 'slate' else 'slate', 'xXyYzZ')
        if lod == 0:                                           # lead flashing
            zf = self.top(abs(y) + sy / 2); bx(1.0, zf - 6, zf + 7, 'zinc', 'xXyYZ')

    def aerial(self, c, u, y):
        if c.lod == 2: return
        z0 = self.zr - 4; o = self.P(u, y, z0); ex, ey = self.P(1, 0, 0) - self.P(0, 0, 0), self.P(0, 1, 0) - self.P(0, 0, 0); K = dict(tint=(.5, .5, .5)); f = 'xXyY'
        c.box(o - ex * .5 - ey * .5, ex, ey, Z * 66, 'zinc', 'xXyY', **K); b = o + Z * 58
        c.box(b - ex * 22 - ey * .4 - Z * .4, ex * 44, ey * .8, Z * .8, 'zinc', f, **K)
        for i in range(7):
            l = 9 + i * 1.2; c.box(b + ex * (-20 + 6.4 * i) - ey * l - Z * .1, ey * 2 * l, ex * .7, Z * .7, 'zinc', f, **K)
        b = o + Z * 42; c.box(b - ey * 15 - ex * .4, ey * 30, ex * .8, Z * .8, 'zinc', f, **K)
        for i in range(3): c.box(b + ey * (-12 + 12 * i) - ex * 13, ex * 26, ey * .7, Z * .7, 'zinc', f, **K)
