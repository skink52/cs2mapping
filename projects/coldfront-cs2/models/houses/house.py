"""house(): one town house of any rectangular footprint as polygons. Two layers: 'body' is a closed low-poly shell for the world mesh (it blocks vis),
'trim' is everything that stands proud of it (timber, frames, gutters, tiles), built at LOD 0, 1 and 2; 'glass' is the few see-through panes.

Local frame: origin at the footprint's centre on the ground, x along size[0], y along size[1], z up. Walls are numbered 0 = -y, 1 = +x, 2 = +y, 3 = -x.
Every random choice is keyed by (seed, what it is for), so the LODs and the body always agree. AI-generated (Claude) for skink52.
"""
import math, zlib
import numpy as np
from mesh import Mesh
from atlas import suv, cuv, strip_h, STRIPS, atlas_of, PAINTED

Z = np.array([0, 0, 1.0])
PLINTH = 14.0
SPROCKET = 26.0      # the eave runs flatter over this width
SLAB = 6.0


def key_rng(seed, *k):
    return np.random.RandomState(zlib.crc32(repr((seed,) + k).encode()) & 0x7fffffff)


class Frame:
    """a wall plane: s to the right as seen from outside, z up, d outwards"""
    def __init__(self, a, b):
        self.a = np.array([a[0], a[1], 0.0]); v = np.array([b[0] - a[0], b[1] - a[1], 0.0]); self.W = float(np.linalg.norm(v)); self.s = v / self.W
        self.n = np.array([self.s[1], -self.s[0], 0.0])

    def __call__(self, s, z, d=0.0): return self.a + self.s * s + self.n * d + Z * z


class Ctx:
    def __init__(self, lod, eco=0):
        """eco 0..4: how much small relief to leave off high up, so that a large house keeps the triangle limit"""
        self.eco = eco; self.hi = [1e9, 300, 250, 170, 120, 120, 120, 120][eco]; self.m = Mesh(); self.lod = lod; self.tint = (1, 1, 1); self.paint = (1, 1, 1); self.parts = []

    def own(self, name): return self.paint if name in PAINTED else (1, 1, 1)     # the trim model has one colour input: the paint

    def quad(self, pts, uvs, mat, layer='trim', tint=(1, 1, 1), sm=0, tag=''):
        self.m.add(pts, uvs, mat, layer, tint, sm, tag)

    def strip(self, name, pts, us, vs, u0=0.0, layer='trim', tint=(1, 1, 1), sm=0, tag='', vscale=1.0):
        if layer == 'trim': tint = self.own(name)
        self.m.add(pts, [suv(name, u, v, u0, vscale) for u, v in zip(us, vs)], atlas_of(name), layer, tint, sm, tag)

    def cell(self, name, pts, layer='trim', tint=(1, 1, 1), fr=(0, 0, 1, 1), tag=''):
        """pts: lower left, lower right, upper right, upper left"""
        if layer == 'trim': tint = self.own(name)
        a, b, c, d = fr
        self.m.add(pts, [cuv(name, a, b), cuv(name, c, b), cuv(name, c, d), cuv(name, a, d)], atlas_of(name), layer, tint, 0, tag)

    def box(self, o, ax, ay, az, strip, faces='xXyYzZ', u0=0.0, tint=(1, 1, 1), layer='trim', tag='', v0=0.0):
        """box from corner o along three edge vectors; U runs along the longest edge of each face"""
        o, ax, ay, az = (np.asarray(q, float) for q in (o, ax, ay, az))
        if np.dot(np.cross(ax, ay), az) < 0: o = o + ax; ax = -ax; faces = faces.translate(str.maketrans('xX', 'Xx'))
        F = {'x': (o, az, ay), 'X': (o + ax, ay, az), 'y': (o, ax, az), 'Y': (o + ay, az, ax), 'z': (o, ay, ax), 'Z': (o + az, ax, ay)}
        for f in faces:
            p, e, g = F[f]; le, lg = np.linalg.norm(e), np.linalg.norm(g); P = [p, p + e, p + e + g, p + g]
            H = strip_h(strip); short = min(le, lg); vs = min(1.0, H / max(short, 1e-6)); c = max(0.0, min(v0, H - short * vs))
            if le >= lg: self.strip(strip, P, [0, le, le, 0], [c, c, c + lg * vs, c + lg * vs], u0, layer, tint, tag=tag)
            else: self.strip(strip, P, [0, 0, lg, lg], [c + le * vs, c, c, c + le * vs], u0, layer, tint, tag=tag)


# ---------------------------------------------------------------- walls

def wall_band(c, fr, s0, s1, z0, z1, ops, strip, u0, tint, vbase=False):
    """one storey of wall with holes, as n-gons whose corners meet"""
    H = strip_h(strip); vbase = max(24.0 if strip in ('rough', 'brick') else 4.0, H - (z1 - z0)) if vbase else 0.0; vs = min(1.0, H / max(z1 - z0 + vbase, 1e-6))          # vbase: keep clear of the strip's damp foot, also where the storey is as tall as the strip
    put = lambda P: c.strip(strip, [fr(s, z) for s, z in P], [s for s, z in P], [z - z0 + vbase for s, z in P], u0, 'body', tint, tag='wall', vscale=vs)
    ops = sorted(ops, key=lambda o: o['s0']); left = [(s0, z0), (s0, z1)]; x = s0
    for o in ops:
        a, b, lo, hi = o['s0'], o['s1'], o['z0'], o['z1']; bottom = lo <= z0 + 1e-6
        right = [(a, z0), (a, hi), (a, z1)] if bottom else [(a, z0), (a, lo), (a, hi), (a, z1)]
        put([left[0]] + right + [left[-1]] + left[1:-1][::-1])
        if not bottom: put([(a, z0), (b, z0), (b, lo), (a, lo)])
        put([(a, hi), (b, hi), (b, z1), (a, z1)])
        left = [(b, z0), (b, hi), (b, z1)] if bottom else [(b, z0), (b, lo), (b, hi), (b, z1)]
    put([left[0], (s1, z0), (s1, z1), left[-1]] + left[1:-1][::-1])


def reveal(c, fr, o, depth, strip, tint, u0=0.0, sides='lrtb'):
    a, b, lo, hi = o['s0'], o['s1'], o['z0'], o['z1']; h = hi - lo; w = b - a; k = dict(u0=u0, layer='body', tint=tint, tag='reveal'); D = min(depth, strip_h(strip) - 1.2)
    # dressed stone and paint run along the reveal, render keeps its own upright
    al = strip in ('stone', 'paint_g', 'white', 'white2'); v0 = .6 if al else 40.0; z1 = 40 + min(h, 90); S = lambda e: ([0, 0, h, h], [v0 + (0 if q else D) for q in e]) if al else ([depth if q == 0 else 0 for q in e], [40, 40, z1, z1])
    if 'l' in sides: us, vs = S((1, 0, 0, 1)); c.strip(strip, [fr(a, lo), fr(a, lo, -depth), fr(a, hi, -depth), fr(a, hi)], us, vs, **k)
    if 'r' in sides: us, vs = S((0, 1, 1, 0)); c.strip(strip, [fr(b, lo, -depth), fr(b, lo), fr(b, hi), fr(b, hi, -depth)], us, vs, **k)
    q = v0 if al else 60.0
    if 't' in sides: c.strip(strip, [fr(a, hi, -depth), fr(b, hi, -depth), fr(b, hi), fr(a, hi)], [0, w, w, 0], [q, q, q + D, q + D], **k)
    if 'b' in sides: c.strip(strip, [fr(a, lo), fr(b, lo), fr(b, lo, -depth), fr(a, lo, -depth)], [0, w, w, 0], [q, q, q + D, q + D], **k)


