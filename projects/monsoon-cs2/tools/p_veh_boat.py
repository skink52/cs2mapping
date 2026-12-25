"""Sunken river patrol boat PBR Mk II, rebuilt on the old wreck's origin, box, hull and resting pose.
Real boat: Uniflite glass-fibre hull 31 ft 11.5 in long, 11 ft 7 in beam, aluminium gunwales, two Detroit Diesel 6V53N on Jacuzzi 14YJ
water jets, twin .50 M2 in the forward tub, coxswain flat behind a low cowl with ceramic armour, armour screens amidships, engine covers,
one .50 aft, radar on a pedestal mast. Built upright in boat coordinates (keel at z 0, bow +x, port +y), then laid into the old pose
(bow down 5 degrees, 17 degrees of list, so that starboard is awash and port stands out of the water). Glass fibre does not rust: chips show
undercoat and pale laminate; where fire ate the resin the bare glass cloth is left."""
import copy
import numpy as np
from scipy.ndimage import map_coordinates
import geo
import p_veh_lib as L
import p_veh_mat as M
from p_veh_lib import Kit, curve, sstep, rrect_uv
from shaders import _c, mix, ao_tint
from noise import fbm, smoothstep

R0, DZ = geo.euler(0, 5.0, 17.0), 8.5                    # the old wreck's pose: do not touch, the hull was fitted to it
WL = 40.0                                                # high-water mark of the river, above the bed
XT, XW, XE, XF, XB = -192.0, -181.0, -62.0, 62.0, 200.0  # transom, aft end of the cockpit, engine room bulkhead, cowl, stem
YW, ZS, ZA = 48.0, 22.0, 35.0                            # half width of the cockpit, sole amidships, sole aft


def world(P): return np.asarray(P, float) @ R0.T + [0, 0, DZ]
def local(P): return (np.asarray(P, float) - [0, 0, DZ]) @ R0


def level(x, y, h): return (h - DZ - R0[2, 0] * x - R0[2, 1] * y) / R0[2, 2]      # boat z of the world height h at (x, y)


# ---------------------------------------------------------------- hull lines
_YS = [(-192, 65), (-100, 66.4), (0, 66.8), (50, 66.3), (90, 62.2), (120, 54.5), (145, 44), (165, 32.5), (180, 21.5), (191, 11.5), (197, 5), (200, .9)]
_YC = [(-192, 59), (-100, 61), (0, 61.5), (40, 60.5), (80, 54), (110, 45), (140, 32), (165, 19), (185, 7.5), (200, .7)]
_ZC = [(-192, 12), (0, 11), (40, 11.5), (80, 13.5), (110, 17), (140, 22), (165, 27.5), (185, 33), (200, 38)]
_ZK = [(-192, 3), (0, 1), (80, .5), (120, 2.5), (150, 7), (175, 14), (200, 23)]
ys, yc, zc, zk = (lambda s, k=k: curve(k, np.atleast_1d(np.asarray(s, float)))[:, 0] for k in (_YS, _YC, _ZC, _ZK))
def zs(s): return 46 + 12 * np.clip(np.asarray(s, float) / 200, 0, 1) ** 2


def hullgrid(s, sd):
    """(station, girth, 3): keel .. chine, spray rail, topside .. sheer"""
    s = np.asarray(s, float); u = np.clip((s - 90) / 110, 0, 1) ** 2; K = np.stack([s - 28 * u, 0 * s, zk(s)], -1); C = np.stack([s - 15 * u, yc(s), zc(s)], -1); S = np.stack([s, ys(s), zs(s)], -1); w = np.clip(C[:, 1] / 12, 0, 1); cols = []
    for t in (0, .5, 1): q = K + (C - K) * t; q[:, 2] -= 1.6 * np.sin(np.pi * t) * np.clip(u * 3, 0, 1); cols.append(q)
    o = np.stack([0 * s, 1.7 * w, 0 * s], -1); cols += [C + o - [0, 0, .5], C + o * .9 + [0, 0, 1.5]]
    for f in (.10, .32, .56, .80, 1): q = C + (S - C) * f; q[:, 1] = C[:, 1] + (S[:, 1] - C[:, 1]) * f ** (1 + .55 * u) + .9 * np.sin(np.pi * f) * (1 - u); cols.append(q)
    return np.stack(cols, 1) * [1, sd, 1]


def side_y(s, f): u = np.clip((s - 90) / 110, 0, 1) ** 2; a, b = yc(s)[0], ys(s)[0]; return a + (b - a) * f ** (1 + .55 * u) + .9 * np.sin(np.pi * f) * (1 - u)


# ---------------------------------------------------------------- small helpers
FIT = {'alu', 'jet', 'steel', 'mount', 'od', 'gun', 'gunj', 'armor', 'engine', 'enginec', 'rustx', 'rubber', 'pad', 'vest', 'canvas', 'rope', 'brass', 'lamp', 'lens', 'crazed', 'radome', 'dash', 'leaf', 'stem', 'pad_', 'sedge', 'weed', 'torn', 'foam', 'void'}


class Boat(Kit):
    """the hull and its moulded parts on one atlas, fittings, guns, engine and plants on the other"""
    def chart(self, w, h, mat, atlas=None, dens=1.0, **kw): return super().chart(w, h, mat, atlas or ('fit' if mat in FIT else None), dens, **kw)
    def box(self, lo, hi, mat, part, bev=0.0, lod=3, **kw):
        """the kit's box with sorted corners (its own is flat when hi < lo); from LOD2 on a bevelled box is drawn plain on the same charts,
        since the chamfers drop out there and would leave open corners"""
        lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
        if not bev or lod < 2: return super().box(lo, hi, mat, part, bev=bev, lod=lod, **kw)
        m = len(self.items); super().box(lo, hi, mat, part, bev=bev, lod=1, **kw); n, c = len(self.items), len(self.charts); super().box(lo, hi, mat, part, lod=lod, minlod=2, **kw)
        for a, b in zip(self.items[n:], self.items[m:]): a['chart'] = b['chart']
        del self.charts[c:]


def lin(G, a, b): a, b = np.clip(a, 0, G.shape[0] - 1), np.clip(b, 0, G.shape[1] - 1); return np.stack([map_coordinates(G[..., k], [a.ravel(), b.ravel()], order=1).reshape(a.shape) for k in range(G.shape[-1])], -1)


def cut(K, it, i0, i1, j0, j1, inner, lift=None, lod=3, mid=None):
    """close the block of masked cells i0..i1, j0..j1 of a skin grid down to the loop `inner` (fractional grid coordinates, starting at the
    -45 degree corner); returns the loop's points and the outward normals there"""
    m = (len(inner) - 1) // 4; sq = rrect_uv(m, 1.0)[0] * 1.03; ca, cb, ha, hb = (i0 + i1) / 2, (j0 + j1) / 2, (i1 - i0) / 2, (j1 - j0) / 2; a, b = ca + sq[:, 0] * ha, cb + sq[:, 1] * hb; P, T = it['P'], it['T']; e = .05
    def nrm(a, b): n = np.cross(lin(P, a + e, b) - lin(P, a - e, b), lin(P, a, b + e) - lin(P, a, b - e)); n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12; return -n if it['flip'] else n
    N = nrm(inner[:, 0], inner[:, 1]); O = lin(P, inner[:, 0], inner[:, 1]) + (0 if lift is None else N * lift[:, None]); n0 = N.mean(0)
    S = [lin(P, a, b) - nrm(a, b) * .06, O]; U = [lin(T, a, b), lin(T, inner[:, 0], inner[:, 1])]
    if mid: a1, b1 = (a - ca) * mid + (inner[:, 0] - ca) * (1 - mid) + ca, (b - cb) * mid + (inner[:, 1] - cb) * (1 - mid) + cb; S.insert(1, lin(P, a1, b1)); U.insert(1, lin(T, a1, b1))
    K.grid(np.stack(S, 1), None, it['part'], T=np.stack(U, 1), chart=it['chart'], sg=it['sg'], crease=it['crease'], out=n0, lod=lod); return O, N


def lath(K, prof, mat, part, c, ax=(0, 0, 1), sides=12, **kw): c, ax = np.asarray(c, float), np.asarray(ax, float); return K.lathe(prof, mat, part, c, ax, sides=sides, out=('a', c, c + ax), **kw)


def bolts(K, pts, n, r, h, mat, part, lod=0):
    """bolt heads: hexagons sharing one chart"""
    n = np.asarray(n, float); n = n / np.linalg.norm(n); A = geo.look_frame(n); th = np.arange(6) * np.pi / 3; e = np.cos(th)[:, None] * A[:, 1] + np.sin(th)[:, None] * A[:, 2]; V = np.vstack([e * r - n * .1, e * r * .84 + n * h]); F = [q for i in range(6) for q in ((i, (i + 1) % 6, 6 + (i + 1) % 6), (i, 6 + (i + 1) % 6, 6 + i))] + [(6, 7, 8), (6, 8, 9), (6, 9, 10), (6, 10, 11)]; m = K.mark(); T = np.vstack([np.stack([np.cos(th), np.sin(th)], 1) * .5 + .5, np.stack([np.cos(th), np.sin(th)], 1) * .36 + .5]); K.raw(V, F, T, mat, part, (2.4 * r, 2.4 * r), out=n, lod=lod, crease=30); K.inst(m, [(None, p) for p in pts])


def lining(K, it):
    """the side of a cloth that looks down gets a chart of its own"""
    c = K.charts[it['chart']]; K.charts.append(dict(c, mat='canvasb', w=c['w'] * .85, h=c['h'] * .85, k=c['k'] * .85)); it['chart'] = len(K.charts) - 1


def tear(P, mk, seed=0, pull=.36, wild=.12):
    """loosen the stair-step outline of a cell mask on the grid P: corners are drawn round, edges wander"""
    r = np.random.RandomState(seed); q = np.pad(mk, 1).astype(int); n = q[1:, 1:] + q[:-1, 1:] + q[1:, :-1] + q[:-1, :-1]; C = (P[1:, 1:] + P[:-1, 1:] + P[1:, :-1] + P[:-1, :-1]) / 4; O = P.copy()
    for i in range(1, P.shape[0] - 1):
        for j in range(1, P.shape[1] - 1):
            if n[i, j] in (1, 3): k = next((a, b) for a in (i - 1, i) for b in (j - 1, j) if mk[a, b] == (n[i, j] == 1)); O[i, j] = P[i, j] + (C[k] - P[i, j]) * pull * r.uniform(.6, 1.4)
            elif n[i, j] == 2: k = [(a, b) for a in (i - 1, i) for b in (j - 1, j) if mk[a, b]]; O[i, j] = P[i, j] + (np.mean([C[a] for a in k], 0) - P[i, j]) * r.uniform(-wild * .5, wild * 2.5)
    return O, n


def poly(K, pts, mat, part, out, ax=(0, 2), at=0.0, **kw):
    q = np.asarray(pts, float); q = q if geo.poly_area(q) > 0 else q[::-1]; F = np.array(geo.ear_clip(q)); V = np.zeros((len(q), 3)); V[:, ax[0]] = q[:, 0]; V[:, ax[1]] = q[:, 1]; V[:, 3 - sum(ax)] = at; e = np.maximum(np.ptp(q, 0), .1); K.raw(V, F, (q - q.min(0)) / e, mat, part, tuple(e), out=out, **kw)


def quad(K, o, u, v, mat, part, out, nu=1, nv=1, **kw): o, u, v = (np.asarray(q, float) for q in (o, u, v)); a, b = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing='ij'); return K.grid(o + a[..., None] * u + b[..., None] * v, mat, part, out=out, **kw)


def room(K, lo, hi, mat, part, skip='', **kw):
    """the inside of a box (faces look inward)"""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float); e = np.diag(hi - lo)
    for ax in range(3):
        for s in (-1, 1):
            if ('%s%s' % ('+' if s > 0 else '-', 'xyz'[ax])) in skip: continue
            u, v = [(1, 2), (0, 2), (0, 1)][ax]; o = lo.copy(); o[ax] = (lo if s < 0 else hi)[ax]; n = np.zeros(3); n[ax] = -s; quad(K, o, e[u], e[v], mat, part, n, **kw)


# ---------------------------------------------------------------- the hull
SHOTS = [(-168, 1, 36, .7), (-97, 1, 24, .9), (-81, 1, 29.5, .55), (-79.4, 1, 28.6, .8), (-70, 1, 31, .6), (-52, 1, 36.5, 1.1), (-48.5, 1, 33, .55), (5, 1, 22.5, .75), (17, 1, 30.4, .55), (18.8, 1, 29.3, .95), (31, 1, 32, .6), (35, 1, 36.6, .8), (54, 1, 39, 1.2), (59, 1, 43, .5), (126, 1, 45, .95), (134, 1, 39.6, .6), (150, 1, 46.5, .75), (-160, -1, 38, .8), (-98, -1, 41, 1.0), (-86, -1, 38, .6), (-20, -1, 36, .8), (66, -1, 42, .8), (121, -1, 40, 1.1)]


def hull(K, q):
    s = np.array([-192, -165, -130, -90, -50, -12, 26, 54, 76, 86, 96, 106, 116, 130, 144, 156, 167, 176, 184, 190.5, 195.5, 198.5, 200.]); i0, i1 = 8, 12; j0, j1 = 5, 8; hi = (4, i0, i1, 15, 18, 21)          # both sides of the chine keep these stations in every LOD
    K.parts[q['hull']].update(burn=[(-112, 64, 50, 46, 1.0)], shots=[(x, sd * side_y(x, (z - zc(x)[0]) / (zs(x) - zc(x)[0])), z, r, 1) for x, sd, z, r in SHOTS]); sg = K.sg(); it = {}
    for sd in (1, -1):
        G = hullgrid(s, sd); mk = np.ones((len(s) - 1, G.shape[1] - 1), bool)
        if sd > 0: mk[i0:i1, j0:j1] = False
        K.grid(G[:, :5], 'gel', q['hull'], out=('a', (0, 0, 24), (1, 0, 24)), sg=sg, crease=32, dens=.62, hard_i=hi); it[sd] = K.grid(G[:, 4:], 'gel', q['hull'], out=(0, sd, 0), mask=mk[:, 4:], mask_low=np.ones_like(mk[:, 4:]), fill_lod=2, sg=sg, crease=32, hard_i=hi)
    j0 -= 4; j1 -= 4; burst(K, q, it[1], i0, i1, j0, j1)
    # transom, stem guard
    e = hullgrid([XT], 1)[0]; k = np.array([-1, 0, 1.]); T = np.stack([np.stack([np.full(len(e), XT), e[:, 1] * a, e[:, 2]], -1) for a in k], 0); K.grid(T, 'gel', q['hull'], out=(-1, 0, 0), sg=sg)
    b = np.array([hullgrid([200.], 1)[0][j] for j in (0, 2, 5, 6, 7, 9)]) * [1, 0, 1] + [.35, 0, 0]; b = np.vstack([hullgrid([a], 1)[0][0] + [0, 0, -.1] for a in (150, 166, 178, 189)] + [b + [.2, 0, 0]]); up = np.r_[[[.25, 0, -1], [.4, 0, -1], [.6, 0, -.9], [.8, 0, -.7]], [[1, 0, -.35]] * (len(b) - 4)]; K.strap(b - up / np.linalg.norm(up, axis=1, keepdims=True), 2.6, 1.7, 'alu', q['fit'], up=up, lod=3)          # its back is let into the planking
    # aluminium gunwale: rubbing strake outside and capping on the edge, dented; torn loose over the burst
    r = np.random.RandomState(4); x = np.r_[-191.6, s[(s > -190) & (s < 199)], 199.7]
    for sd in (1, -1):
        d = r.normal(0, .22, len(x)); d[(x > 80) & (x < 115)] += (-.4 if sd > 0 else 0); y = ys(x) + .1; z = zs(x); lift = np.exp(-((x - 100) / 13) ** 2) * (2.6 if sd > 0 else 0); n = np.stack([-np.gradient(y, x), np.ones(len(x)), 0 * x], -1); n /= np.linalg.norm(n, axis=1, keepdims=True); P = np.stack([x, y, z], -1) + n * (d + lift * .5)[:, None] + np.stack([0 * x, 0 * x, lift - 1.9], -1); m = [1, sd, 1]
        K.strap(P * m, 4.0, 1.35, 'alu', q['fit'], up=n * m, sides='tbl' if sd > 0 else 'tbr', lod=3); K.strap((P + [0, 0, 1.95] - n * .72) * m, 4.6, .42, 'alu', q['fit'], up=(0, 0, 1), sides='tlr', lod=3)
    # nose piece: bent round the stem over the ends of both strakes and cappings
    e = lambda a, o: (lambda t: np.array([a, ys(a)[0] + .1]) + np.array([-t, 1.]) / np.hypot(t, 1) * o)((ys(a + .2)[0] - ys(a - .2)[0]) / .4); c = np.array([e(195.4, 1.9), e(197.6, 1.95), e(199.5, 1.9), (201.5, .7)]); z = float(zs(199)); K.prism(np.vstack([c * [1, -1], c[::-1]]), z - 4.3, z + .75, 'alu', q['fit'], axes=(0, 1, 2), lod=2, crease=50)
    # knee of the foredeck at the stem: nose casting with the bow light and the towing eye
    K.box((190, -6.4, 57), (200.4, 6.4, 59.4), 'alu', q['fit'], lod=2, taper=lambda v: v * np.stack([1 + 0 * v[..., 0], np.clip((203 - v[..., 0]) / 11, .2, 1), 1 + 0 * v[..., 0]], -1)); lath(K, [(1.8, 0), (1.8, 1.2), (1.35, 1.5), (1.3, 3.2), (.8, 3.7), (0, 3.8)], 'lamp', q['fit'], (192.5, 0, 59.3), sides=8, lod=1)
    K.tube([(184.4, 0, 38.2), (192.0, 0, 37.5), (193.8, 0, 39.7), (192.4, 0, 42), (187.6, 0, 42.4)], .85, 'steel', q['fit'], sides=7, lod=1); return s, G


