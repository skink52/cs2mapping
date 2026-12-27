"""Shapes both motorbikes share: BikeKit (the tank kit plus lofts through outlines, rings that repeat their texels, springs, bellows, crescent sheet) and
the parts built from them: wheel, brake plate, fork, bar, lamps, finned cylinder, shock absorber, bags, seat.
A part is a function f(k) that runs once per LOD and lists the same charts every time (thin out with upto=, never skip a call).
Units: 1 u = 1 inch, +x forward, +y left, +z up, origin on the ground under the middle between the wheels. AI-generated (Claude) for skink52. Rendered with our own renderer only."""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); TANKS = os.path.join(os.path.dirname(HERE), 'tanks')
if TANKS not in sys.path: sys.path.insert(0, TANKS)
import tankkit as K
import hardkit as H
from hardkit import Piece, rounded, ring, rect
R = K.geo.rot; S = (1, -1); V3 = lambda *a: np.array(a, float)
DROP = (0.0, 1.5, 6.0, 30.0, 1.6)


class Frame:
    """the measures one bike is built round; the riding poses give grip, seats and pegs (look2/rider/make/bike_points.json), moved back by dx so that the bar lies on the steering axis"""
    def __init__(g, hub, r, rake, off, dx):
        g.hub, g.r, g.rake, g.off, g.dx = hub, r, rake, off, dx; a = np.radians(rake); g.dir = V3(-np.sin(a), 0, np.cos(a)); g.RF = R('y', -rake)
        q = lambda x, y, z: V3(x + dx, y, z); g.grip = q(13.5, 14.5, 41.5); g.seat1 = q(-7, 0, 31.5); g.seat2 = q(-22, 0, 33); g.peg1 = q(7, 8, 10.5); g.peg2 = q(-9.5, 8.5, 11.5)
        g.front = V3(hub, 0, r); g.rear = V3(-hub, 0, r); g.pivot = g.on(34.0)
    def on(g, z): return V3(g.hub - g.off / np.cos(np.radians(g.rake)) - (z - g.r) * np.tan(np.radians(g.rake)), 0, z)          # point of the steering axis at height z
    def f(g, x, y, z): return g.front + g.RF @ V3(x, y, z)          # fork's own frame (z along the legs, axle at 0) -> body space