def ring(c, fr, a, b, lo, hi, t, d0, d1, strip='white', tint=(1, 1, 1), outer=False, inner=True, bottom=True, u0=0.0):
    """flat frame t wide with its face at depth d1, down to d0 at its inner (and outer) edge"""
    H = strip_h(strip); vs = min(1.0, H / t)
    for k, (p, q, P, Q) in enumerate([((a, lo), (b, lo), (b - t, lo + t), (a + t, lo + t)), ((b, lo), (b, hi), (b - t, hi - t), (b - t, lo + t)),
                                      ((b, hi), (a, hi), (a + t, hi - t), (b - t, hi - t)), ((a, hi), (a, lo), (a + t, lo + t), (a + t, hi - t))]):
        if not bottom:
            if k == 0: continue
            if k == 1: p = (b, lo); Q = (b - t, lo)
            if k == 3: q = (a, lo); P = (a + t, lo)
        L = math.hypot(q[0] - p[0], q[1] - p[1]); pr = lambda X: ((X[0] - p[0]) * (q[0] - p[0]) + (X[1] - p[1]) * (q[1] - p[1])) / L
        c.strip(strip, [fr(*p, d1), fr(*q, d1), fr(*P, d1), fr(*Q, d1)], [0, L, pr(P), pr(Q)], [0, 0, t * vs, t * vs], u0, tint=tint)
        if inner: c.strip(strip, [fr(*Q, d1), fr(*P, d1), fr(*P, d0), fr(*Q, d0)], [pr(Q), pr(P), pr(P), pr(Q)], [2, 2, 2 + min(d1 - d0, 3), 2 + min(d1 - d0, 3)], u0, tint=tint)
        if outer: c.strip(strip, [fr(*q, d1), fr(*p, d1), fr(*p, outer if outer is not True else 0), fr(*q, outer if outer is not True else 0)], [L, 0, 0, L], [2, 2, 3.5, 3.5], u0, tint=tint)


def surround(c, fr, a, b, lo, hi, t, d, strip, u0=0.0):
    """stone round an opening: two jambs and a lintel in one piece lying on them, a thin joint between; the stone goes on into the reveal"""
    H = strip_h(strip); vs = min(1.0, H / t); m = lo + (hi - lo) * (.42 + .16 * ((a * 7.3) % 1)); n = lo + (hi - lo) * (.42 + .16 * ((b * 3.7) % 1)); T = [(a - t - 2, hi, b + t + 2, hi + t + 1.5, 0)]
    T += [(a - t, lo, a, m - .3, 1), (a - t, m, a, hi - .35, 1), (b, lo, b + t, n - .3, 1), (b, n, b + t, hi - .35, 1)] if c.lod == 0 and strip == 'stone' else [(a - t, lo, a, hi - .35, 1), (b, lo, b + t, hi - .35, 1)]
    for i, (x0, z0, x1, z1, up) in enumerate(T):
        w, h = x1 - x0, z1 - z0; o = (2.0 + 80 * int((u0 + i * 2.6) % 4)) if strip == 'stone' else u0 + 90 * i; q = [fr(x0, z0, d), fr(x1, z0, d), fr(x1, z1, d), fr(x0, z1, d)]; o = u0 + 90 * i
        if up: c.strip(strip, q, [0, 0, h, h], [w * vs, 0, 0, w * vs], o)
        else: c.strip(strip, q, [0, w, w, 0], [0, 0, h * vs, h * vs], o)
        if c.lod == 0:
            for e, s in ((x0, 0), (x1, 1)):
                p = [fr(e, z0, 0.0), fr(e, z0, d), fr(e, z1, d), fr(e, z1, 0.0)]; c.strip(strip, p if s == 0 else p[::-1], [0, 0, h, h] if s == 0 else [h, h, 0, 0], [0, 1.5, 1.5, 0] if s == 0 else [0, 1.5, 1.5, 0], o)
            p = [fr(x0, z1, d), fr(x1, z1, d), fr(x1, z1, 0.0), fr(x0, z1, 0.0)]
            if not up: c.strip(strip, p, [0, w, w, 0], [6, 6, 7.5, 7.5], o); c.strip(strip, [fr(x0, z0, 0.0), fr(x1, z0, 0.0), fr(x1, z0, d), fr(x0, z0, d)], [0, w, w, 0], [0, 0, 1.5, 1.5], o)


def member(c, fr, pts, w, d, strip='timber', u0=0.0, tint=(1, 1, 1), ends=(False, False), side=(True, True), v0=None, base=-0.3):
    """a timber: centre line pts in (s, z), w wide, its face d proud. Sides are chamfers; ends are open where they butt or run under another timber"""
    pts = np.asarray(pts, float); t = np.diff(pts, axis=0); L = np.linalg.norm(t, axis=1); t = t / L[:, None]
    tt = np.vstack([t[:1], (t[:-1] + t[1:]) if len(t) > 1 else np.zeros((0, 2)), t[-1:]]); tt = tt / np.linalg.norm(tt, axis=1, keepdims=True)
    nn = np.stack([tt[:, 1], -tt[:, 0]], 1); acc = np.concatenate([[0], np.cumsum(L)])          # nn points to the right of the run
    lod = c.lod
    if lod == 0 and c.eco and (d < 1 or (c.eco > 2 and pts[:, 1].min() > c.hi + 60) or (c.eco > 3 and d < 2)): side = (False, False)
    ch = 0.7 if lod == 0 else 0.0; H = strip_h(strip); vs = min(1.0, H / w); v0 = (H - w * vs) / 2 if v0 is None else v0
    hr = w / 2 - (ch if side[0] else 0); hl = w / 2 - (ch if side[1] else 0); hw = w / 2
    P = lambda k, off, dd: fr(pts[k, 0] + nn[k, 0] * off, pts[k, 1] + nn[k, 1] * off, dd)
    for k in range(len(L)):
        us = [acc[k], acc[k], acc[k + 1], acc[k + 1]]
        c.strip(strip, [P(k, -hl, d), P(k, hr, d), P(k + 1, hr, d), P(k + 1, -hl, d)], us, [v0 + (hw - hl) * vs, v0 + (hw + hr) * vs, v0 + (hw + hr) * vs, v0 + (hw - hl) * vs], u0, tint=tint)
        if lod == 0:
            if side[0]: c.strip(strip, [P(k, hr, d), P(k, hw, base), P(k + 1, hw, base), P(k + 1, hr, d)], us, [v0 + w * vs - .8, v0 + w * vs, v0 + w * vs, v0 + w * vs - .8], u0, tint=tint)
            if side[1]: c.strip(strip, [P(k, -hw, base), P(k, -hl, d), P(k + 1, -hl, d), P(k + 1, -hw, base)], us, [v0, v0 + .8, v0 + .8, v0], u0, tint=tint)
    for e, k in ((0, 0), (1, len(pts) - 1)):
        if ends[e] and lod == 0:
            q = [P(k, hw, base), P(k, hw, d), P(k, -hw, d), P(k, -hw, base)]
            c.strip(strip, q[::-1] if e == 1 else q, [0, 2, 2, 0], [v0, v0, v0 + w * vs, v0 + w * vs], u0, tint=tint)