def burst(K, q, it, i0, i1, j0, j1):
    """rocket hit in the port bow: torn mat round the hole, foam core, inner laminate, the dark compartment behind"""
    m = 9; n = 4 * m; inn = rrect_uv(m, 1.0)[1]; r = np.random.RandomState(11); jag = L.ragged(n, 5, .62, .97, .42); up = (inn[:, 0] < -.1) & (inn[:, 1] > .1); jag[up] = np.where(np.arange(n + 1) % 2, .98, .74)[up] + .10 * np.sin(5. * np.arange(n + 1))[up]; loop = inn * jag[:, None]; a, b = (i0 + i1) / 2 + loop[:, 0] * (i1 - i0) / 2, (j0 + j1) / 2 + loop[:, 1] * (j1 - j0) / 2; lift = r.normal(.1, .5, n + 1); lift[-1] = lift[0]; lift[up] = np.abs(lift[up]) + .15; p = K.part(seed=31)
    O, N = cut(K, it, i0, i1, j0, j1, np.stack([a, b], 1), lift, lod=1, mid=.42); c = O[:-1].mean(0); D = O - c; w = np.linalg.norm(D, axis=1, keepdims=True); D /= w; ax = N.mean(0); ax /= np.linalg.norm(ax)
    j2 = r.uniform(.4, 1.6, (n + 1, 1)); j3 = r.uniform(.2, 2.6, (n + 1, 1)); j2[-1], j3[-1] = j2[0], j3[0]
    for (o0, d0), (o1, d1), mat in (((0, 0), (j2 * .7, .55), 'torn'), ((j2 * .7, .55), (j2 * 1.5 + 1.2, .8), 'torn'), ((j2 * 1.5 + 1.2, .8), (.5 - j3 * .7, 1.5), 'foam'), ((.5 - j3 * .7, 1.5), (j3 * .4, 3.6), 'foam'), ((j3 * .4, 3.6), (j3 * .5 - 1.0, 4.1), 'torn')):
        at = lambda o, d: O + D * o - N * (d + np.clip(lift, 0, None)[:, None] * np.clip(o, 0, 1)); K.grid(np.stack([at(o0, d0), at(o1, d1)], 1), mat, p, out=('a', c, c + ax), lod=1); K.items[-1]['flip'] ^= True
    # the inner skin seen past the hole, then the compartment: frames, a stringer, silt on its floor
    J = np.stack([O + D * (j3 * .5 - 1.0) - N * 4.1, O + D * 16 - N * 4.3], 1); J[..., 2] = np.minimum(J[..., 2], zs(J[..., 0]) - 2.6); K.grid(J, 'lam', p, out=-ax, lod=1); y1 = 24.0; m0 = K.mark(); room(K, (64, y1, 12), (128, 64, 50), 'lamd', p, skip='+y', lod=1, dens=.6, nu=3, nv=3)
    for x in (80, 108): K.box((x, y1, 14), (x + 2.2, 47 if x < 90 else 38, 50), 'lamd', p, lod=0, dens=.7)
    K.strap([(66, y1 + .2, 30), (127, y1 + .2, 30)], 3, 2.4, 'lamd', p, up=(0, 1, 0), lod=0)
    def inside(V): V = V.copy(); f = np.clip((V[:, 2] - zc(V[:, 0])) / (zs(V[:, 0]) - zc(V[:, 0])), 0, 1); u = np.clip((V[:, 0] - 90) / 110, 0, 1) ** 2; a = yc(V[:, 0]); lim = a + (ys(V[:, 0]) - a) * f ** (1 + .55 * u) - 4.3; V[:, 1] = np.minimum(V[:, 1], lim); lo = zk(V[:, 0]) + (zc(V[:, 0]) - zk(V[:, 0])) * V[:, 1] / a; V[:, 2] = np.clip(V[:, 2], lo + 2.5, zs(V[:, 0]) - 2.5); return V
    K.deform(inside, m0)
    v = quad(K, (90, y1 - .3, 30), (4, 0, 0), (0, 0, 4), 'void', p, (0, -1, 0), lod=0)['chart']; Q = np.vstack([O[:-1] + N[:-1] * .5, c + ax * .9]); K.raw(Q, [(i, (i + 1) % n, n) for i in range(n)], np.full((n + 1, 2), .5), 'void', p, None, chart=v, minlod=2, lod=3, out=ax)
    # torn mat: stiff tongues bent outward and in, and loose bundles of rovings
    for k in range(26):
        i = r.randint(n); t = D[i]; g = np.cross(ax, t); w0 = r.uniform(.8, 2.4); ln = r.uniform(1.5, 4.6); up = r.uniform(-.7, 1.0); P0 = O[i] - N[i] * .25 - t * .15; P1 = P0 - t * ln * .55 + ax * up * ln * .45 + g * r.normal(0, .5); P2 = P0 - t * ln * .8 + ax * up * ln * 1.0 + g * r.normal(0, .9); V = np.array([P0 - g * w0 / 2, P0 + g * w0 / 2, P1 + g * w0 * .4, P1 - g * w0 * .4, P2]); F = np.array([[0, 1, 2], [0, 2, 3], [3, 2, 4]]); T = np.array([[0, 0], [1, 0], [.9, .5], [.1, .5], [.5, 1]]); ch = K.items[-1]['chart'] if k % 5 else None; sg = K.sg()
        K.raw(V, F, T, 'torn', p, (w0, ln), chart=ch, out=ax if up < .6 else -t, lod=1, sg=sg, crease=60); K.raw(V - np.cross(V[1] - V[0], V[2] - V[0]) / 40, F[:, ::-1], T, 'torn', p, (w0, ln), chart=K.items[-1]['chart'], lod=1, sg=K.sg(), crease=60, out=-(ax if up < .6 else -t))
    for k in range(9): i = r.randint(n); P0 = O[i] - N[i] * r.uniform(.3, 3); K.tube([P0 + D[i], P0 - D[i] * 1.6 + ax * r.normal(.2, .5), P0 - D[i] * r.uniform(2.4, 4) + ax * r.normal(.2, .8) + [0, 0, -r.uniform(1, 3)]], [.2, .16, .07], 'torn', p, sides=3, caps=False, lod=0)


# ---------------------------------------------------------------- decks and wells
def decks(K, q):
    sg = K.sg(); dk = q['deck']; lp = K.part(seed=12, wear=[(20, 48, 24, 40, .8), (-120, 48, 36, 40, .7)], burn=[(-112, 50, 44, 40, 1.0)])
    x = np.array([XF - 1, 78, 94, 118, 142, 156, 168, 178, 186, 192, 196.5, 199.]); k = np.array([-1, -.74, -.42, 0, .42, .74, 1.]); w = ys(x) - .4; P = np.stack([np.repeat(x[:, None], 7, 1), w[:, None] * k, zs(x)[:, None] + 2.4 * np.clip(w / 50, 0, 1)[:, None] * (1 - k ** 2)], -1); mk = np.ones((11, 6), bool); mk[2:4, 2:4] = False
    it = K.grid(P, 'deck', dk, out=(0, 0, 1), mask=mk, mask_low=np.ones_like(mk), fill_lod=3, sg=sg, hard_i=(2, 4)); th = np.linspace(-np.pi / 4, 7 * np.pi / 4, 29); X, Y = 118 + 20.6 * np.cos(th), 20.6 * np.sin(th); a = np.interp(X, x, np.arange(12)); kk = Y / (ys(X) - .4); cut(K, it, 2, 4, 2, 4, np.stack([a, np.interp(kk, k, np.arange(7))], 1))
    # side decks and the aft one: gunwale capping over the coaming, its inner lip rolled up
    xx = np.array([XT, XW, -150, -120, -90, XE, -30, 0, 30, XF + .5])
    for sd in (1, -1): w = ys(xx) - .4; K.grid(np.stack([np.stack([xx, 0 * xx + sd * y, 46 + 0 * xx + dz], -1) for y, dz in ((w, 0), (YW + 1.2, .5), (YW + 1.0, 1.7), (YW - .4, 1.7))], 1), 'deck', dk, out=(0, 0, 1), sg=sg, crease=30, lod=3)
    K.grid(np.array([[[x_, y, 46 + d] for y in (-YW - 1, -24, 24, YW + 1)] for x_, d in ((XT + .1, 0), (XW - 1.2, .5), (XW - 1, 1.7), (XW + .4, 1.7))]), 'deck', dk, out=(0, 0, 1), sg=sg, crease=30)
    wx = np.array([XE, -40, -14, 12, 38, XF]); ax = np.array([XW, -150, -120, -90, XE])
    for sd in (1, -1):
        K.grid(np.array([[[a_, sd * (YW - .4), z] for z in (ZS - 1, 33, 47.7)] for a_ in wx]), 'coam', lp, dens=.75, out=(0, -sd, 0)); K.grid(np.array([[[a_, sd * (YW - .4), z] for z in (ZA - 1, 47.7)] for a_ in ax]), 'coam', lp, dens=.75, out=(0, -sd, 0))
    quad(K, (XW + .4, -YW, ZA - 1), (0, 2 * YW, 0), (0, 0, 13.7), 'coam', lp, (1, 0, 0), 3)
    K.grid(np.array([[[a_, y, ZS] for y in np.linspace(-YW, YW, 7)] for a_ in np.linspace(XE, XF, 6)]), 'sole', q['sole'], out=(0, 0, 1), dens=.6)
    # aft sole with the two engine hatches; the starboard one is open
    X = np.array([XW, -160, -148, -70, XE]); Y = np.array([-YW, -36, -4, 4, 36, YW]); G = np.array([[[a_, b_, ZA] for b_ in Y] for a_ in X]); mk = np.ones((4, 5), bool); mk[2, 1] = False; K.grid(G, 'sole', q['sole'], out=(0, 0, 1), mask=mk, mask_low=np.ones_like(mk), fill_lod=3, dens=.7)
    quad(K, (XE, -YW, ZS - 1), (0, 2 * YW, 0), (0, 0, ZA - ZS + 1), 'coam', lp, (1, 0, 0), 2)
    room(K, (-148, -36, 8), (-70, -4, ZA), 'bay', K.part(seed=14), skip='+z', lod=2, dens=.55); g = q['fit']
    for lo, hi in (((-149.6, -37.6, ZA - .3), (-147, -2.6, 38)), ((-71, -37.6, ZA - .3), (-68.4, -2.6, 38)), ((-147, -37.6, ZA - .3), (-71, -35, 38)), ((-147, -5.2, ZA - .3), (-71, -2.6, 38))): K.box(lo, hi, 'deck', dk, skip='-z', lod=2)
    # stringers and ribs of the coaming amidships, limber holes, a grating in the coxswain's place
    for sd in (1, -1):
        for a_ in (-46, -20, 6, 32): K.box((a_, sd * (YW - 2.4), ZS), (a_ + 2.6, sd * (YW - .2), 44.6), 'coam', lp, skip='-z' + ('+y' if sd > 0 else '-y'), lod=1)
        K.box((-58, sd * (YW - 2), 40.4), (58, sd * (YW - .2), 42.6), 'coam', lp, skip='+y' if sd > 0 else '-y', lod=1)
    for k_ in range(6): K.box((24, -26 + 5.6 * k_, ZS), (47, -23 + 5.6 * k_, ZS + 1.7), 'alu', g, skip='-z', lod=0)
    for a_ in (25, 45): K.box((a_, -26.4, ZS + .3), (a_ + 1.4, 4.8, ZS + 1.4), 'alu', g, skip='-z', lod=0)
    # deck fittings: bow bitt, cleats, chocks, a deck plate, fuel fillers, vents
    m = K.mark(); K.box((-5, -4, 0), (5, 4, .8), 'alu', g, skip='-z', lod=1); lath(K, [(2.2, .7), (2.0, 7.6), (2.5, 8.2), (2.5, 9.2), (0, 9.8)], 'alu', g, (0, 0, 0), sides=10, lod=2); K.tube([(0, -5.6, 5.4), (0, 5.6, 5.4)], [.95, .95], 'alu', g, sides=8, lod=1); bolts(K, [(x_, y_, .8) for x_ in (-4, 4) for y_ in (-3, 3)], (0, 0, 1), .55, .4, 'steel', g); K.xform(m, None, (164, 0, zs(164) + 1.4))
    m = K.mark(); K.box((-3.2, -1.3, 0), (3.2, 1.3, .7), 'alu', g, skip='-z', lod=1); K.tube([(-6, 0, 3.1), (-3, 0, 2.7), (3, 0, 2.7), (6, 0, 3.1)], [.6, .95, .95, .6], 'alu', g, sides=5, lod=1)
    for a_ in (-1.8, 1.8): K.tube([(a_, 0, .5), (a_, 0, 2.7)], .85, 'alu', g, sides=5, caps=False, lod=0)
    K.inst(m, [(geo.rot('z', 6), (-172, 58, 46.3)), (geo.rot('z', -6), (-172, -58, 46.3)), (geo.rot('z', 3), (2, 57.5, 46.3)), (geo.rot('z', -3), (2, -57.5, 46.3)), (geo.rot('z', -33), (146, 34, zs(146) + 1.1)), (geo.rot('z', 33), (146, -34, zs(146) + 1.1))])
    for x_, y_ in ((84, 38), (-30, 57)): lath(K, [(4.0, -.2), (3.8, .7), (3.2, .5), (0, .5)], 'alu', g, (x_, y_, zs(x_) + (1.4 if x_ > 60 else .25)), sides=11, lod=1); K.box((x_ - 1.8, y_ - .3, zs(x_) + (1.8 if x_ > 60 else .6)), (x_ + 1.8, y_ + .3, zs(x_) + (2.4 if x_ > 60 else 1.2)), 'alu', g, lod=0)
    for sd in (1, -1): K.tube([(-136, sd * 58, 46), (-136, sd * 58, 51), (-133, sd * 58, 53.4), (-128, sd * 58, 53), (-127, sd * 58, 50.6)], 2.0, 'gelp', g, sides=6, lod=1); K.tube([(182, sd * 13, 57.4), (184, sd * 13.4, 59.6), (188, sd * 11, 59.8), (190, sd * 9, 58.2)], .8, 'alu', g, sides=6, lod=1)


# ---------------------------------------------------------------- guns
def m2(K, p, grips=True):
    """Browning M2 heavy barrel: trunnion at the origin, bore along +x"""
    K.box((-21, -1.75, -3.6), (2.4, 1.75, 2.4), 'gun', p, bev=.28, lod=3); K.box((-15, -2.0, 2.3), (1.8, 2.0, 3.6), 'gun', p, bev=.35, lod=2, skip='-z'); K.box((-9.6, -1.2, 3.5), (-8.9, 1.2, 5.9), 'gun', p, lod=0, skip='-z'); K.box((-11.4, -1.5, 3.5), (-6.6, 1.5, 4.1), 'gun', p, lod=0, skip='-z')
    lath(K, [(1.9, 2.2), (1.9, 3.0), (1.55, 3.2), (1.55, 11.8), (1.12, 12.5), (.86, 41), (.86, 43.4), (.42, 43.4), (0, 42)], 'gunj', p, (0, 0, 0), (1, 0, 0), 8, lod=3); K.box((11.2, -.3, 1.5), (12.2, .3, 3.4), 'gun', p, lod=0); K.tube([(13.4, .5, .8), (14.2, 2.8, 3.0), (18.8, 3.2, 3.2)], .5, 'gun', p, sides=5, lod=0)
    K.box((-22.2, -2.1, -3.8), (-20.9, 2.1, 2.7), 'gun', p, lod=1); K.box((-9, -3.4, -.4), (-1, -1.7, 2.0), 'gun', p, lod=0, skip='+y'); K.tube([(-6.6, -3.3, .4), (-6.6, -5.6, .4)], .55, 'gun', p, sides=5, lod=0); K.box((-3.6, 1.7, .2), (1.4, 3.0, 2.2), 'gun', p, lod=0, skip='-y')
    if grips:
        K.box((-26.2, -.5, -3.2), (-22.2, .5, -2.4), 'gun', p, lod=0); K.box((-24, -1.1, -.7), (-23, 1.1, .1), 'gun', p, lod=0)
        for y in (-1, 1): K.tube([(-22, y * 1.6, 1.9), (-25.4, y * 2.2, 2.2), (-26, y * 2.2, .9)], .38, 'gun', p, sides=3, caps=False, lod=0); K.tube([(-26, y * 2.2, 1.7), (-26, y * 2.2, -2.6)], .78, 'rubber', p, sides=5, lod=0); K.tube([(-26, y * 2.2, -2.5), (-24.6, y * 1.6, -3), (-22, y * 1.2, -3)], .38, 'gun', p, sides=3, caps=False, lod=0)


