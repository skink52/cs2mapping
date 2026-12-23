"""What stands at the river, in the same stone, timber and atlases as the houses: an arched road bridge, a plank foot bridge, quay walls with and without steps.
Local frame: x along the bridge or quay, y across (quay: the river is at -y), z as in the layout (0 = town). python river.py -> out/models/.../river_pieces, --shot for a picture.
AI-generated (Claude) for skink52."""
import os, sys, json, math
import numpy as np
from mesh import Mesh
from house import Ctx, Z
from atlas import strip_h
from ruin import by_solid

CO = 14.4           # height of one course of stone
B80 = lambda i: 2.0 + 80 * (i % 4)


def clip_z(P, lo, hi):
    """a polygon in (s, z) cut to lo <= z <= hi"""
    for lim, sg in ((lo, 1), (hi, -1)):
        Q = []
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]; da, db = sg * (a[1] - lim), sg * (b[1] - lim)
            if da >= -1e-9: Q.append(a)
            if (da > 1e-9 and db < -1e-9) or (da < -1e-9 and db > 1e-9): t = da / (da - db); Q.append((a[0] + (b[0] - a[0]) * t, lim))
        P = Q
        if len(P) < 3: return []
    out = [P[0]]
    for p in P[1:]:
        if math.dist(p, out[-1]) > 1e-4: out.append(p)
    return out[:-1] if len(out) > 2 and math.dist(out[0], out[-1]) < 1e-4 else out


def masonry(c, to, P, tag, z0=-200.0, flip=False, u0=0.0, layer='body'):
    """coursed stone on a flat face; P: polygon in (s, z), counter-clockwise from outside; to(s, z) -> point"""
    lo, hi = min(p[1] for p in P), max(p[1] for p in P); k = int(math.floor((lo - z0) / CO)); H = strip_h('stone')
    while z0 + k * CO < hi - 1e-3:
        a = z0 + k * CO; Q = clip_z(P, a, a + CO)
        if len(Q) > 2:
            pts = [to(*p) for p in Q]; us = [p[0] for p in Q]; vs = [.2 + (p[1] - a) * (H - .4) / CO for p in Q]
            c.strip('stone', pts[::-1] if flip else pts, us[::-1] if flip else us, vs[::-1] if flip else vs, u0 + k * 137.0, layer, (1, 1, 1), tag=tag)
        k += 1


def stone_box(c, x0, x1, y0, y1, z0, z1, tag, top=None, base=None):
    """a block of coursed stone. top, base: (z at x0, z at x1) where they slope; with a base it is closed below as well"""
    t0, t1 = top or (z1, z1); b0, b1 = base or (z0, z0)
    masonry(c, lambda s, z: (s, y0, z), [(x0, b0), (x1, b1), (x1, t1), (x0, t0)], tag); masonry(c, lambda s, z: (s, y1, z), [(x0, b0), (x1, b1), (x1, t1), (x0, t0)], tag, flip=True)
    masonry(c, lambda s, z: (x1, s, z), [(y0, b1), (y1, b1), (y1, t1), (y0, t1)], tag); masonry(c, lambda s, z: (x0, s, z), [(y0, b0), (y1, b0), (y1, t0), (y0, t0)], tag, flip=True); slab_top(c, [(x0, y0, t0), (x1, y0, t1), (x1, y1, t1), (x0, y1, t0)], tag)
    if base: slab_top(c, [(x0, y0, b0), (x1, y0, b1), (x1, y1, b1), (x0, y1, b0)], tag, up=False)