def peg(c, fr, s, z, d, r=1.0, tint=(1, 1, 1)):
    if c.lod or z > c.hi or (c.eco > 3): return
    c.cell('peg', [fr(s - r, z - r, d), fr(s + r, z - r, d), fr(s + r, z + r, d), fr(s - r, z + r, d)], tint=tint)


# ---------------------------------------------------------------- timber frame

def timber_band(c, fr, W, z0, z1, ops, H, base_sill=True, top=True, gable=None, corner=(True, True)):
    """sill, posts, rails, struts and the figures under the windows. gable: function z -> (s_left, s_right) of the roof line, or None"""
    r = key_rng(H['seed'], 'frame', H['wall'], H['storey']); st = H['timber']; tt = H['timber_tint']; h = z1 - z0
    A, B, C_, D = 2.7, 2.1, 1.5, 0.9            # how far each kind stands out: posts and plates, rails, struts, inner figures
    lim = (lambda z: (0.0, W)) if gable is None else gable
    zs = z0 + (10 if base_sill else 0); zt = z1 - (9 if top else 0); u = lambda: float(r.uniform(0, 400))
    sill = H['sill']; head = H['head']; kw = dict(strip=st, tint=tt)
    ext = lambda e: A if corner[e] and gable is None else 0.0
    if base_sill:
        a, b = lim(z0 + 5); n = 1 if c.lod else 2; x = np.linspace(a - ext(0), b + ext(1), n + 1)
        member(c, fr, [(q, z0 + 5) for q in x], 10, A, u0=u(), **dict(kw, strip='carved' if st == 'timber' and H.get('carve') and gable is None else st))
    if top and h > 40:
        a, b = lim(z1 - 1); a2, b2 = lim(z1 - 8); a = max(a, a2); b = min(b, b2); n = 1 if c.lod else 2; x = np.linspace(a - ext(0), b + ext(1), n + 1)
        member(c, fr, [(q, z1 - 4.5) for q in x], 9, A, u0=u(), **kw)
    a, b = lim(zs)
    # posts: corners, both sides of every opening, then fill the gaps
    P = []
    if gable is None: P += [(5.5, 'c'), (W - 5.5, 'c')] if all(o['s0'] > 14 and o['s1'] < W - 14 for o in ops) else [(4.5, 'c'), (W - 4.5, 'c')]
    for o in ops: P += [(o['s0'] - 4.5, 'o'), (o['s1'] + 4.5, 'o')]
    P.sort(); Q = []
    for p in P:
        if Q and p[0] - Q[-1][0] < 8.5:
            if p[1] == 'c' or Q[-1][1] == 'c': Q[-1] = (p[0] if p[1] == 'c' else Q[-1][0], 'c')
            else: Q[-1] = ((p[0] + Q[-1][0]) / 2, 'm')
            continue
        Q.append(p)
    if gable is not None and not Q: Q = [(W / 2, 'm')]
    F = list(Q)
    for p, q in zip(Q[:-1], Q[1:]):
        gap = q[0] - p[0]
        if any(o['s0'] > p[0] and o['s1'] < q[0] for o in ops): continue
        n = int(round(gap / 62.0))
        for k in range(1, n):
            s = p[0] + gap * k / n + float(r.uniform(-1.5, 1.5)); F.append((s, 'i'))
    if gable is not None:
        s = F[0][0] if F else W / 2; a, b = lim(zs)
        q = min(p[0] for p in F) - 44
        while q > a + 14: F.append((q, 'g')); q -= 44
        q = max(p[0] for p in F) + 44
        while q < b - 14: F.append((q, 'g')); q += 44
    F.sort(); posts = [p[0] for p in F]
    def ztop(s):
        if gable is None: return zt
        lo, hi = zs, z1 + 200
        for _ in range(24):
            m = (lo + hi) / 2; a, b = lim(m)
            if a <= s - 4.5 and s + 4.5 <= b: lo = m
            else: hi = m
        return min(zt, lo)
    pw = {}
    for s, kind in F:
        w = {'c': 11.0 if posts[0] > 5 else 9.0, 'o': 8.6}.get(kind, 7.6) + (float(r.uniform(-.4, .4)) if kind != 'c' else 0); pw[s] = w; e = ztop(s)
        if e - zs < 12: continue
        if kind == 'c':
            lft = s < W / 2; ex = A
            member(c, fr, [(s - (ex if lft else -ex) / 2, zs), (s - (ex if lft else -ex) / 2, e)], w + ex, A, u0=u(), side=(not lft, not lft) if lft else (False, True), **kw)
        else:
            member(c, fr, [(s, zs), (s + float(r.uniform(-.5, .5)), e)], w, A, u0=u(), **kw)
        if kind != 'g':
            for z in (zs + 2.2, zs + 5.0, e - 2.2, e - 5.0):
                if z0 + 1 < z < z1 - 1: peg(c, fr, s + float(r.uniform(-.5, .5)), z, A + .25, tint=tt)
    H['posts'] = posts
    # rails and fields
    fig = H['figure']
    for i, (p, q) in enumerate(zip(posts[:-1], posts[1:])):
        a, b = p + pw[p] / 2, q - pw[q] / 2; o = [o for o in ops if o['s0'] > p and o['s1'] < q]; w = b - a
        if w < 5: continue
        zl, zh = z0 + sill, z0 + head
        cap = min(ztop(p + 1), ztop(q - 1)) if gable is not None else zt
        if o: zl, zh = o[0]['z0'], o[0]['z1']
        rail = lambda z, wd: member(c, fr, [(a - .4, z), (b + .4, z + float(r.uniform(-.6, .6)))], wd, B, u0=u(), **kw) if z + wd / 2 < cap - 4 else None
        if o:
            rail(zl - 4.0, 8.0)
            if zh + 8 < zt: rail(zh + 3.6, 7.2)
        else:
            if zl - zs > 14: rail(zl - 4.0, 7.4)
            if zh + 14 < cap: rail(zh + 3.6, 7.0)
        for s in (p, q):
            if not c.lod: peg(c, fr, s + (3 if s == p else -3), zl - 4, A + .25, tint=tt)
        # the field under the rail
        lo, hi = zs, zl - 8
        if hi - lo > 16 and w > 20 and hi < cap:
            f = (fig if r.rand() < H['fig_share'] else 'none') if o else 'none'
            if f in ('x', 'cx'):
                bow = 0 if f == 'x' else (hi - lo) * .17
                for e, dd in ((1, C_), (-1, D)):
                    x0, x1 = (a - 1, b + 1) if e > 0 else (b + 1, a - 1); mid = ((x0 + x1) / 2, (lo + hi) / 2 + bow * 1)
                    pts = [(x0, lo - 1), mid, (x1, hi + 1)] if bow and c.lod < 2 else [(x0, lo - 1), (x1, hi + 1)]
                    member(c, fr, pts, 5.6, dd, u0=u(), **kw)
                peg(c, fr, (a + b) / 2, (lo + hi) / 2 + bow, C_ + .3, tint=tt)
            elif f == 'raute':
                cx, cz, hx, hz = (a + b) / 2, (lo + hi) / 2, w / 2 + 1, (hi - lo) / 2 + 1
                for k, (p0, p1) in enumerate((((cx - hx, cz), (cx, cz + hz)), ((cx + hx, cz), (cx, cz - hz)), ((cx, cz + hz), (cx + hx, cz)), ((cx, cz - hz), (cx - hx, cz)))):
                    member(c, fr, [p0, p1], 5.0, C_ if k < 2 else D, u0=u(), **kw)
            elif f == 'studs': member(c, fr, [((a + b) / 2, lo - 1), ((a + b) / 2, hi + 1)], 7, C_, u0=u(), **kw)
    # struts: long feet and short heads against the corner posts and the middle posts of blind walls ("Mann")
    def strut(s, dirn, reach, dd=C_):
        if dirn < 0 and dd == C_: dd -= .62                      # two struts may meet under one post
        x0 = s + dirn * reach; top_z = zs + (zt - zs) * .72; e = min(top_z, ztop(s) - 6)
        if e - zs < 30: return
        a, b = lim(zs)
        if gable is not None and not a + 6 < x0 < b - 6: return
        n = 1 if c.lod == 2 else 2; bow = 3.0
        pts = [(x0 + (s - x0) * t + dirn * bow * math.sin(math.pi * t) * -1, zs - 2 + (e - zs + 2) * t) for t in np.linspace(0, 1, n + 1)]
        member(c, fr, pts, 7.0, dd, u0=u(), **kw)
        if zt - e > 20 and gable is None and reach > 24:                      # head brace
            q = 15.0; member(c, fr, [(s + dirn * 3, zt - q - 4), (s + dirn * (q + 4), zt + 1)], 7.0, dd, u0=u(), **kw)
    if gable is None:                                          # one or two struts in every blind bay
        for i, (p, q) in enumerate(zip(posts[:-1], posts[1:])):
            w = q - p
            if w < 26 or any(o['s0'] > p and o['s1'] < q for o in ops): continue
            if i == 0: strut(p, 1, min(w - 5, 44))
            elif i == len(posts) - 2: strut(q, -1, min(w - 5, 44))
            elif w > 60: strut(p, 1, w / 2 - 3); strut(q, -1, w / 2 - 3, C_ - .62)
            else: strut(*((p, 1) if (p + q) / 2 < W / 2 else (q, -1)), min(w - 5, 40))
    else:
        m = min(posts, key=lambda s: abs(s - W / 2))
        for p, q in zip(posts[:-1], posts[1:]):
            if q - p > 26 and not any(o['s0'] > p and o['s1'] < q for o in ops):
                if q <= m + 1: strut(q, -1, min(q - p - 5, 36))
                elif p >= m - 1: strut(p, 1, min(q - p - 5, 36))