def belt(K, p, pts):
    """linked rounds along a curve: cartridges across it"""
    P = np.asarray(pts, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; n = int(s[-1] / 1.4); t = np.linspace(0, s[-1], n); C = np.stack([np.interp(t, s, P[:, k]) for k in range(3)], -1); D = np.gradient(C, axis=0); m = K.mark(); lath(K, [(0, -2.6), (.48, -2.6), (.44, .8), (0, 2.9)], 'brass', p, (0, 0, 0), (0, 1, 0), 4, lod=0); X = []
    for c, d in zip(C, D): d = d / np.linalg.norm(d); y = np.array([0, 1., 0]) - d * d[1]; y /= np.linalg.norm(y); X.append((np.stack([d, y, np.cross(d, y)], 1), c))
    K.inst(m, X)


def ammobox(K, p, lo, hi, lid=True): K.box(lo, hi, 'od', p, lod=2, skip='' if lid else '+z'); lo, hi = np.asarray(lo, float), np.asarray(hi, float); K.strap([(lo[0] + .1, lo[1] - .1, hi[2] - 1.6), (lo[0] + .1, hi[1] + .1, hi[2] - 1.6)], .9, .2, 'od', p, up=(-1, 0, 0), lod=0)


GUNS = [(geo.rot('y', 5), np.array([116, 5.4, 76.4])), (geo.euler(-7, 14, -16), np.array([117, -6.6, 75.6]))]


def tub(K, q):
    """gun tub in the foredeck with the twin mount; the starboard gun has been knocked out of its trunnions"""
    c = np.array([118., 0, 0]); p = K.part(seed=20, shots=[(139.6, 7, 63, 1.0, 0), (112, 22, 62, 1.1, 1), (126, 20.6, 60, .8, 1), (104, -18, 63, 1.0, 1)], wear=[(118, 0, 71, 30, .45), (97, 0, 70, 12, .8)]); g = K.part(seed=21)
    zz = float(zs(118)) + 1.2; lath(K, [(23.6, zz + .1), (22.4, zz + 1.4), (22.2, 68), (21.7, 69.6), (20.7, 70.0), (19.9, 69.4), (19.7, 68)], 'gel', p, c, sides=20, lod=3, hard_i=(3, 6, 10, 13, 17)); K.lathe([(19.7, 68), (19.7, 30)], 'coam', p, c, (0, 0, 1), dens=.6, sides=20, out=('a', c, c + [0, 0, 1]), lod=2); K.items[-1]['flip'] ^= True; th = np.linspace(0, 2 * np.pi, 25); K.fan(np.stack([118 + 19.8 * np.cos(th), 19.8 * np.sin(th), np.full(25, 31.)], 1), (118, 0, 31), 'sole', p, (0, 0, 1), lod=2)
    lath(K, [(20.6, 69.9), (20.4, 71.4), (19.3, 71.4), (19.1, 69.0)], 'rubber', g, c, sides=20, lod=1)                        # edge trim
    bolts(K, [(118 + 22.9 * np.cos(a), 22.9 * np.sin(a), zz + .7) for a in np.radians(np.arange(0, 360, 60) + 8)], (0, 0, 1), .55, .5, 'steel', g)
    # mount: stand, turntable, cradle arms, back rest, shield plate, ammunition trays
    lath(K, [(9, 31), (9, 32.2), (5.2, 33.6), (4.0, 40), (3.6, 58), (5.4, 59), (5.4, 61), (3, 61.4), (2.6, 66)], 'mount', g, c, sides=11, lod=2); m = K.mark()
    K.box((-3, -9.4, 0), (3, 9.4, 2.4), 'mount', g, bev=.5, lod=2)
    for y in (-9.6, 9.6): K.prism([(-3.6, 0), (4.2, 0), (3.0, 9.6), (.8, 11.4), (-1.6, 10.6)], y - .7, y + .7, 'mount', g, lod=1)
    for y in (-8.2, 8.2): K.tube([(-2, y * .6, 1), (-14, y, -3), (-21, y, 0), (-22.5, y, 13)], .9, 'mount', g, sides=7, lod=1)
    K.box((-24.2, -8.5, 6), (-22.3, 8.5, 18), 'pad', g, bev=.7, lod=1); K.xform(m, geo.rot('y', 4), (118, 0, 65)); ZG = 76.4
    sh = K.part(seed=22, shots=[(127.5, -9, 86, .9, 0), (127.5, 12, 80, 1.0, 0)]); m = K.mark(); P_ = [(-17, 0), (17, 0), (17, 15), (12, 21), (-12, 21), (-17, 15)]
    K.prism([(-17, -4), (-7.8, -4), (-7.8, 7), (-3.0, 7), (-3.0, -4), (3.0, -4), (3.0, 7), (7.8, 7), (7.8, -4), (17, -4), (17, 14), (12.4, 20), (-12.4, 20), (-17, 14)], -.55, .55, 'armor', sh, axes=(1, 2, 0), lod=3); bolts(K, [(.55, a, b) for a, b in ((-14.5, 0), (14.5, 0), (-14, 12), (14, 12), (0, 11))], (1, 0, 0), .7, .45, 'steel', g)
    for y in (-10, 10): K.strap([(-6, y, -7), (-.6, y, 1), (-.6, y, 9)], 1.8, .6, 'mount', g, up=(-1, 0, .4), lod=0)
    K.xform(m, geo.rot('y', -9), (125.6, 0, ZG)); m = K.mark(); m2(K, g); G = K.items[m:]; del K.items[m:]
    def put(R, t): k = K.mark(); K.items += [dict(i) for i in G]; K.inst(k, [(R, t)])
    for A, t in GUNS: put(A, t)
    V, F = [], []                                                  # the last LOD: a skirt closes the shield to the tub, two three-sided barrels
    for A, t in GUNS: k = len(V); V += [np.asarray(t) + A @ np.array([x, 1.3 * np.cos(a), 1.3 * np.sin(a)]) for x in (2, 43) for a in (0, 2.09, 4.19)]; F += [f for i in range(3) for f in ((k + i, k + (i + 1) % 3, k + 3 + (i + 1) % 3), (k + i, k + 3 + (i + 1) % 3, k + 3 + i))]
    V = np.array(V); F = np.array(F); n_ = np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]]); F = F if n_ @ (V[F[0]].mean(0) - V[:6].mean(0)) > 0 else F[:, ::-1]; K.raw(V, F, np.full((len(V), 2), .4), 'gunj', g, None, chart=next(i['chart'] for i in K.items if K.charts[i['chart']]['mat'] == 'gunj'), minlod=3)
    Q = np.array([[125.4, -15, 74], [125.4, 15, 74], [127, 15, 64], [127, -15, 64.]]); [K.raw(Q - [.2 * d, 0, 0], [(0, 1, 2), (0, 2, 3)], [(.1, .3), (.9, .3), (.9, .1), (.1, .1)], 'armor', sh, None, chart=next(i['chart'] for i in K.items if i['part'] == sh), out=(-d, 0, 0), minlod=3) for d in (1, -1)]
    for sd in (1, -1): ammobox(K, g, (108, sd * 11.2, 68.4), (121, sd * 17.2, 77.4), lid=sd > 0)
    belt(K, g, [(112, 11.6, 77), (112.4, 11.4, 79.6), (112.6, 9.8, 80.4), (112.8, 8.4, 78.8)]); belt(K, g, [(113, -9.4, 76.4), (113.4, -11, 76.8), (114, -13, 75), (114, -19.4, 71.8), (114, -23.4, 69.6), (114, -24.6, 64), (114, -24.4, 60)])


def aftgun(K, q):
    g = K.part(seed=24); c = (-172, 0, 0); lath(K, [(10, ZA - .2), (10, ZA + 1), (6.4, ZA + 2), (4.2, ZA + 9), (3.3, 72), (4.4, 72.4), (4.4, 74.2), (1.8, 74.6), (1.7, 77)], 'mount', g, c, sides=11, lod=3); bolts(K, [(-172 + 8.5 * np.cos(a), 8.5 * np.sin(a), ZA + 1) for a in np.radians(np.arange(0, 360, 72) + 9)], (0, 0, 1), .75, .6, 'steel', g)
    for a in (25, 145, 265): d = np.array([np.cos(np.radians(a)), np.sin(np.radians(a)), 0]); o = np.array(c, float); K.prism([(3.4, ZA + .9), (8.6, ZA + .9), (3.4, ZA + 15)], -.35, .35, 'mount', g, R=geo.rot('z', a), t=o, lod=0)
    m = K.mark(); K.box((-7, -2.9, -6.4), (4, 2.9, -5.2), 'mount', g, bev=.3, lod=1)
    for y in (-2.7, 2.7): K.prism([(-6.6, -5.8), (3.4, -5.8), (2.4, 1.4), (-1.6, 1.4), (-3, -2.6), (-6.6, -3.4)], y - .4, y + .4, 'mount', g, lod=1)
    m2(K, g); ammobox(K, g, (-9, 4.2, -4.6), (3.6, 10.4, 3.6), lid=False); K.box((-8.6, 4.6, -4), (3.2, 10, -1.5), 'silt', g, skip='-z', lod=0)
    K.prism([(-15, -9), (-3.2, -9), (-3.2, 5.6), (3.2, 5.6), (3.2, -9), (15, -9), (15, 9), (10, 15), (-10, 15), (-15, 9)], 4.4, 5.4, 'armor', K.part(seed=25), axes=(1, 2, 0), lod=3); bolts(K, [(5.4, a, b) for a, b in ((-12.6, -6), (12.6, -6), (-9, 11), (9, 11))], (1, 0, 0), .65, .4, 'steel', g)
    K.xform(m, geo.euler(104, 21, 0), (-172, 0, 81.6))


# ---------------------------------------------------------------- coxswain flat
def cowl(K, q):
    p = K.part(seed=40, shots=[(70, 20, 58, 1.0, 0), (68, -14, 62, 1.1, 0), (70, -31, 57, .8, 0)], wear=[(60, 0, 70, 40, .5)]); g = K.part(seed=41); y = np.array([-42, -40, -24, 0, 24, 40, 42.]); ic = np.array([3.6, .8, 0, 0, 0, .8, 3.6]); sg = K.sg(); zd = float(zs(74)) + 1.2
    # moulded cowl: raked front, rolled top, inner face with the instrument shelf
    prof = [(76, zd - 1.6), (74.4, zd + 1), (66.4, 69), (64.8, 70.8), (62.6, 71.2), (60.4, 70.6), (59.8, 69)]; K.grid(np.array([[[a - i, b * (1 - .06 * (c - zd) / 18), c] for a, c in prof] for b, i in zip(y, ic)]), 'gel', p, out=('a', (60, 0, 48), (60, 1, 48)), sg=sg, crease=50, lod=3)
    for sd in (1, -1): Q = [(76 - 3.6, zd - 1.6), (74.4 - 3.6, zd + 1), (62.8, 69), (61.2, 70.8), (59, 71.2), (56.8, 70.6), (56.2, 69), (40, 50), (38, 47)]; poly(K, Q, 'gel', p, (0, sd, 0), at=sd * 39.6, lod=2); poly(K, Q, 'coam', p, (0, -sd, 0), at=sd * 38.9, lod=1); K.strap([(60.5, sd * 39.2, 68.8), (40, sd * 39.2, 49.8), (37.6, sd * 39.2, 47)], 1.5, .4, 'gel', p, up=(-.7, 0, .7), sides='tlr', lod=1)
    K.grid(np.array([[[59.6, b, c] for c in (69, 58)] for b in (-39, 39)]), 'coam', p, dens=.75, out=(-1, 0, 0), lod=3)
    for lo, hi in (((XF - .4, -YW, ZS - 1), (XF - .4, 12, 58)), ((XF - .4, 34, ZS - 1), (XF - .4, YW, 58))): quad(K, lo, (0, hi[1] - lo[1], 0), (0, 0, hi[2] - lo[2]), 'coam', p, (-1, 0, 0))
    quad(K, (XF - .4, 12, 54), (0, 22, 0), (0, 0, 4), 'coam', p, (-1, 0, 0)); room(K, (XF - .4, 12, ZS), (71, 34, 54), 'lamd', p, skip='-x+x', lod=3, dens=.6); room(K, (71, 12, ZS), (92, 34, 45), 'lamd', p, skip='-x', lod=3, dens=.6); quad(K, (71, 12, 45), (0, 22, 0), (0, 0, 9), 'lamd', p, (-1, 0, 0), lod=3, dens=.6)
    for lo, hi in (((60, 10.6, ZS), (61.8, 12.2, 55.4)), ((60, 33.8, ZS), (61.8, 35.4, 55.4)), ((60, 12.2, 53.8), (61.8, 33.8, 55.4))): K.box(lo, hi, 'gelp', p, lod=1)
    m = K.mark(); K.box((0, 0, 0), (1.1, 20, 30), 'gelp', p, bev=.4, lod=1); K.box((-.8, 15, 14), (0, 17, 17), 'alu', g, lod=0); K.xform(m, geo.euler(38, 0, 7), (59, 34, ZS + .6))                   # its door, off one hinge
    # helm: console with a sloped dash, dials, wheel, throttles, switch panel, compass, radar scope under its hood
    d = K.part(seed=42, dials=[(4, 5, 1.7), (8.6, 5, 1.7), (13.2, 5, 1.7), (17.8, 5, 1.7), (26, 5, 2.1), (31.6, 5, 2.1), (4, 1.7, 1.0), (7, 1.7, 1.0), (10, 1.7, 1.0)], lamps=[(20, 1.6, .45, (.42, .10, .07)), (22, 1.6, .45, (.42, .10, .07)), (24, 1.6, .45, (.15, .30, .12))])
    K.box((49, -37, ZS), (XF - .2, 8, 52), 'gelp', p, bev=1.0, lod=2, skip='-z+x'); K.prism([(47.6, 52), (XF - .3, 52), (XF - .3, 63), (57, 63)], -37.6, 8.4, 'gelp', p, lod=2); th = np.arctan2(11, 9.4); u = np.array([np.cos(th), 0, np.sin(th)]); n = np.array([-u[2], 0, u[0]]); o = np.array([47.6, -34, 52.]) + u * 2.6 + n * .35; K.grid(np.array([[o, o + u * 8], [o + [0, 36, 0], o + [0, 36, 0] + u * 8]]), 'dash', d, out=n, lod=2, dens=1.6); K.strap([o - n * .4 + [0, 18, 0] + u * 4 - [0, 18.4, 0], o - n * .4 + [0, 36.4, 0] + u * 4], 8.8, .35, 'alu', g, up=n, sides='lr', lod=0)
    c = np.array([41.5, -11, 57.]); ax = np.array([-.86, 0, .5]); ax /= np.linalg.norm(ax); e1 = np.array([0, 1., 0]); e2 = np.cross(ax, e1); a = np.linspace(0, 2 * np.pi, 18); K.tube([c + 8 * (np.cos(t) * e1 + np.sin(t) * e2) for t in a], .62, 'rubber', g, sides=5, caps=False, lod=1); lath(K, [(1.9, -1), (1.9, .6), (0, 1.1)], 'alu', g, c, ax, 9, lod=1); K.tube([c, c - ax * 9], 1.2, 'alu', g, sides=8, caps=False, lod=1)
    for t in (90, 210, 330): t = np.radians(t); K.tube([c, c + 7.8 * (np.cos(t) * e1 + np.sin(t) * e2)], .42, 'alu', g, sides=5, caps=False, lod=0)
    K.box((48.6, 1, 52.6), (55, 6.6, 58), 'od', g, bev=.5, lod=1, skip='-z')
    for y0, t in ((2.2, -25), (3.8, 12), (5.4, -6)): t = np.radians(t); K.tube([(51.5, y0, 57.6), (51.5 + 5 * np.sin(t), y0, 57.6 + 5 * np.cos(t))], .26, 'alu', g, sides=5, lod=0); lath(K, [(0, -.7), (.7, 0), (0, .7)], 'rubber', g, (51.5 + 5.4 * np.sin(t), y0, 57.6 + 5.4 * np.cos(t)), sides=6, lod=0)
    lath(K, [(3.0, 0), (3.0, 1.4), (2.5, 1.8), (2.3, 3.2), (1.3, 4.3), (0, 4.6)], 'lens', g, (62.6, -11, 71), sides=11, lod=1)
    m = K.mark(); K.box((-5.6, -5.6, 0), (6, 5.6, 9), 'od', g, bev=.8, lod=2); lath(K, [(4.3, 0), (4.6, 5.6), (4.9, 5.7), (4.9, 6.1), (4.2, 6.1), (3.9, 1.0), (0, .8)], 'rubber', g, (-5.4, 0, 4.6), (-1, 0, .05), 12, lod=1)
    for i in range(3): lath(K, [(.55, 0), (.5, .7), (0, .7)], 'alu', g, (-5.6, -3.6 + 3.6 * i, .9), (-1, 0, 0), 6, lod=0)
    K.xform(m, geo.euler(0, 0, 4), (55.4, 24, 58.2)); K.box((49, 13, 56.8), (61.6, 35, 58), 'gelp', p, bev=.3, lod=1)
    # wind screen: three frames, one pane left cracked, one shard
    fr = [(-36, -13.6), (-11.8, 11.8), (13.6, 36)]; ux = np.array([-.42, 0, .907]); o0 = np.array([64.0, 0, 70.9])
    for k, (a, b) in enumerate(fr):
        h = 15.5; pts = [o0 + [0, a, 0], o0 + [0, a, 0] + ux * h, o0 + [0, b, 0] + ux * h, o0 + [0, b, 0]]
        if k == 2: pts = [pts[0], pts[0] + ux * 9 + [-1.5, 3, 0], pts[0] + ux * 12 + [-4, 10, 0]]
        nn = np.cross([0, 1, 0], ux)
        for i in range(len(pts) - 1): K.strap([pts[i], pts[i + 1]], 1.3, .8, 'alu', g, up=nn, lod=2)
        if k == 0: G = np.array([[pts[0] + (pts[3] - pts[0]) * s + ux * h * t for t in (.03, .97)] for s in (.03, .97)]) + nn * .35; it = K.grid(G, 'crazed', g, out=nn, lod=2); K.grid(G - nn * .22, 'crazed', g, T=it['T'], chart=it['chart'], out=-nn, lod=2)
        if k == 1:
            for V in (np.array([[.04, .02], [.46, .02], [.30, .30], [.04, .55]]), np.array([[.75, .02], [.97, .02], [.97, .42], [.86, .2]])): Q = np.array([pts[0] + (pts[3] - pts[0]) * s + ux * h * t for s, t in V]) + nn * .35; F = np.array([[0, 1, 2], [0, 2, 3]]); K.raw(Q, F, V, 'crazed', g, (24, 15), out=nn, lod=1); K.raw(Q - nn * .2, F, V, 'crazed', g, None, chart=K.items[-1]['chart'], out=-nn, lod=1)
    # radio set on its shelf under the port coaming, handset hanging
    m = K.mark(); K.box((0, 0, 0), (15, 9, 7), 'od', g, bev=.5, lod=1); K.box((1, 1, 7.2), (12, 8, 12), 'od', g, bev=.5, lod=1)
    for a, b, r in ((3, 4.6, 1.1), (6.5, 4.6, 1.1), (10, 2.2, .7), (12.6, 2.2, .7), (3, 1.8, .6), (6, 1.8, .6)): lath(K, [(r, 0), (r * .85, .8), (0, .8)], 'rubber', g, (a, 0, b), (0, -1, 0), 5, lod=0)
    for a in (1.2, 13.8): K.tube([(a, 0, 1.6), (a, -1.5, 2), (a, -1.5, 5.2), (a, 0, 5.6)], .3, 'alu', g, sides=5, caps=False, lod=0)
    K.xform(m, None, (14, 36.4, 27)); K.box((11, 35.4, 25.4), (31, 47.4, 26.9), 'gelp', p, bev=.3, lod=1); K.tube([(26, 36, 30), (26, 33, 25), (22, 32, 23.4), (17, 33.4, 24), (14, 31, 23)], .4, 'rubber', g, sides=5, caps=False, lod=0)
    # coxswain's stool, knocked over
    m = K.mark(); lath(K, [(0, 0), (6.6, 0), (6.8, 1.6), (6.2, 2.6), (0, 2.8)], 'pad', g, (0, 0, 20), sides=11, lod=1); lath(K, [(6, 0), (6, .7), (1.3, 1.2), (1.3, 20)], 'alu', g, (0, 0, 0), sides=10, lod=1); K.xform(m, geo.euler(25, 82, 0), (2, 4, ZS + 6.4))