def slab_top(c, P, tag, up=True):
    """a flat or sloped stone surface of up to four corners, laid in slabs across; P counter-clockwise from above"""
    P = np.asarray(P, float); d = np.linalg.norm(P[3] - P[0]); H = strip_h('stone'); n = max(1, int(math.ceil(d / H - .05)))
    for i in range(n):
        a, b = i / n, (i + 1) / n; q = [P[0] + (P[3] - P[0]) * a, P[1] + (P[2] - P[1]) * a, P[1] + (P[2] - P[1]) * b, P[0] + (P[3] - P[0]) * b]; l = np.linalg.norm(q[1] - q[0]); us, vs = [0, l, l, 0], [.2, .2, d / n + .2, d / n + .2]
        c.strip('stone', q if up else q[::-1], us if up else us[::-1], vs if up else vs[::-1], B80(i) + 31 * i, 'body', (1, 1, 1), tag=tag)


def arch(cx, w, crown, spring, n=10):
    """points of an arch from left to right: a flat ellipse quarter by quarter"""
    return [(round(cx - w / 2 * math.cos(math.pi * i / n), 4), spring + (crown - spring) * math.sin(math.pi * i / n)) for i in range(n + 1)]


def stone_bridge(length=620.0, width=496.0, z=(0, 30, 46, 30, 0), arch_w=200.0, crown=22.0, spring=-10.0, bed=-90.0, parapet=60.0, thick=20.0, flood=(180.0, 92.0, 6.0), lod=0):
    """the old salt bridge: one open arch for men, a blind flood arch on each side, cutwaters at the piers, humped road between parapets. The numbers are the layout's"""
    c = Ctx(lod); L = length / 2; kn = np.linspace(-L, L, len(z)); deck = lambda x: float(np.interp(x, kn, z)); A = arch(0.0, arch_w, crown, spring, 10 if lod == 0 else 10); tag = 'solid0'
    xs = sorted({round(v, 4) for v in [-L, L] + kn.tolist() + [p[0] for p in A]}); lo = lambda x: float(np.interp(x, [p[0] for p in A], [p[1] for p in A]))
    inside = lambda a, b: a >= -arch_w / 2 - 1e-6 and b <= arch_w / 2 + 1e-6
    for sg in (-1, 1):
        y = sg * width / 2; to = lambda s, zz, y=y: (s, y, zz)
        for a, b in zip(xs[:-1], xs[1:]):
            la, lb = (lo(a), lo(b)) if inside(a, b) else (bed, bed); masonry(c, to, [(a, la), (b, lb), (b, deck(b)), (a, deck(a))], tag, flip=sg > 0)
    for x, sg in ((-L, -1), (L, 1)): masonry(c, lambda s, zz, x=x: (x, s, zz), [(-width / 2, bed), (width / 2, bed), (width / 2, deck(x)), (-width / 2, deck(x))], tag, flip=sg < 0)
    for a, b in zip(xs[:-1], xs[1:]): slab_top(c, [(a, -width / 2, deck(a)), (b, -width / 2, deck(b)), (b, width / 2, deck(b)), (a, width / 2, deck(a))], tag)
    for sg in (-1, 1): x = sg * arch_w / 2; masonry(c, lambda s, zz, x=x: (x, s, zz), [(-width / 2, bed), (width / 2, bed), (width / 2, spring), (-width / 2, spring)], tag, flip=sg > 0)          # the abutments under the arch
    s = 0.0
    for (x0, z0), (x1, z1) in zip(A[:-1], A[1:]):                # the barrel
        l = math.dist((x0, z0), (x1, z1)); n = max(1, int(math.ceil(l / strip_h('stone') - .05)))
        for i in range(n): p, q = [np.array([x0 + (x1 - x0) * t, 0, z0 + (z1 - z0) * t]) for t in (i / n, (i + 1) / n)]; Y = np.array([0, width / 2, 0]); c.strip('stone', [p - Y, p + Y, q + Y, q - Y], [0, width, width, 0], [.2, .2, l / n, l / n], B80(int(s) + i) + 40 * i, 'body', tag=tag)
        s += 1
    # parapets with a coping
    k = 1
    for sg in (-1, 1):
        y0, y1 = sorted((sg * (width / 2 + 1.4), sg * (width / 2 - thick)))
        ke = [kn[0] - 1.4] + list(kn[1:-1]) + [kn[-1] + 1.4]
        for a, b in zip(ke[:-1], ke[1:]):
            stone_box(c, a, b, y0, y1, 0, 0, 'solid%d' % k, (deck(a) + parapet - 7, deck(b) + parapet - 7), (deck(a) - 5, deck(b) - 5)); k += 1; o = 2.5; za, zb = deck(a) + parapet - 7, deck(b) + parapet - 7
            P = lambda x, y, dz: (x, y, (za if x == a else zb) + dz)
            for y_, s_ in ((y0 - o, -1), (y1 + o, 1)): q = [P(a, y_, 0), P(b, y_, 0), P(b, y_, 5), P(a, y_, 5)]; c.strip('stone', q if s_ < 0 else q[::-1], [0, b - a, b - a, 0] if s_ < 0 else [0, b - a, b - a, 0], [3, 3, 8, 8] if s_ < 0 else [8, 8, 3, 3], a % 300)
            m = (y0 + y1) / 2; c.strip('stone', [P(a, y0 - o, 5), P(b, y0 - o, 5), P(b, m, 7.6), P(a, m, 7.6)], [0, b - a, b - a, 0], [0, 0, 13, 13], a % 300); c.strip('stone', [P(a, m, 7.6), P(b, m, 7.6), P(b, y1 + o, 5), P(a, y1 + o, 5)], [0, b - a, b - a, 0], [0, 0, 13, 13], a % 300 + 80)
            for y_, s_ in ((y0 - o, y0), (y1, y1 + o)): c.strip('stone', [P(a, y_, 0), P(a, s_, 0), P(b, s_, 0), P(b, y_, 0)], [0, 0, b - a, b - a], [0, 2.5, 2.5, 0], a % 300)
            for x, e in ((a, -1), (b, 1)):
                if abs(x) > L: q = [P(x, y0 - o, 0), P(x, y1 + o, 0), P(x, y1 + o, 5), P(x, m, 7.6), P(x, y0 - o, 5)]; c.strip('stone', q if e > 0 else q[::-1], [0, 25, 25, 12, 0] if e > 0 else [0, 12, 25, 25, 0], [0, 0, 5, 7.6, 5] if e > 0 else [5, 7.6, 5, 0, 0], 40)
    # cutwaters at the piers, up- and downstream
    for sx in (-1, 1):
        for sg in (-1, 1):
            x0, x1 = sorted((sx * arch_w / 2, sx * (arch_w / 2 + 44))); y = sg * width / 2; tip = ((x0 + x1) / 2, y + sg * 34); t = 'solid%d' % k; k += 1; zt = -2.0; B = [(x0, y), tip, (x1, y)]
            for (p, q) in ((B[0], B[1]), (B[1], B[2])): l = math.dist(p, q); masonry(c, lambda s, zz, p=p, q=q, l=l: (p[0] + (q[0] - p[0]) * s / l, p[1] + (q[1] - p[1]) * s / l, zz), [(0, bed), (l, bed), (l, zt), (0, zt)], t, flip=sg > 0)
            top = ((x0 + x1) / 2, y, zt + 26); a, m, b = (x0, y, zt), (*tip, zt), (x1, y, zt)
            for q in ((a, m, top), (m, b, top)): c.strip('stone', q if sg < 0 else q[::-1], [0, 40, 20] if sg < 0 else [20, 40, 0], [.5, .5, 14] if sg < 0 else [14, .5, .5], B80(k), 'body', tag=t)
            masonry(c, lambda s, zz, y=y: (s, y, zz), [(x0, bed), (x1, bed), (x1, zt), (x0, zt)], t, flip=sg < 0); q = [(x0, y, zt), (x1, y, zt), top]; c.strip('stone', q[::-1] if sg < 0 else q, [0, 44, 22], [0, 0, 14], 9, 'body', tag=t)
    # arch rings: wedge stones 2 u proud, for the open arch and the two blind ones
    if lod < 2:
        for cx, w, cr, sp, blind in ((0.0, arch_w, crown, spring, False),) + tuple((e * flood[0], flood[1], flood[2], spring - 14, True) for e in (-1, 1)):
            n = 15 if not blind else 9; I = arch(cx, w, cr, sp, n); O = arch(cx, w + 34, cr + 17, sp, n)
            for sg in (-1, 1):
                y = sg * (width / 2 + 2.0)
                for i in range(n):
                    q = [(O[i][0], y, O[i][1]), (I[i][0], y, I[i][1]), (I[i + 1][0], y, I[i + 1][1]), (O[i + 1][0], y, O[i + 1][1])]; f = (lambda v: v) if sg < 0 else (lambda v: v[::-1]); l = math.dist(I[i], I[i + 1]); u = 326 + 32 * ((i * 5 + int(cx) % 7) % 6)
                    if max(p[2] for p in q) > deck(cx) + 60: continue
                    c.strip('stone', f(q), f([0, 17, 17, 0]), f([.3, .3, 14.2, 14.2]), u)
                    if lod == 0: h = sg * width / 2; q = [(O[i][0], h, O[i][1]), (O[i][0], y, O[i][1]), (O[i + 1][0], y, O[i + 1][1]), (O[i + 1][0], h, O[i + 1][1])]; c.strip('stone', f(q), f([0, 2, 2, 0]), f([0, 0, 14, 14]), u)
                if blind:                                       # walled up with brick, long ago
                    zz = sp
                    while zz < cr - .1:
                        Q = clip_z(I[::-1], zz, zz + 16)
                        if len(Q) > 2: f = (lambda v: v) if sg > 0 else (lambda v: v[::-1]); Q = Q[::-1]; c.strip('brick_c', f([(p[0], sg * (width / 2 + .7), p[1]) for p in Q]), f([p[0] - cx + 60 for p in Q]), f([p[1] - zz for p in Q]), 10.0)
                        zz += 16
    return pack(c, 'stone bridge')