# ---------------------------------------------------------------- windows, doors, shop

def window(c, fr, o, H, masonry):
    a, b, lo, hi = o['s0'], o['s1'], o['z0'], o['z1']; r = key_rng(H['seed'], 'win', H['wall'], H['storey'], round(a)); dep = 7.0 if masonry else 4.0
    kind = o.get('cell') or ['win0', 'win1', 'win2', 'win3'][r.randint(4)]; hit = r.rand()
    if hit < H['damage'] * .8: kind = 'winbroken' if hit < H['damage'] * .5 else 'winboard'
    flip = r.rand() < .5
    if kind == 'shut': dep = 1.6 if masonry else 1.2
    reveal(c, fr, o, dep, *H['rev'](masonry), float(r.uniform(0, 300)))
    f = (1, 0, 0, 1) if flip else (0, 0, 1, 1)
    if kind == 'shut':                                          # closed shutters in the opening, one leaf mirrored
        m = (a + b) / 2; d = -1.6 if masonry else -1.2; dep = -d
        for x0, x1, g in ((a, m, (0, 0, 1, 1)), (m, b, (1, 0, 0, 1))): c.cell('shutter', [fr(x0, lo, d), fr(x1, lo, d), fr(x1, hi, d), fr(x0, hi, d)], 'body', tint=H['paint'], fr=g, tag='pane')
    else: c.cell(kind, [fr(a, lo, -dep), fr(b, lo, -dep), fr(b, hi, -dep), fr(a, hi, -dep)], 'body', tint=H['white'], fr=f, tag='pane')
    if c.lod < 2: sill(c, fr, a, b, lo, dep, H, masonry)
    wt = H['white']
    if c.lod == 0 and kind not in ('winboard', 'shut'):
        k = 2.5; g = -dep + 1.9
        ring(c, fr, a, b, lo, hi, k, -dep + .1, g, H['wood'], tint=wt, u0=float(r.uniform(0, 300)))
        m = (a + b) / 2
        c.strip(H['wood'], [fr(m - 1.5, lo + k, g + .5), fr(m + 1.5, lo + k, g + .5), fr(m + 1.5, hi - k, g + .5), fr(m - 1.5, hi - k, g + .5)], [0, 0, hi - lo, hi - lo], [3.2, .2, .2, 3.2], tint=wt)
        for e in (-1, 1):
            q = [fr(m + e * 1.5, lo + k, g + .5), fr(m + e * 1.5, lo + k, -dep), fr(m + e * 1.5, hi - k, -dep), fr(m + e * 1.5, hi - k, g + .5)]
            c.strip(H['wood'], q if e > 0 else q[::-1], [0, 0, hi - lo, hi - lo] if e > 0 else [hi - lo, hi - lo, 0, 0], [3, 5, 5, 3] if e > 0 else [3, 5, 5, 3], tint=wt)
    if masonry:
        surround(c, fr, a, b, lo, hi, 5.0, 1.3, H['surround_strip'], float(r.uniform(0, 300)))
    if o.get('shutters'):
        sw = (b - a) / 2 + 1; y = 1.6 if masonry else 3.2
        for e in (-1, 1):
            x0 = a - (5 if masonry else 1) - sw if e < 0 else b + (5 if masonry else 1); x1 = x0 + sw
            if c.lod == 0:
                P = lambda s, z, d: fr(s, z, d)
                c.box(P(x0, lo - 1, y - 1.8), fr.s * sw, Z * (hi - lo + 2), fr.n * 1.7, 'paint_g', 'xXyY', tint=H['paint'])
            c.cell('shutter', [fr(x0, lo - 1, y), fr(x1, lo - 1, y), fr(x1, hi + 1, y), fr(x0, hi + 1, y)], tint=H['paint'], fr=(0, 0, 1, 1) if e < 0 else (1, 0, 0, 1))
    c.parts.append(dict(kind='window', wall=H['wall'], storey=H['storey'], s=[a, b], z=[lo, hi], cell=kind))