def armor(K, q):
    """ceramic-faced plates on angle brackets outside the coaming: beside the coxswain and amidships, there with a notch for the M60"""
    g = K.part(seed=50); y0 = 50.6; cx = [(8, 46.8), (59, 46.8), (59, 74), (52, 81), (8, 81)]; md = [(-56, 46.8), (-9, 46.8), (-9, 78), (-24, 78), (-26, 71), (-38, 71), (-40, 78), (-56, 78)]; r = np.random.RandomState(3)
    def plate(pts, sd, bend=0.0, shots=()):
        p = K.part(seed=int(51 + pts[0][0] + sd), shots=[(a, sd * y0, b, s, 1) for a, b, s in shots], tiles=1); m = K.mark(); K.prism(pts, sd * y0, sd * (y0 + 1.5), 'armor', p, lod=3); xs = [a for a, _ in pts]; lo, hi = min(xs), max(xs)
        bolts(K, [(a, sd * (y0 + 1.5), b) for a in (lo + 3, hi - 3) for b in (49.6, 68.5)], (0, sd, 0), .85, .55, 'steel', g)
        for a in np.linspace(lo + 5, hi - 5, 3): K.box((a - 1.4, sd * (y0 - .1), 46.8), (a + 1.4, sd * (y0 - .7), 70), 'mount', g, lod=1, skip='+y' if sd > 0 else '-y')
        if bend: Rm = geo.rot('x', -sd * bend); o = np.array([0, sd * y0, 46.8]); K.xform(m, Rm, o - Rm @ o)
        for a in np.linspace(lo + 5, hi - 5, 3): K.box((a - 2, sd * (y0 - 4), 46.2), (a + 2, sd * (y0 + 2.6), 47.0), 'mount', g, lod=1, skip='-z')
    plate(cx, 1, 0, [(22, 64, 1.5), (31, 70, 1.3), (44, 59, 1.6), (15, 75, 1.2)]); plate(cx, -1, 9, [(30, 62, 1.4), (46, 70, 1.2)]); plate(md, 1, 5, [(-18, 60, 1.5), (-45, 68, 1.4), (-50, 55, 1.2)])
    for a in (-51, -32.5, -14): K.box((a - 2, -y0 - 2.6, 46.2), (a + 2, -y0 + 4, 47.0), 'mount', g, lod=1, skip='-z'); K.strap([(a, -y0 + .4, 46.8), (a + r.normal(0, 1), -y0 - r.uniform(0, 1), 52), (a + r.normal(0, 2), -y0 - r.uniform(1, 4), 57 + 4 * r.rand())], 2.8, .6, 'mount', g, up=(0, 1, 0), lod=1)
    # the starboard midships plate has come down into the well
    m = K.mark(); p = K.part(seed=59, tiles=1); K.prism([(a + 32.5, b - 46.8) for a, b in md], 0, 1.5, 'armor', p, lod=3)
    for a in (-18.5, 0, 18.5): K.box((a - 1.4, 1.4, 0), (a + 1.4, 2.1, 23), 'mount', g, lod=1, skip='-y')
    K.xform(m, geo.euler(9, 4, 58), (-30, -21, ZS + .6))
    # M60 on its swing arm at the port screen, stock gone
    m = K.mark(); K.tube([(0, 0, -7), (0, 0, 0)], .9, 'mount', g, sides=8, lod=1); K.box((-9, -1.1, .4), (6, 1.1, 4), 'gun', g, bev=.35, lod=2); K.box((-7, -1.5, 3.9), (3, 1.5, 5), 'gun', g, skip='-z', lod=1); lath(K, [(1.1, 6), (1.2, 14), (.6, 14.3), (.5, 21), (.85, 21.2), (.85, 23.6), (0, 23.6)], 'gun', g, (0, 0, 2.6), (1, 0, 0), 8, lod=2); K.tube([(6, 0, .9), (13, 0, .7)], .55, 'gun', g, sides=6, lod=0); K.tube([(-6.5, 0, .6), (-7.6, 0, -3)], .75, 'rubber', g, sides=6, lod=0); K.tube([(12, .6, 1.8), (6, 2.6, -1.6)], .3, 'gun', g, sides=4, lod=0); K.xform(m, geo.euler(63, -14, 0), (-32, 49.4, 76)); K.strap([(-32, 49.6, 70), (-32, 47.4, 64), (-32, 47.6, 48)], 3, .7, 'mount', g, up=(0, -1, 0), lod=1)


def canopy(K, q):
    """canopy frame of aluminium pipe, crushed at the after hoop; what the rain has left of the canvas"""
    g = K.part(seed=60); f = K.part(seed=61); H = {}
    def hoop(x, pts, r=.85): K.tube([np.asarray(a, float) for a in pts], r, 'alu', g, sides=7, lod=3)
    zt = 103.0
    H[56] = [(56, 44.5, 47), (55, 44.5, 80), (54, 43.6, 96), (54, 39, zt - 1), (54, 20, zt + 2), (54, 0, zt + 2.6), (54, -20, zt + 1.6), (54.5, -38, zt - 2.4), (55, -42.6, 95), (56, -44.2, 78), (57, -44.5, 47)]
    H[12] = [(12, 44.5, 47), (12, 44.6, 82), (11, 43, 96), (10.6, 38, zt - 1.6), (10, 18, zt), (9.6, 4, zt - 3), (9, -12, zt - 6), (9.6, -34, zt - 8), (11, -42, 88), (12, -44.6, 72), (12, -44.5, 47)]
    H[-34] = [(-34, 44.5, 47), (-33.6, 44, 78), (-31, 42, 91), (-29.6, 36, 96), (-26, 18, 94), (-22, 2, 88), (-21, -10, 78), (-24, -26, 69.5), (-29, -40, 60), (-32, -45, 52)]
    for x, p in H.items(): hoop(x, p); 
    for x in H:
        for sd in (1, -1):
            if x == -34 and sd < 0: continue
            K.box((x - 1.7, sd * 44.5 - 1.7, 47.3), (x + 1.7, sd * 44.5 + 1.7, 49.8), 'alu', g, lod=1, skip='-z')
    def at(x, j): return np.asarray(H[x][j], float)
    for a, b, c in ((3, 3, 3), (4, 4, 4), (6, 6, 5)):
        P = [at(56, a), (at(56, a) + at(12, b)) / 2 - [0, 0, .8], at(12, b), (at(12, b) + at(-34, c)) / 2 - [0, 0, 2.2], at(-34, c)]; K.tube(P, .75, 'alu', g, sides=6, caps=False, lod=2); D = np.gradient(np.array(P), axis=0)[[0, 2, 4]]
        for (x, j), d in zip(((56, a), (12, b), (-34, c)), D): c_ = at(x, j); u = d / np.linalg.norm(d) * (-1 if x != -34 else 1); lath(K, [(.76, 2.6), (1.2, 2.0), (1.2, -1.1)], 'alu', g, c_, u * (1 if x != 12 else -1), 7, lod=0, crease=50)          # sockets of the ridge pipes
    K.tube([at(56, 8), at(56, 8) * .55 + at(12, 8) * .45 + [0, -1, -2], at(12, 8) + [9, -5, -9]], .75, 'alu', g, sides=6, lod=1); K.tube([(-22, 2, 88), (-36, -6, 80), (-46, -9, 60), (-49, -8, ZS + 14)], .75, 'alu', g, sides=6, lod=1)
    # canvas: a sagging sheet over the port half, rotted into ragged tongues; rags along the pipes
    r = np.random.RandomState(8); nu, nv = 16, 12; xk = np.array([56, 12, -34.]); P = np.zeros((nu, nv, 3)); f2 = lambda a, b, k: fbm(np.array([a * 3.1]), np.array([b * 2.7]), k, 3, seed=63)[0]
    def onh(x, t): j = np.clip(t, 0, 8); i = int(j); return at(x, i) * (1 - j + i) + at(x, min(i + 1, len(H[x]) - 1)) * (j - i)
    for i in range(nu):
        for k in range(nv):
            a = np.clip((i + (0 < i < nu - 1) * r.uniform(-.42, .42)) / (nu - 1), 0, 1); b = np.clip((k + r.uniform(-.42, .42) * (k > 0)) / (nv - 1), 0, 1.04); t = 1.6 + 4.3 * b; j = 1 if a > .5 else 0; w = a * 2 - j; A, B = onh(xk[j], t), onh(xk[j + 1], t); sag = np.sin(np.pi * w) * (4.6 * np.sin(np.pi * min(b * 1.1, 1)) + 1.0) + 1.6 * np.sin(np.pi * w) * np.sin(b * 11 + w * 3); P[i, k] = A + (B - A) * w + [0, 0, .85 - sag] + np.array([0, 1.0, 0]) * (b < .25) * .9
    c = (np.arange(nu - 1) + .5) / (nu - 1); d = (np.arange(nv - 1) + .5) / (nv - 1); mk = np.array([[f2(a, b, 1.7) + .62 - .75 * b ** 1.6 - .35 * (a > .8) * b > 0 for b in d] for a in c]); mk[3:5, 4:6] = [[False, True], [False, False]]; mk[11:13, 3:5] = [[False, False], [True, False]]; mk[8, 2] = False; P, nb = tear(P, mk, 4, .42, .30); K.sheet(P, 'canvas', f, th=.22, edge=False, mask=mk, mask_low=mk, lod=3, out=(0, .3, 1), crease=80, dens=.8); lining(K, K.items[-1])
    E = np.argwhere((nb > 0) & (nb < 4)); wn = R0.T @ [0, 0, -1.]
    for i, j in E[r.permutation(len(E))[:9]]: a, l, w = r.uniform(0, 3), r.uniform(2.5, 9), r.uniform(.14, .5); K.strap([P[i, j] - wn * .1, P[i, j] + wn * l * .45 + [.4 * np.sin(a), .5 * np.cos(a), 0], P[i, j] + wn * l + [1.2 * np.sin(a), .9 * np.cos(a), 0]], [w, w * .8, w * .3], .05, 'canvas', f, up=(np.cos(a), np.sin(a), 0), sides='tb', ends=False, lod=0)          # frayed strips
    def pipe(x, y): h = np.asarray(H[x], float); h = h[3:-3]; o = np.argsort(h[:, 1]); return [float(np.interp(y, h[o, 1], h[o, k])) for k in (0, 1, 2)]
    for h_, y_, l, w in ((56, 14, 17, 7), (12, -7, 24, 9), (56, -27, 13, 8), (-34, 6, 18, 8), (12, -25, 15, 10), (-34, 28, 13, 7)):
        x0, y0, z0 = pipe(h_, y_); z0 -= .4; a, b = np.meshgrid(np.linspace(-.5, .5, 3), np.linspace(0, 1, 5), indexing='ij'); d = r.uniform(0, 3.1); w = w * (1 - .5 * b) * (1 + r.uniform(-.35, .35, a.shape) * (b > 0)); l = l * (1 + r.uniform(-.6, .3, (3, 1)) * b); Q = np.stack([x0 + a * w * np.cos(d) * (1 - .05 * b) + 1.5 * np.sin(3 * b + d), y0 + a * w * np.sin(d) * (1 - .05 * b) + 1.6 * np.sin(4 * b + a * 3) * b, z0 - b * l * (1 - .5 * np.abs(a - .15)) + .6 * np.cos(a * 6) * b], -1); Q = Q + (R0.T @ [0, 0, -1.] + [0, 0, 1]) * (b * l)[..., None] * .8; K.sheet(Q, 'canvas', f, th=.2, edge=False, lod=1, crease=70, dens=.8)