def pack(c, name):
    from assemble import weld_t
    m = c.m; return dict(name=name, body=by_solid(m.select('body'), weld_t), extra=m.select('extra'), trim=m.select('trim'), glass=Mesh())


def foot_bridge(length=618.0, width=110.0, z=(0, 14, 14, 0), rail=0.0, posts_to=-85.0, lod=0):
    """planks on three beams, trestles into the river bed, a handrail if rail > 0. The deck is one solid, so nobody trips over a plank"""
    c = Ctx(lod); L = length / 2; kn = np.linspace(-L, L, len(z)); dk = lambda x: float(np.interp(x, kn, z)); W = width / 2; t = 7.0; H = strip_h('boards')
    for i, (a, b) in enumerate(zip(kn[:-1], kn[1:])):
        tag = 'solid%d' % i; n = max(1, int(round((b - a) / (H * 2)))); za, zb = dk(a), dk(b); zz = lambda x: za + (zb - za) * (x - a) / (b - a)
        for k in range(n): x0, x1 = a + (b - a) * k / n, a + (b - a) * (k + 1) / n; c.strip('boards', [(x0, -W, zz(x0)), (x1, -W, zz(x1)), (x1, W, zz(x1)), (x0, W, zz(x0))], [0, 0, width, width], [0, H, H, 0], 61.0 * k, 'body', tag=tag); c.strip('boards', [(x0, W, zz(x0) - t), (x1, W, zz(x1) - t), (x1, -W, zz(x1) - t), (x0, -W, zz(x0) - t)], [width, width, 0, 0], [0, H, H, 0], 61.0 * k, 'body', tag=tag)
        for y, s in ((-W, -1), (W, 1)): q = [(a, y, za - t), (b, y, zb - t), (b, y, zb), (a, y, za)]; c.strip('timber2', q if s < 0 else q[::-1], [0, b - a, b - a, 0], [1, 1, 8, 8] if s < 0 else [8, 8, 1, 1], 20.0, 'body', tag=tag)
        for x, s in ((a, -1), (b, 1)): q = [(x, -W, zz(x) - t), (x, W, zz(x) - t), (x, W, zz(x)), (x, -W, zz(x))]; c.strip('timber2', q if s > 0 else q[::-1], [0, width, width, 0], [1, 1, 8, 8] if s > 0 else [8, 8, 1, 1], 50.0, 'body', tag=tag)
        if lod < 2:
            for y in (-W + 12, 0, W - 12): p, q = np.array([a, y, za - t - 6]), np.array([b, y, zb - t - 6]); ax = q - p; c.box(p - np.array([0, 5, 6]), ax, (0, 10, 0), (0, 0, 11.8), 'timber2', 'xXyYz', u0=y % 90)
    xs = np.linspace(-L + 40, L - 40, max(2, int(length / 150)))
    for j, x in enumerate(xs):
        top = dk(x) - t - 12
        for y in (-W + 14, W - 14): c.box((x - 6, y - 6, posts_to), (12, 0, 0), (0, 12, 0), (0, 0, top - posts_to), 'timber2', 'xXyY', u0=x % 200)
        if lod < 2: c.box((x - 5, -W + 2, top - 9), (10, 0, 0), (0, width - 4, 0), (0, 0, 8.9), 'timber', 'xXyYz', u0=j * 40)
        if lod == 0:
            for s in (-1, 1): p, q = np.array([x + s * 6.6, -s * (W - 14), top - 46]), np.array([x + s * 6.6, s * (W - 14), top - 14]); ax = q - p; c.box(p - np.array([0, 0, 4]), ax, (1.6, 0, 0), (0, 0, 8), 'boards', 'xXyYzZ', u0=j * 33)
    if rail > 0:
        for y in (-W + 4, W - 4):
            for x in np.linspace(-L + 6, L - 6, max(2, int(length / 80))): c.box((x - 3, y - 3, dk(x) - 1), (6, 0, 0), (0, 6, 0), (0, 0, rail - 1.7), 'timber2', 'xXyYZ' if lod < 2 else 'yY', u0=x % 100)
            for a, b in zip(kn[:-1], kn[1:]):
                for h, hh in ((rail - 1, 5), (rail * .52, 4)): p = np.array([a, y - 2, dk(a) + h - hh]); c.box(p, np.array([b, y - 2, dk(b) + h - hh]) - p, (0, 4, 0), (0, 0, hh), 'timber2', 'yYzZ', u0=a % 120)
    return pack(c, 'foot bridge')