class BikeKit(K.TankKit):
    DROP = DROP

    def __init__(s, lod=0): super().__init__(lod, DROP); s.min_sides = (5, 4, 3)[min(lod, 2)]

    def few(s, n): return _Few(s, n)          # round parts may go down to n sides in this block

    def sides(s, r, n=None):
        """a bike has a hundred thin round parts: three quarters of the tank kit's sides, fewer with distance"""
        n = n or (8 if r < 0.45 else 10 if r < 0.9 else 14 if r < 2.0 else 18 if r < 4.5 else 26); return max(s.min_sides, int(round(n * (0.72, 0.42, 0.32)[min(s.lod, 2)])))

    def pipe(s, pts, r, mat, n=None, steps=5, **kw):
        if steps > 1 and 'scale' not in kw: p = H.smooth_path(pts, steps); pts = p[H._simplify(p, 0.07 if r > 0.2 else 0.12, False, 2)]; steps = 1          # points that bend nothing cost a ring each
        super().pipe(pts, r, mat, n=n, steps=steps, **kw)

    def ext(s, poly, c0, c1, mat, axis='y', bev=0.2, *a, **kw): super().ext(poly, c0, c1, mat, axis, bev if bev > 0.12 else 0.0, *a, **kw)          # a bevel under 3 mm is left to the normal map and the paint's worn edge
    def rod(s, p0, p1, r, mat, r1=None, n=None, caps=True, bev=0.0, **kw): super().rod(p0, p1, r, mat, r1, n, caps, bev if r >= 0.75 else 0.0, **kw)

    def loft(s, loops, mat, caps=(1, 1), upto=None, share=None, sa=58.0, rows=None, cols=None, tile=1.0):
        """skin through closed outlines (m, n, 3), n a multiple of 8; ends closed. Always wound outwards. rows / cols: what LOD1, LOD2 keep (stride)"""
        A = np.asarray(loops, float); m, n = A.shape[:2]; per = np.linalg.norm(np.roll(A, -1, 1) - A, axis=2); arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(A, axis=0), axis=2).mean(1))]
        cs = (1,) + (cols or (2, n // 8)); rs = (1,) + (rows or (2, 3)); l = min(s.lod, 2); c = np.arange(0, n, cs[l]); r = np.unique(np.r_[np.arange(0, m, rs[l]), m - 1])
        u = np.r_[0, np.cumsum(per.mean(0))]; u = u / u[-1]; uu = np.r_[u[c], 1.0]; vv = arc / max(arc[-1], 1e-6); pc = Piece(); ch = pc.chart(per.sum(1).max() * tile, arc[-1] * tile, mat)
        P = A[r][:, np.r_[c, 0]]; w = len(c) + 1; q = (np.arange(len(r) - 1)[:, None] * w + np.arange(w - 1)).ravel(); F = np.vstack([np.column_stack([q, q + 1, q + w + 1]), np.column_stack([q, q + w + 1, q + w])])
        vol = 0.0; PV = P.reshape(-1, 3); cen = PV.mean(0); fl = [(PV, F)]; ends = []
        for row, on in ((0, caps[0]), (-1, caps[1])):
            L = P[row][:-1]; o = L.mean(0); k = len(L); FF = np.array([(k, j, (j + 1) % k) for j in range(k)]) if row else np.array([(k, (j + 1) % k, j) for j in range(k)]); VV = np.vstack([L, o]); fl.append((VV, FF)); ends.append((VV, FF, on, A[row]))
        for V, f in fl: a, b, d = [V[f[:, i]] - cen for i in range(3)]; vol += np.einsum('ij,ij->i', a, np.cross(b, d)).sum()
        turn = (lambda f: f[:, ::-1]) if vol < 0 else (lambda f: f)
        pc.put(PV, np.column_stack([np.tile(uu, len(r)), np.repeat(vv[r], w)]), turn(F), ch, sa)
        for VV, FF, on, full in ends:
            o = full.mean(0); e1 = full[0] - o; e1 = e1 / max(np.linalg.norm(e1), 1e-6); nn = np.cross(full[0] - o, full[len(full) // 4] - o); nn = nn / max(np.linalg.norm(nn), 1e-9); e2 = np.cross(nn, e1)
            D = np.column_stack([(full - o) @ e1, (full - o) @ e2]); lo, hi = D.min(0) - 1e-3, D.max(0) + 1e-3; ex = np.maximum(hi - lo, 0.02); cc = pc.chart(ex[0] * tile, ex[1] * tile, mat)
            if on: pc.put(VV, np.clip((np.column_stack([(VV - o) @ e1, (VV - o) @ e2]) - lo) / ex, 0, 1), turn(FF), cc, sa)
        s.emit(pc, upto, share)

    def ring(s, prof, mat, n, rep, open_last=False, bump=None, upto=None, share=None, sa=62.0):
        """closed outline [(y, r)] turned round the y axis; the texels run round it `rep` times. n sides (multiple of rep) for LOD0; bump(column, row) moves r"""
        p = np.asarray(prof, float); n = max(rep, int(round(n * (1, .55, .34)[min(s.lod, 2)] / rep)) * rep); per = n // rep; ln = np.linalg.norm(np.roll(p, -1, 0) - p, axis=1)
        if open_last: ln = ln[:-1]
        q = np.vstack([p, p[:1]])[:len(ln) + 1]; full = np.r_[0, np.cumsum(ln)]; ki = H._simplify(q, (0, .13, .5)[min(s.lod, 2)], False, 4); q = q[ki]; vv = full[ki] / full[-1]; k = len(q)
        pc = Piece(); ch = pc.chart(2 * np.pi * p[:, 1].max() / rep, full[-1], mat); area = (p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum()
        for g in range(rep):
            i = np.arange(per + 1); a = (g * per + i) * 2 * np.pi / n; rr = np.tile(q[:, 1], (per + 1, 1))
            if bump is not None and s.lod == 0: rr = rr + np.array([[bump((g * per + x) % n, y) for y in ki] for x in i])
            V = np.stack([rr * np.cos(a)[:, None], np.tile(q[:, 0], (per + 1, 1)), rr * np.sin(a)[:, None]], -1).reshape(-1, 3); T = np.column_stack([np.repeat(i / per, k), np.tile(vv, per + 1)])
            b = (np.arange(per)[:, None] * k + np.arange(k - 1)).ravel(); F = np.vstack([np.column_stack([b, b + k, b + k + 1]), np.column_stack([b, b + k + 1, b + 1])])
            pc.put(V, T, F if area > 0 else F[:, ::-1], ch, sa, row=1)
        s.emit(pc, upto, share)

    def wire(s, p0, p1, r, mat, n=3, **kw):
        with s.few(n): s.rod(p0, p1, r, mat, n=n, caps=False, **kw)

    def cable(s, pts, r=0.13, mat='sheath', upto=0, steps=4):
        with s.few(3): s.pipe(pts, r, mat, n=4, steps=steps, upto=upto)

    def cover(s, poly, y0, y1, mat, bev=0.7, corner=0.8, side=1, **kw):
        """cast cover with a soft rim on the plane y = y0, outwards to y1 (side -1: the same on the right)"""
        p = rounded(poly, corner, 3); d = np.linalg.norm(np.roll(p, -1, 0) - p, axis=1); a = np.r_[0, np.cumsum(d)]; t = np.arange(16) / 16 * a[-1]; q = np.vstack([p, p[:1]]); p = np.column_stack([np.interp(t, a, q[:, 0]), np.interp(t, a, q[:, 1])])
        if K.geo.poly_area(p) < 0: p = p[::-1]
        c = p.mean(0); e = np.ptp(p, 0).min() / 2; lp = [np.column_stack([c[0] + (p[:, 0] - c[0]) * (1 - i / e), np.full(16, side * y), c[1] + (p[:, 1] - c[1]) * (1 - i / e)]) for i, y in ((0, y0), (0, y1 - bev), (bev * 0.3, y1 - bev * 0.3), (bev, y1))]
        s.loft(lp, mat, caps=(1, 1), rows=(1, 3), cols=(2, 2), sa=40.0, **kw)

    def spring(s, p0, p1, R_, r, coils, mat='spring', per=6):
        """a real helix at LOD0, a sleeve further away"""
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float); L = np.linalg.norm(p1 - p0); t = np.linspace(0, 1, coils * per + 1); a = 2 * np.pi * coils * t; q = R_ * (0.66 if s.lod == 0 else 1.0)
        with s.at(p0, K.geo.look_frame(p1 - p0)):
            with s.few(3): s.pipe(np.column_stack([t * L, R_ * np.cos(a), R_ * np.sin(a)]), r, mat, n=4, steps=1, caps=False, upto=0)
            s.turn([(0, 0), (0, q), (L, q), (L, 0)], mat, 8, upto=2)

    def bellows(s, p0, p1, r0, r1, folds, mat='rubber', n=11, dip=0.72):
        L = np.linalg.norm(np.subtract(p1, p0)); q = [(0, 0), (0, r0)]
        for i in range(folds): a = (i + 0.5) / folds; r = r0 + (r1 - r0) * a; q += [(L * (i + 0.12) / folds, r * dip), (L * a, r)]
        if s.lod: q = [(x, r0 * 0.93 if x == 0 and y else r1 * 0.93 if y else 0) for x, y in q]          # further away: a plain sleeve
        with s.at(p0, K.geo.look_frame(np.subtract(p1, p0))): s.turn(q + [(L, r1 * dip), (L, 0)], mat, n, upto=2, sa=75.0)

    def crescent(s, c, R_, a0, a1, half, drop, mat, th=0.14, n=12, up=0.0, **kw):
        """mudguard: a bowed sheet of real thickness along the arc a0..a1 (degrees from +x, over the top) round c; the rims are rolled"""
        n = (n, max(4, n // 2), 5)[min(s.lod, 2)]; t = np.linspace(-1, 1, 5); o = np.column_stack([-drop * np.abs(t) ** 2.4, t * half]); i = np.column_stack([-drop * np.abs(t[::-1]) ** 2.4 - th, t[::-1] * (half - th)])
        sec = np.vstack([o, [[-drop - 0.22, half + 0.06], [-drop - 0.30, half - th]], i[1:-1], [[-drop - 0.30, -half + th], [-drop - 0.22, -half - 0.06]]])
        a = np.radians(np.linspace(a0, a1, n + 1)); g = np.linspace(0, 1, n + 1); pts = np.column_stack([c[0] + (R_ + up * g ** 2) * np.cos(a), np.full(n + 1, c[1]), c[2] + (R_ + up * g ** 2) * np.sin(a)])
        s.pipe(pts, 1, mat, steps=1, sec=sec, up=(0, 1, 0), upto=2, **kw)


class _Few:
    def __init__(s, k, n): s.k, s.n = k, n
    def __enter__(s): s.old = s.k.min_sides; s.k.min_sides = min(s.n, s.old)
    def __exit__(s, *a): s.k.min_sides = s.old


def oval(cz, hy, zt, zb, p=2.6, n=24, x=0.0):
    """outline across the bike at x: half width hy, from zb to zt, superellipse of power p"""
    t = np.arange(n) * 2 * np.pi / n; f = lambda v: np.sign(v) * np.abs(v) ** (2 / p); zz = f(np.sin(t)); return np.column_stack([np.full(n, x), hy * f(np.cos(t)), np.where(zz > 0, cz + zz * (zt - cz), cz + zz * (cz - zb))])


# ---------------------------------------------------------------- the wheel: round the y axis, hub at 0
def wheel(k, r, hub_r, tw=1.65, ribs=4):
    rr = 9.45; h = r - rr; rep = 6
    with k.use(spin=1):
        with k.tag('tyre'):
            prof = [(-1.05, rr - 0.1), (-tw * 0.97, rr + 0.34 * h), (-tw, rr + 0.60 * h), (-tw * 0.80, rr + 0.83 * h), (-tw * 0.40, rr + 0.965 * h), (0, r), (tw * 0.40, rr + 0.965 * h), (tw * 0.80, rr + 0.83 * h), (tw, rr + 0.60 * h), (tw * 0.97, rr + 0.34 * h), (1.05, rr - 0.1)]
            k.ring(prof, 'tyre', 42, rep, open_last=True, upto=2, bump=lambda c, y: (0.10 if (c + (y > 5)) % 2 else -0.06) if y in (2, 3, 7, 8) else 0.0)
        with k.tag('rim'):
            k.ring([(-1.12, rr + 0.32), (-1.22, rr + 0.20), (-0.95, rr - 0.50), (0, rr - 0.80), (0.95, rr - 0.50), (1.22, rr + 0.20), (1.12, rr + 0.32)], 'rim', 42, rep, open_last=True, upto=2, sa=40.0)
        with k.tag('hub'):
            q = [(-1.95, 0.5), (-1.95, hub_r * 0.62), (-1.62, hub_r * 0.88), (-1.62, hub_r), (-1.30, hub_r)]
            d_ = 0.88 if k.lod == 0 else 0.97
            for i in range(ribs): a = -0.9 + 1.8 * i / max(ribs - 1, 1); q += [(a - 0.18, hub_r * d_), (a, hub_r * 0.99), (a + 0.18, hub_r * d_)]
            q += [(1.30, hub_r), (1.62, hub_r), (1.62, hub_r * 0.88), (1.95, hub_r * 0.62), (1.95, 0.5)]
            k.turn(q, 'alloy', 17, axis='y', upto=2); k.rod((0, -2.1, 0), (0, 2.1, 0), 0.62, 'steel', n=8, upto=1)
        with k.tag('spokes'):
            l = min(k.lod, 2); n = (36, 18, 8)[l]; rad = (0.085, 0.13, 0.20)[l]
            for i in range(n):
                sd = 1 if i % 2 else -1; lean = (1 if (i // 2) % 2 else -1) * np.radians(58); a = 2 * np.pi * i / n; b = a + lean
                with k.inst('spoke'): k.wire((np.cos(b) * hub_r * 0.95, sd * 1.46, np.sin(b) * hub_r * 0.95), (np.cos(a) * (rr - 0.68), sd * 0.30, np.sin(a) * (rr - 0.68)), rad, 'steel', upto=2)


def brake_plate(k, c, hub_r, side, lever=150.0):
    """the still half of a drum brake beside the hub, with cam lever and spindle nut. Returns the lever's end"""
    x, _, z = c; a = np.radians(lever); p = V3(np.cos(a) * hub_r * 0.62, 0, np.sin(a) * hub_r * 0.62); e = p + V3(np.cos(a - 0.5), 0, np.sin(a - 0.5)) * 2.6
    with k.at((x, 0, z)), k.tag('brake'), (k.mirror() if side < 0 else k.at()):
        k.turn([(2.02, hub_r * 0.98), (2.18, hub_r * 0.98), (2.42, hub_r * 0.78), (2.42, 1.1), (2.75, 0.9), (2.75, 0)], 'alloy', 20, axis='y', upto=1, sa=40)
        k.rod(p + (0, 2.3, 0), p + (0, 3.0, 0), 0.36, 'steel', n=8, upto=0); k.pipe([p + (0, 2.85, 0), e + (0, 2.85, 0)], 1, 'steel', steps=1, sec=rect(-0.10, -0.32, 0.10, 0.32), up=(0, 1, 0), upto=0)
    return V3(x + e[0], side * 2.95, z + e[2])


# ---------------------------------------------------------------- fork, bar, lamps (body space; build.py moves them to the pivot)
def fork_legs(k, g, zy0, zy1, gaiter, shroud='paint', leg=3.55, sl=1.0, folds=9):
    """zy0, zy1: heights of the yokes along the legs; gaiter = (from, to) of the bellows along the legs"""
    with k.at(g.front, g.RF), k.tag('legs'):
        for s_ in S:
            with (k.mirror() if s_ < 0 else k.at()), k.inst('leg'):
                k.turn([(-1.15, 0), (-1.15, 0.7), (-0.8, 0.98), (0.9, sl + 0.05), (1.3, sl), (gaiter[0] - 0.85, sl), (gaiter[0] - 0.8, sl + 0.16), (gaiter[0] + 0.2, sl + 0.16), (gaiter[0] + 0.2, 0)], 'alloy', 14, axis='z', c=(0, leg, 0), upto=2)
                k.bellows((0, leg, gaiter[0]), (0, leg, gaiter[1]), 1.28, 1.34, folds)
                k.turn([(gaiter[1] - 0.2, 0), (gaiter[1] - 0.2, 1.36), (gaiter[1] + 0.35, 1.36), (gaiter[1] + 0.45, 1.24), (zy1 + 0.1, 1.24), (zy1 + 0.1, 0)], shroud, 14, axis='z', c=(0, leg, 0), upto=2)
                k.turn([(zy1 + 0.7, 0), (zy1 + 0.7, 0.62), (zy1 + 1.15, 0.62), (zy1 + 1.3, 0.4), (zy1 + 1.3, 0)], 'steel', 6, axis='z', c=(0, leg, 0), upto=0)
                k.rod((0, leg + 0.6, 0), (0, leg + 1.45, 0), 0.55, 'steel', n=6, upto=0, bev=0.1)
        k.rod((0, -4.6, 0), (0, 4.6, 0), 0.36, 'steel', n=8, upto=1)
        for y in S: k.rod((0, y * 2.0, 0), (0, y * 2.65, 0), 0.7, 'steel', n=10, upto=0)
        o = -g.off; Y = [(o - 1.35, -1.2), (o - 1.35, 1.2), (-1.35, leg + 0.7), (-0.6, leg + 1.5), (0.8, leg + 1.5), (1.5, leg + 0.5), (1.4, 1.2), (1.4, -1.2), (1.5, -leg - 0.5), (0.8, -leg - 1.5), (-0.6, -leg - 1.5), (-1.35, -leg - 0.7)]
        k.ext(Y, zy0, zy0 + 1.0, 'black', 'z', bev=0.18, upto=1); k.ext(Y, zy1, zy1 + 0.8, 'black', 'z', bev=0.18, upto=2)
        k.turn([(zy1 + 0.7, 0), (zy1 + 0.7, 1.05), (zy1 + 1.2, 1.05), (zy1 + 1.35, 0.8), (zy1 + 1.35, 0)], 'chrome', 6, axis='z', c=(o, 0, 0), upto=0)
        k.turn([(zy0 - 0.5, 0), (zy0 - 0.5, 0.9), (zy0 + 0.1, 1.1), (zy0 + 0.1, 0)], 'steel', 10, axis='z', c=(o, 0, 0), upto=0)


def bar(k, g, base, rise=0.4):
    """handlebar, grips where the poses hold them, both levers with perches, switch boxes, clamps. Returns the lever joints"""
    x, y0, z = g.grip; b = np.asarray(base, float); out = {}
    with k.tag('bar'):
        half = [(b[0], 2.6, b[2]), (b[0] + 0.1, 4.6, b[2] + 0.5), (x + 0.9, 8.0, z + rise), (x + 0.35, 10.6, z + 0.12), (x, 14.5, z), (x - 0.35, 18.2, z - 0.05)]
        k.pipe([(p[0], -p[1], p[2]) for p in half[::-1]] + half, 0.44, 'chrome', n=9, steps=2, upto=2)
        for s_ in S:
            with (k.mirror() if s_ < 0 else k.at()):
                with k.inst('grip'), k.at((x + 0.27, 11.5, z), K.geo.look_frame(V3(-0.62, 6.8, -0.05))): k.turn([(0, 0), (0, 0.92), (0.3, 0.92), (0.4, 0.68), (6.3, 0.68), (6.5, 0.82), (6.95, 0.7), (6.95, 0)], 'grip', 12, upto=2)
                with k.inst('lever'):
                    k.box(x + 0.0, 9.7, z - 0.55, x + 1.25, 10.9, z + 0.75, 'black', bev=0.15, upto=0); k.rod((x + 1.35, 10.3, z - 0.45), (x + 1.35, 10.3, z + 0.55), 0.42, 'steel', n=8, upto=0)
                    k.pipe([(x + 1.3, 10.0, z + 0.05), (x + 1.75, 11.6, z), (x + 2.15, 14.0, z - 0.1), (x + 1.85, 16.4, z - 0.2), (x + 1.75, 17.5, z - 0.22)], 1, 'lever', steps=2, sec=[(-0.30, 0), (-0.18, -0.14), (0.18, -0.14), (0.30, 0), (0.18, 0.14), (-0.18, 0.14)], up=(0, 0, 1), upto=1)
                    k.turn([(-0.36, 0), (-0.25, 0.25), (0, 0.36), (0.25, 0.25), (0.36, 0)], 'lever', 7, c=(x + 1.75, 17.6, z - 0.22), upto=0)
                k.box(b[0] - 0.85, 1.6, b[2] - 1.6, b[0] + 0.85, 2.7, b[2] + 0.75, 'alloy', bev=0.2, upto=1)          # clamps
                out[s_] = V3(x + 1.0, s_ * 9.6, z + 0.1)
        k.box(x - 0.45, 8.0, z - 0.75, x + 1.35, 9.5, z + 1.05, 'black', bev=0.25, upto=1); k.box(x - 0.75, 8.4, z + 0.2, x - 0.35, 8.9, z + 0.7, 'red', bev=0.08, upto=0)          # lights and horn
        k.box(x - 0.45, -10.0, z - 0.75, x + 0.95, -8.7, z + 0.85, 'black', bev=0.25, upto=1)
    return out


def mirror(k, root, eye, r, yaw):
    root, eye = np.asarray(root, float), np.asarray(eye, float); s_ = np.sign(eye[1])
    with k.tag('mirrors'):
        k.pipe([root, root + (0.2, 0.2 * s_, 1.8), eye + (1.3, -1.4 * s_, -2.6), eye + (0.85, 0, -0.5)], 0.17, 'chrome', n=6, steps=2, upto=1)
        with k.at(eye, R('z', yaw) @ R('y', -4)):
            k.turn([(-0.10, r - 0.18), (-0.22, r - 0.05), (-0.22, r + 0.04), (0.1, r + 0.06), (0.75, r * 0.7), (1.0, 0)], 'black', 16, upto=1); k.turn([(-0.10, 0), (-0.10, r - 0.1)], 'mirror', 16, upto=1)


def headlamp(k, c, r, mat='paint', deep=4.4):
    with k.at(c), k.tag('lamp'):
        k.turn([(-deep, 0), (-deep * 0.95, r * 0.40), (-deep * 0.68, r * 0.78), (0.1, r)], mat, 22, upto=2); k.turn([(-0.02, r - 0.1), (-0.02, r + 0.20), (0.35, r + 0.28), (0.72, r - 0.12), (0.62, r - 0.22)], 'chrome', 22, upto=2)
        k.turn([(0.60, r - 0.14), (0.92, r * 0.62), (1.05, r * 0.25), (1.06, 0)], 'lens', 22, upto=2, sa=80); k.box(-0.3, -0.35, r + 0.05, 0.5, 0.35, r + 0.42, 'steel', bev=0.1, upto=0)


def blinker(k, root, c, yaw=0, mat='amber'):
    """turn signal on its stalk, glass to the front (yaw 180: to the rear)"""
    k.rod(root, c, 0.24, 'black', n=6, upto=1)
    with k.at(c, R('z', yaw)), k.inst('blink'): k.turn([(-1.0, 0), (-0.8, 0.95), (0.33, 1.25)], 'black', 12, upto=1); k.turn([(0.30, 1.22), (0.85, 0.85), (1.05, 0)], mat, 12, upto=1)


def dial(k, c, r, tilt, deep=1.5):
    with k.at(c, R('y', -tilt)), k.tag('dials'):          # looks up and back at the rider
        k.turn([(-deep, 0), (-deep, r * 0.7), (-deep * 0.7, r * 0.95), (0, r), (0.18, r + 0.04), (0.22, r - 0.12), (0.1, r - 0.2)], 'black', 16, axis='z', upto=1); k.turn([(0.10, r - 0.18), (0.10, 0)], 'dial', 16, axis='z', upto=1)


# ---------------------------------------------------------------- engine and springs
def fins(k, base, tilt, sizes, pitch, core, th=0.17):
    """finned cylinder and head: sizes = [(half length, half width)] from the bottom up; fewer and thicker fins at LOD1, LOD2. Returns the top"""
    with k.at(base, R('y', tilt)), k.tag('fins'):
        L = pitch * len(sizes); c_ = core if k.lod < 2 else sizes[-1][0] * 0.96; k.turn([(-0.6, 0), (-0.6, c_), (L, c_), (L, 0)], 'fin', 12 if k.lod < 2 else 20, axis='z', ph=22, upto=2); st = (1, 2, 1)[min(k.lod, 2)]; seen = set()
        # LOD2: only the core, as thick as the fins, with the shade between them
        for i, (a, b) in enumerate(sizes):
            if i % st and a in seen: continue
            seen.add(a)
            with k.inst('fin%g' % a): k.ext(rounded(rect(-a, -b, a, b), min(a, b) * 0.42, 2 if k.lod == 0 else 1), i * pitch, i * pitch + (th, th * 2.2, th)[min(k.lod, 2)], 'fin', 'z', bev=0, upto=1 if i % st == 0 else -1, sa=40)
    return V3(*base) + R('y', tilt) @ V3(0, 0, L)


def shock(k, p0, p1, cover=0.0, mat='spring'):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); d = p1 - p0; L = np.linalg.norm(d); d /= L; at = lambda t: p0 + d * t; e = L - 0.9 - cover
    with k.tag('shocks'):
        for q in (p0, p1): k.rod(q - (0, 0.75, 0), q + (0, 0.75, 0), 0.62, 'rubber', n=10, upto=0); k.rod(q - (0, 0.95, 0), q + (0, 0.95, 0), 0.34, 'steel', n=6, upto=0)
        k.rod(at(0.3), at(3.4), 0.78, 'black', n=10, upto=1); k.rod(at(3.2), at(3.7), 1.22, 'steel', n=12, upto=1, bev=0.1); k.spring(at(3.7), at(e), 0.98, 0.17, max(3, int(round((e - 3.7) / 1.4))), mat)
        k.rod(at(e - 0.1), at(L - 0.4), 1.24, 'black' if cover else 'steel', n=12, upto=2, bev=0.2)


def peg(k, p, y0, y1, r=0.72):
    with (k.mirror() if p[1] < 0 else k.at()), k.tag('pegs'), k.inst('peg%.1f' % y0):
        k.rod((p[0], y0 - 0.9, p[2]), (p[0], y1 - 0.2, p[2]), 0.42, 'steel', n=8, upto=1); k.turn([(y0, 0), (y0, r), (y1 - 0.5, r), (y1 - 0.25, r + 0.22), (y1, r + 0.18), (y1, 0)], 'grip', 10, axis='y', c=(p[0], 0, p[2]), upto=2)


def bag(k, x0, x1, z0, z1, y0, y1, side, mat='canvas', straps=2, lid=0.38):
    """saddle bag: a stuffed body, a flap over it, straps with buckles"""
    with (k.mirror() if side < 0 else k.at()), k.tag('bags'):
        hx, cx = (x1 - x0) / 2, (x0 + x1) / 2; n = 16; t = np.arange(n) * 2 * np.pi / n; f = lambda v, p: np.sign(v) * np.abs(v) ** (2 / p); w = y1 - y0
        def o(y, sx, a, b, p=6.0): return np.column_stack([cx + hx * sx * f(np.cos(t), p), np.full(n, y), (a + b) / 2 + (b - a) / 2 * f(np.sin(t), p)])
        k.loft([o(y0, 0.95, z0 + .3, z1 - .2), o(y0 + w * .2, 1.0, z0 + .05, z1), o(y0 + w * .55, 1.01, z0, z1), o(y0 + w * .85, 0.98, z0 + .25, z1 - .35), o(y1, 0.88, z0 + 1.2, z1 - 1.3)], mat, caps=(1, 1), rows=(2, 4))
        zz = z1 - (z1 - z0) * lid; P = [(y0 + 0.1, z1 + 0.05), (y0 + w * .3, z1 + 0.32), (y0 + w * .72, z1 + 0.18), (y1 - 0.25, z1 - 0.7), (y1 + 0.32, z1 - 2.0), (y1 + 0.30, zz)]          # the flap: a bent sheet
        k.pipe([(cx, a, b) for a, b in P], 1, mat, steps=2, sec=rect(-hx * 1.03, -0.12, hx * 1.03, 0.12), up=(0, 0.35, 1), upto=1)
        for i in range(straps):
            x = cx + hx * (0.0 if straps == 1 else (-0.55 + 1.1 * i))
            with k.inst('strap'):
                k.pipe([(x, a + 0.10, b + 0.12) for a, b in P[1:]] + [(x, y1 + 0.22, zz - 1.6), (x, y1 + 0.16, z0 + 2.6)], 1, 'strap', steps=1, sec=rect(-0.45, -0.07, 0.45, 0.07), up=(0, 0.35, 1), upto=0)
                k.box(x - 0.62, y1 + 0.24, zz - 0.95, x + 0.62, y1 + 0.52, zz + 0.1, 'steel', bev=0.08, upto=0)


def saddle(k, secs, mat='seat'):
    """secs: [(x, half width, top z, bottom z)] from the front; ends drawn in, a black pan below"""
    a, b = secs[0], secs[-1]; e = lambda q, dx, f: (q[0] + dx, q[1] * f, q[2] - (q[2] - q[3]) * 0.30, q[3] + 0.2); L = [e(a, 0.75, 0.62)] + list(secs) + [e(b, -0.75, 0.66)]
    with k.tag('seat'):
        k.loft([oval(zb + (zt - zb) * 0.48, w, zt, zb, 3.4, 16, x) for x, w, zt, zb in L], mat, rows=(2, 3)); k.loft([oval(zb - 0.15, w * 0.96, zb + 0.25, zb - 0.45, 5, 8, x) for x, w, zt, zb in secs], 'black', rows=(3, 9), cols=(1, 1), upto=1)