def radar(K, q):
    """radar on its pedestal mast behind the canopy, the scanner housing split open"""
    g = K.part(seed=65); p = K.part(seed=66, shots=[(-4, -11.4, 5, 1.0, 1), (6, 9.8, 6, 1.2, 1)]); m = K.mark(); lath(K, [(6.5, 0), (6.5, 1), (3.0, 2), (2.3, 6), (2.0, 62), (3.4, 63), (6.6, 65.4), (6.6, 66.4), (0, 66.4)], 'mount', g, (0, 0, 0), sides=12, lod=3)
    for a in (40, 160, 280): c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); K.tube([(2 * c, 2 * s, 34), (12 * c, 12 * s, .4)], .7, 'mount', g, sides=6, lod=1); K.box((12 * c - 1.6, 12 * s - 1.6, -.1), (12 * c + 1.6, 12 * s + 1.6, .6), 'mount', g, lod=0)
    for z in (22, 42): K.tube([(2.2, .5, z), (4, 5.5, z), (8.5, 1.5, z), (4, -5, z)][:3], .4, 'mount', g, sides=5, lod=0)
    lath(K, [(6.0, 66.0), (12.2, 66.8), (12.8, 68), (12.8, 69.4), (12.0, 69.6)], 'radome', p, (0, 0, 0), sides=18, lod=3); K.lathe([(12.0, 69.6), (0, 69.4)], 'alu', p, (0, 0, 0), (0, 0, 1), sides=18, out=(0, 0, 1), lod=2)
    n = 18; th = np.linspace(0, 2 * np.pi, n + 1); pr = np.array([(12.5, 69.5), (12.4, 72.5), (11.6, 75.4), (9.4, 77.3), (5.2, 78.4), (.1, 78.7)]); P = np.stack([np.stack([rr * np.cos(th), rr * np.sin(th), np.full(n + 1, zz)], -1) for rr, zz in pr], 1); r = np.random.RandomState(2); P[1:-1, 1:4] += r.normal(0, .22, (n - 1, 3, 3)); mk = np.ones((n, 5), bool); mk[10:14, 0:2] = False; mk[11:15, 2] = False; mk[12:14, 3] = False; it = K.grid(P, 'radome', p, out=('c', (0, 0, 69)), mask=mk, mask_low=np.ones_like(mk), fill_lod=2, lod=3); I = P * [.965, .965, 1] - [0, 0, .4]; a = K.grid(I, 'lam', p, out=('c', (0, 0, 69)), mask=mk, lod=1); a['flip'] ^= True
    V, F, C = [], [], (P[1:, 1:] + P[:-1, :-1]) / 2                                       # the broken edge: joins the two skins round the hole
    for i in range(n):
        for j in range(5):
            for u, v, e, f in ((i + 1, j, (i + 1, j), (i + 1, j + 1)), (i, j + 1, (i, j + 1), (i + 1, j + 1))):
                if u >= n or v > 4 or mk[i, j] == mk[u, v]: continue
                W = np.array([P[e], P[f], I[f], I[e]]); k = 4 * len(F); d = (C[u, v] - C[i, j]) * (1 if mk[i, j] else -1); V.append(W); F.append([k, k + 1, k + 2, k + 3] if np.cross(W[1] - W[0], W[2] - W[0]) @ d > 0 else [k + 3, k + 2, k + 1, k])
    m_ = len(F); K.raw(np.concatenate(V), [t for a, b, c, d in F for t in ((a, b, c), (a, c, d))], [w for k in range(m_) for w in ((k / m_, 0), ((k + 1) / m_, 0), ((k + 1) / m_, 1), (k / m_, 1))], 'torn', p, (3.2 * m_, 1.2), lod=1)
    K.box((-9, -1.5, 71), (9, 1.5, 74.4), 'alu', g, R=geo.rot('z', 25), bev=.4, lod=1); lath(K, [(2.4, 69.4), (1.6, 71.2)], 'steel', g, (0, 0, 0), sides=9, lod=1)
    K.tube([(2.2, 0, 60), (6, -1, 48), (3.2, -1.4, 30), (4, -1, 10), (9, 2, 1)], .5, 'rubber', g, sides=5, caps=False, lod=0); K.xform(m, geo.euler(20, 3.5, 5.2), (-48, 10, ZS))


# ---------------------------------------------------------------- engines, stern
def covers(K, q):
    p = K.part(seed=70, burn=[(-134, 24, 60, 40, 1.15)], shots=[(-84, 36, 50, 1.2, 1), (-98, 36, 47, 1.0, 1), (-90, 20, 61.8, 1.3, 2), (-76, 12, 61.8, 1.0, 2), (-69, 22, 52, 1.1, 0)], wear=[(-100, 20, 62, 34, .6)]); g = K.part(seed=71); lo, hi = np.array([-149., 3.4, ZA + .1]), np.array([-69., 36.6, 61.6])
    # port cover: a crowned box with louvres both sides, burnt through at its after end
    xs_ = np.array([-149, -146.6, -128, -108, -88, -71.4, -69.]); yy = np.array([3.4, 5.6, 14, 26, 34.4, 36.6]); top = np.zeros((7, 6, 3))
    for i, a in enumerate(xs_):
        for j, b in enumerate(yy): e = 2.0 * (i in (0, 6)) + 2.0 * (j in (0, 5)); top[i, j] = (a, b, 61.6 - e * .9 + .9 * np.sin(np.pi * (b - 3.4) / 33.2))
    top[1:3, 1:4, 2] -= np.array([[2.2, 4.6, 2.6], [1.2, 3.0, 1.5]]); mk = np.ones((6, 5), bool); mk[1, 2] = False; sg = K.sg(); it = K.grid(top, 'gel', p, out=(0, 0, 1), mask=mk, mask_low=np.ones_like(mk), sg=sg, crease=50); m_ = 6; inn = rrect_uv(m_, 1.0)[1] * L.ragged(24, 9, .6, 1.0, .4)[:, None]; r = np.random.RandomState(5); O, N = cut(K, it, 1, 2, 2, 3, np.stack([1.5 + .5 * inn[:, 0], 2.5 + .5 * inn[:, 1]], 1), r.normal(-.5, .5, 25) * np.r_[np.ones(24), 1], lod=2); c = O[:-1].mean(0); D = O - c; D /= np.linalg.norm(D, axis=1, keepdims=True); O[-1] = O[0]; K.grid(np.stack([O, O + D * .6 - N * .8, O + D * 3 - N * 1.2], 1), 'torn', p, out=('a', c, c + [0, 0, 1]), lod=1); K.items[-1]['flip'] ^= True; room(K, (-146, 8, 42), (-112, 34, 58), 'charred', p, skip='+z', lod=1, dens=.5)
    for sd, j in ((-1, 0), (1, 5)): K.grid(np.stack([top[:, j] * [1, 1, 0] + [0, 0, ZA], top[:, j]], 1), 'gel', p, out=(0, sd, 0), sg=sg, crease=50)
    for sd, i in ((-1, 0), (1, 6)): K.grid(np.stack([top[i] * [1, 1, 0] + [0, 0, ZA], top[i]], 1), 'gel', p, out=(sd, 0, 0), sg=sg, crease=50)
    def louv(y, sd, x0, n, z0, z1, pt):
        for k in range(n): a = x0 + 4.2 * k; K.grid(np.array([[[a, y, z], [a + 2.6, y + sd * 1.5, z], [a + 3.0, y + sd * .1, z]] for z in (z0, z1)]), 'gelp', pt, out=(-.2, sd, 0), lod=1, crease=20); K.raw([[a, y, z1], [a + 2.6, y + sd * 1.5, z1], [a + 3.0, y, z1]], [(0, 1, 2)], [[0, 0], [1, 1], [1, 0]], 'gelp', pt, (3, 1.5), out=(0, 0, 1), lod=1)
    louv(36.6, 1, -104, 7, 43, 55, p); louv(3.4, -1, -104, 7, 43, 55, p)
    def handle(c, d, pt=g): c, d = np.asarray(c, float), np.asarray(d, float); K.tube([c - d * 3, c - d * 3 + [0, 0, 1.8], c + d * 3 + [0, 0, 1.8], c + d * 3], .42, 'alu', pt, sides=5, caps=False, lod=0)
    handle((-80, 8, 61.9), (1, 0, 0)); handle((-104, 8, 62.0), (1, 0, 0))
    for a in (-140, -108, -78): K.box((a - 2.6, 36.4, ZA + .2), (a + 2.6, 38.0, ZA + 3.4), 'alu', g, lod=0)
    K.box((-69.2, 12, 44), (-64.6, 29, 57), 'gelp', p, bev=1.2, lod=1)
    [K.box((-64.8, 13.4, 46 + 2.6 * k), (-63.9, 27.6, 47.4 + 2.6 * k), 'gelp', p, lod=0, skip='-x') for k in range(4)]
    # starboard cover: torn off, its hinges and a strip of its flange are left
    r = np.random.RandomState(9); xs_ = np.linspace(-147, -71, 11); K.sheet(np.array([[[a, -38.0 - .5 * v, ZA + .3 + v * (3.0 + h)] for v in (0, .5, 1)] for a, h in zip(xs_, np.where(r.rand(11) < .3, 6.5, 0) + r.uniform(0, 2.6, 11))]), 'gelp', p, th=.35, edge=True, out=(0, -1, 0), lod=1)
    for a in (-140, -108, -78): K.box((a - 2.6, -39.6, ZA + .2), (a + 2.6, -38.5, ZA + 3.6), 'alu', g, lod=0)
    engine(K)


def engine(K):
    """Detroit Diesel 6V53N in the open bay: seen from above and from port"""
    e = K.part(seed=75); g = K.part(seed=76); m = K.mark()                              # x: crank axis, origin on it
    K.box((-19, -8.5, -4), (19, 8.5, 6), 'engine', e, bev=1.0, lod=2, skip='-z'); K.box((-17, -7, -11), (17, 7, -4), 'engine', e, lod=1, skip='-z')
    for sd in (1, -1):
        R = geo.rot('x', -sd * 31.5); t = np.array([0, sd * 3.0, 3.]); K.box((-17, -4.6, 0), (17, 4.6, 11), 'engine', e, R=R, t=t, bev=.6, lod=2); K.box((-17.6, -4.4, 11), (17.6, 4.4, 13), 'engine', e, R=R, t=t, lod=1); K.box((-16.8, -3.9, 13), (16.8, 3.9, 17), 'enginec', e, R=R, t=t, bev=1.2, lod=2)
        bolts(K, [R @ np.array([a, 0, 17.0]) + t for a in (-10, 10)], R @ [0, 0, 1.], .95, .9, 'steel', g); lath(K, [(1.7, 0), (1.7, 1.6), (0, 1.8)], 'steel', g, R @ np.array([2., 0, 16.8]) + t, R @ [0, 0, 1.], 9, lod=0)
        for x in (-11, 0, 11): K.tube([R @ np.array([x, sd * 4.2, 9]) + t, R @ np.array([x, sd * 7.2, 9.4]) + t, R @ np.array([x, sd * 8.2, 7.2]) + t], 1.7, 'rustx', g, sides=6, caps=False, lod=1)
        K.tube([R @ np.array([x, sd * 8.4, 6.4]) + t for x in (-15.5, 15)] + [R @ np.array([20, sd * 8.0, 7]) + t], [2.4, 2.4, 2.1], 'rustx', g, sides=8, lod=1); K.tube([R @ np.array([15, sd * -3.2, 12]) + t, R @ np.array([-15, sd * -3.2, 12]) + t], .45, 'steel', g, sides=5, lod=0)
        for x in (-10, 6): K.tube([R @ np.array([x, sd * -3.2, 12]) + t, R @ np.array([x + 1, sd * -4.4, 13.6]) + t, R @ np.array([x + 1, sd * -2.4, 15]) + t], .3, 'steel', g, sides=4, caps=False, lod=0)
    K.box((-12, -4.4, 9), (12, 4.4, 16.4), 'enginec', e, bev=.9, lod=1); K.box((-13.4, -4.8, 8.6), (-12, 4.8, 16.8), 'engine', e, lod=0); K.box((12, -4.8, 8.6), (13.4, 4.8, 16.8), 'engine', e, lod=0); K.box((-9.6, -5.4, 16.2), (9.6, 5.4, 21), 'engine', e, bev=1.4, lod=2)
    K.box((13.4, -3, 10), (18, 3, 17.6), 'engine', e, lod=1); lath(K, [(4.6, -11), (5, -10.4), (5, 10.4), (4.6, 11), (0, 11.4)], 'enginec', e, (22.5, 0, 12.5), (0, 1, 0), 12, lod=2); K.lathe([(4.6, -11), (0, -11.4)], 'enginec', e, (22.5, 0, 12.5), (0, 1, 0), sides=12, out=(0, -1, 0), lod=1); lath(K, [(1.6, 0), (1.6, 2.4), (2.1, 2.6), (2.1, 3.4), (0, 3.6)], 'steel', g, (22.5, 4, 17), sides=9, lod=1)
    lath(K, [(6.2, 0), (5.3, 1.3), (6.2, 2.6), (2, 2.7), (2, 3.6), (0, 3.6)], 'rustx', g, (19, 0, 0), (1, 0, 0), 12, lod=1); lath(K, [(3.0, 0), (2.4, 1.1), (3.0, 2.2), (0, 2.4)], 'rustx', g, (19.4, 11.5, 4.5), (1, 0, 0), 9, lod=1); lath(K, [(2.9, -9), (3.1, -8.4), (3.1, -1), (0, -.6)], 'steel', g, (19.6, 11.5, 4.5), (1, 0, 0), 11, lod=1)
    th = np.linspace(0, 2 * np.pi, 15); lp = [(6 * np.cos(a), 6 * np.sin(a)) for a in np.radians(np.linspace(118, 292, 7))] + [(11.5 + 2.9 * np.cos(a), 4.5 + 2.9 * np.sin(a)) for a in np.radians(np.linspace(-68, 118, 5))]; lp.append(lp[0]); K.strap([(20.4, a, b) for a, b in lp], .9, .4, 'rubber', g, up=[(0, a - 5, b - 2) for a, b in lp], close=True, lod=0)
    for y in (-10.4, -14.4): lath(K, [(1.9, 0), (2.0, 7.4), (2.2, 8.4), (2.0, 9.2), (0, 9.4)], 'od', g, (-9 + (y < -12) * 3, y, -5), sides=8, lod=1)
    K.tube([(22.5, 8.5, 15), (17, 12, 20), (4, 14.5, 19), (-12, 15.5, 14), (-24, 14, 8)], 1.3, 'rubber', g, sides=6, caps=False, lod=1); K.tube([(22.5, -8, 9), (24, -13, 2), (16, -15, -5)], 1.5, 'rubber', g, sides=6, caps=False, lod=1); K.tube([(-9, -11, 3), (-4, -10, 9), (2, -9.6, 14), (6, -5, 17)], .5, 'rubber', g, sides=5, caps=False, lod=0); K.tube([(-15, 12, 14), (-13, 7, 19), (-3, 3, 22), (6, 4, 22.6), (16, 2, 18.6)], .45, 'rubber', g, sides=5, caps=False, lod=0)
    lath(K, [(10.5, 0), (10.5, 3.2), (9, 5), (5, 6.4), (2.6, 12), (2.4, 18)], 'engine', e, (-19, 0, 0), (-1, 0, 0), 10, lod=1)
    K.xform(m, None, (-106, -20, 23)); K.box((-134, -31.6, 8.4), (-78, -28.6, 15), 'bay', e, lod=1); K.box((-134, -11.4, 8.4), (-78, -8.4, 15), 'bay', e, lod=1)
    lath(K, [(4.4, -6.4), (4.4, 6.4), (0, 6.6)], 'od', g, (-141, -26, 24), (0, 1, 0), 11, lod=1)