def open_window(c, fr, o, H, masonry, T):
    """a window of a room you can enter: a real hole through the wall, glass, a frame on both faces"""
    a, b, lo, hi = o['s0'], o['s1'], o['z0'], o['z1']; dep = 5.0 if masonry else 3.6; k, wt = 2.5, H['wood']; m = (a + b) / 2
    reveal(c, fr, o, T, *H['rev'](masonry), a * 3)
    if H.get('bare'):                                           # men shoot through it: no glass and no bars, only the frame
        if c.lod < 2: sill(c, fr, a, b, lo, dep, H, masonry)
        ring(c, fr, a, b, lo, hi, k, -dep + .1, -dep + 1.7, wt, inner=c.lod == 0); fi = Frame(fr(b, 0)[:2], fr(a, 0)[:2])
        if c.lod == 0: ring(c, fi, 0.0, b - a, lo, hi, k, dep + .3, dep + 1.7, wt, inner=True)
        if masonry and c.lod < 2: surround(c, fr, a, b, lo, hi, 5.0, 1.3, H['surround_strip'], a)
        c.parts.append(dict(kind='window', wall=H['wall'], storey=H['storey'], s=[a, b], z=[lo, hi], cell='open')); return
    c.cell('dark', [fr(a, lo, -dep), fr(b, lo, -dep), fr(b, hi, -dep), fr(a, hi, -dep)], 'glass', tag='pane')
    if c.lod < 2: sill(c, fr, a, b, lo, dep, H, masonry)
    bars = [lo + (hi - lo) * q for q in (.345, .655)]; fi = Frame(fr(b, 0)[:2], fr(a, 0)[:2]); w = b - a          # the same window from inside
    for f, x0, g0, g1 in ((fr, a, -dep + .1, -dep + 1.7), (fi, 0.0, dep + .3, dep + 1.7)):
        if f is fi and H.get('lod0', c.lod): continue
        far, n0 = c.lod, len(c.m.P); c.lod = H.get('lod0', far) if f is fi else far      # seen from inside at arm's length, however large the house
        x1 = x0 + w; xm = x0 + w / 2; ring(c, f, x0, x1, lo, hi, k, g0, g1, wt, inner=c.lod == 0)
        c.strip(wt, [f(xm - 1.5, lo + k, g1 + .3), f(xm + 1.5, lo + k, g1 + .3), f(xm + 1.5, hi - k, g1 + .3), f(xm - 1.5, hi - k, g1 + .3)], [0, 0, hi - lo, hi - lo], [3.2, .2, .2, 3.2])
        for z in bars: c.strip(wt, [f(x0 + k, z - .7, g1 - .4), f(x1 - k, z - .7, g1 - .4), f(x1 - k, z + .7, g1 - .4), f(x0 + k, z + .7, g1 - .4)], [0, w, w, 0], [1, 1, 2.4, 2.4])
        if c.lod != far: c.m.tag[n0:] = ['inside'] * (len(c.m.P) - n0); c.lod = far
    near, n0 = H.get('lod0', c.lod) == 0, len(c.m.P)
    if near:                                                    # the sides of the bars, so that they are solid from every angle
        for e in (-1, 1): q = [fr(m + e * 1.5, lo + k, -dep + 2.0), fr(m + e * 1.5, lo + k, -dep - 2.0), fr(m + e * 1.5, hi - k, -dep - 2.0), fr(m + e * 1.5, hi - k, -dep + 2.0)]; c.strip(wt, q if e > 0 else q[::-1], [0, 0, hi - lo, hi - lo] if e > 0 else [hi - lo, hi - lo, 0, 0], [.5, 4, 4, .5] if e > 0 else [.5, 4, 4, .5])
        for z in bars:
            for e in (-1, 1): q = [fr(a + k, z + e * .7, -dep - 1.3), fr(b - k, z + e * .7, -dep - 1.3), fr(b - k, z + e * .7, -dep + 1.3), fr(a + k, z + e * .7, -dep + 1.3)]; c.strip(wt, q if e < 0 else q[::-1], [0, w, w, 0], [1, 1, 3.4, 3.4])
    if near and c.lod: c.m.tag[n0:] = ['inside'] * (len(c.m.P) - n0)
    if masonry and c.lod < 2: surround(c, fr, a, b, lo, hi, 5.0, 1.3, H['surround_strip'], a)
    c.parts.append(dict(kind='window', wall=H['wall'], storey=H['storey'], s=[a, b], z=[lo, hi], cell='open'))


def open_door(c, fr, o, H, T, wood=False):
    a, b, lo, hi = o['s0'], o['s1'], o['z0'], o['z1']; base = lo if lo > 40 else 0.0; wood = wood and base > 0      # an upper door ends at its own floor, and the posts of a framed storey are its frame
    reveal(c, fr, o, T, *H['rev'](True), 20.0)
    if c.lod < 2:
        if not wood:
            surround(c, fr, a, b, base, hi, 6.0, 1.8, 'stone', a)
            c.box(fr(a - 9, hi + 6.2, -.2), fr.s * (b - a + 18), fr.n * 6, Z * 5, 'stone', 'xXYzZ' if c.lod == 0 else 'YZ')
        ring(c, Frame(fr(b, 0, -T)[:2], fr(a, 0, -T)[:2]), -5, b - a + 5, base, hi + 5, 5, -.2, 1.0, strip='paint_g', outer=-.3, inner=False, bottom=False)
    c.parts.append(dict(kind='door', wall=H['wall'], s=[a, b], z=[base, hi], steps=0, open=True, note='empty doorway: hang a leaf or leave it open'))