def quay(length=256.0, bed=-90.0, top=0.0, parapet=0.0, steps=False, lod=0, thick=20.0, batter=6.0):
    """a quay wall, river at -y, its top edge on y = 0. parapet > 0: a wall 20 u thick on it. steps: a flight along the wall down to the water (12 u up, 16 u deep, 60 u wide)"""
    c = Ctx(lod); L = length / 2; D = 26.0; tag = 'solid0'; f = lambda s, z: (s, -batter * (top - z) / (top - bed), z); q = [(-L, bed), (L, bed), (L, top), (-L, top)]; masonry(c, f, q, tag); masonry(c, lambda s, z: (s, D, z), q, tag, flip=True); k = 1
    for x, s in ((-L, -1), (L, 1)): masonry(c, lambda y, z, x=x: (x, y, z), [(-batter, bed), (D, bed), (D, top), (0.0, top)], tag, flip=s < 0)
    slab_top(c, [(-L, 0, top), (L, 0, top), (L, D, top), (-L, D, top)], tag)
    gap = (-L + 24, -L + 88) if steps else None
    if parapet > 0:
        for a, b in ([(-L, gap[0]), (gap[1], L)] if gap else [(-L, L)]): stone_box(c, a, b, 0.0, thick, top - 2, top + parapet, 'solid%d' % k); k += 1
    if lod < 2 and not parapet:                                  # a rounded edge stone and mooring rings
        c.strip('stone', [(-L, -2.5, top - 9), (L, -2.5, top - 9), (L, -2.5, top + .8), (-L, -2.5, top + .8)], [0, length, length, 0], [2, 2, 12, 12]); c.strip('stone', [(-L, -2.5, top + .8), (L, -2.5, top + .8), (L, 14, top + .8), (-L, 14, top + .8)], [0, length, length, 0], [0, 0, 14, 14], 80); c.strip('stone', [(-L, -batter * 9 / (top - bed), top - 9), (L, -batter * 9 / (top - bed), top - 9), (L, -2.5, top - 9), (-L, -2.5, top - 9)], [0, length, length, 0], [0, 0, 3, 3])
        for x, s in ((-L, -1), (L, 1)): q = [(x, -2.5, top - 9), (x, 0, top - 9), (x, 0, top + .8), (x, -2.5, top + .8)]; c.strip('stone', q if s > 0 else q[::-1], [0, 2.5, 2.5, 0], [0, 0, 10, 10] if s > 0 else [10, 10, 0, 0])
    if steps:
        n = int((top - bed - 14) // 12); w = 60.0; x = gap[1]; t = 'solid%d' % k; land = [gap[0], gap[1]]; n = min(n, int((L - 4 - gap[1]) // 16))
        # a landing at the top, then steps going down to +x, one closed solid
        prof = [(land[0], bed), (land[0], top)] + [p for i in range(n) for p in ((gap[1] + 16 * i, top - 12 * i), (gap[1] + 16 * i, top - 12 * (i + 1)))] + [(gap[1] + 16 * n, top - 12 * n), (gap[1] + 16 * n, bed)]
        for y, s in ((-w - 2.5, -1), (-2.5 if not parapet else 0.0, 1)):
            y = -w - 3 if s < 0 else 0.0
            cols = [(land[0], gap[1], top)] + [(gap[1] + 16 * i, gap[1] + 16 * (i + 1), top - 12 * (i + 1)) for i in range(n)]
            for a, b, h in cols: masonry(c, lambda u, z, y=y: (u, y, z), [(a, bed), (b, bed), (b, h), (a, h)], t, flip=s > 0)
        y0, y1 = -w - 3, 0.0; masonry(c, lambda u, z: (land[0], u, z), [(y0, bed), (y1, bed), (y1, top), (y0, top)], t, flip=True); slab_top(c, [(land[0], y0, top), (gap[1], y0, top), (gap[1], y1, top), (land[0], y1, top)], t)
        for i in range(n):
            x0, z1, z0 = gap[1] + 16 * i, top - 12 * i, top - 12 * (i + 1); c.strip('stone', [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], [0, 63, 63, 0], [.5, .5, 12.5, 12.5], B80(i), 'body', tag=t); c.strip('stone', [(x0, y1, z0), (x0, y0, z0), (x0 + 16, y0, z0), (x0 + 16, y1, z0)], [63, 0, 0, 63], [0, 0, 14.6, 14.6], B80(i + 1), 'body', tag=t)
        xe = gap[1] + 16 * n; masonry(c, lambda u, z: (xe, u, z), [(y0, bed), (y1, bed), (y1, top - 12 * n), (y0, top - 12 * n)], t)
    o = pack(c, 'quay')
    if steps: o['ramp'] = dict(kind='steps_ramp', pts=[[x, y, z] for y in (-63.0, 0.0) for x, z in ((gap[1], top), (gap[1] + 16 * n + 2, top - 12 * n), (gap[1], top - 12 * n - 4))])
    return o


def pieces():
    return {'salt_bridge': lambda l: stone_bridge(lod=l), 'foot_bridge': lambda l: foot_bridge(lod=l), 'foot_bridge_rail': lambda l: foot_bridge(300, 72, (0, 6, 0), 42.0, lod=l), 'quay_128': lambda l: quay(128, lod=l), 'quay_256': lambda l: quay(256, lod=l), 'quay_256_wall': lambda l: quay(256, parapet=60.0, lod=l),
            'quay_256_steps': lambda l: quay(256, steps=True, lod=l), 'quay_256_wall_steps': lambda l: quay(256, parapet=60.0, steps=True, lod=l)}


def export_river(out, used):
    from export import world, write_model, REL; from check import open_edges, coplanar, uv_ok, volume
    rel = REL + '/river_pieces'; d = os.path.join(out, rel); os.makedirs(d, exist_ok=True); bad = 0; R = {}
    for n, fn in pieces().items():
        M = [fn(l) for l in (0, 1, 2)]; b = M[0]['body']; e = []
        for t in sorted(set(b.tag)):
            m = b.select(tag=t); z_ = m.bounds()[0][2]; oe = [x for x in open_edges(m) if not (x[0][2] < z_ + .05 and x[1][2] < z_ + .05)]; v = volume(m)
            if oe: e.append('%s %d open edges %s' % (t, len(oe), [tuple(float(round(q, 1)) for q in p) for p in oe[0][:2]]))
        for i, m in enumerate(M):
            if not m['trim'].P: continue
            z = coplanar([b, m['trim']]); e += ['lod%d %d coplanar %s' % (i, len(z), z[0][:3])] if z else []; e += ['uv'] if uv_ok(m['trim']) or uv_ok(b) else []
        if e: bad += 1; print(n, '; '.join(e)[:500])
        mdl = write_model(out, rel, n, [m['trim'] for m in M], Mesh(), [M[0]['ramp']] if 'ramp' in M[0] else []) if M[0]['trim'].P else None
        json.dump(dict(shell=[world(b.select(tag=t), used) for t in sorted(set(b.tag), key=lambda t: int(t[5:]))], extra=[], trim=dict(model=mdl, bakelighting=0) if mdl else None, hulls=[M[0]['ramp']] if 'ramp' in M[0] else []), open(os.path.join(d, n + '.json'), 'w'), separators=(',', ':'), default=float); R[n] = dict(shell=b.tris(), trim=[m['trim'].tris() for m in M])
    return R, bad


if __name__ == '__main__':
    import tex
    R, bad = export_river(tex.OUT, {}); print(R, '%d with faults' % bad)
    if '--shot' in sys.argv:
        import scene, bpy; from mathutils import Vector; scene.reset(); scene.sun(200, 38, 1.6); P = pieces(); out = os.environ.get('SHOTS', 'renders')
        def put(n, at, yaw=0.0):
            m = P[n](0)
            for k in ('body', 'trim'): scene.add(n + k + str(at), m[k], at, yaw)
        put('salt_bridge', (0, 0, 0)); put('foot_bridge', (-900, 0, 0)) if 0 else None
        for i, n in enumerate(('quay_256_steps', 'quay_256', 'quay_256_wall_steps', 'quay_256_wall')): put(n, (320 + 20, -400 - 270 * i, 0), 90 + 180)
        put('foot_bridge', (0, -900, 0)); scene.ground(9000); bpy.data.objects['g'].location = (0, 0, -62); g = bpy.data.materials['ground'].node_tree.nodes['Principled BSDF']; g.inputs['Roughness'].default_value = .12
        put('foot_bridge_rail', (-520, -640, 0), 60)
        dr = '--draft' in sys.argv; scene.shot(out + '/river.jpg', (-560, -900, 190), (0, -170, -10), 76, (1500, 850) if dr else (1900, 1080), 16 if dr else 48)