def stern(K, q):
    """two water jets under the transom: housing, steering nozzle, reversing bucket and links; exhausts, scuppers, eyes"""
    g = K.part(seed=80); t = K.part(seed=81); m = K.mark(); X = (-1, 0, 0)
    lath(K, [(9.4, -.1), (9.4, 1), (8.0, 1.4), (7.4, 3.8), (5.5, 7.8)], 'jet', t, (0, 0, 0), X, 18, lod=3, hard_i=range(0, 19, 2)); bolts(K, [(-1, 8.6 * np.cos(a), 8.6 * np.sin(a)) for a in np.radians(np.arange(0, 360, 60))], X, .75, .6, 'steel', g); lath(K, [(6.1, 7.3), (5.9, 10), (5.3, 12.3), (4.6, 12.3), (4.9, 8.4)], 'jet', t, (0, 0, 0), X, 18, lod=2, hard_i=range(0, 19, 2)); K.lathe([(5.0, 8.6), (0, 8.6)], 'void', t, (0, 0, 0), X, sides=11, out=X, lod=2)
    [lath(K, [(1.4, 5.4), (1.4, 7.6), (0, 7.9)], 'steel', g, (-9, 0, 0), (0, 0, d), 6, lod=1) for d in (1, -1)]; K.box((-10.4, -1.6, 7), (-1.4, 1.6, 8.4), 'jet', t, lod=1); K.tube([(-8.6, 0, 8.6), (-8.2, 5.4, 8.8), (-1, 7.6, 9.2), (.2, 7.8, 9.3)], .6, 'steel', g, sides=6, lod=1)
    n = 7; a = np.radians(np.linspace(-78, 78, n)); b = np.radians(np.linspace(8, 78, 4)); P = np.array([[[-9.2 - 3.6 * np.sin(2 * v) * .9, 7.4 * np.sin(u) * (.75 + .25 * np.cos(v)), 5.4 + 7.6 * np.sin(v) * np.cos(u * .8) * .9] for v in b] for u in a]); K.sheet(P, 'jet', t, th=.5, out=(-1, 0, .7), lod=2)          # the bucket, up
    for sd in (1, -1): K.strap([(-9.4, sd * 7.0, 8), (-7.4, sd * 6.6, 3), (-6.6, sd * 6.3, 0)], 1.8, .5, 'jet', t, up=(0, sd, 0), lod=1); K.tube([(-9.8, sd * 6, 10), (-3, sd * 6.4, 13.4), (.2, sd * 6.4, 14)], .55, 'steel', g, sides=6, lod=0)
    K.inst(m, [(None, (XT, 22, 15.6)), (None, (XT, -22, 15.6))])
    for y in (46, -46):                                            # exhausts: a rubber flap hangs from a strap round the pipe's lip
        lath(K, [(4.6, -.1), (4.6, .8), (3.4, 1), (3.3, 4.6), (2.75, 4.6), (2.6, 1.2)], 'jet', t, (XT, y, 27), X, 16, lod=2, hard_i=range(0, 17, 2)); K.lathe([(2.7, 1.2), (0, 1.2)], 'void', t, (XT, y, 27), X, sides=9, out=X, lod=1); lath(K, [(3.48, 3.5), (3.48, 4.25)], 'steel', g, (XT, y, 27), X, 16, lod=0)
        K.sheet(np.array([[[XT - 4.75 - (1.9 + .5 * (y < 0)) * v ** 1.3 - .25 * np.cos(u * 1.4), y + 3.3 * u * (1 if v < .7 else 1 - .22 * abs(u)), 30.5 - 7.0 * v - .35 * u * u * (v < .1)] for v in (0, .35, .7, 1)] for u in (-1, -.5, 0, .5, 1)]), 'rubber', g, th=.35, edge=True, out=(-1, 0, .2), lod=1); K.box((XT - 5.0, y - .9, 30.0), (XT - 3.4, y + .9, 30.8), 'steel', g, lod=0)
    for y in (-54, 54): lath(K, [(2.0, -.1), (2.0, .4), (1.2, .4), (1.2, .1)], 'alu', g, (XT, y, 38.4), X, 10, lod=1); K.lathe([(1.25, .12), (0, .12)], 'void', g, (XT, y, 38.4), X, sides=6, out=X, lod=0)
    for y in (-32, 32): K.box((XT - .9, y - 3, 36), (XT + .1, y + 3, 42), 'alu', g, lod=1); K.tube([(XT - .8, y, 37.4), (XT - 3.6, y, 37.6), (XT - 4.4, y, 39), (XT - 3.6, y, 40.4), (XT - .8, y, 40.6)], .75, 'steel', g, sides=6, lod=1)
    lath(K, [(1.9, 0), (1.9, 1.4), (1.5, 1.7), (1.4, 3.6), (0, 4.2)], 'lamp', g, (XT + 3, 0, 46.3), sides=8, lod=1)
    # splash rail over the jets, ensign staff in its socket (bent)
    K.tube([(XT, 38, 31), (XT - 6.5, 38, 31), (XT - 9, 34, 31), (XT - 9.4, 10, 31), (XT - 9.2, -12, 30.4), (XT - 8, -30, 28), (XT - 7.4, -36.5, 24.6)], .95, 'alu', g, sides=7, lod=2)
    for y in (22, -20): K.tube([(XT, y, 31), (XT - 9.2, y, 31)], .8, 'alu', g, sides=6, lod=1)
    lath(K, [(1.5, 0), (1.3, 5), (.8, 5.2)], 'alu', g, (-187, 30, 46.2), (-.1, .1, 1), 8, lod=1); K.tube([(-187.4, 30.4, 50), (-188.6, 31.6, 68), (-187.4, 34.6, 84), (-182, 39, 95.5)], [.6, .55, .5, .4], 'alu', g, sides=5, lod=2)


def gear(K, q):
    """what is left lying about: ammunition cans, a jerrycan, spent brass, a life jacket, rope"""
    g = K.part(seed=90); r = np.random.RandomState(17); W0 = lambda x, y: max(level(x, y, 26), ZS)
    def can(R, t):
        m = K.mark(); K.box((-5.6, -3, 0), (5.6, 3, 6.6), 'od', g, skip='-z+z', lod=2); K.box((-5.8, -3.2, 6.5), (5.8, 3.2, 7.6), 'od', g, lod=1); K.strap([(-2.6, 0, 7.6), (-2.2, 0, 8.4), (2.2, 0, 8.4), (2.6, 0, 7.6)], 1, .2, 'steel', g, sides='tb', ends=False, lod=0); K.box((5.7, -1.2, 3.6), (6.3, 1.2, 7), 'steel', g, lod=0); K.xform(m, R, t)
    can(geo.euler(20, 0, 0), (-54, 34, ZS - .1)); can(geo.euler(96, 0, 0), (-52, 22, ZS - .1)); can(geo.euler(-40, 12, 96), (18, -22, ZS + 4)); can(geo.euler(65, 0, 0), (-158, 38, ZA - .1)); can(geo.euler(10, 0, 0), (-168, 40, ZA - .1))
    m = K.mark(); K.box((-3.3, -6.6, 0), (3.3, 6.6, 17), 'od', g, bev=1.1, lod=2)
    for y in (-2.4, 0, 2.4): K.box((-.4, y - .5, 16.8), (.4, y + 2.2, 18.6), 'od', g, lod=0, skip='-z')
    lath(K, [(1.4, 0), (1.5, 1.4), (0, 1.6)], 'steel', g, (0, -5, 16.6), (0, -.4, 1), 8, lod=0); K.xform(m, geo.euler(12, 0, 0), (-56, -2, ZS))
    for k in range(7):
        a, b = r.uniform(-164, -152), r.uniform(-14, 26); m = K.mark() if k == 0 else m
        if k == 0: lath(K, [(0, -2), (.42, -2), (.42, 1.2), (.3, 1.9)], 'brass', g, (0, 0, 0), (1, 0, 0), 4, lod=0); base = K.items[m:]; del K.items[m:]
        k0 = K.mark(); K.items += [dict(i) for i in base]; K.inst(k0, [(geo.euler(r.uniform(0, 360), r.uniform(-6, 6), 0), (a, b - 18 * (k % 3 == 0), ZA + .42))])
    a = np.linspace(0, 4 * np.pi, 23); rad = 7 + .5 * np.sin(a * 1.3) + .12 * a; K.tube(np.stack([-34 + rad * np.cos(a), 34 + rad * .8 * np.sin(a), ZS + .8 + .09 * a], 1), .7, 'rope', g, sides=4, lod=1)
    m = K.mark(); u, v = np.meshgrid(np.linspace(0, 1, 6), np.linspace(0, 1, 4), indexing='ij'); K.sheet(np.stack([(u - .5) * 20, (v - .5) * 13 * (1 - .2 * np.cos(u * 9)), 1.0 + 1.6 * np.sin(np.pi * u) * np.sin(np.pi * v) * (1 + .5 * np.cos(u * 18))], -1), 'vest', g, th=1.0, lod=1, out=(0, 0, 1), crease=60); K.xform(m, geo.euler(28, 0, 0), (10, 26, ZS + .2))


# ---------------------------------------------------------------- river: silt, weed, creepers (world coordinates)
def creeper(K, pts, r, part, seed, leaves, size):
    """a climber through world points: winding stem, heart-shaped leaves in loose pairs that lie along the hull's side or face the sky"""
    from scipy.interpolate import CubicSpline
    g = np.random.RandomState(seed); pts = np.asarray(pts, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; f = CubicSpline(s, pts, axis=0); n0 = int(s[-1] / 11); tt = np.linspace(0, 1, n0 + 1); q = f(tt * s[-1]); w = np.gradient(q, axis=0); w = np.cross(w / np.linalg.norm(w, axis=1, keepdims=True), [0, .8, .6]); q += w * (1.9 * np.sin(np.arange(n0 + 1) * 1.9 + seed) + g.normal(0, .5, n0 + 1))[:, None] * np.clip(8 * tt * (1 - tt), 0, 1)[:, None]
    f = CubicSpline(tt, q, axis=0); n = int(s[-1] / 7); tt = np.linspace(0, 1, n + 1); q = f(tt); rs = r * .85 * (1 - .6 * tt) * np.clip(.45 + 4 * tt, 0, 1); b = local(q)
    for i, (x, y, z) in enumerate(b):                              # it lies on the planking and climbs over the strake: never inside either
        if y > 45 and XT < x < 150 and z < zs(x) + .3: h = float(np.clip((z - zc(x)[0]) / (zs(x) - zc(x)[0]), 0, 1)); b[i, 1] = max(y, side_y(x, h) + rs[i] + .15 + 1.5 * sstep(4.6, 3.8, zs(x) - z))
        elif y > 45 and XT < x < 150: b[i, 2] = max(z, zs(x) + rs[i] + .4)
    q = world(b); K.tube(q, rs, 'stem', part, sides=4, caps=False, lod=1); ch = K.chart(size, size * .85, 'leaf')
    for k in range(leaves):
        if k % 2 == 0: i = min(g.uniform(.1, n - .02), g.uniform(.1, n - .02) + n * .25, n - .02); a = g.uniform(0, 2 * np.pi)
        else: a += np.pi + g.normal(0, .5)
        b = q[int(i)] + (q[int(i) + 1] - q[int(i)]) * (i % 1); l = size * g.uniform(.6, 1.2); y = local(b)[1]; u = np.array([0, 1., .45]) if y > 62 else np.array([0, .25, 1.]); u = u + g.normal(0, .22, 3); u /= np.linalg.norm(u); e = np.cross(u, [1., 0, 0]); e /= np.linalg.norm(e); d = np.cos(a) * np.cross(e, u) + np.sin(a) * e; d = d + [0, 0, -.35]; d /= np.linalg.norm(d); w = np.cross(u, d); w /= np.linalg.norm(w); u = np.cross(d, w); b = b + d * r * .3
        V = b + np.array([d * l * c0 + w * l * c1 + u * l * c2 for c0, c1, c2 in ((0, 0, .05), (.13, .33, .15), (.52, .34, .13), (1, 0, -.08), (.52, -.34, .13), (.13, -.33, .15))]); V[:, 1] = np.minimum(V[:, 1], 57.6); T = np.array([[0, .5], [.13, .97], [.52, .98], [1, .5], [.52, .02], [.13, .03]])
        K.raw(V, [(0, 2, 1), (0, 3, 2), (0, 4, 3), (0, 5, 4)], T, 'leaf', part, None, chart=ch, lod=1, crease=70, out=u); K.raw(V - u * .06, [(0, 2, 3), (0, 3, 4)], T, 'leaf', part, None, chart=ch, lod=1, crease=70, out=-u)


def river(K, q):
    p = K.part(seed=95); r = np.random.RandomState(6)
    def silt(x0, x1, y0, y1, nx, ny, h, floor, amp=1.2, hi=99., mat='silt'):
        x, y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny), indexing='ij'); f = fbm(x * .05, y * .05, 3.3, 3, seed=61); z = np.clip(level(x, y, h + amp * 2 * f), floor - 1.6, hi); K.grid(world(np.stack([x, y, z], -1)), mat, p, out=(0, 0, 1), lod=2, crease=80, dens=.75)
    silt(XE + .3, XF - .7, -YW + .5, YW - .5, 11, 10, 26, ZS, 1.4, 45); silt(-147.8, -70.2, -35.8, -4.2, 6, 4, 27.5, 8, .6); silt(100, 136, -17, 17, 5, 5, 38, 31, .8, 60)
    x, v = np.meshgrid(np.linspace(XW + .6, XE - .5, 13), np.linspace(0, 1, 5), indexing='ij'); f = fbm(x * .06, v * 2, 1.0, 3, seed=62); K.grid(world(np.stack([x, -YW + .5 + v * (11 + 7 * f), ZA + 5.2 * (1 - v) ** 1.7 * (1 + .6 * f) - .4 * (v > .9)], -1)), 'silt', p, out=(0, 0, 1), lod=2, crease=80)
    # water hyacinth stranded on the silt, sedge growing in it
    hy = K.part(seed=96); base = []; ch = K.chart(5, 5, 'pad_'); cs = K.chart(3, 16, 'sedge')
    def leaf(c, d, L_, w): d = d / np.linalg.norm(d); s = np.cross(d, [0, 0, 1.]); s /= np.linalg.norm(s); u = np.cross(s, d); V = np.array([c, c + d * L_ * .35 + s * w * .5 + u * .4, c + d * L_ * .8 + s * w * .42 + u * .35, c + d * L_ - u * .1, c + d * L_ * .8 - s * w * .42 + u * .35, c + d * L_ * .35 - s * w * .5 + u * .4]); T = np.array([[0, .5], [.35, 1], [.8, .95], [1, .5], [.8, .05], [.35, 0]]); F = np.array([[3, 1, 0], [3, 2, 1], [3, 5, 4], [3, 0, 5]]); K.raw(V, F, T, 'pad_', hy, None, chart=ch, out=(0, 0, 1), lod=1, crease=70); K.raw(V - u * .06, F[:, ::-1], T, 'pad_', hy, None, chart=ch, out=(0, 0, -1), lod=1, crease=70)
    for bx, by in ((36, -30), (12, -36), (-22, -38), (44, -12), (-50, -40)):
        o = world([bx, by, max(level(bx, by, 26), ZS)])
        for k in range(6): a = k * 1.05 + r.uniform(-.3, .3); e = r.uniform(.25, .9); d = np.array([np.cos(a), np.sin(a), e]); t = o + d * r.uniform(2.5, 5) + [0, 0, 1]; K.tube([o, t], [.42, .22], 'stem', hy, sides=3, caps=False, lod=0); leaf(t, d * [1, 1, .3], r.uniform(3.6, 5.4), r.uniform(3.4, 4.6))
    for bx, by, n in ((56, -40, 8), (26, -43, 6), (-8, -44, 6), (-36, -45, 5), (-80, -44, 5), (-128, -45, 6), (128, -12, 4)):
        fl = ZA if bx < XE else ZS; o = world([bx, by, max(level(bx, by, 26 if bx < 90 else 38), fl if bx < 90 else 31) + (3 if bx < XE else -.4)])
        for k in range(n):
            a = r.uniform(0, 6.3); h = r.uniform(12, 25); b = o + [r.normal(0, 3), r.normal(0, 1.4), 0]; d = np.array([np.cos(a), np.sin(a), 0]); s = np.array([-d[1], d[0], 0]) * r.uniform(.3, .55); P = np.array([[b + d * h * .5 * t ** 2 + [0, 0, h * (t - .35 * t ** 3)] + s * k_ * (1 - t ** 2 * .92) for k_ in (-1, 1)] for t in (0, .5, 1)]); n_ = np.array([-d[0], -d[1], .6]); K.grid(P, 'sedge', hy, chart=cs, out=n_, lod=1, crease=80); K.grid(P - n_ * .04, 'sedge', hy, chart=cs, out=-n_, lod=1, crease=80)
    # weed hung up on the rail, guns and pipes at the last high water
    wd = K.part(seed=97); cw = K.chart(2.2, 14, 'weed')
    def weed(o, l, w): a = r.uniform(0, 3.1); s = np.array([np.cos(a), np.sin(a), 0]); t = np.linspace(0, 1, 4); c = np.maximum(np.asarray(o, float), [-999, -77.2, -999]) + np.stack([.9 * np.sin(t * 4 + a), 1.1 * np.cos(t * 3 + a), -t * l], -1) - [.9 * np.sin(a), 1.1 * np.cos(a), 0]; P = np.stack([c - s * (w * (1 - .75 * t))[:, None] / 2, c + s * (w * (1 - .75 * t))[:, None] / 2], 1); n_ = np.cross([0, 0, 1.], s); K.grid(P, 'weed', wd, chart=cw, out=n_, lod=1, crease=80); K.grid(P - n_ * .05, 'weed', wd, chart=cw, out=-n_, lod=1, crease=80)
    for k in range(15): x_ = r.uniform(-30, 178); y_ = -float(ys(x_)[0]) - 1.2; weed(world([x_, y_, zs(x_) - r.uniform(0, 3)]), r.uniform(4, 15), r.uniform(.6, 1.7))
    for k in range(6): A, t_ = GUNS[k % 2]; weed(world(A @ [r.uniform(14, 42), 0, -.95] + t_), r.uniform(4, 10), r.uniform(.5, 1.2))
    # creepers have come over the dry port quarter from the bank
    v = K.part(seed=98)
    def pts(*a): return [world(b) for b in a]
    def side(x_, z_): f = (z_ - zc(x_)[0]) / (zs(x_) - zc(x_)[0]); return (x_, side_y(x_, np.clip(f, 0, 1)) + 1.2, z_)
    creeper(K, pts(side(-176, 14), side(-170, 32), (-166, 68, 46), (-160, 58, 47.6), (-150, 48, 48.6), (-144, 40, 40), (-140, 37.6, 52), (-126, 30, 62.6), (-104, 14, 64), (-88, 2, 62.4), (-84, -6, 52)), .85, v, 3, 40, 6.7)
    creeper(K, pts(side(-120, 16), side(-108, 30), side(-90, 40), (-76, 69, 47), (-58, 62, 47.4), (-44, 55, 48.4), (-40, 55.6, 60), (-34, 57, 74), (-33.5, 49, 84), (-31, 43, 93)), .8, v, 5, 36, 6.4)
    creeper(K, pts(side(-42, 13), side(-26, 27), side(0, 40), (16, 68.4, 47), (28, 61, 47.6), (36, 55, 49), (44, 54.6, 66), (50, 53, 82.4), (54, 45, 90), (54, 40, 103)), .75, v, 8, 30, 6.1)
    creeper(K, pts((-168, 59, 47.4), (-176, 50, 48.6), (-184, 40, 48.6), (-190, 28, 48), (-195, 26, 38), (-196, 27, 26)), .7, v, 12, 19, 5.6); creeper(K, pts((-168, 59, 47.4), (-172, 30, 37), (-170, 6, 38), (-168.4, 4.6, 52), (-172, 4.4, 66), (-176, 0, 74.8)), .6, v, 14, 17, 5.4)
    # anchor and its line, over the starboard bow on the river bed
    g = K.part(seed=99); a = world([184, -14, 58.6]); b = np.array([192, -33, -.8]); mid = (a + b) / 2; K.tube([world([165, -3, 57.6]), world([174, -9, 59.4]), a, a + [1.5, -3.0, -4], mid + [1.5, -3, -5], b + [-3, 2, 2.4], b], .6, 'rope', g, sides=5, lod=1)
    m = K.mark(); K.tube([(0, 0, 0), (22, 0, 0)], .9, 'steel', g, sides=6, lod=1); K.tube([(21.6, -8, 0), (21.6, 8, 0)], .8, 'steel', g, sides=6, lod=1)
    for sd in (1, -1): K.raw(np.array([[20, sd * 1.2, 0], [21, sd * 6.4, 0], [7, sd * 4.6, 5.0], [20, sd * 1.2, -.7], [21, sd * 6.4, -.7], [7, sd * 4.6, 4.9]]), np.array([[0, 1, 2], [5, 4, 3], [0, 3, 4], [0, 4, 1], [1, 4, 5], [1, 5, 2], [2, 5, 3], [2, 3, 0]]) if sd > 0 else np.array([[2, 1, 0], [3, 4, 5], [4, 3, 0], [1, 4, 0], [5, 4, 1], [2, 5, 1], [3, 5, 2], [0, 3, 2]]), np.array([[0, 0], [1, 0], [.5, 1]] * 2), 'steel', g, (6, 14), lod=1)
    K.xform(m, geo.euler(-150, 14, 6), b)