def sill(c, fr, a, b, z, dep, H, masonry):
    p = 3.4 if masonry else 3.6; e = 5.0 if masonry else .9; st = 'stone' if masonry else 'zinc'; t = 3.2 if masonry else 1.1; tn = (1, 1, 1)
    P = [(a - e, z - t), (b + e, z - t)]
    c.strip(st, [fr(a - e, z - t, p), fr(b + e, z - t, p), fr(b + e, z + .3, p), fr(a - e, z + .3, p)], [0, b - a, b - a, 0], [1, 1, 1 + t, 1 + t], tint=tn)
    c.strip(st, [fr(a - e, z + .3, p), fr(b + e, z + .3, p), fr(b, z + 1.2, -dep + .2), fr(a, z + 1.2, -dep + .2)], [0, b - a + 2 * e, b - a + e, e], [0, 0, 5, 5], tint=tn)
    if c.lod == 0 and z < c.hi + 90:
        c.strip(st, [fr(a - e, z - t, 0), fr(b + e, z - t, 0), fr(b + e, z - t, p), fr(a - e, z - t, p)], [0, b - a, b - a, 0], [0, 0, 3, 3], tint=(.6 * tn[0], .6 * tn[1], .6 * tn[2]))
        for s, k in ((a - e, 0), (b + e, 1)):
            q = [fr(s, z - t, 0), fr(s, z - t, p), fr(s, z + .3, p), fr(s, z + .8, 0)]; c.strip(st, q if k == 0 else q[::-1], [0, p, p, 0] if k == 0 else [0, p, p, 0], [0, 0, t, t] if k == 0 else [t, t, 0, 0], tint=tn)


def door(c, fr, o, H, steps=0):
    a, b, lo, hi = o['s0'], o['s1'], o['z0'], o['z1']; r = key_rng(H['seed'], 'door', H['wall'], round(a)); dep = 9.0
    reveal(c, fr, dict(o, z0=max(lo, .6)), dep, *H['rev'](True), 20.0, sides='lrtb')      # the sill too, a hair over the ground: where that falls away one looks under the leaf
    k = H.get('door_cell') or 'door%d' % r.randint(2); tr = 20.0 if hi - lo > 118 else 0.0
    c.cell(k, [fr(a, lo, -dep), fr(b, lo, -dep), fr(b, hi, -dep), fr(a, hi, -dep)], 'body', tint=H['paint'], tag='pane')
    if True:
        surround(c, fr, a, b, max(lo - 4, 0), hi, 6.0, 1.8, 'stone', a)
    if c.lod == 0:
        ring(c, fr, a, b, lo, hi, 4.0, -dep + .1, -dep + 2.0, strip='paint_g', tint=H['paint'], bottom=False)
    if c.lod < 2:                                             # sandstone hood
        c.box(fr(a - 9, hi + 6.2, -.2), fr.s * (b - a + 18), fr.n * 6, Z * 5, 'stone', 'xXYzZ' if c.lod == 0 else 'YZ')
    n = max(1, int(round(lo / 8.0))) if lo > 2 else 0
    for i in range(n):
        z1 = lo - lo / n * i; z0 = 0.0 if i == n - 1 else -0.0; run = 14.0
        d0 = -dep if i == 0 else 12 + run * (i - 1) ; d1 = 12 + run * i
        c.box(fr(a - 6 - 3 * i, 0, d0 if i else 0.0), fr.s * (b - a + 12 + 6 * i), fr.n * (d1 - (d0 if i else 0.0)), Z * z1, 'stone', 'xXYZ' if c.lod < 2 else 'YZ', u0=2 + 80 * ((i + int(a)) % 4), v0=0)
    H['c_hulls'].append(('steps', fr, a, b, lo, n))
    c.parts.append(dict(kind='door', wall=H['wall'], s=[a, b], z=[lo, hi], steps=n, open=False))


def goods(c, fr, a, b, lo, dep, r):
    """what stands in the window: a low pyramid of tins and cartons between two crates, a jar or two, a price card"""
    n0 = len(c.m.tag); z = lo + .1; w = b - a; F = lambda i, x, zz, ww, hh, d, t: (c.cell('good%d' % i, [fr(x, zz, d), fr(x + ww, zz, d), fr(x + ww, zz + hh, d), fr(x, zz + hh, d)]), c.box(fr(x, zz, d - t), fr.s * ww, fr.n * (t - .02), Z * hh, 'boards' if i == 5 else 'white2', 'xXZ', u0=x * 7 % 200))
    for x in (a + 5, b - 17): F(5, x + float(r.uniform(-1, 2)), z, 11.5, 6.5, -dep - 4.5, 8.0)
    k = int(r.choice([0, 1, 2, 4])); m = (a + b) / 2 + float(r.uniform(-6, 6)); n = 4 if w > 84 else 3
    for row in range(2):
        for i in range(n - row): F((k, 3)[row], m + (i - (n - row) / 2) * 6.0, z + 7.6 * row, 5.2, 7.4, -dep - 5.5 - .1 * row, 4.5)
    for x in (a + 5 + 14.5, b - 17 - 8.5) if w > 88 else ():                       # a stoneware jug, six-sided
        R, m6 = 3.0, 6; pr = [(R * .9, 0), (R * 1.15, 4.5), (R * .5, 8.0), (R * .6, 9.0)]; P = lambda i, q: fr(x + R + q[0] * math.sin(2 * math.pi * i / m6), z + q[1], -dep - 8 + q[0] * math.cos(2 * math.pi * i / m6))
        for i in range(-3, 3):
            for q0, q1 in zip(pr[:-1], pr[1:]): c.strip('stone', [P(i, q0), P(i + 1, q0), P(i + 1, q1), P(i, q1)], [i * 3, i * 3 + 3, i * 3 + 3, i * 3], [q0[1] + 2, q0[1] + 2, q1[1] + 2, q1[1] + 2], 90.0, sm=60)
    x = m + n * 3 + 2; c.cell('good6', [fr(x, z, -dep - 3), fr(x + 4.4, z, -dep - 3), fr(x + 4.4, z + 6, -dep - 4), fr(x, z + 6, -dep - 4)])
    for i in range(n0, len(c.m.tag)): c.m.tag[i] = 'inside'


