"""Timber, bags, earth and rope for the mine props, as triangle soups with the map's own tiling materials (no baked texture: a beam 240 u long stays as sharp as a wedge).
Used by build_mine.py. Model space = Hammer space, units. Everything seeded. AI-generated (Claude) for skink52.
27 Dec 2026: Soup.wood ('old' grey timber of 1887, 'new' sawn in the war) turns every board material into that one; plate() makes flat pieces with any outline (turning plate); sweep() runs a rail section along any line."""
import math
import numpy as np
from scipy.spatial import ConvexHull

S = 'materials/models/tw/stock/'
MAT = {'boards': S + 'boards_trench.vmat', 'warm': S + 'boards_warm.vmat', 'dark': S + 'boards_dark.vmat', 'bark': S + 'bark_maple.vmat', 'hess': S + 'hessian.vmat', 'hess_b': S + 'hessian_b.vmat', 'hess_c': S + 'hessian_c.vmat',
       'mud': S + 'mud_brown.vmat', 'steel': S + 'steel.vmat', 'iron': S + 'paint_dark.vmat', 'rope': S + 'rope.vmat', 'canvas': S + 'canvas_dark.vmat', 'clay': 'materials/tw/mine/tw_mine_clay_prop.vmat', 'end': 'materials/tw/mine/tw_mine_log_end.vmat', 'end_old': 'materials/tw/mine/tw_mine_log_end_old.vmat',
       'rust': 'materials/tw/mine/tw_mine_rust.vmat', 'old': 'materials/tw/mine/tw_mine_wood_old.vmat', 'old_d': 'materials/tw/mine/tw_mine_wood_old_dark.vmat', 'new': 'materials/tw/mine/tw_mine_wood_new.vmat', 'new_d': 'materials/tw/mine/tw_mine_wood_new_dark.vmat',
       'check': 'materials/tw/mine/tw_mine_checker.vmat', 'grease': 'materials/tw/mine/tw_mine_grease.vmat', 'char': 'materials/tw/mine/tw_mine_char.vmat', 'glow': 'materials/tw/mine/tw_mine_bulb.vmat'}
ROWS = [(.008, .150), (.166, .240), (.258, .360), (.386, .505), (.522, .622), (.642, .892), (.915, .990)]      # clean board rows of the plank texture (v from the top), no joint inside
WOOD = {'old': {'boards': 'old', 'warm': 'old', 'dark': 'old_d', 'bark': 'old', 'end': 'end_old'}, 'new': {'boards': 'new', 'warm': 'new', 'dark': 'new_d'}, 'char': {'boards': 'char', 'warm': 'char', 'dark': 'char', 'bark': 'char', 'end': 'char'}}
T_U = 128.0                                      # units per texture width along the grain