def boat():
    K = Boat(); q = dict(hull=K.part(seed=1, lines=[dict(ax='x', at=[-300, -64.5], al='z', st='gap', w=.14, d=.08, sp=0, cell=False)], hatches=[dict(ax='yz', c=(0, 27), s=(8, 6), r=1.5, sp=2.8, rng=[('x', -193, -191)]), dict(ax='yz', c=(22, 15.6), s=(11.5, 11.5), r=11.5, sp=0, rng=[('x', -193, -191)]), dict(ax='yz', c=(-22, 15.6), s=(11.5, 11.5), r=11.5, sp=0, rng=[('x', -193, -191)]), dict(ax='xy', c=(-144, 22), s=(16, 7), sp=3, rng=[('z', -5, 10.5)]), dict(ax='xy', c=(-144, -22), s=(16, 7), sp=3, rng=[('z', -5, 10.5)])], spall=[(96, 57, 36, 24, 1.0), (118, 21, 66, 6, .5)], wear=[(0, 68, 46, 24, .5), (-80, 68, 46, 30, .5), (80, 60, 46, 30, .5), (190, 8, 44, 24, .7)]), fit=K.part(seed=2, burn=[(-118, 62, 50, 44, 1.0)]), deck=K.part(seed=3, wear=[(150, 0, 58, 40, .5), (90, 30, 50, 24, .7), (-10, 58, 46, 40, .6), (-140, 58, 46, 40, .6)], burn=[(-118, 54, 47, 38, 1.0)], shots=[(150, 14, 55, 1.2, 2), (132, 34, 51, 1.0, 2), (-60, 60, 46.3, 1.0, 2), (-20, 58, 46.3, 1.1, 2), (86, -30, 50, 1.1, 2)], hatches=[dict(ax='xy', c=(152, -14), s=(8, 8), r=2, sp=2.6)]), sole=K.part(seed=4, lines=[dict(ax='x', at=[-120, -20, 20], al='y', st='gap', w=.2, sp=0)], hatches=[dict(ax='xy', c=(-40, 0), s=(13, 16), r=1.5, sp=4)], burn=[(-150, 30, 35, 34, .8)]))
    hull(K, q); decks(K, q); tub(K, q); aftgun(K, q); cowl(K, q); armor(K, q); canopy(K, q); radar(K, q); covers(K, q); stern(K, q); gear(K, q); K.xform(0, R0, (0, 0, DZ)); river(K, q); return K


# ---------------------------------------------------------------- materials
GEL, CHALK, UNDER, LAM = _c(.232, .252, .158), _c(.425, .425, .325), _c(.57, .575, .51), _c(.595, .55, .41)
SLIME, MUD, DRY = _c(.155, .170, .075), _c(.245, .195, .130), _c(.44, .385, .285)


def boatctx(c):
    """the same texels in boat coordinates (seams, hits and wear are given there)"""
    q = copy.copy(c); q.P = local(c.P); q.N = c.N @ R0; return q


def spots(q, key):
    """marks (x, y, z, r, strength) -> 1 at the centre .. 0 at r, not mirrored"""
    o = np.zeros(q.n, np.float32)
    for p in np.unique(q.part):
        for x, y, z, r, k in q.parts[p].get(key, ()): s = np.nonzero(q.part == p)[0]; o[s] = np.maximum(o[s], k * np.clip(1 - np.linalg.norm(q.P[s] - [x, y, z], axis=1) / r, 0, 1))
    return o


def hits(q, soft=1.0):
    """bullet holes, each its own size and shape: (dark, broken edge, shatter lines and crazing, stain running down)"""
    d_, l_, z_, st = (np.zeros(q.n, np.float32) for _ in range(4))
    for p in np.unique(q.part):
        for i, (x, y, z, r, ax) in enumerate(q.parts[p].get('shots', ())):
            s = np.nonzero(q.part == p)[0]; D = q.P[s] - [x, y, z]; k = np.linalg.norm(D, axis=1); s, D, k = s[k < 14 * r], D[k < 14 * r], k[k < 14 * r]
            if not len(s): continue
            e = 1.0 + (1.1 if i % 5 == 2 else .35 * (i % 3) / 2); t = i * 2.1; a, b = [(1, 2), (0, 2), (0, 1)][int(ax)]; u, v = D[:, a] * np.cos(t) + D[:, b] * np.sin(t), D[:, b] * np.cos(t) - D[:, a] * np.sin(t); th = np.arctan2(v, u); w = 1 + .10 * np.sin(3 * th + i * 1.7) + .30 * M.nz(D, .9, 2, 640 + i); g = np.hypot(u / e, v) / w; edge = 1.12 + .55 * ((i * .618) % 1) ** 1.5
            n = 3 + i % 3; ray = np.abs((th / (2 * np.pi) * n + .21 * np.sin(k * .9 + i) + i * .37) % 1 - .5) * 2 * np.pi * k / n; ln = r * (3.0 + 1.6 * np.sin(np.floor(th / (2 * np.pi) * n + i * .37 + .5) * 2.3 + i))
            d_[s] = np.maximum(d_[s], smoothstep(1.02, .72, g / r)); l_[s] = np.maximum(l_[s], smoothstep(edge + .22, edge - .16, g / r) * np.clip(.65 + 1.2 * M.nz(D, 1.3, 2, 660 + i) + .35 * np.sin(th + i), 0, 1)); z_[s] = np.maximum(z_[s], smoothstep(.18, .05, ray) * smoothstep(ln, ln * .4, k) * (g > .8 * r))
            if ax < 2: st[s] = np.maximum(st[s], smoothstep(1.1 * r, .2 * r, np.abs(D[:, a] + .1 * D[:, 2])) * smoothstep(-13 * r, -2 * r, D[:, 2]) * (D[:, 2] < 0) * .8)
    return d_, l_, np.clip(z_, 0, 1), st


def weave(c, pitch=1.15):
    """woven roving: over-and-under squares; -> height -1 .. 1, tint"""
    u, v, _, _ = M.uv(c); a, b = u / pitch, v / pitch; o = (np.floor(a) + np.floor(b)) % 2; f = np.cos((a % 1 - .5) * np.pi), np.cos((b % 1 - .5) * np.pi); return np.where(o > 0, f[0] * .8 + .2 * f[1], f[1] * .8 + .2 * f[0]) * 2 - 1, o


def wet(c, o, amt=1.0, film=1.0, bands=1.0):
    """what the river did, by height over its bed: slime below the high-water mark, drying lines of silt above one another, drips"""
    P, N = c.P, c.N; up = np.clip(N[:, 2], 0, 1); n = M.nz(P, .035, 4, 601); f = M.nz(P, .28, 4, 602); g = M.nz(P, 1.1, 3, 603); z = P[:, 2] + 2.2 * n + .8 * f
    sub = smoothstep(WL + .7, WL - 1.2, z); deep = smoothstep(WL, WL - 24, z); film_ = sub * np.clip(.50 + .32 * deep + .75 * f + .3 * n + .15 * up, 0, 1) * film
    col = mix(SLIME * 1.25, _c(.235, .225, .115), np.clip(.5 + .9 * n + .4 * g, 0, 1)); col = mix(col, MUD, np.clip(deep * .6 + .5 * smoothstep(.1, .5, M.nz(P, .09, 4, 604)), 0, 1) * .75); o['color'] = mix(o['color'], col * (1 + .16 * g[:, None]), np.clip(film_, 0, .94) * amt)
    ln = np.max([smoothstep(w, w * .3, np.abs(z - WL + d)) * k for d, w, k in ((.3, 1.0, .9), (3.6, .6, .5), (7.8, .9, .45), (13.5, .7, .3))], 0) * np.clip(.60 + 1.2 * f, 0, 1) * bands * (1 - up) ** 1.5; o['color'] = mix(o['color'], DRY * (1 + .15 * g[:, None]), ln * .8 * amt)
    si = up ** 2 * smoothstep(WL + 9, WL - 3, z) * smoothstep(-.25, .3, f + .5 * n) * amt; o['color'] = mix(o['color'], mix(MUD, DRY, np.clip(.45 + f, 0, 1)), si * .85)
    t = np.clip(film_ * amt + si, 0, 1); o['rough'] = np.clip(o['rough'] * (1 - t) + (.56 + .3 * si + .12 * g) * t, .2, 1); o['metal'] = o['metal'] * (1 - .9 * t) * (1 - .7 * ln); o['height'] = o['height'] + t * (.05 * f + .05 * g) + .05 * ln
    return o


def charr(c, q, t, o, cloth=1.0):
    """burnt glass fibre: soot, blistered black resin, and bare cloth where the resin has gone"""
    if t.max() <= 0: return o
    n = M.nz(q.P, .10, 4, 611); f = M.nz(q.P, .7, 3, 612); h, _ = weave(c, .85); k = np.clip(t * 1.5 + .55 * n, 0, 2); soot, res, bare = smoothstep(.10, .55, k), smoothstep(.45, .62, k), smoothstep(.86, 1.02, k) * cloth
    o['color'] = mix(o['color'], o['color'] * .22 + .012, soot); o['color'] = mix(o['color'], _c(.045, .042, .038) * (1 + .7 * np.clip(f, 0, 1)[:, None]), res * .95); g = M.nz(q.P, .22, 4, 613); cl = mix(_c(.13, .125, .115), _c(.47, .455, .41), np.clip(.55 + .13 * h + .5 * f + 1.0 * g, 0, 1)); cl = mix(cl, _c(.27, .215, .13), smoothstep(0, .5, -g) * .5); o['color'] = mix(o['color'], cl, bare * .9); o['rough'] = o['rough'] * (1 - res) + res * (.55 + .4 * bare + .1 * f); o['metal'] = o['metal'] * (1 - soot); o['height'] = o['height'] + res * (1 - bare) * .10 * f + bare * (.045 * h - .10); return o


def gelcoat(c, base=GEL, fade=1.0, rough=.52, river=1.0, chips=1.0, grit=0.0):
    q = boatctx(c); P = q.P; F = M.Fields(q, c.d); up = np.clip(c.N[:, 2], 0, 1); n1 = M.nz(P, .018, 4, 621); n2 = M.nz(P, .13, 4, 622); n3 = M.nz(P, .85, 2, 623); wr = M._near(q, 'wear'); e = np.clip(c.edge, 0, 1)
    ch = np.clip(.30 + .55 * n1 + .25 * n2 + .45 * up, 0, 1) * fade; col = np.broadcast_to(np.asarray(base, np.float32), (c.n, 3)) * (1 + .10 * n2 + .05 * n3)[:, None]; col = mix(col, CHALK * (base / GEL) ** .5, ch * .62); r = rough + .22 * ch + .06 * n2; h = .010 * n3 + .02 * n1
    rain = smoothstep(.0, .6, M.nz(c.P, (.16, .16, .012), 5, 624)) * (1 - np.abs(c.N[:, 2])) ** 1.2; col = mix(col, col * _c(.60, .57, .47), rain * .55); pale = smoothstep(.15, .6, M.nz(c.P, (.22, .22, .010), 4, 625)) * (1 - np.abs(c.N[:, 2])); col = mix(col, CHALK * 1.05, pale * .22)
    if grit: g = M.nz(P, 2.3, 2, 626); h = h + .045 * g * grit; col = col * (1 + .10 * g * grit)[:, None]; r = r + .16 * grit; tr = smoothstep(.05, .5, n2 * .6 + wr - .35); col = mix(col, col * 1.22 + .03, tr * .5)
    # crazing, long scrapes along the boat, chips: undercoat first, then the laminate
    cz = smoothstep(.030, .008, np.abs(M.nz(P, .24, 3, 627))) * smoothstep(.16, .40, M.nz(P, .03, 3, 628)); col = mix(col, col * .62, cz * .42); h = h - .04 * cz
    sc = smoothstep(.42, .56, M.nz(P, (.035, 1.3, 1.3), 3, 629) + .20 * wr - .06) * (np.abs(q.N[:, 0]) < .6); k = .55 * n2 + .5 * n3 + .5 * wr + .16 * e; sp = spots(q, 'spall'); k = k + .62 * sp - .1 * (sp > 0); un = smoothstep(.41, .54, k) * chips; la = smoothstep(.57, .70, k) * chips; un = np.maximum(un, sc * .75 * chips); la = np.maximum(la, sc * smoothstep(.1, .4, n3) * .8 * chips); w_, _ = weave(c)
    col = mix(col, UNDER * (.80 + .15 * n3[:, None]), un * .85); col = mix(col, LAM * (.78 + .12 * w_[:, None] + .2 * n2[:, None]), la * .92); r = r + .12 * la; h = h - .035 * un - .05 * la + .025 * w_ * la
    col = mix(col, col * _c(.38, .35, .28), np.clip(F.groove * .9 + smoothstep(.45, 1.0, 1 - c.ao) * .45, 0, .9)); h = h + F.h; col = mix(col, col * .7, np.clip(F.rivet * 2, 0, 1) * .4)
    dk, lm, ray, st = hits(q); col = mix(col, col * _c(.52, .46, .36), st * .6); col = mix(col, col * .5, ray * .6 * (1 - lm)); col = mix(col, mix(_c(.47, .43, .32), _c(.30, .265, .185), np.clip(.5 + n3 + .6 * n2, 0, 1)), lm * .9); col = mix(col, _c(.012, .011, .010), dk); h = h - .10 * lm - .35 * dk - .03 * ray; r = r * (1 - dk) + dk
    o = dict(color=col, rough=np.clip(r, .2, 1), metal=np.zeros(c.n, np.float32), height=h); o = charr(c, q, spots(q, 'burn'), o); o = wet(c, o, river); o = M.moss(c, o, .55 * river, zref=-30, h=110.); o['color'] = np.clip(ao_tint(o['color'], c, .35), 0, 1); return o


def laminate(c, dark=0.0, river=1.0):
    q = boatctx(c); w, k = weave(c, 1.3); n = M.nz(q.P, .08, 4, 631); f = M.nz(q.P, .6, 3, 632); col = mix(_c(.36, .325, .215), _c(.60, .55, .41), np.clip(.5 + .16 * w + .8 * n, 0, 1)); col = mix(col, _c(.22, .175, .105), smoothstep(.1, .55, n * .5 + f * .5) * .6); o = dict(color=col * (1 - dark), rough=.62 + .12 * f, metal=0 * n, height=.05 * w + .04 * f); o = wet(c, o, river, 1.0); o['color'] = np.clip(o['color'] * (.5 + .5 * c.ao[:, None]), 0, 1); return o