def shop(c, fr, o, H):
    """a painted wooden shop front: pilasters, stall board, fascia with sign, blind drawn half down behind the pane"""
    a, b, lo, hi = o['s0'], o['s1'], o['z0'], o['z1']; r = key_rng(H['seed'], 'shop', H['wall']); dep = 9.0; pt = H['paint']; w = b - a
    B = 26.0; reveal(c, fr, o, B, 'paint_g', H['paint'], sides='lrt'); plain = H.get('shop_plain', False); sg = 'sign%d' % H['sign']
    c.cell('shop%d' % (H['seed'] % 2), [fr(a, lo, -B), fr(b, lo, -B), fr(b, hi, -B), fr(a, hi, -B)], 'body', tag='pane'); c.cell('floor', [fr(a, lo), fr(b, lo), fr(b, lo, -B), fr(a, lo, -B)], 'body', fr=(0, 0, 1, .4), tag='pane')
    c.cell('dark', [fr(a, lo, -dep), fr(b, lo, -dep), fr(b, hi, -dep), fr(a, hi, -dep)], 'glass', tag='pane')
    H['c_hulls'].append(('shop_fill', fr, a, b, lo, (hi, -dep, -B + .5))); L0 = c.lod == 0; F = 'xXYzZ' if L0 else 'Y'
    if c.lod == 2:
        for x0, x1, z0, z1 in (*(() if plain else ((a - 8, a, 4, hi + 2), (b, b + 8, 4, hi + 2))), (a, b, H['plinth'], lo)): c.strip('paint_g', [fr(x0, z0, 2.4), fr(x1, z0, 2.4), fr(x1, z1, 2.4), fr(x0, z1, 2.4)], [0, 0, z1 - z0, z1 - z0] if z1 - z0 > x1 - x0 else [0, x1 - x0, x1 - x0, 0], [4.5, 0, 0, 4.5] if z1 - z0 > x1 - x0 else [0, 0, 4.5, 4.5])
        c.cell(sg, [fr(a - 9, hi + 2, 3), fr(b + 9, hi + 2, 3), fr(b + 9, hi + 20, 3), fr(a - 9, hi + 20, 3)], tint=pt); return
    for s in () if plain else (a - 8, b):                                   # pilasters with base and cap
        c.box(fr(s, 4, 0), fr.s * 8, fr.n * 2.4, Z * (hi - 2), 'paint_g', 'xXY' if L0 else 'Y', tint=pt, u0=37 * s % 400)
        if L0:
            c.box(fr(s - 1, 0, -.2), fr.s * 10, fr.n * 4, Z * (H['plinth'] + 4), 'stone', 'xXYZ')
            c.box(fr(s - 1, hi - 5, -.2), fr.s * 10, fr.n * 3.8, Z * 5, 'paint_g', 'xXYzZ', tint=pt, u0=(61 * s + 90) % 400)
            for e in (2.2, 5.0): c.box(fr(s + e - .5, lo + 2, 2.3), fr.s * 1.2, fr.n * .7, Z * (hi - lo - 14), 'paint_g', 'xXY', tint=pt, u0=(37 * s + 61 * e) % 400)
    c.box(fr(a - 1, H['plinth'] + 1, -.2), fr.s * (w + 2), fr.n * 2, Z * (lo - H['plinth'] - 2), 'paint_g', 'Y', tint=pt)      # stall board
    if L0:
        goods(c, fr, a, b, lo, dep, r); n = max(2, int(w // 34)); q = w / n
        for i in range(n): ring(c, fr, a + q * i + 2, a + q * (i + 1) - 2, H['plinth'] + 3, lo - 3, 2.2, 1.8, 2.8, 'paint_g', pt, outer=1.8, u0=71.0 * i + 13)
    c.box(fr(a - 2, lo - 1.5, -dep), fr.s * (w + 4), fr.n * (dep + 4.5), Z * 2.6, 'paint_g', 'xXYzZ' if L0 else 'YZ', tint=pt)     # sill board
    c.box(fr(a - 10, hi + .5, -.2), fr.s * (w + 20), fr.n * 3.4, Z * 19, 'paint_g', 'xXz' if L0 else '', tint=pt)
    c.cell(sg, [fr(a - 10, hi + .5, 3.2), fr(b + 10, hi + .5, 3.2), fr(b + 10, hi + 19.5, 3.2), fr(a - 10, hi + 19.5, 3.2)], tint=pt)
    c.box(fr(a - 12, hi + 19.5, -.2), fr.s * (w + 24), fr.n * 8, Z * 3, 'paint_g', F + ('Z' if not L0 else ''), tint=pt)
    if L0:
        c.strip('zinc', [fr(a - 12, hi + 22.7, 8.4), fr(b + 12, hi + 22.7, 8.4), fr(b + 12, hi + 26, -.2), fr(a - 12, hi + 26, -.2)], [0, w + 24, w + 24, 0], [0, 0, 6, 6])
        g = -dep + 2.6; ring(c, fr, a, b, lo, hi, 3.2, -dep + .1, g, 'paint_g', pt)
        m = a + w * .5
        c.box(fr(m - 1.4, lo + 3, -dep + .1), fr.s * 2.8, fr.n * 2.8, Z * (hi - lo - 6), 'paint_g', 'xXY', tint=pt)
        z = hi - 17; c.box(fr(a + 3, z, -dep + .1), fr.s * (w - 6), fr.n * 2.2, Z * 2.2, 'paint_g', 'Yz', tint=pt)
    c.parts.append(dict(kind='shop', wall=H['wall'], s=[a - 12, b + 12], z=[0, hi + 23]))


def lit_room(c, fr, o, H):
    """a warm room behind a clear pane: tiled stove, window seat with a cushion (the cat's place), curtains, lamp"""
    a, b, lo, hi = o['s0'], o['s1'], o['z0'], o['z1']; t = 11.0; D = 60.0; w = b - a
    r0, r1 = o.get('room', (8.0, fr.W - 7)); A0, B0, L0, H0 = max(a - 34, r0), min(b + 34, r1), lo - 26, hi + 9
    reveal(c, fr, o, t, *H['rev'](True))
    H['c_hulls'].append(('lit_fill', fr, a, b, lo, (hi, -t + 2.2, -t - 1))); k = dict(layer='body', tag='room'); warm = (.93, .88, .78)
    f = lambda s, z, d: fr(s, z, -d)
    for q in ([(a, lo), (A0, L0), (B0, L0), (b, lo)], [(b, lo), (B0, L0), (B0, H0), (b, hi)], [(b, hi), (B0, H0), (A0, H0), (a, hi)], [(a, hi), (A0, H0), (A0, L0), (a, lo)]):
        c.strip('plaster', [f(s, z, t) for s, z in q[::-1]], [s for s, z in q[::-1]], [z for s, z in q[::-1]], tint=warm, **k)
    c.cell('paper', [f(A0, L0, D), f(B0, L0, D), f(B0, H0, D), f(A0, H0, D)], **k)
    c.cell('paper', [f(A0, L0, t), f(A0, L0, D), f(A0, H0, D), f(A0, H0, t)], fr=(0, 0, .55, 1), **k)
    c.cell('paper', [f(B0, L0, D), f(B0, L0, t), f(B0, H0, t), f(B0, H0, D)], fr=(0, 0, .55, 1), **k)
    m_ = A0 + (B0 - A0) * .70; c.cell('picture', [f(m_ - 9, L0 + (H0 - L0) * .56, D - .6), f(m_ + 9, L0 + (H0 - L0) * .56, D - .6), f(m_ + 9, L0 + (H0 - L0) * .80, D - .6), f(m_ - 9, L0 + (H0 - L0) * .80, D - .6)], tag='room')
    c.cell('floor', [f(A0, L0, t), f(B0, L0, t), f(B0, L0, D), f(A0, L0, D)], **k)
    c.strip('plaster', [f(A0, H0, D), f(B0, H0, D), f(B0, H0, t), f(A0, H0, t)], [0, B0 - A0, B0 - A0, 0], [40, 40, 90, 90], tint=warm, **k)
    c.cell('dark', [fr(a, lo, -t + 2.2), fr(b, lo, -t + 2.2), fr(b, hi, -t + 2.2), fr(a, hi, -t + 2.2)], 'glass', tag='pane')
    seat = [float(x) for x in fr((a + b) / 2, lo + 1.5, -t - 7)]
    c.parts.append(dict(kind='cat_seat', wall=H['wall'], at=seat, note='cushion top; 36 x 12 u of room for the cat behind the pane'))
    c.parts.append(dict(kind='light', at=[float(x) for x in f((A0 + B0) / 2 + 4, H0 - 14, 30)], colour=[255, 196, 120], radius=150, note='warm lamp of the lit window'))
    if c.lod == 2: surround(c, fr, a, b, lo, hi, 5.0, 1.3, 'stone', a); return
    wt = H['white']; g = -t + 4.2; kk = 2.5
    ring(c, fr, a, b, lo, hi, kk, -t + 2.3, g, H['wood'], tint=wt); m = (a + b) / 2
    c.box(fr(m - 1.5, lo + kk, -t + 2.4), fr.s * 3, fr.n * 2.4, Z * (hi - lo - 2 * kk), H['wood'], 'xXY', tint=wt)
    z = lo + (hi - lo) * .68; c.box(fr(a + kk, z, -t + 2.4), fr.s * (w - 2 * kk), fr.n * 1.7, Z * 1.6, H['wood'], 'Yz', tint=wt)
    sill(c, fr, a, b, lo, t - 2.4, H, True)
    surround(c, fr, a, b, lo, hi, 5.0, 1.3, 'stone', a)
    if c.lod: return
    n0 = len(c.m.tag)
    # window seat: boards and a cushion
    c.box(f(A0 + .5, lo - 5, t + 15.5), fr.s * (B0 - A0 - 1), fr.n * 15, Z * 2.6, 'timber2', 'yZ', tint=(1.5, 1.3, 1.1))
    x0, x1 = a + 2, b - 2; P = []
    for (d, dz) in ((t + 13.5, -2.2), (t + 13.0, .6), (t + 7.5, 1.5), (t + 2.2, .6), (t + 1.8, -2.2)): P.append((d, lo + dz))
    for i in range(4): c.cell('fabric', [f(x0, P[i + 1][1], P[i + 1][0]), f(x1, P[i + 1][1], P[i + 1][0]), f(x1, P[i][1], P[i][0]), f(x0, P[i][1], P[i][0])], fr=(0, i * .12, 1, i * .12 + .12))
    # stove: base, body, cornice, upper body, top
    sx = max(A0 + 2, a - 13); q = lambda ds, z, d, W_, H_, D_, F: [
        c.cell('stove', p, fr=(0, 0, min(1, W_ / 26 if i == 0 else D_ / 26), min(1, H_ / 26))) for i, p in enumerate([
            [f(sx + ds, z, d), f(sx + ds + W_, z, d), f(sx + ds + W_, z + H_, d), f(sx + ds, z + H_, d)],
            [f(sx + ds, z, d + D_), f(sx + ds, z, d), f(sx + ds, z + H_, d), f(sx + ds, z + H_, d + D_)],
            [f(sx + ds, z + H_, d), f(sx + ds + W_, z + H_, d), f(sx + ds + W_, z + H_, d + D_), f(sx + ds, z + H_, d + D_)]]) if str(i) in F]
    q(0, L0, 33, 28, 6, 24, '012'); q(1.5, L0 + 6, 34.5, 25, 26, 22, '01'); q(0, L0 + 32, 33, 28, 3, 24, '012'); q(3, L0 + 35, 36, 22, 26, 20, '01'); q(1.5, L0 + 61, 34.5, 25, 3, 22, '012')
    # curtains, gathered
    for e in (0, 1):
        n = 5; xs = np.linspace(0, 7.5, n + 1)
        for i in range(n):
            s0, s1 = (a + xs[i], a + xs[i + 1]) if e == 0 else (b - 7.5 + xs[i], b - 7.5 + xs[i + 1]); d0, d1 = t + 1.2 + (i % 2) * 1.8, t + 1.2 + ((i + 1) % 2) * 1.8
            c.cell('fabric', [f(s0, lo + 1, d0), f(s1, lo + 1, d1), f(s1, hi, d1), f(s0, hi, d0)], fr=(i / n, .5, (i + 1) / n, 1))
    c.cell('fabric', [f(a + 1, hi - 7, t + 1), f(b - 1, hi - 7, t + 1), f(b - 1, hi, t + 1), f(a + 1, hi, t + 1)], fr=(0, .5, 1, .62))          # valance
    # lamp under the ceiling
    x, y = (A0 + B0) / 2 + 2, 30; s = 7.5
    for i in range(6):
        p, q_ = i * math.pi / 3, (i + 1) * math.pi / 3
        c.cell('lamp', [f(x + s * math.cos(p), H0 - 16, y - s * math.sin(p)), f(x + s * math.cos(q_), H0 - 16, y - s * math.sin(q_)), f(x + 3 * math.cos(q_), H0 - 9, y - 3 * math.sin(q_)), f(x + 3 * math.cos(p), H0 - 9, y - 3 * math.sin(p))], tint=(1, 1, 1))
    for i in range(n0, len(c.m.tag)): c.m.tag[i] = 'inside'


def passage(c, fr, o, H, back):
    """a way through the house: an opening in this wall, the same in the wall opposite, and a tunnel between them. Drawn once, from the first wall"""
    a, b, hi = o['s0'], o['s1'], o['z1']; D = back
    if c.lod < 2: surround(c, fr, a, b, 0.0, hi, 7.0, 1.8, 'stone', a)
    if not o.get('main'): return
    k = dict(layer='body', tag='reveal'); n = max(1, int(math.ceil(hi / 140.0)))
    c.strip(H['strip'], [fr(a, 0), fr(a, 0, -D), fr(a, hi, -D), fr(a, hi)], [0, D, D, 0], [0, 0, hi, hi], tint=H['tint'], **k)
    c.strip(H['strip'], [fr(b, 0, -D), fr(b, 0), fr(b, hi), fr(b, hi, -D)], [0, D, D, 0], [0, 0, hi, hi], 200.0, tint=H['tint'], **k)
    m = int(math.ceil((b - a) / 14.0)); w = (b - a) / m
    for i in range(m): x = a + w * i; c.strip('boards', [fr(x, hi, -D), fr(x + w, hi, -D), fr(x + w, hi), fr(x, hi)], [0, 0, D, D], [0, w, w, 0], 61.0 * i, tint=(1, 1, 1), **k)
    if c.lod < 2:
        q = max(2, int(D / 44))
        for i in range(1, q): c.box(fr(a, hi - 8, -D * i / q - 4), fr.s * (b - a), fr.n * 8, Z * 7.9, 'timber', 'xXyYz' if c.lod == 0 else 'z', u0=31.0 * i)
    c.parts.append(dict(kind='passage', wall=H['wall'], s=[a, b], z=[0, hi], length=D))