def unit(v): v = np.asarray(v, float); return v / max(np.linalg.norm(v), 1e-9)
def rot(axis, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); return np.array({'x': [[1, 0, 0], [0, c, -s], [0, s, c]], 'y': [[c, 0, s], [0, 1, 0], [-s, 0, c]], 'z': [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis], float)
def smooth_noise(x, seed, n=4):
    """soft 1-D or n-D noise in -1..1 from a few sines, deterministic"""
    r = np.random.RandomState(seed); x = np.asarray(x, float); x = x[..., None] if x.ndim == 1 else x; o = 0
    for k in range(n): f = r.normal(size=x.shape[-1]) * (1 + k * .8); o = o + np.sin(x @ f + r.uniform(0, 6.28)) / (1 + k * .6)
    return o / 2.2


class Soup:
    def __init__(s, lod=0, wood=None): s.lod = lod; s.wood = WOOD.get(wood, {}); s.t = {}; s.hulls = []; s.R = np.eye(3); s.o = np.zeros(3); s.stack = []
    # ---- placing
    def at(s, o=(0, 0, 0), R=None): return _At(s, np.asarray(o, float), np.eye(3) if R is None else np.asarray(R, float))
    def put(s, mat, P, N, UV, F):
        """indexed mesh piece: P, N (n,3), UV (n,2), F (k,3)"""
        F = np.asarray(F, int).reshape(-1, 3); mat = s.wood.get(mat, mat)
        if not len(F): return
        P = np.asarray(P, float) @ s.R.T + s.o; N = np.asarray(N, float) @ s.R.T; q = P[F]; a = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1); F = F[a > 1e-5]
        if np.linalg.det(s.R) < 0: F = F[:, ::-1]
        s.t.setdefault(mat, []).append((P[F], N[F], np.asarray(UV, float)[F]))
    def hull(s, pts): s.hulls.append(np.asarray(pts, float) @ s.R.T + s.o)
    def box_hull(s, x0, y0, z0, x1, y1, z1): s.hull([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])
    def tris(s): return sum(len(a[0]) for v in s.t.values() for a in v)
    def bounds(s): P = np.concatenate([a[0].reshape(-1, 3) for v in s.t.values() for a in v]); return P.min(0), P.max(0)
    def mirror(s):
        """the same thing for the other side (x -> -x)"""
        q = Soup(s.lod); q.wood = s.wood; M = np.array([-1., 1, 1])
        q.t = {m: [((P * M)[:, ::-1], (N * M)[:, ::-1], U[:, ::-1]) for P, N, U in v] for m, v in s.t.items()}; q.hulls = [h * M for h in s.hulls]; return q

    # ---- timber
    def beam(s, a, b, w, h, up=(0, 0, 1), mat='boards', seed=0, bev=.55, warp=.5, ends=True, segs=None, tw=0.0):
        """sawn timber from a to b, w wide and h high (h along up), edges chamfered, a little warped"""
        r = np.random.RandomState(abs(int(seed)) * 7919 % 4000000007 + 13); a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); d = (b - a) / max(L, 1e-6); u = np.asarray(up, float); u = u - d * (u @ d)
        if np.linalg.norm(u) < 1e-3: u = np.cross(d, (1, 0, .01)); u -= d * (u @ d)
        u = unit(u); v = np.cross(d, u); bev = 0 if s.lod or bev < .05 else min(bev, w * .3, h * .3); n = segs or (1 if s.lod or L < 40 else max(1, int(L / 45)))
        x, y = w / 2, h / 2
        prof = [(-x, -y), (x, -y), (x, y), (-x, y)] if not bev else [(-x + bev, -y), (x - bev, -y), (x, -y + bev), (x, y - bev), (x - bev, y), (-x + bev, y), (-x, y - bev), (-x, -y + bev)]
        prof = np.array(prof); m = len(prof); t = np.linspace(0, 1, n + 1); ph = r.uniform(0, 6.28, 2); am = warp * min(1, L / 90)
        off = np.stack([np.sin(t * 3.1 + ph[0]) * am * np.sin(np.pi * t), np.sin(t * 2.7 + ph[1]) * am * np.sin(np.pi * t)], 1) if n > 1 else np.zeros((n + 1, 2)); u0 = r.uniform(0, 1); row = r.permutation(len(ROWS)); k = 0
        for i in range(m):
            p, q = prof[i], prof[(i + 1) % m]; e = q - p; wide = np.linalg.norm(e); nr = np.array([e[1], -e[0]]) / max(wide, 1e-9)
            lo, hi = ROWS[row[k % len(ROWS)]] if wide > bev * 1.6 else (.30, .33)
            if wide > bev * 1.6: k += 1
            if wide > 11 and wide > bev * 2: lo, hi = ROWS[5]
            span = min(hi - lo, wide / 64.0 * 1.15); c = r.uniform(lo, hi - span) if hi - lo > span else lo; P, U = [], []
            for j in range(n + 1):
                g = off[j]
                for z, vv in ((p, c), (q, c + span)): P.append(a + d * (L * t[j]) + v * (z[0] + g[0]) + u * (z[1] + g[1])); U.append((u0 + L * t[j] / T_U, vv))
            N = np.tile(v * nr[0] + u * nr[1], (len(P), 1)); F = []
            for j in range(n): o = 2 * j; F += [(o, o + 1, o + 3), (o, o + 3, o + 2)]
            s.put(mat, P, N, U, _face(P, F, N))
        if ends:
            for e, sg in ((a, -1), (b, 1)):
                P = [e + v * z[0] + u * z[1] for z in prof]; U = [(z[0] / 40 + .3, .70 + z[1] / 90) for z in prof]; N = np.tile(d * sg, (m, 1)); s.put(mat, P, N, U, _face(P, [(0, i, i + 1) for i in range(1, m - 1)], N))
    def log(s, a, b, r0, r1=None, seed=0, n=None, bend=1.0, mat='bark', peeled=False, ends=True, split=0.0):
        """round pit prop with the bark on; split: the far end is torn into splinters that long"""
        r = np.random.RandomState(abs(int(seed)) * 104729 % 4000000007 + 7); r1 = r0 if r1 is None else r1; a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); d = (b - a) / L; u = np.cross(d, (.31, .95, .02)); u = unit(u); v = np.cross(d, u)
        n = n or (12, 8, 5, 4)[s.lod]; m = (max(2, int(L / 26)), 2, 1, 1)[s.lod]; t = np.linspace(0, 1, m + 1); th = np.linspace(0, 2 * np.pi, n + 1); ph = r.uniform(0, 6.28, 4); u0, v0 = r.uniform(0, 1, 2); P, N, U = [], [], []; rep = max(1, round(2 * np.pi * r0 / 40)); peel = s.wood.get(mat, mat) != 'bark'
        for j in range(m + 1):
            c = a + d * L * t[j] + (u * math.sin(t[j] * 3 + ph[0]) + v * math.sin(t[j] * 2.3 + ph[1])) * bend * math.sin(math.pi * t[j]); rr = r0 + (r1 - r0) * t[j] + .22 * math.sin(t[j] * 9 + ph[2])
            for i in range(n + 1): q = th[i % n]; k = rr * (1 + (.09 if peel else .05) * math.sin(3 * q + ph[3])); e = u * math.cos(q) + v * math.sin(q); P.append(c + e * k); N.append(e); U.append((u0 + i / n * rep * .5, v0 + L * t[j] / 150) if not peel else (u0 + L * t[j] / T_U, .655 + .22 * abs(1 - 2 * i / n)))          # peeled: the grain runs along, out and back over one wide board row, so no seam
        F = [];
        for j in range(m):
            for i in range(n): o = j * (n + 1) + i; F += [(o, o + 1, o + n + 2), (o, o + n + 2, o + n + 1)]
        s.put(mat, P, N, U, _face(P, F, N)); tip = P[-(n + 1):]
        if ends:
            for e, rr, sg, cc in ((a, r0, -1, P[:n]), (b, r1, 1, P[-(n + 1):-1])):
                if sg > 0 and split: continue
                Q = [np.mean(cc, 0)] + list(cc); W = [(.5, .5)] + [(.5 + .48 * math.cos(th[i]), .5 + .48 * math.sin(th[i])) for i in range(n)]; M_ = np.tile(d * sg, (n + 1, 1)); s.put('end', Q, M_, W, _face(Q, [(0, i + 1, (i + 1) % n + 1) for i in range(n)], M_))
        if split:
            Q = [np.mean(tip[:-1], 0) - d] + list(tip); s.put('warm', Q, np.tile(d, (n + 2, 1)), [(.13, .66)] + [(.13 + .03 * math.cos(6.283 * i / n), .66 + .03 * math.sin(6.283 * i / n)) for i in range(n + 1)], _face(Q, [(0, i + 1, i + 2) for i in range(n)], np.tile(d, (n + 2, 1))))          # the broken wood behind the splinters
            for i in range(n):
                x, y = tip[i], tip[(i + 1) % n]; z = (x + y) / 2 + d * split * r.uniform(.2, 1) + (b - (x + y) / 2) * r.uniform(.1, .8); nn = unit(np.cross(y - x, z - x)); nn = nn if nn @ ((x + y) / 2 - b) > 0 else -nn
                s.put('warm', [x, y, z], [nn] * 3, [(.1, .7), (.16, .7), (.13, .72 + split / 90)], _face([x, y, z], [(0, 1, 2)], [nn] * 3)); s.put('warm', [y, x, b - d * 2, z], [-nn] * 4, [(.1, .7), (.16, .7), (.12, .6), (.13, .8)], [(0, 1, 3)] if np.cross(x - y, z - y) @ -nn > 0 else [(1, 0, 3)])
    def plank(s, a, b, w, t, up, mat='boards', seed=0, jag=(0, 0)):
        """board from a to b, w wide, t thick along up (its face normal); jag: length of torn ends (at a, at b)"""
        s.beam(a, b, w, t, up, mat, seed, bev=.18 if t > 1.2 else 0, warp=.35)
        d = unit(np.asarray(b, float) - a); f = unit(up); q = np.cross(d, f); r = np.random.RandomState(abs(int(seed)) + 5)
        for e, sg, j in ((np.asarray(a, float), -1, jag[0]), (np.asarray(b, float), 1, jag[1])):
            if not j or s.lod > 1: continue
            for k in range(3): o = r.uniform(-.34, .34) * w; ww = w * r.uniform(.14, .28); s.beam(e + q * o - d * sg * 2, e + q * (o * .9) + d * sg * r.uniform(.3, 1) * j, ww, t * .8, up, mat, seed + 30 + k, bev=0, warp=0)
    def staple(s, a, b, n, seed=0):
        """iron dog across a joint: a flat bar with its two ends driven in; n = the way it faces"""
        if s.lod > 0: return
        a, b, n = np.asarray(a, float), np.asarray(b, float), unit(n); s.beam(a + n * .35, b + n * .35, .9, .5, n, 'rust', seed, bev=0, warp=0)
        for e in (a, b): s.beam(e - n * .8, e + n * .6, .9, .5, unit(b - a), 'rust', seed, bev=0, warp=0)
    def nails(s, pts, n, seed=0):
        if s.lod > 0: return
        n = unit(n); u = unit(np.cross(n, (.3, .2, .9))); v = np.cross(n, u)
        for p in np.asarray(pts, float): q = [p + u * .32 + n * .06, p + v * .32 + n * .06, p - u * .32 + n * .06, p - v * .32 + n * .06]; s.put('rust', q, [n] * 4, [(.1, .1), (.12, .1), (.12, .12), (.1, .12)], _face(q, [(0, 1, 2), (0, 2, 3)], [n] * 4))

    # ---- sandbags
    def bag(s, c, yaw, L=20.0, W=10.0, H=5.6, seed=0, pitch=0.0, roll=0.0, squash=.25, mat=None, belly=False):
        """a filled bag lying on z = c[2]; belly False leaves its underside out while the bag lies low (over 34 a man on his knees looks under it)"""
        r = np.random.RandomState(abs(int(seed)) * 31 % 4000000007 + 3); nu, xs = ((10, (-1, -.93, -.74, -.28, .28, .74, .93, 1)), (8, (-1, -.84, 0, .84, 1)), (6, (-1, -.7, .7, 1)), (4, (-.86, .86)))[s.lod]; nv = len(xs) - 1; mat = mat or ('hess', 'hess', 'hess', 'hess_b', 'hess_b', 'hess_b', 'hess_c', 'hess_c')[r.randint(8)]; tie = r.randint(2) * 2 - 1; ph = r.uniform(0, 6.28, 5); uo = r.uniform(0, 1, 2)
        P, U = [], []
        for j in range(nv + 1):
            x = xs[j]; e = 1 - abs(x) ** 3.6; k = .38 + .62 * max(e, 0) ** .55; nk = 1 - .45 * max(0, (x * tie - .74) / .26) ** 1.5
            for i in range(nu + 1):
                q = 2 * math.pi * i / nu; cs, sn = math.cos(q), math.sin(q); y = math.copysign(abs(cs) ** .66, cs); z = math.copysign(abs(sn) ** .72, sn); lm = 1 + .055 * math.sin(3.1 * x + 2 * q + ph[0]) + .04 * math.sin(5 * x - 3 * q + ph[1])
                P.append((x * L / 2 * (1 + .04 * math.sin(q + ph[2])), y * W / 2 * k * nk * lm * (1 + squash * .18 * (1 - z * z)), H / 2 * (1 - squash * .3) * (1 + (z * k * nk * lm if z > 0 else z * .92 * min(1, k + .15))) + .5 * math.sin(2.4 * x + ph[3]))); U.append((uo[0] + (x * L / 2) / 26, uo[1] + i / nu * (2 * W + 2 * H) / 26))
        P = np.array(P); F = []
        for j in range(nv):
            for i in range(nu):
                if not (belly or c[2] > 34) and s.lod < 3 and math.sin(2 * math.pi * (i + .5) / nu) < -.86: continue
                o = j * (nu + 1) + i; F += [(o, o + nu + 1, o + nu + 2), (o, o + nu + 2, o + 1)]
        cen = np.array([0, 0, H / 2]); n0 = len(P); Q = [np.array([-L / 2 * 1.02, 0, H * .42]), np.array([L / 2 * 1.02, 0, H * .42])]; P = np.vstack([P, Q]); U += [(uo[0] - L / 52, uo[1]), (uo[0] + L / 52, uo[1])]
        for i in range(nu): F += [(n0, i, i + 1), (n0 + 1, nv * (nu + 1) + i + 1, nv * (nu + 1) + i)]
        F = np.array(F); N = _normals(P, F, cen, weld=[(j * (nu + 1), j * (nu + 1) + nu) for j in range(nv + 1)]); R = rot('z', yaw) @ rot('y', pitch) @ rot('x', roll); s.put(mat, P @ R.T + c, N @ R.T, U, _face(P @ R.T, F, N @ R.T))
    def bagwall(s, L, H, seed=0, two=True, batter=.035, hole=None):
        """free-standing wall of bags along x, faces +y and -y, 22 to 24 deep: stretchers on both faces, header courses between, ragged top. hole (x0, x1, z0, z1): a peek hole right through, boxed with planks; the hulls leave it open too"""
        r = np.random.RandomState(seed); z = 0.0; k = 0; h = 6.9; hx0, hx1, hz0, hz1 = hole or (0, 0, 1e9, 1e9); q0, q1 = hx0 - 2.2, hx1 + 2.2
        def spans(a, b, z_):
            """what a hole leaves of a stretch of a course"""
            if not (z_ + h > hz0 - 1.4 and z_ < hz1 + 1.2) or b <= q0 or a >= q1: return [(a, b)]
            return [v for v in ((a, min(b, q0)), (max(a, q1), b)) if v[1] - v[0] > 5]
        while z < H - h * .8:
            hd = k % 3 == 2; sq = .42 * (1 - z / H); hh = h * (1 - sq * .3) - .95; in_ = z * batter; zz = z
            if hole and hz1 - 3 < z < hz1 + 1.6: zz = max(z, hz1 + 1.5)          # the course over the hole lies on its board
            if hd:
                for a, b in spans(-L / 2, L / 2, z):
                    n = max(1, int(round((b - a) / 11.6))); st = (b - a) / n
                    for i in range(n):
                        if s.lod == 3 and i % 2: continue
                        s.bag((a + (i + .5) * st, r.uniform(-.7, .7), zz if hole and a < hx0 < b else z), 90 + r.uniform(-5, 5) + 180 * r.randint(2), 23.2 - in_ * 2, st * 1.06, h, seed * 997 + k * 61 + i, r.uniform(-2, 2), r.uniform(-3, 3), sq)
            else:
                n = max(2, int(round(L / 22.0))); st = L / n; sh = st / 2 if k % 3 == 1 else 0
                for sd in (-1, 1):
                    for i in range(n + (sh > 0)):
                        for x0, x1 in spans(max(-L / 2 + i * st - sh, -L / 2), min(-L / 2 + (i + 1) * st - sh, L / 2), z):
                            if x1 - x0 < 5: continue
                            s.bag(((x0 + x1) / 2, sd * (6.2 - in_) + r.uniform(-.5, .5), z), r.uniform(-4.5, 4.5) * min(1, (x1 - x0) / 20) + 180 * r.randint(2), (x1 - x0) * r.uniform(.96, 1.03), 11.8, h * r.uniform(.94, 1.08), seed * 991 + k * 67 + i + (sd > 0) * 31 + (x0 > hx0) * 7 * (hole is not None), r.uniform(-2, 2), r.uniform(-4, 4), sq)
            z += hh; k += 1
        for i in range(max(1, int(L / 27))):                 # the last bags, thrown on anyhow
            if s.lod < 3 and r.rand() < .8: s.bag((-L / 2 + 13 + i * 27 + r.uniform(-4, 4), r.uniform(-3, 3), z - .2), r.uniform(-40, 40), 20, 10.4, h, seed * 983 + i, r.uniform(-4, 4), r.uniform(-5, 5), .1)
        if not hole:
            s.beam((-L / 2 + 4, 0, (H - 7) / 2), (L / 2 - 4, 0, (H - 7) / 2), 9, H - 7, mat='hess_c', bev=0, warp=0, seed=seed)          # the filling: no daylight between the bags
            s.box_hull(-L / 2, -11.5, 0, L / 2, 11.5, H); return
        for a, b, z0, z1 in ((-L / 2 + 4, q0, 0, H - 7), (q1, L / 2 - 4, 0, H - 7), (q0, q1, 0, hz0 - 1.7), (q0, q1, hz1 + 1.7, H - 6)):
            if z1 - z0 > 1: s.beam((a, 0, (z0 + z1) / 2), (b, 0, (z0 + z1) / 2), 9, z1 - z0, mat='hess_c', bev=0, warp=0, seed=seed)
        for z_, sg in ((hz0 - .8, -1), (hz1 + .8, 1)): s.plank((hx0 - 2.4, 0, z_), (hx1 + 2.4, 0, z_), 25.5, 1.6, (0, 0, 1), 'boards', seed + 5 + sg)          # the box: a sill, a board over it, two sides
        for x_ in (hx0 - .8, hx1 + .8): s.plank((x_, 0, hz0), (x_, 0, hz1), 25.0, 1.6, (1, 0, 0), 'dark', seed + int(x_) + 40)
        for a, b, z0, z1 in ((-L / 2, hx0, 0, H), (hx1, L / 2, 0, H), (hx0, hx1, 0, hz0), (hx0, hx1, hz1, H)): s.box_hull(a, -12, z0, b, 12, z1)

    # ---- earth, rope, iron
    def heap(s, rx, ry, h, seed=0, n=None, mat='mud', pw=1.4, rough=.16, cut=None, uv=70.0):
        """spoil heap on z = 0; cut(x, y) -> height factor"""
        n = n or (15, 10, 6, 4)[s.lod]; X, Y = np.meshgrid(np.linspace(-1, 1, n + 1), np.linspace(-1, 1, n + 1), indexing='ij'); q = np.stack([X * np.sqrt(1 - Y * Y / 2), Y * np.sqrt(1 - X * X / 2)], -1); rr = np.linalg.norm(q, axis=-1); nz = smooth_noise(q.reshape(-1, 2) * 2.3, seed, 6).reshape(rr.shape); nf = smooth_noise(q.reshape(-1, 2) * 6.5, seed + 1, 6).reshape(rr.shape)
        ed = 1 + .13 * smooth_noise(np.stack([np.cos(np.arctan2(q[..., 1], q[..., 0])), np.sin(np.arctan2(q[..., 1], q[..., 0]))], -1).reshape(-1, 2) * 1.6, seed + 2, 4).reshape(rr.shape)
        Z = h * np.clip(1 - rr ** pw, 0, 1) * (1 + rough * nz + rough * .5 * nf) - 1.5 * (rr > .98)
        if cut is not None: Z = Z * cut(q[..., 0] * rx, q[..., 1] * ry)
        P = np.stack([q[..., 0] * rx * ed, q[..., 1] * ry * ed, Z], -1).reshape(-1, 3); a = (np.arange(n)[:, None] * (n + 1) + np.arange(n)).ravel(); F = np.concatenate([np.stack([a, a + n + 1, a + n + 2], 1), np.stack([a, a + n + 2, a + 1], 1)]); N = _normals(P, F, np.array([0, 0, -999.])); s.put(mat, P, N, P[:, :2] / uv, _face(P, F, N))
    def clod(s, c, r, seed=0, mat='mud'):
        """a lump of clay"""
        if s.lod > 1: return
        n, m = ((7, 5), (5, 3))[s.lod]; P = []
        for j in range(m + 1):
            for i in range(n + 1): a, b = 2 * math.pi * (i % n) / n, math.pi * j / m; e = np.array([math.sin(b) * math.cos(a), math.sin(b) * math.sin(a), math.cos(b)]); P.append(e * np.asarray(r) * (1 + .28 * float(smooth_noise(e[None] * 1.7, seed, 4)[0])))
        P = np.array(P) + c; o = lambda j, i: j * (n + 1) + i; F = [f for j in range(m) for i in range(n) for f in ((o(j, i), o(j + 1, i), o(j + 1, i + 1)), (o(j, i), o(j + 1, i + 1), o(j, i + 1)))]; N = P - c; N /= np.linalg.norm(N, axis=1, keepdims=True); s.put(mat, P, N, np.stack([P[:, 0] + P[:, 2] * .6, P[:, 1] + P[:, 2] * .5], 1) / 60, _face(P, F, N))
    def tube(s, pts, r, mat='rope', n=None, steps=4, per=12.0, drop=2):
        if s.lod > drop: return
        p = np.asarray(pts, float); n = n or (7, 5, 3, 3)[s.lod]; st = max(1, (steps, steps // 2, 1, 1)[s.lod]); q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); o = []
        for i in range(len(p) - 1):
            a, b, c, d = q[i:i + 4]
            for t in np.arange(st) / st: o.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
        o = np.array(o + [p[-1]]); T = np.gradient(o, axis=0) if len(o) > 2 else np.repeat(o[1:] - o[:1], 2, 0); T /= np.linalg.norm(T, axis=1, keepdims=True); u = unit(np.cross(T[0], (.2, .3, .93))); P, N, U = [], [], []; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(o, axis=0), axis=1))]
        for i in range(len(o)):
            u = unit(u - T[i] * (u @ T[i])); v = np.cross(T[i], u)
            for k in range(n + 1): a = 2 * math.pi * (k % n) / n; e = u * math.cos(a) + v * math.sin(a); P.append(o[i] + e * r); N.append(e); U.append((k / n, L[i] / per))
        F = [f for i in range(len(o) - 1) for k in range(n) for f in ((i * (n + 1) + k, i * (n + 1) + k + 1, (i + 1) * (n + 1) + k + 1), (i * (n + 1) + k, (i + 1) * (n + 1) + k + 1, (i + 1) * (n + 1) + k))]; s.put(mat, P, N, U, _face(P, F, N))
    def turn(s, prof, mat, n=16, o=(0, 0, 0), axis='z', uv=(40.0, 40.0), sharp=40):
        """profile [(r, z)] turned round z (outside: walk upward)"""
        n = max(5, int(n * (1, .6, .4, .3)[s.lod])); R = {'z': np.eye(3), 'x': rot('y', 90), 'y': rot('x', -90)}[axis]; prof = np.array(prof, float); th = np.linspace(0, 2 * np.pi, n + 1); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]
        for j in range(len(prof) - 1):
            (r0, z0), (r1, z1) = prof[j], prof[j + 1]; e = unit((r1 - r0, z1 - z0)); nr = np.array([e[1], -e[0]]); P, N, U = [], [], []
            for r_, z_, l in ((r0, z0, L[j]), (r1, z1, L[j + 1])):
                for t in th: P.append((r_ * math.cos(t), r_ * math.sin(t), z_)); N.append((nr[0] * math.cos(t), nr[0] * math.sin(t), nr[1])); U.append((t / 6.2832 * max(1, round(6.28 * max(r0, r1) / uv[0])), l / uv[1]) if abs(nr[1]) < .8 else (.5 + r_ * math.cos(t) / uv[0], .5 + r_ * math.sin(t) / uv[1]))
            P = np.array(P) @ R.T + o; N = np.array(N) @ R.T; F = [f for i in range(n) for f in ((i, i + 1, n + 1 + i + 1), (i, n + 1 + i + 1, n + 1 + i))]; s.put(mat, P, N, U, _face(P, F, N))
    def cloth(s, f, nu, nv, mat='hess_b', uv=26.0, size=(1, 1), two=True):
        """f(u, v) -> point on a hanging cloth, both sides drawn"""
        k = (1, .6, .35, .2)[s.lod]; nu, nv = max(2, int(nu * k)), max(1, int(nv * k)); U, V = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing='ij'); P = np.array([f(a, b) for a, b in zip(U.ravel(), V.ravel())], float); a = (np.arange(nu)[:, None] * (nv + 1) + np.arange(nv)).ravel(); F = np.concatenate([np.stack([a, a + nv + 1, a + nv + 2], 1), np.stack([a, a + nv + 2, a + 1], 1)])
        q = P[F]; fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); N = np.zeros_like(P)
        for i in range(3): np.add.at(N, F[:, i], fn)
        N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9; W = np.stack([U.ravel() * size[0] / uv, V.ravel() * size[1] / uv], 1); s.put(mat, P, N, W, F)
        if two: s.put(mat, P - N * .03, -N, W, F[:, ::-1])


    # ---- iron: flat pieces of any outline, rails along any line
    def plate(s, poly, z0, z1, mat, side=None, uv=40.0, bottom=False, seed=(0.0, 0.0)):
        """a flat piece with the outline poly (shapely), its top at z1, its rim down to z0"""
        import shapely
        for g in getattr(poly, 'geoms', [poly]):
            if g.is_empty or g.area < .02: continue
            T = [np.array(q.exterior.coords)[:3] for q in shapely.constrained_delaunay_triangles(g).geoms]; Q = np.concatenate(T); P = np.c_[Q, np.full(len(Q), z1)]; F = np.arange(len(P)).reshape(-1, 3); N = np.tile([0, 0, 1.], (len(P), 1)); UV = Q / uv + seed; s.put(mat, P, N, UV, _face(P, F, N))
            if bottom: s.put(mat, P * (1, 1, 0) + (0, 0, z0), -N, UV, _face(P, F, -N))
            for ring in [g.exterior, *g.interiors]:
                c = np.array(shapely.geometry.polygon.orient(shapely.Polygon(ring), 1.0).exterior.coords); sg = 1 if ring is g.exterior or ring.equals(g.exterior) else -1; L = 0.0
                for a, b in zip(c[:-1], c[1:]):
                    e = b - a; l = np.linalg.norm(e)
                    if l < 1e-4: continue
                    n = np.array([e[1], -e[0], 0]) / l * sg; q = [(*a, z0), (*b, z0), (*b, z1), (*a, z1)]; s.put(side or mat, q, [n] * 4, [(L / uv, z0 / uv), ((L + l) / uv, z0 / uv), ((L + l) / uv, z1 / uv), (L / uv, z1 / uv)], _face(q, [(0, 1, 2), (0, 2, 3)], [n] * 4)); L += l
    def sweep(s, path, prof, mats, caps=True):
        """a closed section prof [(across to the left, z)] (counter clockwise seen from behind) along path (n, 2); mats: one material a side of the section, None = left out (what lies on the ground)"""
        path = np.asarray(path, float); d = np.gradient(path, axis=0) if len(path) > 2 else np.repeat(path[1:] - path[:1], 2, 0); d /= np.linalg.norm(d, axis=1, keepdims=True); l = np.stack([-d[:, 1], d[:, 0]], 1); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; m = len(prof)
        for i in range(m):
            if mats[i] is None: continue
            a, b = np.array(prof[i], float), np.array(prof[(i + 1) % m], float); e = b - a; n = np.array([e[1], -e[0]]) / max(np.linalg.norm(e), 1e-9); k = len(path)
            P = np.concatenate([np.c_[path + l * a[0], np.full(k, a[1])], np.c_[path + l * b[0], np.full(k, b[1])]]); N = np.tile(np.c_[l * n[0], np.full(k, n[1])], (2, 1)); w = np.linalg.norm(e); UV = np.concatenate([np.c_[L / 40, np.full(k, i * .13)], np.c_[L / 40, np.full(k, i * .13 + w / 40)]]); F = [f for j in range(k - 1) for f in ((j, j + 1, k + j + 1), (j, k + j + 1, k + j))]; s.put(mats[i], P, N, UV, _face(P, F, N))
        if caps:
            for j, sg in ((0, -1), (len(path) - 1, 1)):
                P = [(*(path[j] + l[j] * a), z) for a, z in prof]; N = np.tile([*(d[j] * sg), 0], (m, 1)); s.put('rust', P, N, [(a / 40, z / 40) for a, z in prof], _face(P, [(0, i, i + 1) for i in range(1, m - 1)], N))


class _At:
    def __init__(s, k, o, R): s.k, s.o, s.R = k, o, R
    def __enter__(s): k = s.k; k.stack.append((k.R, k.o)); k.o = k.R @ s.o + k.o; k.R = k.R @ s.R; return k
    def __exit__(s, *a): s.k.R, s.k.o = s.k.stack.pop()


def _face(P, F, N):
    """wind the triangles so that they face along the normals"""
    P, F, N = np.asarray(P, float), np.asarray(F, int).reshape(-1, 3), np.asarray(N, float); q = P[F]; n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); k = (n * N[F].mean(1)).sum(1) < 0; F = F.copy(); F[k] = F[k][:, ::-1]; return F
def _normals(P, F, cen, weld=()):
    q = P[F]; fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); k = (fn * (q.mean(1) - cen)).sum(1) < 0; fn[k] *= -1; N = np.zeros_like(P)
    for i in range(3): np.add.at(N, F[:, i], fn)
    for a, b in weld: N[a] = N[b] = N[a] + N[b]
    return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9)