def tornmat(c):
    q = boatctx(c); u, v, _, _ = M.uv(c); n = M.nz(q.P, .5, 3, 641); f = M.nz(q.P, 2.6, 2, 642); st = np.cos(u * 11 + 2.5 * n) * .5 + .5; col = mix(_c(.52, .48, .36), _c(.82, .79, .67), np.clip(.45 + .5 * st * .8 + .5 * f, 0, 1)); col = mix(col, _c(.30, .25, .155), smoothstep(.05, .5, n) * .65); return wet(c, dict(color=np.clip(ao_tint(col, c, .4), 0, 1), rough=.82 + 0 * n, metal=0 * n, height=.09 * st + .05 * f), .8, .7)


def rusted(c, base, k=1.0, river=1.0, rough=.55, gloss=0.0):
    """painted or parkerised steel after a few monsoons"""
    q = boatctx(c); P = q.P; F = M.Fields(q, c.d); n1 = M.nz(P, .05, 4, 651); n2 = M.nz(P, .35, 4, 652); n3 = M.nz(P, 1.1, 2, 653); e = np.maximum(M.edge_wear(c, .5), .6 * np.clip(c.edge, 0, 1)); low = smoothstep(WL + 26, WL - 4, c.P[:, 2]); t = .55 * n1 + .6 * n2 + .32 * e + .30 * low + .28 * (k - 1); rs = smoothstep(.10, .34, t); sc = smoothstep(.42, .62, t + .2 * n3); base = np.broadcast_to(np.asarray(base, np.float32), (c.n, 3)); col = base * (1 + .12 * n2 + .08 * n3)[:, None]; col = mix(col, col * 1.35 + .03, np.clip(c.N[:, 2], 0, 1) * .35)
    ru = mix(_c(.150, .088, .058), _c(.375, .215, .120), np.clip(.42 + .75 * n3 + .35 * n2, 0, 1)); col = mix(col, ru, rs * .93); col = mix(col, _c(.105, .070, .052) * (1 + .5 * n3[:, None]), sc * .55); dr = smoothstep(.1, .5, M.nz(c.P, (.5, .5, .03), 3, 654)) * (1 - np.abs(c.N[:, 2])) * (1 - rs); col = mix(col, _c(.29, .175, .10), dr * .4); col = mix(col, col * .4, F.groove * .7)
    return M.moss(c, wet(c, dict(color=np.clip(ao_tint(col, c, .45), 0, 1), rough=np.clip(rough + .3 * rs + .08 * n3, .25, 1), metal=np.clip(.55 * (1 - rs) * gloss + .12 * rs, 0, 1), height=.02 * n3 + rs * (.03 * n2 + .05 * n3) + F.h), river * .85), .35, zref=-30, h=110.)


def armorplate(c):
    """ceramic-faced armour: paint, 6-inch tiles showing through, struck tiles shattered to white"""
    q = boatctx(c); o = rusted(c, _c(.232, .248, .160), .72); P = q.P; face = np.abs(q.N[:, 1]) > .7; t = np.array([p.get('tiles', 0) for p in c.parts])[c.part] * face; u, v, w, h = M.uv(c); a, b = np.abs((u / 6 + .5) % 1 - .5) * 6, np.abs((v / 6 + .5) % 1 - .5) * 6; g = smoothstep(.22, .08, np.minimum(a, b)) * t; o['color'] = mix(o['color'], o['color'] * .72, g * .45 * smoothstep(-.3, .2, M.nz(P, .06, 3, 662))); o['height'] = o['height'] - .06 * g; dk, lm, ray, st = hits(q); n = M.nz(P, 1.1, 2, 661); o['color'] = mix(o['color'], o['color'] * _c(.72, .56, .42), st * .5); o['color'] = mix(o['color'], _c(.135, .125, .105), lm * .85); o['color'] = mix(o['color'], _c(.315, .305, .28) * (1 + .5 * n[:, None]), dk * .9); o['color'] = mix(o['color'], o['color'] * .42, ray * .7 * (1 - dk)); o['metal'] = np.clip(o['metal'] * (1 - lm) + .35 * dk, 0, 1); o['rough'] = o['rough'] * (1 - dk) + .62 * dk; o['height'] = o['height'] - .06 * lm - .22 * dk + .05 * n * dk - .03 * ray; return o


def alloy(c, painted=.75):
    """aluminium fittings: olive paint worn to dull oxidised metal, white bloom in the corners"""
    q = boatctx(c); P = q.P; n1 = M.nz(P, .06, 4, 671); n2 = M.nz(P, .4, 4, 672); n3 = M.nz(P, 1.15, 2, 673); e = np.maximum(M.edge_wear(c, .4), .5 * np.clip(c.edge, 0, 1)); b = smoothstep(.27, .47, .5 * n1 + .5 * n2 + .22 * n3 + .42 * e + .32 * (1 - painted) - .02); col = GEL * 1.12 * (1 + .1 * n2[:, None]); col = mix(col, CHALK * 1.0, np.clip(c.N[:, 2], 0, 1) * .35); me = mix(_c(.40, .405, .39), _c(.60, .605, .59), np.clip(.5 + .7 * n3, 0, 1)); col = mix(col, me, b); bl = smoothstep(.2, .5, n2 + .5 * (1 - c.ao)) * b; u, v, w_, h_ = M.uv(c); lg = np.maximum(w_, h_) > 200; a_ = np.where(w_ > h_, u, v); t_ = np.where(w_ > h_, v, u); d_ = np.hypot((a_ / 9 % 1 - .5) * 9, t_ - np.minimum(w_, h_) / 2); sw = smoothstep(.62, .45, d_) * lg; col = mix(col, me * .62, sw); n3 = n3 + 6 * sw - 9 * smoothstep(.2, .05, np.abs(d_ - .75)) * lg; col = mix(col, _c(.70, .70, .66), bl * .5)
    return M.moss(c, wet(c, dict(color=np.clip(ao_tint(col, c, .4), 0, 1), rough=np.clip(.58 - .10 * b + .25 * bl + .06 * n3, .3, 1), metal=np.clip(b * (.75 - .6 * bl), 0, 1), height=-.02 * b + .015 * n3), .85), .3, zref=-30, h=110.)


def flat(col, r=.85, s=.4, h=.05, river=.9, var=.4):
    def f(c): q = boatctx(c); n = M.nz(q.P, s, 3, 9); g = M.nz(q.P, s * 3.2, 2, 10); return wet(c, dict(color=np.clip(ao_tint(np.asarray(col, np.float32) * (1 + var * n + .5 * var * g)[:, None], c, .45), 0, 1), rough=np.clip(r + .08 * g, 0, 1), metal=0 * n, height=h * g), river)
    return f


def shaders():
    import p_veh_c123 as C; base = C.shaders(9e3, 1.0)
    def foam(c): q = boatctx(c); n = M.nz(q.P, .5, 3, 681); g = M.nz(q.P, 2.4, 2, 682); return dict(color=np.clip(ao_tint(mix(_c(.50, .43, .28), _c(.72, .67, .52), np.clip(.5 + n + .4 * g, 0, 1)), c, .5), 0, 1), rough=.95 + 0 * n, metal=0 * n, height=.16 * g + .1 * n)
    def coam(c): o = gelcoat(c, _c(.345, .375, .315), .8, .55); return o
    def sole(c): o = gelcoat(c, _c(.275, .300, .240), .8, .66, grit=1.5); s = smoothstep(-.35, .35, M.nz(c.P, .045, 4, 683) + .5 * smoothstep(20, -44, local(c.P)[:, 1]) - .1); o['color'] = mix(o['color'], mix(MUD, DRY, np.clip(.5 + M.nz(c.P, .2, 3, 684), 0, 1)), s * .8); o['rough'] = o['rough'] * (1 - s) + .93 * s; o['height'] += s * .08 * M.nz(c.P, .7, 3, 685); return o
    def bay(c): o = laminate(c, .45); s = smoothstep(-.2, .5, M.nz(c.P, .06, 4, 686)); o['color'] = mix(o['color'], _c(.055, .050, .042), s * .6); return o
    def gunj(c): o = rusted(c, _c(.115, .115, .11), .95, gloss=.8); u, v, w, h = M.uv(c); x = v; t = (u / w * 6 + .5 * (np.floor((x - 2.2) / 2.1) % 2)) % 1 - .5; d = np.hypot(t * w / 6, ((x - 2.2) / 2.1 % 1 - .5) * 2.1); k = smoothstep(.62, .45, d) * (x > 2.4) * (x < 9.6); o['color'] = mix(o['color'], _c(.02, .018, .016), k); o['height'] = o['height'] - .25 * k; return o
    def silt(c): P = c.P; n = M.nz(P, .055, 4, 691); f = M.nz(P, .5, 4, 692); g = M.nz(P, 2.0, 2, 693); ck = smoothstep(.05, .012, np.abs(M.nz(P, .16, 2, 694))) * smoothstep(-.1, .2, n); col = mix(MUD * .92, DRY * .94, np.clip(.45 + .9 * n + .3 * f, 0, 1)); col = mix(col, SLIME * 1.5, smoothstep(.12, .45, f * .6 - n * .5) * .6); col = mix(col, col * .45, ck * .8); lf = smoothstep(.50, .56, M.nz(P, .75, 2, 695)); col = mix(col, _c(.29, .18, .085), lf * .7); return dict(color=np.clip(ao_tint(col * (1 + .10 * g[:, None]), c, .4), 0, 1), rough=np.clip(.86 - .3 * smoothstep(.1, -.4, n), .4, 1), metal=0 * n, height=.10 * f + .05 * g - .22 * ck + .08 * lf)
    def leaf(c): o = base['leaf'](c); n = M.nz(c.P, .06, 3, 474); o['color'] = np.clip(mix(o['color'] * _c(.92, .84, .95), _c(.36, .31, .13), smoothstep(.12, .4, n) * .6), 0, 1); return o
    def crazed(c):
        q = boatctx(c); u, v, w, h = M.uv(c); P = q.P; n = M.nz(P, .12, 4, 711); f = M.nz(P, .9, 3, 712); e = np.minimum(np.minimum(u, w - u), np.minimum(v, h - v)); d = np.hypot(u - w * .62, v - h * .45); th = np.arctan2(v - h * .45, u - w * .62); ray = np.abs((th / (2 * np.pi) * 11 + .10 * np.sin(d * .7)) % 1 - .5) * 2 * np.pi * d / 11; k = np.maximum(smoothstep(.16, .04, ray), smoothstep(.16, .05, np.abs(d - 3.2 - .5 * np.sin(th * 5))) * .8); k = np.maximum(k, smoothstep(.05, .01, np.abs(M.nz(P, .3, 2, 713))) * smoothstep(5, 0, e) * .6); ds = np.clip(.35 + .6 * n + .25 * f + smoothstep(4, 0, e) * .5 + .35 * smoothstep(.5, 0, v / h), 0, 1)
        col = mix(_c(.105, .125, .110), _c(.40, .375, .27), ds * .85); col = mix(col, _c(.62, .62, .55), k * .7); return dict(color=np.clip(ao_tint(col, c, .3), 0, 1), rough=.14 + .55 * ds, metal=0 * n, height=-.03 * k)
    def pad_(c): u, v, w, h = M.uv(c); b = np.abs(v / h - .5); n = M.nz(c.P, .3, 3, 471); col = mix(_c(.14, .215, .075), _c(.29, .35, .13), np.clip(n + .5, 0, 1)); vn = smoothstep(.05, .0, np.abs((b * 9 + 1.6 * u / w) % 1 - .5) * .4); return dict(color=mix(col, col * 1.3, vn * .4), rough=.42 + 0 * n, metal=0 * n, height=-.03 * vn)
    def sedge(c): n = M.nz(c.P, .2, 3, 472); u, v, w, h = M.uv(c); col = mix(_c(.22, .29, .10), _c(.42, .42, .20), np.clip(n + .5, 0, 1)); return dict(color=mix(col, _c(.47, .39, .22), smoothstep(.62, 1, v / h) * .8), rough=.6 + 0 * n, metal=0 * n, height=0 * n)
    def dash(c): o = M.panel_black(c); n = M.nz(c.P, .4, 3, 91); s = np.clip(smoothstep(-.25, .5, n) * .55 + .12, 0, 1); o['color'] = mix(o['color'], DRY * .62, s); o['rough'] = o['rough'] * (1 - s) + .9 * s; return o
    def canvas(c, back=False):
        """back: the side that looks down, with daylight coming through the wet cloth (as on the burnt truck)"""
        c = copy.copy(c); c.ao = np.maximum(c.ao, .85); o = M.fabric(c, _c(.285, .295, .20), 1.5); u, v, w, h = M.uv(c); wv = np.cos(u * 6.5) * np.cos(v * 6.5); o['color'] = o['color'] / (1 + .05 * wv)[:, None]; fo = M.nz(c.P, (.07, .24, .24), 3, 703); o['height'] = .26 * fo + .04 * M.nz(c.P, .9, 2, 704); o['color'] = o['color'] * (1 + .28 * fo)[:, None]; e = smoothstep(4, 0, np.minimum(np.minimum(u, w - u), np.minimum(v, h - v)) + 4 * fo); o['color'] = mix(o['color'], _c(.17, .15, .095), e * .6); n = M.nz(c.P, .06, 4, 701); o['color'] = mix(o['color'], _c(.40, .385, .30), smoothstep(-.1, .5, n) * .5); o = M.moss(c, o, .7, zref=60, h=60); o['ao'] = c.ao
        if back: g = o['color'].mean(1, keepdims=True); o['color'] = np.clip(mix(o['color'], g * _c(1.02, 1.05, .86), .4) * (1.75 * (1 + .45 * fo))[:, None], 0, 1)
        return o
    def engine(b, k): return lambda c: rusted(c, b, k, .75)
    def radome(c): return gelcoat(c, _c(.30, .31, .235), .35, .55)
    return {'gel': gelcoat, 'gelp': lambda c: gelcoat(c, GEL * 1.12, .9, .55, chips=1.1), 'coam': coam, 'deck': lambda c: gelcoat(c, GEL * 1.06, 1.05, .60, grit=1.0), 'sole': sole, 'lam': laminate, 'lamd': lambda c: laminate(c, .08), 'bay': bay, 'torn': tornmat, 'foam': foam, 'charred': lambda c: charr(c, boatctx(c), np.full(c.n, .55), laminate(c, .5)),
            'alu': alloy, 'jet': lambda c: alloy(c, .35), 'steel': lambda c: rusted(c, _c(.30, .30, .285), 1.15, gloss=.8), 'mount': lambda c: rusted(c, _c(.225, .243, .158), .95), 'od': lambda c: rusted(c, _c(.240, .245, .150), 1.0), 'gun': lambda c: rusted(c, _c(.125, .125, .12), .85, gloss=.8), 'gunj': gunj, 'armor': armorplate, 'engine': engine(_c(.315, .330, .262), .95), 'enginec': engine(_c(.35, .368, .295), .8), 'rustx': lambda c: rusted(c, _c(.2, .15, .12), 1.6),
            'rubber': flat((.075, .073, .070), .78), 'pad': lambda c: wet(c, M.fabric(c, _c(.13, .13, .11), 1.3)), 'vest': lambda c: wet(c, M.fabric(c, _c(.44, .27, .11), 1.4), .8), 'lagg': lambda c: M.fabric(c, _c(.45, .42, .33), 1.8), 'canvas': canvas, 'canvasb': lambda c: canvas(c, True), 'rope': flat((.40, .35, .24), .92, 1.4, .1), 'brass': flat((.38, .33, .17), .5, 1.0, .02, .5), 'lamp': flat((.10, .13, .12), .25, .5, .01), 'lens': flat((.07, .085, .085), .16, .3, .0, .6), 'void': flat((.010, .010, .009), 1.0, river=0), 'crazed': crazed,
            'radome': radome, 'dash': dash, 'silt': silt, 'leaf': leaf, 'stem': flat((.175, .160, .095), .85, .4, .05, river=0), 'pad_': pad_, 'sedge': sedge, 'weed': flat((.16, .17, .07), .5, .6, .05, .3)}


def spec(hulls, targets=None):
    K = boat(); tg = (9400, 3700, 985) if targets is None else targets
    return dict(lods=[K.mesh(0)] if not tg else K.lods(tg), lod_thresholds=[0.0, 3.0, 8.0, 19.0], size=2048, ground=0.0, res=1.4, surface='metal', metal=True, shaders=shaders(), decal_imgs={}, hulls=hulls, stock={}, normal_strength=.95, atlases={'main': dict(size=2048, fill=.86), 'fit': dict(size=2048, fill=.86)})
