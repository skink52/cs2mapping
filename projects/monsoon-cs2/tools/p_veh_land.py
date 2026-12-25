"""Burnt M113 and burnt M35 truck, rebuilt from real dimensions on the old props' origins, pose, boxes and hulls.
M113: hull 4.86 x 2.69 m, roof 1.85 m, 24-in dual road wheels, 15-in track of 6-in shoes (63 + 64); the hull is aluminium armour, so the
fire leaves it chalky grey with soot round the openings and scorched olive at the cool end; only the running gear rusts.
M35: 9.00-20 tyres (dual behind), 8 x 12 ft cargo body with racks and bows, soft-top cab, in-line six under a hood that lifts from the nose.
The hull helpers keep one set of stations on both sides of every shared edge, so the plates stay closed after sagging and warping."""
import copy
import numpy as np
import geo
import p_veh_lib as L
import p_veh_mat as M
from shaders import _c, mix, part_param
from p_veh_lib import lerp
from noise import fbm, cells, hash01, smoothstep


class Kit(L.Kit):
    def box(self, lo, hi, mat, part, bev=0.0, lod=3, **k):
        """corners sorted (the kit's box is a sheet when lo > hi); from LOD2 on a bevelled box is drawn plain on the same charts: its chamfers drop
        out there and would leave the edges open"""
        lo, hi = np.asarray(lo, float), np.asarray(hi, float); assert np.abs(hi - lo).min() > .05, (lo, hi); lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
        if not bev or lod < 2 or k.get('minlod'): return super().box(lo, hi, mat, part, bev=bev, lod=lod, **k)
        m = len(self.items); super().box(lo, hi, mat, part, bev=bev, lod=1, **k); n, c = len(self.items), len(self.charts); super().box(lo, hi, mat, part, lod=lod, minlod=2, **k)
        for a, b in zip(self.items[n:], self.items[m:]): a['chart'] = b['chart']
        del self.charts[c:]

    def _item_mesh(self, it, tol, lod):
        """grids that share a ring ('loft') drop the same rows of it in every LOD, so no hole opens between them"""
        return super()._item_mesh(dict(it, hard_i=[*it['hard_i'], *L._dp(it['loft'], tol, it['hard_i'], True)]) if tol > 0 and 'loft' in it else it, tol, lod)


def lath(K, prof, mat, part, c, ax=(0, 1, 0), sides=16, **kw):
    """lathe facing outward. A pole of any size gets a planar chart of its own (a fan): on the lathe's chart half of every pole quad is never baked and
    shows as a star of seams"""
    q = np.asarray(prof, float); c, ax = np.asarray(c, float), np.asarray(ax, float); o = ('a', c, c + ax); u = ax / np.linalg.norm(ax); m = lambda p: (np.diff(p[:, 1]) * (p[1:, 0] + p[:-1, 0]) ** 2).sum(); a, b = (1 if q[0, 0] == 0 else 0), (len(q) - 1 if q[-1, 0] == 0 else len(q)); r = q[a:b]
    if 'mask' in kw or sides < 8 or (a == 0 and b == len(q)) or len(r) < 2 or q[:, 0].max() < 1.4: return K.lathe(prof, mat, part, c, ax, sides=sides, out=o, **kw)
    kw.setdefault('sg', K.sg()); it = K.lathe(r, mat, part, c, ax, sides=sides, out=o, **kw); it['flip'] ^= m(r) * m(q) < 0; it['loft'] = it['P']; k = {x: y for x, y in kw.items() if x not in ('wh', 'hard_j')}
    for on, j, p, s in ((a, 0, q[0], -1), (b < len(q), -1, q[-1], 1)):
        if on: K.fan(it['P'][:, j], c + u * p[1], mat, part, u * s * np.sign(m(q)), **k)['loft'] = it['P']
    return it


def rnd(pts, r=3.0, k=3, closed=False):
    """polyline with its corners rounded: k + 1 points on each, r from the corner at most"""
    P = np.asarray(pts, float); n = len(P)
    if closed: m = (P[0] + P[1]) / 2; P = np.vstack([m, P[1:-1], P[0], m]); n = len(P)
    Q = [P[0]]
    for a, b, d in zip(P[:-2], P[1:-1], P[2:]):
        u, v = a - b, d - b; lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        if (u @ v) / (lu * lv) < -.985: Q.append(b); continue
        e = min(r, .46 * lu, .46 * lv); Q += [(b + u / lu * e) * (1 - t) ** 2 + 2 * b * t * (1 - t) + (b + v / lv * e) * t * t for t in np.linspace(0, 1, k + 1)]
    return np.array(Q + [P[-1]])
def place(K, R, dz): K.xform(0, R, (0, 0, dz))


def warp(K, amp, freq, seed, mark=0): K.deform(lambda V: V + amp * np.stack([fbm(V[:, 0] * freq, V[:, 1] * freq, V[:, 2] * freq + 7 * k, 2, seed=seed + k) for k in range(3)], 1), mark)


def bolts(K, pts, n, r, h, mat, part, sides=6, lod=0, **kw):
    """bolt heads at pts, all along n; they share one chart"""
    m = K.mark(); K.lathe([(r, -.1), (r * .86, h), (0, h * 1.08)], mat, part, (0, 0, 0), n, sides=sides, out=('a', (0, 0, 0), n), lod=lod, crease=35, **kw); K.inst(m, [(None, p) for p in pts])


def bead(K, pts, mat, part, r=.42, lod=1, **kw):
    """weld seam: half a rope laid in the corner of two plates"""
    K.tube(np.asarray(pts, float), r, mat, part, sides=5, caps=False, lod=lod, **kw)


def holed(K, at, x0, x1, y0, y1, c, r, mat, part, out, jag, **kw):
    """the plate cell (x0..x1, y0..y1) with a round hole at c; at(a, b) -> point. Returns the rim"""
    n = len(jag) - 1; t = np.linspace(0, 2 * np.pi, n + 1) + np.pi / 4; k = 1 / np.maximum(np.abs(np.cos(t)), np.abs(np.sin(t))); hx, hy = (x1 - x0) / 2, (y1 - y0) / 2; mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    q = lambda s: np.stack([(1 - s) * (mx + hx * k * np.cos(t)) + s * (c[0] + r * jag * np.cos(t)), (1 - s) * (my + hy * k * np.sin(t)) + s * (c[1] + r * jag * np.sin(t))], 1)
    Q = np.stack([q(0.), q(.55), q(1.)], 1); Q[-1] = Q[0]; T = np.stack([(Q[..., 0] - x0) / (2 * hx), (Q[..., 1] - y0) / (2 * hy)], -1); m = np.array([mx, my]); Q[:, 0] = m + (Q[:, 0] - m) * 1.03; P = at(Q[..., 0], Q[..., 1]); P[:, 0] -= np.asarray(out, float) * .07          # the border tucks under the plate round it
    K.grid(P, mat, part, T=T, wh=(2 * hx, 2 * hy), out=out, **kw); return Q[:, -1]


# ---------------------------------------------------------------- M113
ZI = np.array([41, 48, 60, 71.4])
G113 = lambda x: -1.89 + .0262 * x                                 # the ground (sunk 1.5 u) under the nose-down hull, in hull coordinates
XS = np.array([-96, -86, -82, -53, -24, 0, 4, 16, 24, 27, 43, 52, 58, 78, 96.]); YS = np.array([-53, -38, -30, -25, -1, 21, 28, 38, 53.])


def _shoe(K, p, fine, knuckles=(-5.9, 0, 5.9, -2.95, 2.95), guide=True):
    """one track shoe: x along the track, y across (15 u), z away from the wheels. Web with a rubber pad, interleaving hinge knuckles (three in
    front, two behind, on the pins 6 u apart), centre guide. fine: the shoes of the thrown track, seen from a yard away"""
    m = K.mark(); K.box((-2.15, -7.4, -.55), (2.15, 7.4, .4), 'shoe', p, lod=1, dens=2.4, taper=lambda q: q * np.stack([1 - .08 * (q[..., 2] > 0), 1 - .02 * (q[..., 2] > 0), 1 + 0 * q[..., 0]], -1)); ch = (K.items[m + 5]['chart'], K.items[m + 4]['chart'])
    a = np.radians([-68, 68] if fine else [-60, 60]); r = .78
    def kn(x, y0, y1, s):
        q = np.stack([x + s * r * np.cos(a), -.08 + r * np.sin(a)], 1); q = np.vstack([[x - s * 1.0, q[0, 1]], q, [x - s * 1.0, q[-1, 1]]]); P = np.stack([np.stack([q[:, 0], np.full(len(q), y), q[:, 1]], 1) for y in (y0, y1)], 1)
        K.grid(P, 'lug', p, out=('a', (x, 0, -.08), (x, 1, -.08)), lod=0, dens=2, crease=60)
        for y, d in ((y0, -1), (y1, 1)):
            if abs(y) < 7: continue                                                               # inner faces close on the next shoe's knuckles
            V = np.stack([q[:, 0], np.full(len(q), y), q[:, 1]], 1); n = len(q); K.raw(V, [(0, i, i + 1) for i in range(1, n - 1)], (q - q.min(0)) / np.ptp(q, 0), 'lug', p, tuple(np.ptp(q, 0)), out=(0, d, 0), lod=0)
    for y in knuckles: kn(3.0, y - 1.2, y + 1.2, 1) if abs(y) != 2.95 else kn(-3.0, y - 1.65, y + 1.65, -1)
    if guide: K.box((-1.1, -.62, -3.1), (1.1, .62, -.5), 'lug', p, skip='+z', lod=0, dens=2, taper=lambda q: q * np.stack([1 - .45 * (q[..., 2] < -2), 1 - .35 * (q[..., 2] < -2), 1 + 0 * q[..., 0]], -1)); return ch


def _run(K, p, path, pitch=6.0, side=None, fine=False):
    """shoes along a 3-D path; side: cross direction per path point. Returns shoe charts"""
    pts = np.asarray(path, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; n = int(round(s[-1] / pitch)); t = (np.arange(n) + .5) * s[-1] / n; f = lambda u: np.stack([np.interp(u, s, pts[:, k]) for k in range(3)], -1); c = f(t); d = f(np.minimum(t + 2.6, s[-1])) - f(np.maximum(t - 2.6, 0)); d /= np.linalg.norm(d, axis=1, keepdims=True); X = []
    for i in range(n):
        T = d[i]; S = np.array([np.interp(t[i], s, side[:, k]) for k in range(3)]); S = S - T * (S @ T); S /= np.linalg.norm(S); X.append((np.stack([T, S, np.cross(T, S)], 1), c[i]))
    low = [i for i, x in enumerate(X) if x[0][2, 2] < -.9 and not fine]                       # shoes under the wheels: hinges and pads are in the ground
    high = [i for i, x in enumerate(X) if x[0][2, 2] > .9 and not fine]                                # the slack upper run: its guides are between the wheels
    m = K.mark(); ch = _shoe(K, p, fine); K.inst(m, [x for i, x in enumerate(X) if i not in low and i not in high])
    if not fine:                                                    # inner hinges of the slack run are hidden by the hull; from LOD1 on wider webs close the gaps the hinges leave
        m = K.mark(); K.box((-1.35, -4.6, .3), (1.35, 4.6, 1.0), 'pad', p, skip='-z', lod=0, dens=2); K.grid(np.array([[[x, y, 1.0] for y in (-4.6, 4.6)] for x in (-1.35, 1.35)]), 'pad', p, out=(0, 0, 1), lod=1, minlod=1, chart=K.items[-1]['chart']); K.inst(m, [x for i, x in enumerate(X) if i % 4 != 1 and i not in low]); m = K.mark(); _shoe(K, p, fine, (-5.9, 0, -2.95), False); K.inst(m, [X[i] for i in high])
        m = K.mark(); K.box((-3.0, -7.3, -.5), (3.0, 7.3, .3), 'shoe', p, skip='-x+x', lod=1, minlod=1, dens=2.4); K.items[-1]['chart'], K.items[-2]['chart'] = ch[0], ch[1]; K.inst(m, [x for i, x in enumerate(X) if i not in low])
    if low:
        m = K.mark(); _shoe(K, p, fine, (), False)
        for it in K.items[m:]: K.charts[it['chart']]['mat'] = 'shoelow'
        for y in (-6.5,): K.box((-1.75, y - 1.0, -1.35), (1.75, y + 1.0, -.45), 'shoelow', p, skip='+z', lod=0, dens=2)
        K.box((-.8, -.62, -2.5), (.8, .62, -.5), 'shoelow', p, skip='+z', lod=0, dens=2, taper=lambda q: q * np.stack([1 - .4 * (q[..., 2] < -2), 1 - .3 * (q[..., 2] < -2), 1 + 0 * q[..., 0]], -1)); K.inst(m, [(X[i][0] @ np.diag([1.43, 1, 1]), X[i][1]) for i in low])
    # from LOD2 on the track is one ribbon wearing the shoes' own texels
    for k, l0, l1 in ((26 if not fine else 13, 2, 2), (17 if not fine else 6, 3, 3)):
        u = np.linspace(0, s[-1], k + 1); C = f(u); D = f(np.minimum(u + 3, s[-1])) - f(np.maximum(u - 3, 0)); D /= np.linalg.norm(D, axis=1, keepdims=True); S = np.stack([np.interp(u, s, side[:, j]) for j in range(3)], 1); S -= D * (S * D).sum(1)[:, None]; S /= np.linalg.norm(S, axis=1, keepdims=True); N = np.cross(D, S)
        for g, off in ((0, .7), (1, -.6)):
            for i in range(k):
                q = [C[i] - S[i] * 7.4 + N[i] * off, C[i + 1] - S[i + 1] * 7.4 + N[i + 1] * off, C[i + 1] + S[i + 1] * 7.4 + N[i + 1] * off, C[i] + S[i] * 7.4 + N[i] * off]; K.raw(q, [(0, 1, 2), (0, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], 'shoe', p, None, chart=ch[g], out=N[i] * (1 if g == 0 else -1), minlod=l0, lod=l1)
        for y in (-7.4, 7.4):
            a, b = C + S * y + N * .7, C + S * y - N * .6
            for i in range(k): K.raw([a[i], a[i + 1], b[i + 1], b[i]], [(0, 1, 2), (0, 2, 3)], [(.1, .1), (.9, .1), (.9, .2), (.1, .2)], 'shoe', p, None, chart=ch[0], out=S[i] * y, minlod=l0, lod=l1)


def _road(K, p, tyre):
    """dual road wheel about the y axis, outer side +y: rims, dished disc, bolted hub cap; tyre: some of the rubber is left as char"""
    S = 28; h = dict(hard_i=range(0, S + 1, 2)); lath(K, [(9.5, 6.9), (11.1, 7.0), (11.1, 2.0)], 'rust', p, (0, 0, 0), sides=S, lod=2, **h); r0 = K.items[-1]['chart']
    K.lathe([(9.5, 6.9), (8.6, 4.8), (1.2, 6.8)], 'disc', p, (0, 0, 0), (0, 1, 0), sides=S, out=(0, 1, 0), wh=(66, 9), lod=2, crease=50, dens=1.8, **h); d0 = K.items[-1]['chart']; lath(K, [(3.6, 6.0), (3.2, 8.3), (0, 8.8)], 'rust', p, (0, 0, 0), sides=14, lod=2, crease=45, dens=1.6, hard_i=range(0, 15, 2))
    lath(K, [(11.38, 2.15), (4.4, 0), (11.1, -2.2), (11.1, -7.0)], 'rust', p, (0, 0, 0), sides=14, lod=2, hard_i=range(0, 15, 2)); K.fan(K.items[-1]['P'][:, -1], (0, -5.4, 0), 'rust', p, (0, -1, 0), lod=2)
    far = dict(sides=8, minlod=3, hard_i=range(9)); [K.lathe([(11.7, y), (0, y)], 'disc', p, (0, 0, 0), (0, 1, 0), out=(0, y, 0), chart=d0, **far) for y in (6.6, -6.8)]; lath(K, [(11.7, 6.6), (11.7, -6.8)], 'rust', p, (0, 0, 0), chart=r0, **far)
    if tyre: lath(K, [(11.0, 6.8), (12.1, 6.2), (12.1, 2.4)], 'char', p, (0, 0, 0), sides=S, lod=2, **h)
def _star(n, r0, r1):
    """toothed ring outline"""
    P = []
    for k in range(n):
        for d, r in ((-.30, r0), (-.12, r1), (.12, r1), (.30, r0)): a = 2 * np.pi * (k + d) / n; P.append((r * np.cos(a), r * np.sin(a)))
    return np.array(P)


def m113():
    K = Kit(); rr = np.random.RandomState(136); I = dict(atlas='int')
    p = K.part(seed=1); sk_ = K.part(seed=1, lines=[dict(ax='v', at=[1.5], al='u', st='rivet', sp=8, r=.8)]); hs = K.part(seed=2); inn = K.part(seed=3); wood = K.part(seed=8); rp = K.part(seed=6); hp = K.part(seed=5, noedge=1)
    top = lambda x: np.interp(x, [58, 96], [73, 48.]); h0 = (10., 54.); jag = 1 + .17 * np.random.RandomState(5).uniform(-1, 1, 25); jag[-1] = jag[0]; jw = np.random.RandomState(9).uniform(0, 1, 25) ** 1.6; jw[-1] = jw[0]; zf = np.array([0, 8, 20, 33]) / 33.
    side = lambda x, z, y: np.stack([x, np.full(np.shape(x), float(y)), z], -1)
    # ---- armour: sides (a shaped charge went through the right one), sponson floors, lower hull, glacis, nose, belly, roof
    for s in (-1, 1):
        xx, zz = np.meshgrid(XS, zf, indexing='ij'); zz = 40 + zz * (top(xx) - 40); mk = np.ones((len(XS) - 1, 3), bool)
        if s < 0: mk[6, 1] = False
        K.grid(side(xx, zz, 53 * s), 'alu', p, out=(0, s, 0), mask=mk, fill_lod=3, dens=1.15); xs = XS[XS <= 43]
        K.grid(np.array([[[x, s * y, 40] for y in (38, 53)] for x in XS]), 'alu', p, out=(0, 0, -1), dens=.5); K.grid(np.array([[[x, s * 38, z] for z in (np.interp(x, [-96, -86, 78, 96], [15, 14, 14, 35]), 40)] for x in XS]), 'alu', p, out=(0, s, 0), dens=.7)
        mi = np.ones((len(xs) - 1, 3), bool); mi[6, 1] = s > 0; xx, zz = np.meshgrid(xs, 41 + zf * 30.4, indexing='ij'); zz[:] = ZI; K.grid(side(xx, zz, 51.4 * s), 'inside', inn, out=(0, -s, 0), mask=mi, **I)
    rim = holed(K, lambda a, b: side(a, b, -53), 4, 16, 48, 60, h0, 1.45, 'alu', hp, (0, -1, 0), jag, lod=2, dens=1.5); holed(K, lambda a, b: side(a, b, -51.4), 4, 16, 48, 60, h0, 2.3, 'inside', inn, (0, 1, 0), jag, lod=2, **I)
    ring = lambda k, y: (lambda q: np.stack([q[:, 0], np.broadcast_to(np.asarray(y, float), (25,)), q[:, 1]], 1))(np.array(h0) + (rim - h0) * k); mm = K.mark(); K.grid(np.stack([ring(2.15 + .5 * jw[:, None], -52.92), ring(1.55 + .35 * jw[:, None], -53.35 - .35 * jw), ring(1.22 + .10 * jw[:, None], -53.5 - .75 * jw), ring(.97, -53.0), ring(1.02, -52.2), ring(1.7, -51.3)], 1), 'melt', hs, out=None, flip=True, lod=1, crease=50, dens=2.4)
    for a, l, r_ in ((-1.2, 2.6, .24), (.7, 1.5, .20)): K.tube([(10 + a, -53.3, 53.0), (10 + a * 1.1, -53.3, 52.3 - l * .4), (10 + a * 1.15 + .1, -53.14, 52.3 - l * .85), (10 + a * 1.15 + .1, -53.02, 52.2 - l)], [r_, r_ * .8, r_, r_ * .5], 'melt', hs, sides=5, lod=0, dens=2.4)          # frozen drips
    K.items[mm]['flip'] = bool(np.cross(K.items[mm]['P'][1, 0] - K.items[mm]['P'][0, 0], K.items[mm]['P'][0, 1] - K.items[mm]['P'][0, 0])[1] > 0)
    K.grid(np.array([[[58 + 38 * t, y, 73 - 25 * t] for t in (0, 20 / 38, 1)] for y in YS]), 'alu', p, out=(1, 0, 1), dens=1.15); K.grid(np.array([[[96, y, 48], [96, y, 40]] for y in YS]), 'alu', p, out=(1, 0, 0)); ym = YS[1:-1]; K.grid(np.array([[[96, y, 40], [96, y, 35], [78, y, 14]] for y in ym]), 'alu', p, out=(1, 0, -.5)); K.grid(np.array([[[78, y, 14], [-86, y, 14], [-96, y, 15]] for y in ym]), 'alu', p, out=(0, 0, -1), dens=.3)
    mk = np.ones((len(XS) - 1, len(YS) - 1), bool); xm, ym = (XS[1:] + XS[:-1]) / 2, (YS[1:] + YS[:-1]) / 2; mk &= ~((xm[:, None] > -82) & (xm[:, None] < -24) & (ym[None] > -30) & (ym[None] < 28)); mk &= ~((xm[:, None] > 0) & (xm[:, None] < 24) & (ym[None] > -25) & (ym[None] < -1)); mk &= ~((xm[:, None] > 27) & (xm[:, None] < 43) & (ym[None] > 21) & (ym[None] < 38)); n = int(np.searchsorted(XS, 58))
    P = np.array([[[x, y, 73.] for y in YS] for x in XS[:n + 1]]); K.grid(P, 'alu', p, out=(0, 0, 1), mask=mk[:n], mask_low=mk[:n]); K.grid(np.clip(P, [-99, -51.4, 0], [99, 51.4, 71.4]), 'inside', inn, out=(0, 0, -1), mask=mk[:n], mask_low=mk[:n], lod=2, dens=.7, **I)
    xq, yq = lambda a, b: XS[(XS >= a) & (XS <= b)], lambda a, b: YS[(YS >= a) & (YS <= b)]
    def rim_(a, b, c, d): X, Y = xq(a, c), yq(b, d); Q = np.array([(x, b, 0) for x in X] + [(c, y, 0) for y in Y[1:]] + [(x, d, 0) for x in X[::-1][1:]] + [(a, y, 0) for y in Y[::-1][1:]], float); K.grid(np.stack([Q + [0, 0, 72.9], Q + [0, 0, 71.2]], 1), 'alu', hs, out=('c', ((a + c) / 2, (b + d) / 2, 72.)), lod=2); K.items[-1]['flip'] ^= True
    rim_(-82, -30, -24, 28); rim_(27, 21, 43, 38); rim_(0, -25, 24, -1)
    bead(K, [(96.1, y, 39.9) for y in (-38, -1, 38)], 'weld', hs)
    for s in (-1, 1):                                              # weld beads along the plate edges
        bead(K, [(x, s * 53, 73) for x in (-96, -53, -24, 16, 58)], 'weld', hs); bead(K, [(58, s * 53, 73), (78, s * 53, top(78)), (96, s * 53, 48), (96, s * 53, 40)], 'weld', hs); bead(K, [(x, s * 38.1, 39.9) for x in (-94, -24, 43, 96)], 'weld', hs, lod=0)
        # the skirt's retaining strip with bolts and three torn stubs of rubber, steps, grab rail, a bracket for the tools
        K.strap([(-94, s * 53, 41.4), (-50, s * 53, 41.4), (10, s * 53, 41.4), (94, s * 53, 41.4)], 3.0, .55, 'alu', sk_, up=(0, s, 0), lod=1); m0 = K.mark()
        for a, b, d in (((-90, -71, 13), (-40, -31, 8), (52, 74, 11)) if s < 0 else ((-78, -70, 9), (20, 34, 12), (70, 88, 7))):
            u = np.linspace(a, b, 6); o = .9 * (a == -90); z1 = 40.2 - d * (.55 + .45 * rr.rand(6)); K.sheet(np.stack([np.stack([u, np.full(6, s * 53.7), np.full(6, 42.2)], 1), np.stack([u, s * (54.0 + .5 * rr.rand(6) + o), (z1 + 41) / 2], 1), np.stack([u, s * (53.2 + 1.2 * rr.rand(6) + o * 1.1), z1], 1)], 1), 'char', hs, th=.45, out=(0, s, 0), lod=1)
        K.tube([(-80, s * 52.8, 66), (-80, s * 54.6, 66), (-62, s * 54.6, 66), (-62, s * 52.8, 66)], .5, 'rust', hs, sides=6, caps=False, lod=0)
        for x in (-46, 44): K.box((x - 4, s * 52.9, 44.6), (x + 4, s * 54.9, 45.4), 'alu', hs, lod=0); K.box((x - 4, s * 54.4, 45.3), (x + 4, s * 54.9, 46.4), 'alu', hs, lod=0, skip='-z')
        for x in (-20, 26): K.box((x - 1.5, s * 52.9, 60), (x + 1.5, s * 53.7, 65), 'alu', hs, lod=0); K.tube([(x, s * 53.6, 61), (x, s * 54.8, 61), (x, s * 54.8, 63)], .35, 'rust', hs, sides=5, lod=0)
    # ---- rear: frame of the opening, ramp dropped with the crew door in it, hinge, tail lamps, towing eyes
    for s in (-1, 1):
        K.box((-97.6, s * 52.8, 40.2), (-93.6, s * 44, 72.8), 'alu', rp, bev=.4, lod=3); K.box((-97.6, s * 44, 15), (-93.6, s * 36, 40.2), 'alu', rp, bev=.4, lod=2); K.box((-99.6, s * 51.4, 54), (-97.4, s * 46.4, 61.5), 'rust', hs, bev=.4, lod=1); lath(K, [(1.7, 0), (1.7, .6), (0, .7)], 'glassb', hs, (-99.5, s * 48.9, 59), (-1, 0, 0), 10, lod=0); K.tube([(-97, s * 41, 20), (-100.6, s * 41, 20.6), (-101, s * 41, 25), (-97, s * 41, 26.4)], .9, 'rust', hs, sides=6, lod=0)
        K.box((-98.4, s * 43.5, 64), (-97.4, s * 40.5, 69), 'alu', hs, bev=.25, lod=0)
    K.box((-97.6, -44, 68.6), (-93.6, 44, 72.8), 'alu', rp, bev=.4, lod=3); K.box((-97.6, -36.2, 12.8), (-93.6, 36.2, 17.3), 'alu', rp, bev=.4, lod=2); K.tube([(-98.2, -37, 14.8), (-98.2, 37, 14.8)], 1.7, 'rust', hs, sides=9, lod=1)
    m0 = K.mark(); sk = dict(lod=3); f = 1.7; dx, dy = (-43, -10), (3, 27)                                    # the door's leaf lies .5 deep in a groove .7 wide
    K.box((-54.5, -44, -f), (0, 44, .6), 'alu', rp, bev=.4, skip='+z', **sk); X = np.array([-54.1, dx[0] - .7, dx[1] + .7, -.4]); Y = np.array([-43.6, -14, dy[0] - .7, dy[1] + .7, 43.6]); mk = np.ones((3, 4), bool); mk[1, 2] = False
    K.grid(np.array([[[x, y, f] for y in Y] for x in X]), 'ramp', rp, out=(0, 0, 1), mask=mk, mask_low=mk, dens=1.2, **sk); Q = np.array([[-54.1, -43.6], [-.4, -43.6], [-.4, 43.6], [-54.1, 43.6], [-54.1, -43.6]]); K.grid(np.stack([np.c_[Q * [1, 1], np.full(5, f)], np.c_[(Q - [-27.2, 0]) * [54.5 / 53.7, 88 / 87.2] + [-27.2, 0], np.full(5, .1)]], 1), 'alu', rp, out=('c', (-27, 0, .8)), lod=2)
    q = np.array([[X[1], Y[2]], [X[2], Y[2]], [X[2], Y[3]], [X[1], Y[3]], [X[1], Y[2]]]); K.grid(np.stack([np.c_[q, np.full(5, f)], np.c_[q, np.full(5, f - .9)]], 1), 'char', rp, out=('c', (-26, 15, f)), lod=1); K.items[-1]['flip'] ^= True; K.box((dx[0], dy[0], f - .9), (dx[1], dy[1], f + .1), 'ramp', rp, bev=.35, skip='-z', lod=3)
    K.grid(np.array([[[x, y, f - .85] for y in Y[2:4]] for x in X[1:3]]), 'char', rp, out=(0, 0, 1), lod=2, dens=.3)
    for x in (-38, -26.5, -15): K.tube([(x - 2, dy[0] - .4, f + .5), (x + 2, dy[0] - .4, f + .5)], .95, 'rust', hs, sides=7, lod=0); K.box((x - 1.4, dy[0] + .3, f), (x + 1.4, dy[0] + 6, f + .7), 'alu', hs, bev=.2, skip='-z', lod=0)
    K.box((-28, 20.5, f), (-25, 24.5, f + 1.0), 'alu', hs, bev=.25, skip='-z', lod=0); K.tube([(-26.5, 22, f + .9), (-26.5, 22, f + 2.1), (-26.5, 16, f + 2.5), (-26.5, 12.5, f + 2.4)], .6, 'rust', hs, sides=6, lod=0)
    for y, a, b in ((-36, -52, -4), (-24.5, -52, -4), (-12, -52, -4), (36, -52, -4)): K.box((a, y - 1.1, f - .1), (b, y + 1.1, f + 1.3), 'ramp', rp, bev=.45, skip='-z', lod=1)
    for y in (-40, 40): K.box((-52, y - 1.6, f), (-46, y + 1.6, f + 1.6), 'rust', hs, bev=.3, skip='-z', lod=0)
    K.xform(m0, geo.rot('y', -14.2), (-97.2, 0, 14.8))
    # ---- roof: cargo hatch rim and its cover folded back on the ramp's edge, driver's ring with periscopes, cupola, guns, grille, exhaust
    for s, y in ((-1, -31), (1, 29)): K.strap([(x, y, 72.9) for x in (-84, -53, -24, -22)], 2.0, 2.5, 'alu', hs, sides='tlr', lod=2)
    for x in (-83, -23): K.strap([(x, y, 72.9) for y in yq(-30, 28)], 2.0, 2.5, 'alu', hs, sides='tlr', ends=False, lod=2)
    m0 = K.mark(); cv = K.part(seed=7); K.box((0, -29.5, 0), (40, 27.5, 1.7), 'alu', cv, bev=.45, lod=3)
    for y in (-26, -9, 8, 24): K.box((2, y - 1.1, -1.3), (38, y + 1.1, .1), 'alu', cv, skip='+z', lod=0)
    for x in (4, 36): K.box((x - 1.0, -24.8, -1.1), (x + 1.0, 22.8, .1), 'alu', cv, skip='+z', lod=0)
    K.tube([(28, -5, .1), (28, -5, -3), (28, 4, -3), (28, 4, .1)], .55, 'rust', hs, sides=6, lod=0); R = geo.rot('y', -136); K.xform(m0, R, (-83.6, 0, 76.8))
    for y in (-20, 18): K.tube([(-83.6, y - 4, 76.4), (-83.6, y + 4, 76.4)], 1.5, 'rust', hs, sides=8, lod=1); K.box((-86, y - 2.6, 72.9), (-81.6, y + 2.6, 76), 'alu', hs, bev=.4, skip='-z', lod=0)
    c = (35, 29.5, 73); lath(K, [(12.4, -.2), (12.4, 1.7), (11.6, 2.5), (10.4, 2.5), (10.2, -1.6)], 'alu', hs, c, (0, 0, 1), 20, lod=2); K.items[-1]['flip'] ^= True
    for k in range(4): a = 62 - 41 * k; m0 = K.mark(); K.box((-1.6, -3.2, 0), (1.9, 3.2, 3.9), 'alu', hs, bev=.35, skip='-z', lod=1); K.grid(np.array([[[2.04, y, z] for z in (1.5, 3.4)] for y in (-2.6, 2.6)]), 'glassb', hs, out=(1, 0, 0), lod=0); K.xform(m0, geo.rot('z', a), (c[0] + 14.4 * np.cos(np.radians(a)), c[1] + 14.4 * np.sin(np.radians(a)), 72.9))
    m0 = K.mark(); K.lathe([(0, 1.9), (6, 1.9), (11.2, 1.1), (12.2, .2), (11.4, -.2), (0, -.2)], 'alu', hs, (0, 0, 0), (0, 0, 1), sides=20, out=('c', (0, 0, .8)), lod=3); K.box((-13.4, -2.4, -.5), (-8, 2.4, 2.4), 'alu', hs, bev=.35, lod=0); K.tube([(3, -3, -.2), (3, -3, -2), (3, 3, -2), (3, 3, -.2)], .5, 'rust', hs, sides=5, lod=0); K.xform(m0, geo.rot('y', -66), (17.4, 29.5, 85.6)); K.box((18.4, 26.4, 72.9), (24, 32.6, 75.4), 'alu', hs, bev=.35, skip='-z', lod=0)
    c = (12, -13, 73); lath(K, [(17.2, -.4), (17.2, 3.0), (15.6, 4.6), (15.6, 9.4), (14.8, 10.3), (13, 10.3), (12.6, -1.8)], 'alu', hs, c, (0, 0, 1), 24, lod=3, hard_i=range(0, 25, 3))
    for k in range(5):
        a = np.radians(72 * k + 36); m0 = K.mark(); K.box((-1.8, -4.1, 4.2), (1.0, 4.1, 9.4), 'alu', hs, bev=.35, lod=1); K.grid(np.array([[[1.14, y, z] for z in (5.6, 8.6)] for y in (-3.2, 3.2)]), 'glassb', hs, out=(1, 0, 0), lod=0); K.xform(m0, geo.rot('z', 72 * k + 36), (12 + 16.2 * np.cos(a), -13 + 16.2 * np.sin(a), 73))
    m0 = K.mark(); K.lathe([(0, 1.9), (9, 1.9), (12.6, 1.1), (13.2, .2), (12.6, -.2), (0, -.2)], 'alu', hs, (0, 0, 0), (0, 0, 1), sides=22, out=('c', (0, 0, .8)), lod=3); K.box((-3, -3, -1.5), (3, 3, -.1), 'alu', hs, bev=.4, skip='+z', lod=0); K.tube([(7, -3, -.1), (7, -3, -2.4), (7, 3, -2.4), (7, 3, -.1)], .5, 'rust', hs, sides=5, lod=0); K.xform(m0, geo.euler(6, -80, 0), (-6.4, -13.4, 96.2)); K.box((-7.6, -17.4, 77), (-3.4, -9, 84.4), 'alu', hs, bev=.4, lod=1)
    o = (29.5, -21, 91.5); _fifty(K, o, -30, 13); K.box((23.5, -24.5, 80), (33, -17.5, 84), 'rust', hs, lod=2); K.tube([(29.5, -21, 83), (29.5, -21, 88)], 1.7, 'rust', hs, sides=8, lod=1)
    g = K.part(seed=9); gx = (29.4, 56.4)
    K.grid(np.array([[[x, y, 73.4] for y in (-48, -30)] for x in gx]), 'void', g, out=(0, 0, 1), lod=2, dens=.3)
    for a, b, c_, d in ((29, -49, 57, -47.4), (29, -30.6, 57, -29), (29, -47.4, 30.6, -30.6), (55.4, -47.4, 57, -30.6)): K.box((a, b, 72.9), (c_, d, 75), 'alu', g, bev=.35, skip='-z', lod=1)
    m0 = K.mark(); K.box((-.35, -8.5, 0), (.35, 8.5, 1.6), 'rust', g, skip='-z', lod=1, R=geo.rot('y', 28)); K.inst(m0, [(geo.rot('x', 9) if k == 6 else None, (32.6 + 2.15 * k, -39, 73.2)) for k in range(11) if k not in (3, 4)])
    K.tube([(20, -46, 72.6), (20, -46, 77.4), (17, -46.6, 80), (10, -47.6, 81.4)], [2.5, 2.5, 2.4, 2.4], 'rust', hs, sides=10, lod=2); lath(K, [(4, -.1), (4, .8), (2.6, 1.0)], 'rust', hs, (20, -46, 73), (0, 0, 1), 10, lod=0)
    lath(K, [(2.6, -.1), (2.6, 1.6), (1.5, 2.4), (1.2, 8.4), (.75, 9.2), (.32, 31.5)], 'rust', hs, (-89, 47, 73), (.03, .03, 1), 8, lod=1); lath(K, [(2.6, -.1), (2.6, 1.6), (1.5, 2.4), (1.2, 7.5), (.9, 9), (0, 8.4)], 'rust', hs, (-89, -47, 73), (.1, 0, 1), 8, lod=1)
    lath(K, [(5.2, -.1), (5.2, 1.4), (4.2, 2.8), (0, 3.6)], 'alu', hs, (-8, 40, 73), (0, 0, 1), 14, lod=1)                                    # ventilator dome
    m0 = K.mark(); K.tube([(-2.6, 0, -.2), (-1.8, 0, 2.6), (1.8, 0, 2.6), (2.6, 0, -.2)], .75, 'alu', hs, sides=6, caps=False, lod=0); K.inst(m0, [(None, q) for q in ((-90, 36, 73), (-90, -36, 73), (54, 47, 73), (-20, -40, 73))])
    # ---- glacis: power-plant door, the plywood trim vane burnt off above it, lamp clusters in their guards, towing eyes
    A = geo.rot('y', 33.34); O = (77., 0, 60.5); gl = K.part(seed=12); m0 = K.mark()                                                          # x down the slope, z out of the plate
    for a, b, c_, d in ((-19, -36, -17.6, 14), (12.6, -36, 14, 14), (-17.6, -36, 12.6, -34.6), (-17.6, 12.6, 12.6, 14)): K.box((a, b, -.1), (c_, d, .75), 'alu', gl, bev=.25, skip='-z', lod=1)
    for y in (-26, 4): K.tube([(-19.4, y - 3.4, .9), (-19.4, y + 3.4, .9)], 1.0, 'rust', hs, sides=7, lod=0); K.box((-18.6, y - 2.4, .5), (-10, y + 2.4, 1.1), 'alu', gl, bev=.2, skip='-z', lod=0)
    K.tube([(-6, -16, 0), (-6, -16, 1.7), (-6, -6, 1.7), (-6, -6, 0)], .5, 'rust', hs, sides=6, caps=False, lod=0); bolts(K, [(x, y, .6) for x in (-14, -3, 9) for y in (-35.3, 13.3)] + [(13.3, y, .6) for y in (-30, -20, -10, 0, 9)], (0, 0, 1), .65, .6, 'rust', hs)
    K.tube([(-20, 22, .2), (-8, 24, 1.0), (2, 22, .7)], .5, 'rust', hs, sides=5, lod=0)
    yv = np.linspace(-44, 44, 21); r2 = np.random.RandomState(8).uniform(0, 1, 21); eat = np.interp(yv, [-44, -36, -28, -8, 8, 22, 32, 44], [-19, -17, 1, 7, 5, -3, -15, -20]) + 3.6 * (r2 - .5); lift = 2.6
    P = np.stack([np.stack([lerp(eat, 19.5, t), yv, lift + .5 * np.sin(yv * .3 + 4 * t) * (1 - t)], 1) for t in (0, .12, .5, 1)], 1); K.sheet(P, 'vane', wood, th=1.1, out=(0, 0, 1), lod=2, dens=1.2); q = P[[0, 5, 10, 15, 20]][:, [0, 3]]; K.grid(q + [0, 0, .4], 'vane', wood, chart=K.items[-1]['chart'], out=(0, 0, 1), minlod=3)
    for y, a in ((-39, -19), (-14, -16), (14, -18), (39, -20)): K.strap([(20.5, y, lift + .3), (6, y, lift + .4), ((a + 6) / 2, y, lift + (.4 if abs(y) > 20 else 1.4)), (a, y + (0 if abs(y) > 20 else 2), lift + (.4 if abs(y) > 20 else 3.4))], 2.2, .5, 'rust', hs, lod=2)
    for y in (-39, -14, 14, 39): K.tube([(20.6, y - 2.4, 1.6), (20.6, y + 2.4, 1.6)], 1.3, 'rust', hs, sides=7, lod=0); K.box((18.6, y - 1.6, -.1), (22.4, y + 1.6, 1.2), 'alu', gl, bev=.2, skip='-z', lod=0)
    K.xform(m0, A, O)
    for s in (-1, 1):
        for y, z, r in ((44, 57.4, 3.7), (37.2, 56.6, 2.7)): _lamp(K, hs, (92.6, s * y, z), (1, 0, .08), r, 18 if r > 3 else 12, 'rust', lod=2 if r > 3 else 1, seed=int(y + s)); K.tube([(91, s * y, z - 1), (90, s * y, 51)], .8, 'rust', hs, sides=6, lod=0)
        K.box((86, s * 48.6, 51.6), (92.5, s * 34, 53), 'rust', hs, bev=.3, lod=1); gz = lambda x: top(x) + .1
        for y in (48.8, 33.4):                                      # guard hoops: each foot stands on a bolted plate on the glacis
            K.tube(rnd([(88.6, s * y, gz(88.6)), (96.8, s * y, 56.0), (96.9, s * y, 62.8), (80.4, s * y, 62.4), (80.2, s * y, gz(80.2))], 3.4, 2), .5, 'rust', hs, sides=6, caps=False, lod=1)
            for x in (88.6, 80.2): m1 = K.mark(); K.box((-1.4, -1.0, -.1), (1.4, 1.0, .3), 'rust', hs, skip='-z', lod=0); K.xform(m1, geo.rot('y', 33.34), (x, s * y, gz(x) - .1))
        K.tube([(96.8, s * 48.8, 59.6), (96.8, s * 33.4, 59.6)], .45, 'rust', hs, sides=6, caps=False, lod=1); K.tube([(95.6, s * 27, 41), (98.8, s * 27, 41.6), (99.9, s * 27, 45), (98.5, s * 27, 48), (95.6, s * 27, 48.2)], 1.1, 'rust', hs, sides=7, lod=1); K.box((95.8, s * 24.8, 40.6), (97, s * 29.2, 48.4), 'alu', hs, bev=.25, lod=0)
    m0 = K.mark(); [_shoe(K, K.part(seed=15), True)]; K.inst(m0, [(np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]]) @ geo.rot('y', a), (x, 54.2, z)) for x, z, a in ((-9, 57, 0), (-3, 57, 0), (3, 56.9, 1.5))]); K.strap([(-13, 54.9, 52.6), (-3, 55.0, 52.4), (7.4, 54.9, 52.3)], 1.4, .4, 'rust', hs, up=(0, 1, 0), lod=0); K.strap([(-13, 54.9, 61.6), (-3, 55.0, 61.5), (7.4, 54.9, 61.4)], 1.4, .4, 'rust', hs, up=(0, 1, 0), lod=0)
    _inside(K, inn, rr, I)
    sag = lambda V: V - np.stack([0 * V[:, 0], 0 * V[:, 0], 3.6 * np.exp(-((V[:, 0] + 8) / 34) ** 2 - ((V[:, 1] - 10) / 28) ** 2) * L.sstep(56, 70, V[:, 2])], 1); K.deform(sag); warp(K, .7, .03, 41)
    # ---- running gear: arms on torsion bar housings, dual wheels pressed into the soil, sprockets of two toothed rings, plain idlers
    wp = K.part(seed=10); WX = (-66, -33, 0, 33, 66); zc = lambda x, s: G113(x) + (11.9 if s > 0 else 13.2)
    for t, xs in ((True, ((-33, 1), (66, 1), (33, -1), (-66, -1), (0, -1))), (False, ((-66, 1), (0, 1), (33, 1), (-33, -1), (66, -1)))):
        m0 = K.mark(); _road(K, wp, t); K.inst(m0, [(np.diag([1., s, 1.]) @ geo.rot('y', 37. * k), (x, s * 46.4, zc(x, s))) for k, (x, s) in enumerate(xs)])
    m0 = K.mark(); _road(K, wp, False); K.inst(m0, [(np.diag([.88, .92 * s, .88]), (-84, s * 46.4, 25)) for s in (-1, 1)])
    for s in (-1, 1):
        for x in WX: lath(K, [(4.0, 37.6), (3.7, 40.3), (0, 40.8)], 'rust', wp, (x + 13, 0, 19.4), (0, s, 0), 9, lod=1); K.strap([(x + 13, s * 39.6, 19.4), (x + 6, s * 39.7, (19.4 + zc(x, s)) / 2 + .4), (x, s * 39.8, zc(x, s))], [5.4, 4.2, 4.6], 1.8, 'rust', wp, up=(0, s, 0), lod=1)
        for x, d in ((-66, 9), (66, -9)): a = np.array([x, s * 40.6, zc(x, s) + 1]); b = np.array([x + d, s * 39.4, 34.]); K.tube([a, a + (b - a) * .5], .8, 'rust', wp, sides=6, lod=0); K.tube([a + (b - a) * .42, b], 1.6, 'rust', wp, sides=8, lod=0)
        K.strap([(-84, s * 39.4, 25), (-70, s * 38.4, 31)], [6, 5], 1.8, 'rust', wp, up=(0, s, 0), lod=3); K.box((-86, s * 38, 23), (-82, s * 41.4, 27), 'rust', wp, skip='+y-y', lod=0); lath(K, [(7.6, 37.5), (7.4, 39), (5.4, 40.6), (4.6, 42.4), (0, 42.6)], 'rust', wp, (84, 0, 26.5), (0, s, 0), 14, lod=1)
    m0 = K.mark(); star = _star(10, 8.3, 10.3)
    for y in (3.7, -4.7): K.prism(star, y, y + 1.0, 'rust', wp, lod=2, crease=30)
    lath(K, [(2.4, 7.0), (3.3, 6.8), (3.6, 5.6), (6.5, 5.0), (6.9, 3.8), (6.9, -4.8), (0, -4.9)], 'rust', wp, (0, 0, 0), sides=15, lod=3); lath(K, [(2.6, 6.8), (2.3, 7.6), (0, 7.8)], 'rust', wp, (0, 0, 0), sides=10, lod=0); bolts(K, [(5.6 * np.cos(a), 5.0, 5.6 * np.sin(a)) for a in np.arange(5) * np.pi / 2.5 + .3], (0, 1, 0), .8, 1.0, 'rust', wp, sides=5); K.inst(m0, [(np.diag([1., s, 1.]) @ geo.rot('y', 11. * s), (84, s * 46.4, 26.5)) for s in (-1, 1)])
    # right track: tight round the wheels, slack on top of them (there are no return rollers)
    tp = K.part(seed=11); th = np.linspace(0, 2 * np.pi, 73)[:-1]; C = [(x, zc(x, -1), 12.0) for x in (-66, 66)] + [(84, 26.5, 9.6), (-84, 25, 10.4)]; from scipy.spatial import ConvexHull
    Q = np.concatenate([np.stack([x + r * np.cos(th), z + r * np.sin(th)], 1) for x, z, r in C]); Q = Q[ConvexHull(Q).vertices]; i = int(np.argmax(np.where(Q[:, 0] > 60, Q[:, 1], -9))); Q = np.roll(Q, -i, 0); j = int(np.argmax(np.where(Q[:, 0] < -60, Q[:, 1], -9)))
    from scipy.interpolate import PchipInterpolator as PC; kx = np.array([-84, -74, -60, -33, -16, 0, 16, 33, 58, 74, 84.]); kz = [35.4, 33.6, 28.8, zc(-33, -1) + 12.5, 24.2, zc(0, -1) + 12.5, 24.8, zc(33, -1) + 12.5, 28.6, 34.2, 36.1]; xt = np.linspace(-82, 82, 40); low = Q[j:]; loop = np.vstack([Q[:1], np.stack([xt, PC(kx, kz)(xt)], 1)[::-1], low, Q[:1]])
    loop = np.stack([loop[:, 0], np.full(len(loop), -46.4), loop[:, 1]], 1); _run(K, tp, loop[::-1], side=np.tile([0, 1., 0], (len(loop), 1)))
    # left track: thrown, flat on the ground in a lazy S, one kink standing up where it folded
    xx = np.linspace(-148, 60, 60); gz = .0262 * xx - .39 + .55; hump = lambda c, w, h: h * np.exp(-((xx - c) / w) ** 2)
    path = np.stack([xx, 85.2 + 7.0 * np.sin(xx * .031 + .4), gz + hump(47, 9, 4.2) + hump(-62, 13, 1.5)], 1); cr = np.stack([0 * xx, 0 * xx + 1, .03 * np.sin(xx * .06) + hump(-120, 12, .10) + hump(47, 9, .14)], 1); _run(K, tp, path, side=-cr, fine=True)
    place(K, geo.rot('y', 1.5), .39); return K


def _inside(K, p, rr, I):
    """walls' ribs, roof beams, sponson shelves, burnt benches, engine cover, driver's place, ash, ammunition tins and cases"""
    fz = 17.0; xa, xb = -95.2, 43
    for s in (-1, 1):
        K.grid(np.array([[[x, s * y, 41.] for y in (36.4, 51.4)] for x in (xa, -24, xb)]), 'ashy', p, out=(0, 0, 1), lod=3, **I); K.grid(np.array([[[x, s * 36.4, z] for z in (fz, 41)] for x in (xa, -24, xb)]), 'inside', p, out=(0, -s, 0), lod=3, **I)
        m0 = K.mark(); K.box((-1, s * 51.5, 41), (1, s * 49.9, 71.4), 'inside', p, skip=('+y' if s > 0 else '-y') + '-z+z', lod=1, dens=.6, **I); K.box((-1, s * 36.5, fz), (1, s * 35.1, 40), 'inside', p, skip=('+y' if s > 0 else '-y') + '-z', lod=1, dens=.6, **I); K.inst(m0, [(None, (x, 0, 0)) for x in (-84, -60, -36, -12, 28)])
        # bench: tube frame on legs, the springs' wires sagging between the rails
        for y in (17.6, 34.6): K.tube([(-92, s * y, 33.4), (-40, s * y, 33.2 - (y < 20) * 1.0), (8, s * y, 33.4)], .75, 'rust', p, sides=6, lod=1, dens=.6, **I)
        m0 = K.mark(); K.tube([(0, s * 17.6, 32.8), (0, s * 34.6, 33.4)], .6, 'rust', p, sides=5, caps=False, lod=1, **I); K.tube([(0, s * 17.6, 33), (-2, s * 18, fz)], .7, 'rust', p, sides=5, caps=False, lod=1, **I); K.inst(m0, [(None, (x, 0, 0)) for x in (-90, -58, -26, 6)])
        m0 = K.mark(); q = np.linspace(0, 1, 5); K.tube(np.stack([1.2 * np.sin(q * 9), s * (17.6 + 17 * q), 32.6 + .7 * q - 2.4 * np.sin(np.pi * q)], 1), .24, 'rust', p, sides=3, caps=False, lod=0, dens=2, **I); K.inst(m0, [(geo.rot('x', rr.uniform(-1.5, 1.5)), (x, 0, 0)) for x in np.arange(-86, 4, 10.) if rr.rand() > .22])
        for x in (-74, -44, -16): K.tube([(x, s * 50.8, 56), (x + 1, s * 49, 54), (x + 3 * rr.rand(), s * 48.6, 46)], .5, 'char', p, sides=4, caps=False, lod=0, **I)              # what is left of the seat backs' webbing
    X = np.linspace(xa, xb, 12); Y = np.linspace(-36.4, 36.4, 9); XX, YY = np.meshgrid(X, Y, indexing='ij'); e = L.sstep(36.4, 30, np.abs(YY)) * L.sstep(-95.2, -80, XX); K.grid(np.stack([XX, YY, fz + e * (.9 + 1.5 * fbm(XX * .06, YY * .06, 0 * XX, 3, seed=5)) + 1.6 * L.sstep(24, 36, np.abs(YY)) * L.sstep(-95, -84, XX)], -1), 'ashy', p, out=(0, 0, 1), lod=3, dens=1.3, **I)
    K.grid(np.array([[[xb, y, z] for z in ZI] for y in np.clip(YS, -51.4, 51.4)]), 'inside', p, out=(-1, 0, 0), lod=3, **I); K.grid(np.array([[[xb, y, z] for z in (fz, 41)] for y in (-36.4, 36.4)]), 'inside', p, out=(-1, 0, 0), lod=3, **I)
    m0 = K.mark(); K.strap([(0, y, 68.4) for y in YS * .96], 2.4, 3.1, 'inside', p, sides='blr', ends=False, lod=1, dens=.7, **I); K.inst(m0, [(None, (x, 0, 0)) for x in (-90, -12, 25.5)])
    # engine cover on the right of the driver: panels, louvres, latches, a fat hose burst out of it
    ex, ey = 22., 4.; K.box((ex, -36, fz), (42.8, ey, 60), 'inside', p, bev=1.0, skip='+x-z', lod=2, **I)
    for a, b, c, d in ((-33, -17, 21, 38), (-14, 2, 21, 38), (-33, -17, 41, 58), (-14, 2, 41, 58)): K.box((ex - .7, a, c), (ex + .2, b, d), 'inside', p, bev=.3, skip='+x', lod=1, dens=1.2, **I)
    m0 = K.mark(); K.box((-.2, -6, 0), (.2, 6, 1.5), 'inside', p, R=geo.rot('y', 35), lod=0, **I); K.inst(m0, [(None, (ex - .9, y, z)) for y in (-25, -6) for z in (43.5, 46, 48.5, 51, 53.5)]); K.tube([(23, -30, 60), (22, -30, 65), (17, -34, 66), (10, -44, 60), (9, -48, 50), (12, -49, 42)], 2.0, 'char', p, sides=8, caps=False, lod=0, **I)
    # fuel tank on the left shelf with its straps, driver's seat frame, laterals, panel
    K.box((-88, 38.5, 41), (-36, 50.4, 62), 'inside', p, bev=2.0, skip='-z', lod=2, **I)
    for x in (-76, -48): K.strap([(x, 38.2, 41), (x, 38.0, 61), (x, 39.4, 62.4), (x, 50, 62.5)], 1.8, .4, 'rust', p, up=[(0, -1, 0), (0, -1, .1), (0, -1, 1), (0, 0, 1)], lod=0, **I)
    lath(K, [(2.4, 0), (2.4, 1.4), (0, 1.6)], 'rust', p, (-62, 45, 62), (0, 0, 1), 10, lod=0, **I); K.tube([(-37, 40, 50), (-30, 39, 49), (-14, 42, 42), (14, 46, 41.4)], .6, 'rust', p, sides=5, caps=False, lod=0, **I)
    sx, sy = 24, 26
    for y in (sy - 8, sy + 8): K.tube([(sx + 14, y, 28), (sx, y, 27.4), (sx - 3, y, 46)], .8, 'rust', p, sides=6, lod=1, **I); K.tube([(sx + 12, y, 28.4), (sx + 12, y, fz)], .7, 'rust', p, sides=5, caps=False, lod=0, **I)
    for a, b in (((sx + 13, 28), (sx + 13, 28)), ((sx + 6, 27.6), (sx + 6, 26)), ((sx, 27.4), (sx, 27.4)), ((sx - 1.6, 37), (sx - 3.2, 37)), ((sx - 3, 46), (sx - 3, 46))): K.tube([(a[0], sy - 8, a[1]), (b[0], sy, b[1]), (a[0], sy + 8, a[1])], .5, 'rust', p, sides=5, caps=False, lod=0, **I)
    for y in (sy - 5, sy + 5): K.tube([(41, y, fz), (38, y, 34), (36, y, 45)], .75, 'rust', p, sides=6, lod=0, **I); K.tube([(36, y, 44.6), (35.4, y, 49)], 1.1, 'char', p, sides=6, lod=0, **I)
    K.box((39.6, sy - 13, 50), (42.9, sy + 10, 60), 'inside', p, bev=.5, skip='+x', lod=0, **I); [lath(K, [(1.9, -.1), (1.8, .6), (0, .3)], 'rust', p, (39.6, sy + y, 55.4), (-1, 0, 0), 8, lod=0, **I) for y in (-9, -4, 1, 6)]
    # ammunition tins, some burst, some shut; cartridge cases and links in the ash
    m0 = K.mark(); K.box((-5.5, -3, 0), (5.5, 3, 7), 'rust', p, skip='+z', lod=1, **I); K.box((-5.2, -2.7, 1.6), (5.2, 2.7, 7), 'char', p, skip='+z', lod=1, **I)
    for it in K.items[-5:]: it['flip'] ^= True
    K.box((-5.6, 3, 6.6), (5.6, 3.6, 12.6), 'rust', p, lod=1, **I); K.inst(m0, [(geo.rot('z', a), (x, y, fz + .6)) for x, y, a in ((-30, 12, 24), (-62, -10, -70), (4, 10, 150))]); m0 = K.mark(); K.box((-5.5, -3, 0), (5.5, 3, 7.2), 'rust', p, lod=1, **I); K.tube([(-2, 0, 7.1), (-2, 0, 8.2), (2, 0, 8.2), (2, 0, 7.1)], .3, 'rust', p, sides=4, caps=False, lod=0, **I); K.inst(m0, [(geo.euler(35, 0, 88), (-18, -14, fz + 3.6)), (geo.rot('z', -12), (-34, 26, fz + 1.4)), (geo.euler(80, 9, 0), (-48, 24, fz + .8))])
    m0 = K.mark(); K.tube([(-1.9, 0, 0), (1.9, 0, 0)], [.45, .3], 'case', p, sides=5, caps=False, lod=0, dens=2.5, **I); K.inst(m0, [(geo.euler(rr.uniform(0, 180), rr.uniform(-14, 14), 0), (-40 + 22 * rr.randn(), 11 * rr.randn(), fz + 1.7 + .5 * rr.rand())) for _ in range(14)])


def _fifty(K, o, yaw, pitch):
    """M2 with its cradle: trunnion at the origin, bore along +x"""
    p = K.part(seed=20); m0 = K.mark(); G = 'gun'; K.box((-20, -1.9, -1.4), (9, 1.9, 4.2), G, p, bev=.35, lod=1); K.box((-20, -1.9, -1.4), (9.6, 1.9, 5.0), G, p, minlod=2); K.box((-9, -2.2, 4.0), (5, 2.2, 5.4), G, p, bev=.4, lod=1); K.box((-19.6, -1.5, 4.1), (-9.5, 1.5, 4.9), G, p, bev=.25, lod=0, skip='-z'); K.box((-21.4, -2.2, -1.7), (-19.8, 2.2, 4.5), G, p, bev=.3, lod=0)
    lath(K, [(1.75, 6.6), (1.75, 18.6), (1.35, 19), (.86, 20), (.72, 43), (.98, 43.4), (.98, 45.6), (.5, 45.8), (.42, 44)], G, p, (0, 0, 1.6), (1, 0, 0), 12, lod=3); K.box((17.6, -.35, 3.2), (18.6, .35, 5.6), G, p, lod=0)
    for y in (-2.6, 2.6): K.tube([(-21, y * .6, 3.6), (-23.6, y, 3.6), (-24.4, y, 2.6), (-24.4, y, -1.4), (-23.4, y, -2.2), (-21, y * .6, -1.2)], .6, G, p, sides=6, caps=False, lod=0)
    K.box((-4, 1.8, .6), (3, 3.0, 1.8), G, p, bev=.2, lod=0); K.tube([(-1, 2.6, 1.2), (-1, 5.2, 1.2)], .6, G, p, sides=6, lod=0); K.tube([(-18, -1.6, 4.8), (-18, -1.6, 7.2), (-18, 1.6, 7.2), (-18, 1.6, 4.8)], .3, G, p, sides=4, caps=False, lod=0)
    for y in (-3.0, 2.5): K.box((-6, y, -4.4), (7, y + .5, 1.6), 'rust', p, bev=.15, lod=1, taper=lambda q: q * np.stack([1 - .5 * (q[..., 2] < -2), 1 + 0 * q[..., 0], 1 + 0 * q[..., 0]], -1))
    K.box((-4, -2.9, -4.6), (4, 2.4, -3.6), 'rust', p, bev=.2, lod=1); K.tube([(0, -3.6, 0), (0, 3.6, 0)], .9, 'rust', p, sides=7, lod=0); K.box((-7, -9.4, -5.6), (5, -2.4, 2.4), 'rust', p, lod=2); K.box((-7.2, -9.6, 2.2), (5.2, -3.0, 2.9), 'rust', p, lod=0); K.tube([(-3, -6.3, 2.8), (-3, -6.3, 4), (1, -6.3, 4), (1, -6.3, 2.8)], .3, 'rust', p, sides=4, caps=False, lod=0); K.xform(m0, geo.euler(yaw, pitch, 0), o); K.tube([np.array(o) + [0, 0, -5.4], np.array(o) + [0, 0, -3.6]], 2.4, 'rust', p, sides=9, lod=1)


# ---------------------------------------------------------------- M35
SINK = 1.23; GT = lambda x: -1 - SINK + .0559 * x                       # ground (sunk 1 u) under the truck's 3.2 degree nose-down pose


def _tyre(K, p, zc, y, s, ch, gone=None, flat=-17.0, wide=.55, seed=0):
    """a tyre burnt hollow: shoulder lugs staggered left and right, flat and bulging on the ground. y: centre, s: side the outer wall looks to; gone (deg, deg): arc burnt away"""
    full = ch['full']; out = [(10.7, 3.0), (12.8, 4.7), (17.2, 4.9), (19.1, 3.9), (19.6, 2.4), (19.6, -2.4), (18.8, -4.1), (10.7, -3.0)] if full else [(10.7, 3.0), (16.4, 4.8), (19.2, 2.8), (19.2, -2.6), (17.0, -4.6), (10.7, -3.0)]
    n = 36 if full else 14; th = np.linspace(0, 2 * np.pi, n + 1); P = np.zeros((n + 1, len(out), 3)); w = 1 + .030 * fbm(2 * np.cos(th), 2 * np.sin(th), 0 * th + seed, 3, seed=3); odd = np.arange(n + 1) % 2
    for j, (r, b) in enumerate(out): q = r * w - (({3: .95, 4: .75}.get(j, 0) * odd + {5: .75, 6: .95}.get(j, 0) * (1 - odd)) if full else 0); P[:, j] = np.stack([q * np.cos(th), np.full(n + 1, b), q * np.sin(th)], 1)
    P[-1] = P[0]; k = smoothstep(-4, -12.5, P[..., 2]) * (1 - .22 * smoothstep(-15.5, -17, P[..., 2])); P[..., 1] *= 1 + wide * k * smoothstep(10.2, 13.6, np.hypot(P[..., 0], P[..., 2])); P[..., 2] = np.where(P[..., 2] < flat, flat - .18 * (flat - P[..., 2]), P[..., 2]); mk = None
    if gone: a = np.degrees((th[1:] + th[:-1]) / 2)[:, None] + 9 * np.random.RandomState(seed).uniform(-1, 1, (n, len(out) - 1)); mk = ~((a > gone[0]) & (a < gone[1]))
    split = full and not gone; W = P * [1, s, 1] + [0, y, zc]
    if split: mk = np.ones((n, len(out) - 1), bool); mk[:, -1] = False                       # the wall between the duals: half as many facets
    it = K.grid(W, 'tyre', p, out=None, flip=s < 0, chart=ch.get('id'), dens=1.3, crease=52, lod=3 if full else 2, mask=mk, mask_low=None if split else mk, fill_lod=3 if split else 9, hard_i=range(0, n + 1, 4)); ch['id'] = it['chart']
    if split: e = np.r_[0, 1:n:2, n]; K.grid(W[e, -2:], 'tyre', p, T=it['T'][e, -2:], chart=it['chart'], flip=it['flip'], sg=it['sg'], crease=52, lod=2)
    if gone: N = P.mean(1, keepdims=True); m2 = mk & ((a > gone[0] - 50) & (a < gone[1] + 50)); K.grid((P + (N - P) * .07) * [1, s, 1] + [0, y, zc], 'tyre', p, flip=s > 0, chart=it['chart'], crease=52, lod=1, mask=m2, mask_low=m2, fill_lod=9)              # its inside shows
def _wheel(K, p, dish, wires, rr):
    """disc wheel about y, outer side +y: rim with its gutters, disc with five hand holes, six-stud hub flange. dish > 0: the disc stands out (front)"""
    S = 25; h = dict(hard_i=[0, 3, 5, 8, 10, 13, 15, 18, 20, 23, 25]); lath(K, [(10.2, 4.0), (11.2, 3.7), (9.9, 2.3), (9.9, -2.3), (11.2, -3.7), (10.2, -4.0)] if wires else [(10.2, 4.0), (11.2, 3.7), (10.6, 3.0)], 'rust', p, (0, 0, 0), sides=S, lod=3 if wires else 2, dens=1.4, **h)
    lath(K, [(9.5, -2.4), (9.5, 2.4), (10.2, 4.0)] if wires else [(9.5, -2.4), (10.2, 4.0)], 'rust', p, (0, 0, 0), sides=S, lod=1 if wires else 2, dens=1.2, **h); K.items[-1]['flip'] ^= True
    d = 1.6 if dish > 0 else -2.2; mk = np.ones((S, 3), bool)
    for k in range(5): mk[5 * k + 1:5 * k + 4, 1] = False
    prof = [(9.6, d), (8.5, d + .35 * dish), (6.0, d + .8 * dish), (0.6, d + .75 * dish)]; it = K.lathe(prof, 'rust', p, (0, 0, 0), (0, 1, 0), sides=S, out=(0, 1, 0), wh=(60, 11), lod=2, mask=mk, mask_low=mk, fill_lod=2, dens=1.8, hard_i=range(0, S + 1, 5))
    for k in range(5):                                             # the holes' corners are round
        for i in (5 * k + 1, 5 * k + 4): it['P'][i, 1], it['P'][i, 2] = lerp(it['P'][i, 1], it['P'][i, 2], .30), lerp(it['P'][i, 2], it['P'][i, 1], .30)
    if wires: K.lathe([(9.6, d - .5), (0.4, d - .3)], 'rust', p, (0, 0, 0), (0, 1, 0), sides=10, out=(0, -1, 0), lod=2, chart=it['chart'])
    for y, o in ((d + .3 if wires else 2.0, 1), (d - .5 if wires else -2.0, -1)): K.lathe([(10.8 if wires else 14.5, y), (0, y + .75 * dish * (o > 0))], 'rust', p, (0, 0, 0), (0, 1, 0), sides=10, out=(0, o, 0), minlod=3, chart=it['chart'], hard_i=range(11))
    y0 = d + .8 * dish; lath(K, [(4.6, y0 - .2), (4.4, y0 + .8), (3.2, y0 + 1.0), (2.8, y0 + 4.9), (0, y0 + 5.4)], 'rust', p, (0, 0, 0), sides=10, lod=1, dens=1.4); bolts(K, [(5.3 * np.cos(a), y0 - .15, 5.3 * np.sin(a)) for a in np.arange(6) * np.pi / 3], (0, 1, 0), .74, 1.4, 'rust', p, sides=5, dens=2)
    if wires:                                                      # only the bead wires are left of the tyre: two bundles in the gutters, a strand sprung a little
        for y, n in ((3.0, 20), (-3.0, 8)): a = np.linspace(0, 2 * np.pi, n + 1); q = (10.95 if y > 0 else 10.6) + .16 * np.sin(5 * a); K.tube(np.stack([q * np.cos(a), y + .15 * np.sin(3 * a), q * np.sin(a)], 1), .42, 'wire', p, sides=3, caps=False, lod=1)
        for k in range(1): t = np.linspace(0, 1, 13); a = np.radians(230 + 70 * k) * t + 2.4 * k + .5; e = np.sin(np.pi * t) ** .8; q = 10.7 + (1.2 + .5 * k) * e; K.tube(np.stack([q * np.cos(a), 3.0 - 5.6 * k * t + 1.5 * e * np.sin(a * 1.3 + k), q * np.sin(a)], 1), .11, 'wire', p, sides=3, caps=False, lod=0)
def _lamp(K, p, c, ax, r, sides, mat, lod=1, seed=0, shards=3, **kw):
    """burnt-out lamp: bowl, retaining ring round a sooted reflector with its bulb socket, splinters of the lens still in the ring"""
    c, ax = np.asarray(c, float), np.asarray(ax, float); ax = ax / np.linalg.norm(ax); q = np.array([(0, -.68), (.55, -.60), (.90, -.15), (1.00, .50), (1.09, .56), (1.07, .78), (.90, .76)]) * r; lath(K, q, mat, p, c, ax, sides, lod=lod, dens=1.5, **kw); o = dict(sides=sides, out=ax, dens=1.5)
    K.lathe(np.array([(.90, .76), (.66, .05), (.02, -.22)]) * r, 'soot', p, c, ax, lod=min(lod, 1), **o); lath(K, np.array([(.20, -.25), (.20, .04), (.12, .08), (.11, .26), (0, .30)]) * r, mat, p, c, ax, 7, lod=0)
    rs = np.random.RandomState(seed); R = geo.look_frame(ax); f = lambda a, k: c + ax * r * .60 + (R[:, 1] * np.cos(a) + R[:, 2] * np.sin(a)) * r * k
    for a in rs.uniform(0, 2) + 2.1 * np.arange(shards) + rs.uniform(-.5, .5, shards): V = np.array([f(a, .92), f(a + .62, .92), f(a + .5, rs.uniform(.35, .7)), f(a + .16, rs.uniform(.5, .8))]); [K.raw(V + ax * .03 * d, [(0, 1, 2), (0, 2, 3)], [(0, 0), (1, 0), (.8, 1), (.2, .7)], 'glassb', p, (3, 2), out=ax * d, lod=0) for d in (1, -1)]


def _panel(K, p0, u, v, mat, part, th=.6, n=(5, 5), dent=1.0, seed=0, us=None, vs=None, press=None, **kw):
    """sheet-metal panel with dents; us, vs: own stations; press(a, b) -> relief along u x v"""
    a, b = np.meshgrid(np.linspace(0, 1, n[0]) if us is None else us, np.linspace(0, 1, n[1]) if vs is None else vs, indexing='ij'); P = np.asarray(p0, float) + a[..., None] * np.asarray(u, float) + b[..., None] * np.asarray(v, float); N = np.cross(u, v); N = N / np.linalg.norm(N)
    P = P + N * (dent * 1.6 * fbm(P[..., 0] * .06, P[..., 1] * .06, P[..., 2] * .06 + seed, 3, seed=seed) + (press(a, b) if press else 0))[..., None]; return K.sheet(P, mat, part, th=th, out=kw.pop('out', N), **kw)


def _board(K, p, x0, x1, y, z, w, th, rr, burn=(0, 0), sag=0.0, up=(0, 0, 1), n=5, mat='charwood', lod=2, yaw=0.0, sides='tblr'):
    """a charred plank along x; a burnt end has split along the grain into three uneven splinters"""
    b0, b1 = [rr.uniform(6, 11) * bool(b) for b in burn]; X0, X1 = x0 + b0, x1 - b1; up = np.asarray(up, float); q = np.cross((1., 0, 0), up); L_ = x1 - x0; dz = lambda x: -4 * sag * ((x - x0) / L_) * (1 - (x - x0) / L_) - sag * .6 * (burn[1] * ((x - x0) / L_) ** 3 + burn[0] * (1 - (x - x0) / L_) ** 3)
    u = np.linspace(0, 1, n); X = X0 + (X1 - X0) * u; W = w * (1 - .05 * rr.rand(n)); P = np.stack([X, y + yaw * (u - .5) + .3 * (rr.rand(n) - .5), z + dz(X)], 1); K.strap(P, W, th, mat, p, up=up, lod=lod, sides=sides)
    for on, i, s, b in ((b0, 0, -1, b0), (b1, -1, 1, b1)):
        if not on: continue
        c = np.sort(rr.uniform(-.24, .24, 2)); e = np.r_[-.5, c, .5] * W[i]; big = rr.randint(3)
        for k in range(3): m, v = (e[k] + e[k + 1]) / 2, e[k + 1] - e[k]; l = b * (1. if k == big else rr.uniform(.2, .62)); o = P[i] + q * m - [s * .1, 0, 0]; t = o + [s * l, 0, dz(P[i, 0] + s * l) - dz(P[i, 0])] + q * rr.uniform(-.3, .3) * v; K.strap([o, t], [v * 1.02, v * .14], th * .92, mat, p, up=up, lod=min(lod, 1), ends=False, sides=sides)
def _bow(K, p, x, pts, r=1.05):
    """steel hoop: corners (y, z, dx, radius), rounded where a radius is given"""
    Q = []
    for i, (y, z, dx, c) in enumerate(pts):
        a = np.array([x + dx, y, z]); c = c or 3.0 * (0 < i < len(pts) - 1)
        if c:
            b, d = np.array([x + pts[i - 1][2], *pts[i - 1][:2]]), np.array([x + pts[i + 1][2], *pts[i + 1][:2]]); c0, c1 = min(c, .46 * np.linalg.norm(b - a)), min(c, .46 * np.linalg.norm(d - a)); e0, e1 = a + (b - a) / np.linalg.norm(b - a) * c0, a + (d - a) / np.linalg.norm(d - a) * c1; Q += [e0 * (1 - t) ** 2 + 2 * a * t * (1 - t) + e1 * t * t for t in np.linspace(0, 1, 6 if c > 9 else 3)]
        else: Q.append(a)
    Q = np.array(Q); K.tube(Q, r, 'burnt', p, sides=5, crease=80, lod=3); return Q
def _vine(K, stems, p, leaves, size, seed):
    """creeper: thin winding stems from the soil; pointed leaves folded along the midrib, each on a short stalk that starts on the stem's axis"""
    from scipy.interpolate import CubicSpline
    rng = np.random.RandomState(seed); m = K.chart(size, size * .8, 'leafd', None, 1.8)
    for pts in stems:
        pts = np.asarray(pts, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; f0 = CubicSpline(s, pts, axis=0); v = np.linspace(0, s[-1], max(6, int(s[-1] / 6)) + 1); q = f0(v); q[1:-1] += rng.normal(0, .8, (len(v) - 2, 3)) * [1, .5, 1]; f = CubicSpline(v, q, axis=0); t = np.linspace(0, s[-1], int(s[-1] / 5.8) + 1); K.tube(f(t), np.linspace(.40, .13, len(t)), 'stem', p, sides=3, caps=False, lod=1)
        for _ in range(int(leaves * s[-1] / 60)):
            c = f(rng.beta(1.6, 1.0) * s[-1]); a = rng.uniform(0, 2 * np.pi); l = size * rng.uniform(.6, 1.15); d = np.array([np.cos(a), np.sin(a), rng.uniform(-1.1, .1)]); d /= np.linalg.norm(d); w = np.cross(d, [0, 0, 1.]); w /= np.linalg.norm(w); u = np.cross(w, d)
            V = c + np.array([d * l * x + w * l * y + u * l * z for x, y, z in ((0, 0, 0), (.22, .03, .03), (.30, .30, .13), (.62, .27, .10), (1.15, 0, -.16), (.62, -.27, .10), (.30, -.30, .13), (.22, -.03, .03), (.55, 0, .0))]); T = np.array([[0, .5], [.12, .53], [.2, 1], [.56, .95], [1, .5], [.56, .05], [.2, 0], [.12, .47], [.5, .5]]); F = np.array([[0, 7, 1], [1, 8, 2], [2, 8, 3], [3, 8, 4], [4, 8, 5], [5, 8, 6], [6, 8, 7], [7, 8, 1]])
            sg = K.sg(); K.raw(V, F, T, 'leafd', p, None, chart=m, lod=1, sg=sg, crease=70, out=(0, 0, 1)); K.raw(V[[0, 2, 4, 6]] - u * .05, [(0, 1, 2), (0, 2, 3)], T[[0, 2, 4, 6]], 'leafd', p, None, chart=m, lod=1, sg=sg, crease=70, out=(0, 0, -1))
def truck():
    K = Kit(); rr = np.random.RandomState(135); p = K.part(seed=1); f = K.part(seed=2); fl = dict(dens=.6)
    # ---- frame: two channels, cross members, bogie on inverted springs, front axle on its springs
    for s in (-1, 1):
        K.strap([(-131, s * 16.4, 29), (-40, s * 16.4, 29), (60, s * 16.4, 29), (126, s * 16.4, 29)], .7, 9, 'burnt', f, up=(0, 0, 1), sides='lr', lod=3, ends=False, **fl); [K.strap([(-131, s * 14.6, z), (0, s * 14.6, z), (126, s * 14.6, z)], 3.3, .6, 'burnt', f, lod=1, **fl) for z in (28.7, 37.5)]
        for x, d in ((-72, 6), (-24, -6)): K.box((x - 3, s * 24.6, GT(x) + 19.4), (x + 3, s * 17.6, GT(x) + 22.4), 'rust', f, lod=0)
        zr = lambda x: GT(x) + 22.4
        for k in range(3): e = 1 - .25 * k; K.strap([(-48 - 26 * e, s * 21, (1 - e) * 25.2 + e * zr(-74) + .95 * k), (-48 - 12 * e, s * 21, 24.6 + .95 * k - 2.0 * e), (-48, s * 21, 25.2 + .95 * k), (-48 + 12 * e, s * 21, 24.8 + .95 * k - 1.6 * e), (-48 + 26 * e, s * 21, (1 - e) * 25.2 + e * zr(-22) + .95 * k)], 3.2 - .14 * k, .8, 'rust', f, lod=1 if k == 0 else 0, sides='tblr' if k == 0 else 'tlr')
        K.box((-52, s * 23.4, 24.6), (-44, s * 18.6, 31), 'rust', f, bev=.6, lod=1); K.box((-55, s * 18.7, 26), (-41, s * 16.8, 37), 'burnt', f, skip='-z', lod=0); lath(K, [(4.4, 18.4), (4.4, 22.6), (3.2, 24.6), (0, 24.8)], 'rust', f, (-48, 0, 24.6), (0, s, 0), 12, lod=0)
        zf = GT(92) + 14.0
        for k in range(3): e = 26 * (1 - .27 * k); K.strap([(92 - e, s * 19, zf + 9.2 * (e / 26) ** 2 - .85 * k), (92 - e * .5, s * 19, zf + 2.3 * (e / 26) ** 2 - .85 * k), (92, s * 19, zf - .85 * k), (92 + e * .5, s * 19, zf + 2.3 * (e / 26) ** 2 - .85 * k), (92 + e, s * 19, zf + 9.2 * (e / 26) ** 2 - .85 * k)], 2.8 - .14 * k, .8, 'rust', f, lod=1 if k == 0 else 0, sides='tblr' if k == 0 else 'blr')
        for x in (66, 118): K.box((x - 1.6, s * 20.8, zf + 7.4), (x + 1.6, s * 16.6, 31), 'rust', f, lod=0)
        K.box((89.6, s * 21, zf - 5), (94.4, s * 17, zf + 1.6), 'rust', f, lod=0)
    for x in (-122, -88, -48, 4, 44, 74, 118): K.box((x - 1.6, -16, 30), (x + 1.6, 16, 37), 'burnt', f, lod=1, **fl)
    ax = [(2.2, -40), (2.6, -22), (3.2, -13), (6.6, -7), (8.4, 0), (6.6, 7), (3.2, 13), (2.6, 22), (2.2, 40)]
    for x in (-72, -24): z = GT(x) + 17.4; lath(K, ax, 'rust', f, (x, 0, z), sides=9, lod=3); K.tube([(x + 6, 2, z + 1), (x + 15, 2, z + 4)], [4, 2.6], 'rust', f, sides=8, caps=False, lod=1); K.fan(K.items[-1]['P'][:, -1], (x + 14.6, 2, z + 3.9), 'rust', f, (3, 0, 1), lod=1); K.box((-1.9, -1.9, -1.9), (1.9, 1.9, 1.9), 'rust', f, R=geo.rot('x', 45), t=(x + 17, 2, z + 4.1), lod=0)
    K.tube([(-59, 2, GT(-72) + 21.6), (-31, 1.6, GT(-24) + 18.2)], 1.6, 'rust', f, sides=7, caps=False, lod=1); K.tube([(-11, 2, GT(-24) + 21.2), (20, 1.6, 27), (46, 1, 32)], 1.7, 'rust', f, sides=8, lod=1)
    z = GT(92) + 11.1; lath(K, [(2.4, -34), (2.6, -22), (3.0, 0), (6.4, 4), (7.9, 11), (6.4, 18), (2.8, 23), (2.4, 34)], 'rust', f, (92, 0, z), sides=10, lod=3); [lath(K, [(5.4, 31), (8.2, 33.4), (8.2, 42.1), (4, 42.4)], 'rust', f, (92, 0, z), (0, s, 0), 12, lod=2) for s in (-1, 1)]; K.tube([(86.6, -33, z), (85.6, 0, z), (86.6, 33, z)], .9, 'rust', f, sides=6, lod=0); K.tube([(85.8, 18, z + .6), (84, 20, z + 8), (72, 20, 27)], .8, 'rust', f, sides=6, lod=0)
    # ---- wheels: rear duals on collapsed tyres, one of them burnt open; the front ones sit on bare rims
    wf, wi = dict(full=True), dict(full=False); m0 = K.mark(); _wheel(K, p, -1.0, False, rr); K.inst(m0, [(np.diag([1., s, 1.]) @ geo.rot('y', a), (x, s * 42.8, GT(x) + 17.4)) for x, s, a in ((-72, 1, 10), (-24, 1, 47), (-72, -1, 80), (-24, -1, 25))])
    for i, (x, s) in enumerate(((-72, 1), (-24, 1), (-72, -1), (-24, -1))): m1 = K.mark(); _tyre(K, p, 0, s * 42.8, s, wf, gone=(28, 128) if i == 1 else None, wide=(.5, .75, .4, .62)[i], seed=i); _tyre(K, p, 0, s * 31.8, s, wi, wide=.45, seed=i + 4); K.deform(lambda V: V + [x, 0, GT(x) + 17.4], m1)
    m0 = K.mark(); lath(K, [(11.0, 7.7), (11.0, 2.9)], 'rust', p, (0, 0, 0), sides=10, lod=2); K.fan(K.items[-1]['P'][:, 0], (0, 2.6, 0), 'rust', p, (0, 1, 0), lod=2)          # inner wheel: spacer and dish behind the outer one's hand holes; inboard its rim, disc and brake drum
    K.lathe([(12.6, -3.2), (10.0, -2.6), (9.8, 1.4), (7.9, 1.4), (7.9, -5.2), (2.4, -5.8)], 'rust', p, (0, 0, 0), (0, 1, 0), sides=10, out=(0, -1, 0), lod=2, dens=.7); K.inst(m0, [(np.diag([1., s, 1.]), (x, s * 31.8, GT(x) + 17.4)) for x in (-72, -24) for s in (-1, 1)])
    a = np.linspace(np.radians(35), np.radians(122), 9)
    for k in range(2): K.tube(np.stack([-24 + (10.9 + 1.2 * (k + .6) * np.sin(np.linspace(0, np.pi, 9))) * np.cos(a), 42.8 + 2.6 + .7 * k + 0 * a, GT(-24) + 17.4 + (10.9 + 1.2 * (k + .6) * np.sin(np.linspace(0, np.pi, 9))) * np.sin(a)], 1), .16, 'wire', p, sides=3, caps=False, lod=0)
    m0 = K.mark(); _wheel(K, p, 1.6, True, rr); K.inst(m0, [(np.diag([1., s, 1.]) @ geo.rot('y', b), (92, s * 40, GT(92) + 11.1)) for s, b in ((1, 20), (-1, 70))])
    e = K.part(seed=5); _engine(K, e, rr); _bed(K, p, f, rr); _cab(K, K.part(seed=10), rr); _nose(K, f, rr)
    # fuel tank on its straps on the right, tool and battery box on the left
    lath(K, [(0, 0), (8.2, 0), (9.2, 1.6), (9.2, 34.4), (8.2, 36), (0, 36)], 'burnt', f, (17, -38, 27.4), (1, 0, 0), 18, lod=2, hard_i=range(0, 19, 3)); [lath(K, [(9.55, x), (9.55, x + 2)], 'rust', f, (17, -38, 27.4), (1, 0, 0), 18, lod=0) for x in (8, 26)]; [K.box((x + .3, -30.5, 26), (x + 1.7, -17, 34), 'rust', f, lod=0) for x in (25, 43)]; lath(K, [(2.4, 8.6), (2.4, 10.4), (0, 10.8)], 'rust', f, (46, -38, 27.4), (0, -.6, 1), 10, lod=0)
    K.box((20, 30, 23), (50, 45.6, 36.4), 'burnt', f, bev=.6, lod=2, taper=lambda q: q); K.box((21, 45.5, 24.4), (34.4, 46.2, 35), 'burnt', f, skip='-y', lod=0); K.box((35.6, 45.5, 24.4), (49, 46.2, 35), 'burnt', f, skip='-y', lod=0); [K.box((x, 46.1, 31), (x + 2, 47, 34), 'rust', f, lod=0) for x in (26.6, 41.6)]; [K.strap([(x, 17, 36.6), (x, 31, 36.4)], 2.4, .6, 'rust', f, lod=0) for x in (24, 46)]
    v = K.part(seed=60); g = GT(-60) + .4; _vine(K, [[(-66, 58, g), (-62, 53, g + 9), (-54, 50.4, 28), (-58, 48.6, 45), (-46, 48.8, 58), (-52, 47, 74)], [(-62, 57, g), (-70, 52, g + 13), (-86, 50, 33), (-94, 48.8, 48), (-104, 48.6, 57), (-98, 46.8, 72), (-88, 46.6, 80)], [(-65, 58.5, g), (-57, 55, g + 5), (-44, 52, 18), (-40, 50.6, 34), (-34, 48.8, 50), (-22, 48.6, 57)]], v, 16, 4.1, 3)
    for it in K.items:
        if it['part'] in (f, e) or K.charts[it['chart']]['mat'] == 'charwood': K.charts[it['chart']]['atlas'] = 'int'                  # chassis, engine and boards: a second sheet
    warp(K, .7, .025, 51); place(K, geo.rot('y', 3.2), SINK); return K


def _engine(K, e, rr):
    """in-line six: block, head and rocker cover, manifolds, injection pump, fan with its ring, pulleys and hoses, generator; the stack beside the cab"""
    K.box((68, -7.5, 33), (108, 7.5, 50), 'rust', e, bev=1.0, lod=1); K.box((67.5, -8.4, 49.5), (108.5, 8.4, 55), 'rust', e, lod=1); K.box((69, -5.4, 54.6), (107, 5.4, 60), 'rust', e, bev=1.6, skip='-z', lod=1); K.box((71, -6.5, 28), (104, 6.5, 33.4), 'rust', e, skip='-z+z', lod=0); bolts(K, [(x, 0, 60) for x in (76, 101)], (0, 0, 1), 1.1, 1.1, 'rust', e); lath(K, [(2.2, -.2), (2.2, 1.4), (1.6, 1.8), (0, 1.8)], 'rust', e, (88, 2, 60), (0, 0, 1), 10, lod=0)
    m0 = K.mark(); K.tube([(0, -7.6, 52.4), (0, -10.6, 52.6), (0, -12.6, 50.6)], 1.35, 'rust', e, sides=6, caps=False, lod=0); K.inst(m0, [(None, (71.5 + 6.6 * k, 0, 0)) for k in range(6)]); K.tube([(69.4, -12.8, 50), (88, -13.2, 49.6), (107, -12.8, 50)], 2.1, 'rust', e, sides=9, lod=1)
    K.tube([(88, -13, 48.4), (87, -14.5, 42), (74, -17.5, 38), (62, -30, 37), (57.6, -46, 41), (57, -49.4, 50), (57, -49.6, 98), (57.6, -50.4, 103), (55.4, -53, 106)], 2.0, 'rust', e, sides=8, lod=2); lath(K, [(2.9, 0), (2.9, 30), (2.5, 30.4)], 'rust', e, (57, -49.5, 58), (0, 0, 1), 10, lod=1); [K.box((56, -49.4, z), (58, -45, z + 1.6), 'rust', e, lod=0) for z in (62, 82)]
    m0 = K.mark(); K.tube([(0, 7.6, 52), (0, 11.4, 53.6)], 1.3, 'rust', e, sides=6, caps=False, lod=0); K.inst(m0, [(None, (71.5 + 6.6 * k, 0, 0)) for k in range(6)]); K.box((68, 11, 51.4), (107, 14.6, 56), 'rust', e, lod=1); K.box((78, 8, 38), (96, 13, 44), 'rust', e, skip='-z-y', lod=0); m0 = K.mark(); K.tube([(0, 10.5, 43.8), (0, 10.6, 48), (1.4, 8.6, 50.4)], .32, 'rust', e, sides=4, caps=False, lod=0); K.inst(m0, [(None, (80 + 2.8 * k, 0, 0)) for k in range(6)])
    lath(K, [(0, 0), (3.2, 0), (3.4, .8), (3.4, 7.6), (3.0, 8.4), (0, 8.4)], 'rust', e, (97, 13.4, 43), (1, 0, 0), 10, lod=0); lath(K, [(2.6, 0), (2.8, .6), (2.8, 7.6), (0, 8.2)], 'rust', e, (74, 10.2, 48), (0, 0, -1), 10, lod=0); lath(K, [(0, 0), (6.4, 0), (7.4, 1), (7.4, 5.4), (6.6, 6.2), (0, 7)], 'rust', e, (78, 17, 58.6), (0, .15, 1), 14, lod=0); K.tube([(78, 17, 58.8), (79, 15.5, 55.4)], 2.2, 'rust', e, sides=8, caps=False, lod=0)
    for x, y, z, r in ((109, 0, 38, 4.2), (109, 0, 50, 3.4), (105.2, 13.4, 43, 2.4)): lath(K, [(r, 0), (r - .7, .8), (r, 1.7), (r * .3, 2.1)], 'rust', e, (x, y, z), (1, 0, 0), 9, lod=0)
    m0 = K.mark(); K.sheet(np.array([[[x + (.9 if j else -.9) * (1 - .3 * i / 3), w * (1 + .12 * i), 2.2 + 2.2 * i] for j, w in ((0, -1.5), (1, 1.5))] for i, x in enumerate((0, 0, .2, .5))]), 'rust', e, th=.21, out=(1, 0, 0), edge=False, lod=0); K.inst(m0, [(geo.rot('x', 60 * k + 14), (112.2, 0, 50)) for k in range(6) if k != 4])
    lath(K, [(10.6, 0), (10.6, 2.6)], 'rust', e, (112, 0, 50), (1, 0, 0), 20, lod=0); lath(K, [(10.3, 2.6), (10.3, 0)], 'rust', e, (112, 0, 50), (1, 0, 0), 20, lod=0); K.items[-1]['flip'] ^= True; K.box((114.6, -22, 43), (115.4, 22, 73), 'radiator', e, lod=1)
    K.tube([(104, 3, 56.5), (110, 4, 62), (113, 6, 67), (115, 6, 68)], 1.5, 'char', e, sides=7, caps=False, lod=0); K.tube([(108, -4, 36), (111, -9, 40), (114.8, -12, 46)], 1.5, 'char', e, sides=7, caps=False, lod=0); K.box((44, -7, 27), (68, 7, 45), 'rust', e, lod=1)


def _lining(K, it):
    """the side of a cloth that looks down gets a chart of its own: daylight comes through it"""
    c = K.charts[it['chart']]; K.charts.append(dict(c, mat='ragb', w=c['w'] * .75, h=c['h'] * .75, k=c['k'] * .75)); it['chart'] = len(K.charts) - 1


def _chain(K, p, q, pitch=2.9, l=3.7, w=1.9, r=.34):
    """welded chain along q: closed oval links, each a quarter turn from the last and passed through it"""
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; n = int(round((d[-1] - l + pitch) / pitch)); f = lambda t: np.stack([np.interp(t, d, q[:, k]) for k in range(3)], -1); a, b = l / 2 - r, w / 2 - r
    c = np.array([(a, 0), (a * .45, b), (-a * .45, b), (-a, 0), (-a * .45, -b), (a * .45, -b), (a, 0)]); o = np.array([(1, 0), (.42, .95), (-.42, .95), (-1, 0), (-.42, -.95), (.42, -.95), (1, 0)]); th = np.linspace(0, 2 * np.pi, 4) + np.pi
    P = np.stack([np.concatenate([c + o * r * 1.1 * np.cos(h), np.full((7, 1), r * np.sin(h))], 1) for h in th], 1); m = K.mark(); K.grid(P, 'rust', p, lod=0, crease=130, dens=1.5); it = K.items[-1]; N = np.cross(P[1, 0] - P[0, 0], P[0, 1] - P[0, 0]); it['flip'] = bool(N @ (P[0, 0] + P[0, 1] - 2 * np.array([a, 0, 0])) < 0)
    t = l / 2 + (d[-1] - l) * np.arange(n) / (n - 1); K.inst(m, [(geo.look_frame(f(x + 1) - f(x - 1)) @ geo.rot('x', 90 * (i % 2) + 20), f(x)) for i, x in enumerate(t)])


def _bed(K, p, f, rr):
    """cargo body: cross sills, twelve charred boards between steel skid strips, ribbed drop sides, stakes, racks, headboard, tailgate, bows, canvas"""
    z0 = 41.0
    for s in (-1, 1): K.box((-132, s * 18, 38), (6, s * 14.8, 39.6), 'burnt', f, lod=1, dens=.6)
    m0 = K.mark(); K.box((-1.5, -45.6, 37), (1.5, 45.6, 40.9), 'burnt', f, lod=1, skip='+z', dens=.7); K.grid(np.array([[[x, y, 40.9] for y in (-45.6, 45.6)] for x in (-1.5, 1.5)]), 'burnt', f, out=(0, 0, 1), lod=1, dens=.7); K.inst(m0, [(None, (x, 0, 0)) for x in np.linspace(-126, 0, 8)])
    Y = -42.2 + 7.67 * np.arange(12); bp = [K.part(seed=30 + i, o=(0, float(y), z0)) for i, y in enumerate(Y)]; n0 = len(K.items)
    burn = {3: ((-132, -84, (0, 1)), (-52, 3.5, (1, 0))), 4: ((-132, -100, (0, 1)), (-38, 3.5, (1, 0))), 5: ((-132, -76, (0, 1)), (-24, 3.5, (1, 0))), 9: ((-132, -34, (0, 1)),)}
    for i, y in enumerate(Y):
        for x0, x1, b in burn.get(i, ((-132, 3.5, (0, 0)),)): _board(K, bp[i], x0, x1, y, z0 + .15 * rr.rand(), 7.2, 1.4, rr, b, sag=(2.4 if i in (2, 6) else .5 * rr.rand()) * (x1 - x0) / 138, n=5 if x1 - x0 > 80 else 3, yaw=2.4 if i == 6 else 0, sides='tlr')
    K.raw([(-132, -46, 42.3), (6, -46, 42.3), (6, 46, 42.3), (-132, 46, 42.3)], [(0, 1, 2), (0, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], 'charwood', bp[0], None, chart=K.items[n0]['chart'], out=(0, 0, 1), minlod=3)
    for i in (0, 2, 6, 8, 10): K.strap([(-132, Y[i] + 3.83, 42.5), (-80, Y[i] + 3.83, 42.35 - (i == 2) * .8), (-40, Y[i] + 3.83, 42.4 - (i == 2) * .5), (3.4, Y[i] + 3.83, 42.5)], 1.5, .45, 'rust', p, lod=0)
    # drop sides: ribs pressed out of the plate every 12.5 u, rolled top rail; stakes in their pockets, two rows of rack boards
    c = np.arange(11) * 12.5 + 6.5; us = np.sort(np.r_[0, (c[:, None] + [-2.2, -1.3, 1.3, 2.2]).ravel(), 138.]) / 138; on = np.r_[0, np.tile([0, 1, 1, 0], 11), 0]
    for s in (-1, 1):
        side = np.array([[[-132 + 138 * u, s * (46.2 + 1.3 * r + .8 * fbm(np.array([u * 9.]), np.array([j * .4]), np.array([s * 3.]), 2, seed=6)[0] * (0 < j < 3)), z] for j, z in ((0, 40), (1, 47.5), (3, 55.4))] for u, r in zip(us, on)]); K.grid(side, 'cool' if s < 0 else 'burnt', p, out=(0, s, 0), lod=3)
        K.grid(np.array([[[x, s * (45.4 + .5 * (0 < i < 5) * np.sin(3 * i + s)), z] for z in (40, 48, 55.4)] for i, x in enumerate(np.linspace(-132, 6, 7))]), 'burnt', p, out=(0, -s, 0), lod=3)
        K.tube([(-132.4, s * 46.4, 56), (-84, s * 46.4, 56), (-40, s * 46.6, 55.6), (6, s * 46.4, 56)], 1.25, 'burnt', p, sides=7, lod=1)
        sx = np.linspace(-126, 0, 6); m0 = K.mark(); K.box((-1.4, s * 48.9, 42), (1.4, s * 47.4, 77.6), 'burnt', p, skip='-z', lod=2); K.box((-2.3, s * 49.4, 44), (2.3, s * 47.2, 50), 'burnt', p, skip='-y' if s > 0 else '+y', lod=0)
        K.inst(m0, [(geo.rot('x', -s * a) @ geo.rot('y', b), (x, -s * a * .87, 0)) for x, a, b in zip(sx, (0, 0, 2.2, 0, 0, 0), (0, 1.5, -2.5, 0, 0, 0))])
        for k, z in enumerate((61.6, 68.2, 74.8)):
            for i in range(3):
                if (i, k, s) in ((1, 2, 1), (2, 0, -1), (1, 1, -1), (0, 1, 1), (2, 1, 1)): continue
                x0 = -131.6 + 45 * i; e = rr.rand() > .45; x1 = x0 + 44.6 - e * rr.uniform(8, 24); _board(K, K.part(seed=50 + i + 3 * k + s, o=(0, s * 46., z)), x0, x1, s * (46.05 if s > 0 else 46.2) - 1.5 * (s < 0), z, 5.0, 1.5, rr, (0, int(e)), up=(0, 1, 0), sag=.5 + 1.5 * e * rr.rand(), n=3)
    m = K.part(seed=8); rib = lambda ps, d, w: (lambda a, b: d * np.max([smoothstep(w * 1.6, w, np.abs(a - q)) for q in ps], 0) * smoothstep(0, .05, b) * smoothstep(1, .95, b))
    us = np.sort(np.r_[0, .5, 1, *[(q - .026, q - .016, q + .016, q + .026) for q in (.18, .82)]]); _panel(K, (4.4, -46, 41), (0, 92, 0), (0, 0, 33), 'burnt', p, th=1.0, us=us, vs=(0, .05, .5, .95, 1), dent=.9, seed=11, lod=3, press=rib((.18, .82), -1.1, .016)); K.tube([(4.4, -46.4, 74.4), (4.0, 0, 74.0), (4.4, 46.4, 74.4)], 1.3, 'burnt', p, sides=7, lod=1); [K.box((2.4, s * 48.3, 40.6), (5.4, s * 45.2, 74), 'burnt', p, bev=.3, lod=1) for s in (-1, 1)]
    us = np.sort(np.r_[0, 1, *[(q - .03, q - .018, q + .018, q + .03) for q in (.12, .37, .63, .88)]]); _panel(K, (-133.4, -45, 39.8), (0, 90, 0), (-7.4, 0, -28.6), 'cool', m, th=1.0, us=us, vs=(0, .05, .5, .95, 1), dent=1.1, seed=13, lod=3, press=rib((.12, .37, .63, .88), 1.2, .018), out=(-1, 0, 0)); K.tube([(-134.2, -45.6, 39.6), (-134.2, 45.6, 39.6)], 1.1, 'rust', p, sides=7, lod=0); K.tube([(-141.2, -44.6, 11), (-142.0, 6, 10.4), (-141.2, 44.6, 11)], 1.1, 'cool', m, sides=7, lod=1)
    for s in (-1, 1):                                              # tailgate chains, hanging slack from the corner posts
        K.box((-133.6, s * 47.6, 41), (-131, s * 45, 57.4), 'burnt', p, lod=1); t = np.linspace(0, 1, 13); q = np.stack([-133.8 - 6.6 * t - 1.4 * np.sin(np.pi * t), s * (46.8 - .9 * t), 54 - 34 * t - 6 * np.sin(np.pi * t)], 1); _chain(K, p, q); K.box((-140.9, s * 46.5, 19.2), (-138.6, s * 44.4, 20.6), 'rust', p, skip='-y' if s > 0 else '+y', lod=0)
    # bows: the first and third still stand, the second lies over, the last has torn off one leg; a rag of canvas between the first two
    B1 = _bow(K, p, -126, [(-45.6, 60, 0, 0), (-45.4, 104, 0, 15), (0, 120.6, 1, 26), (45.4, 104, 0, 15), (45.6, 60, 0, 0)]); B2 = _bow(K, p, -75.6, [(-45.6, 60, 0, 0), (-45.2, 84, 2, 0), (-38, 99, 12, 5), (-6, 101, 20, 8), (22, 95, 19, 4), (43, 89, 9, 6), (45.6, 60, 0, 0)]); _bow(K, p, -25.2, [(-45.6, 60, 0, 0), (-49, 88, 0, 0), (-44, 104, -1, 11), (0, 114.6, -3, 24), (39, 106, -2, 12), (43, 82, -1, 0), (45.6, 60, 0, 0)]); _bow(K, p, -1.6, [(45.6, 60, 0, 0), (45, 92, -1, 0), (36, 102, -7, 6), (10, 95, -17, 6), (-9, 76, -25, 0), (-15, 58, -28, 0)])
    def along(B, t): d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(B, axis=0), axis=1))]; return np.stack([np.interp(t * d[-1], d, B[:, k]) for k in range(3)], -1)
    # what is left of the cover drapes from the left rack over two hoops, bellies between them, hangs in three long tongues on the left, torn short on the right
    nu, nv = 17, 12; u, V = np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1); r3 = np.random.RandomState(12); tg = lambda a, c, w: np.exp(-np.abs((a - c) / w) ** 3); t0 = .80 + .175 * np.max([tg(u, .06, .13), .80 * tg(u, .46, .075), .95 * tg(u, .93, .12), .4 * tg(u, .70, .06)], 0) + r3.uniform(-.013, .013, nu + 1); t1 = .34 + .16 * np.max([tg(u, .30, .10), .8 * tg(u, .72, .09), .3 * tg(u, .5, .05)], 0) + r3.uniform(-.02, .02, nu + 1); P = np.zeros((nu + 1, nv + 1, 3))
    for i, a in enumerate(u):
        t = t0[i] + (t1[i] - t0[i]) * V; q = (1 - a) * along(B1, t) + a * along(B2, t); o = q - [0, 0, 1] * q - [0, 0, 74.]; o[:, 0] = 0; o /= np.linalg.norm(o, axis=1, keepdims=True); bel = np.sin(np.pi * a) ** .8 * (6.0 + 1.8 * np.sin(5 * V + 2 * a)) + .5 * np.sin(13 * a + 4 * V) * np.sin(np.pi * a) ** .5 - 1.35; P[i] = q - o * bel[:, None]
        P[i, 0] += [r3.uniform(-.9, .9), 1.2 * np.sin(9 * a), 0]
    mk = np.ones((nu, nv), bool); hol = ((6, 8, 5, 7), (11, 14, 3, 5), (3, 5, 8, 10))
    for a, b, c_, d in hol:                                        # rents: the rim is pulled to an uneven round
        mk[a:b, c_:d] = False; o = P[a:b + 1, c_:d + 1].mean((0, 1))
        for i in range(a, b + 1):
            for j in range(c_, d + 1): k = (i in (a, b)) + (j in (c_, d)); P[i, j] += (o - P[i, j]) * (.34 if k == 2 else r3.uniform(-.12, .14) if k else 0)
    rg = K.part(seed=9); K.sheet(P, 'rag', rg, th=.25, out=(0, .3, 1), edge=False, lod=3, mask=mk, mask_low=mk, crease=80); _lining(K, K.items[-1])
    for i, j, l in ((1, 0, 7), (4, 0, 11), (6, 0, 6), (10, 0, 9), (13, 0, 12), (16, 0, 5), (7, 7, 8), (12, 5, 6), (4, 10, 7), (5, nv, 8), (12, nv, 10)): a = r3.uniform(0, 3); w_ = r3.uniform(.12, .34); q = P[i, j] - [0, 0, .1]; K.strap([q, q + [.3 * np.sin(a), .4 * np.cos(a), -l * .4], q + [1.1 * np.sin(a), .9 * np.cos(a), -l]], [w_, w_ * .8, w_ * .4], .05, 'rag', rg, up=(np.cos(a), np.sin(a), 0), sides='tb', ends=False, lod=0)          # threads
    for x0, y, z1, ln, w, sg_ in ((-126, -41, 107, 24, 5, 1), (-126, -34, 111, 14, 4, 2), (-27.4, 26, 109.6, 27, 5, 3)):
        t = np.linspace(0, 1, 6); W = w * (1 - .8 * t ** 1.3) * (1 + .35 * np.sin(11 * t + sg_)); K.sheet(np.stack([np.stack([x0 + 2.0 * np.sin(5 * t + sg_) * t - k * 1.6 * np.sin(6 * t), y + W * k + 3 * np.sin(4 * t + sg_) * t, z1 - ln * t - abs(k) * 1.2], 1) for k in (-.5, 0, .5)], 1), 'rag', K.part(seed=9), th=.22, out=(-1, 0, 0), edge=False, lod=1); _lining(K, K.items[-1])


def _cab(K, c, rr):
    """open cab of the soft-top truck: tub, cowl, dash, doors hung from the front pillars, windscreen in two frames, burnt-out seats, controls"""
    X0, X1 = 9, 61; K.box((X0, -44.4, 44), (X1, 44.4, 46.4), 'burnt', c, bev=.4, lod=3, dens=.8); K.box((26, -8, 46.2), (X1 - .4, 8, 53), 'burnt', c, bev=1.8, lod=1, skip='-z')
    us = (0, .04, .06, .46, .48, .52, .54, .94, .96, 1); _panel(K, (X0 + .6, 45, 46), (0, -90, 0), (0, 0, 35), 'burnt', c, th=.9, us=us, vs=(0, .08, .12, .88, .92, 1), dent=.8, seed=17, lod=3, press=lambda a, b: 1.0 * ((np.abs(a - .26) < .205) | (np.abs(a - .74) < .205)) * (np.abs(b - .5) < .39))
    for s in (-1, 1):
        K.box((X0 - .4, s * 45.8, 46), (X0 + 4.4, s * 43.4, 81.4), 'burnt', c, lod=2); K.box((X1 - 3.6, s * 45.8, 46), (X1 + .8, s * 43, 77), 'burnt', c, bev=.5, lod=3); _panel(K, (X0, s * 45.4, 37), (X1 - X0, 0, 0), (0, 0, 9.6), 'cool', c, th=.7, n=(5, 3), dent=.8, seed=19, lod=2, out=(0, s, 0)); K.box((22 if s > 0 else 12, s * 51, 26.6), (50 if s > 0 else 58, s * 45.8 if s > 0 else -47.4, 28), 'burnt', c, bev=.3, lod=1); [K.strap([(x, s * 45, 38), (x, s * 46.8, 27)], 1.8, .5, 'burnt', c, up=(0, s, 0), lod=0) for x in ((24, 47) if s > 0 else (13, 57))]
    # soft-top frame: rear hoop and header still up, the rails between them bent by heat, each its own way
    K.tube(rnd([(X0 + 1.6, -44.4, 80), (X0 + 1.4, -44.2, 102.4), (X0 + 1.2, 0, 104.2), (X0 + 1.4, 44.2, 102.4), (X0 + 1.6, 44.4, 80)], 6.5, 3), 1.15, 'burnt', c, sides=6, crease=70, lod=3); K.tube(rnd([(X0 + 1.6, 42.4, 101.4), (24, 43.6, 97), (38, 41, 98.6), (56, 42.8, 104.6)], 6, 3), .95, 'burnt', c, sides=5, crease=80, lod=2); K.tube(rnd([(X0 + 1.6, -42.4, 101.4), (30, -44, 102.4), (47, -39.6, 93), (51, -37, 84)], 6, 4), .95, 'burnt', c, sides=5, crease=80, lod=2)
    # windscreen: two hinged frames of channel, shards and molten beads in the bottom groove
    R = geo.rot('y', -5.5); m0 = K.mark()
    for s, tilt in ((1, 0), (-1, 9)):
        m1 = K.mark()
        for a, b, w in (((.6, 0), (43, 0), 'z'), ((.6, 28), (43, 28), 'z'), ((1.6, 0), (1.6, 28), 'y'), ((42, 0), (42, 28), 'y')): K.box((-.9 if w == 'z' else -.75, s * (a[0] - (.9 if w == 'y' else 0)), a[1] - (1.0 if w == 'z' else 0)), (.9 if w == 'z' else .75, s * (b[0] + (.9 if w == 'y' else 0)), b[1] + (1.0 if w == 'z' else 0)), 'burnt', c, lod=2)
        y = np.linspace(3, 40.6, 14); h = np.array([7, 3, 1.2, .8, 1.6, .7, .9, 2.4, .8, .7, 1.8, 3.4, 6, 11]) if s > 0 else np.array([2, .8, .7, 1.4, .7, .8, .7, 1.9, .9, .7, .8, .7, 1.2, 2.2])
        for d in (1, -1): K.grid(np.stack([np.stack([0 * y + .12 * d, s * y, 0 * y + .8], 1), np.stack([0 * y + .12 * d, s * (y + .8 * np.sin(y)), h + .9], 1)], 1), 'glassb', c, out=(d, 0, 0), lod=0)
        K.xform(m1, geo.rot('y', -tilt))
    K.xform(m0, R, (X1 - 1.4, 0, 78.6)); [K.box((X1 - 3.4, s * 45, 76.4), (X1 + .6, s * 42.4, 80.4), 'rust', c, lod=0) for s in (-1, 1)]
    us = np.linspace(0, 1, 7); _panel(K, (X1 - .4, -45, 46), (0, 90, 0), (0, 0, 30.4), 'burnt', c, th=.9, us=us, vs=(0, .3, .7, 1), dent=.6, seed=29, lod=3, out=(1, 0, 0)); K.grid(np.array([[[X1 + .4, y, 76.2], [X1 - 1.8, y, 77.4], [X1 - 7.6, y, 77.0], [X1 - 8.6, y, 75.6], [X1 - 8.2, y, 66.6], [X1 - 5, y, 65.6]] for y in np.linspace(-43, 43, 7)]), 'burnt', c, out=('c', (X1 - 4, 0, 70)), lod=2)
    d = X1 - 8.35
    for y, z, r in ((12.4, 72.6, 1.7), (17, 72.6, 1.7), (27, 72.6, 1.7), (31.6, 72.6, 1.7), (14.6, 68.8, 1.5), (29.4, 68.8, 1.5)): lath(K, [(r * 1.15, -.2), (r * 1.02, .6), (0, .1)], 'rust', c, (d, y, z), (-1, 0, .05), 8, lod=0)
    lath(K, [(3.6, -.2), (3.5, .7), (2.9, .6), (2.8, .05), (0, .05)], 'rust', c, (d, 22, 71.6), (-1, 0, .05), 12, lod=0); K.box((d - .5, -36, 67.6), (d + .3, -16, 75), 'burnt', c, bev=.3, lod=0); K.box((d - 5, -9, 60), (d + 2, 6, 65.6), 'rust', c, bev=.8, lod=0)
    # doors
    for s, yaw, roll in ((1, 30, 0), (-1, 29, 7)):
        q = K.part(seed=11 + s); m0 = K.mark(); us = np.array([0, 2.6, 3.4, 20, 35.6, 36.4, 39]) / 39; vs = np.array([0, 2.6, 3.4, 18, 22.4, 23.2, 33]) / 33
        _panel(K, (0, 0, 0), (-39, 0, 0), (0, 0, 33), 'cool', q, th=1.1, us=us, vs=vs, dent=1.0, seed=23 + s, lod=3, dens=1.3, out=(0, s, 0), press=lambda a, b, s=s: -.9 * s * 1.0 * ((a > .08) & (a < .92) & (b > .09) & (b < .69)))
        if s > 0: K.strap([(-3, -1.4, 3), (-36, -1.4, 3)], 1.4, 1.0, 'burnt', q, up=(0, 1, 0), lod=0); K.strap([(-3, -1.4, 23), (-36, -1.4, 23)], 1.4, 1.0, 'burnt', q, up=(0, 1, 0), lod=0); K.strap([(-34, -2.6, 7), (-14, -2.8, 21), (-6, -2.6, 21)], 1.3, .4, 'rust', q, up=(0, 1, 0), lod=0); K.strap([(-8, -2.9, 6), (-26, -3.0, 21)], 1.3, .4, 'rust', q, up=(0, 1, 0), lod=0); lath(K, [(2.6, 0), (2.6, .7), (0, .9)], 'rust', q, (-19, -1.8, 13), (0, -1, 0), 12, lod=0)
        else: _panel(K, (-2.4, 2.7, 2.4), (-34, 0, 0), (0, 0, 22), 'burnt', q, th=.4, n=(4, 3), dent=.5, seed=3, lod=0, out=(0, 1, 0))
        K.tube([(-1, -s * .6, 33.2), (-38, -s * .6, 33.0)], .8, 'burnt', q, sides=6, lod=1)
        for z in (6, 25): K.tube([(1.0, s * .2, z - 2), (1.0, s * .2, z + 2)], .95, 'rust', q, sides=7, lod=0); K.box((-6, s * .1, z - 1.2), (.6, s * .9, z + 1.2), 'rust', q, lod=0)
        lath(K, [(1.5, -.2), (1.4, .5), (0, .6)], 'rust', q, (-34, s * .8, 26.4), (0, s, 0), 10, lod=0); K.tube([(-34, s * 1.2, 26.4), (-34, s * 2.2, 26.4), (-29.4, s * 2.3, 26)], .5, 'rust', q, sides=6, lod=0); K.xform(m0, geo.rot('z', -s * yaw) @ geo.rot('y', -roll), (X1 - 2.2, s * 46.6, 44.6))
    K.tube(rnd([(X1 + .4, 45.6, 70), (X1 + 4, 53, 72), (X1 + 4.6, 55, 80), (X1 + 2, 47, 84)], 2.6), .45, 'rust', c, sides=5, lod=0)                            # what is left of the mirror's arm
    # seats: frames on pedestals, six coil springs each inside a border wire, bent back frames
    m0 = K.mark(); t = np.linspace(0, 5 * np.pi, 18); K.tube(np.stack([(2.2 - .5 * np.sin(t / 6)) * np.cos(t), (2.2 - .5 * np.sin(t / 6)) * np.sin(t), 6.2 * t / t[-1]], 1), .17, 'rust', c, sides=3, caps=False, lod=0, dens=1.5)
    X = [(geo.euler(rr.uniform(0, 360), rr.uniform(-9, 9), rr.uniform(-9, 9)) @ np.diag([1, 1, rr.uniform(.6, 1)]), (21 + 7 * i, s * 23 - 9 + 9 * j, 53.5)) for s in (-1, 1) for i in range(3) for j in range(3) if (i, j, s) not in ((2, 0, 1), (0, 2, -1), (1, 1, -1), (2, 2, 1), (0, 0, 1), (1, 0, -1), (2, 1, -1), (1, 2, 1), (0, 1, -1), (1, 1, 1), (2, 2, -1), (1, 0, 1), (0, 2, 1), (2, 1, 1))]; K.inst(m0, X)
    for s in (-1, 1):
        y0 = s * 23; q = np.array([(17, -14), (38.6, -14), (40, -12), (40, 12), (38.6, 14), (17, 14), (17, -14)]); m0 = K.mark(); Q = rnd([(17, y0 - 14, 54.2), (40, y0 - 14, 54.2), (40, y0 + 14, 54.2), (17, y0 + 14, 54.2), (17, y0 - 14, 54.2)], 2.6, 2, closed=True); K.tube(Q, .75, 'rust', c, sides=5, caps=False, lod=1); K.tube(Q * [1, .96, 1] + np.stack([0 * Q[:, 0], .04 * y0 + 0 * Q[:, 0], 5.4 + 1.2 * np.sin(np.arange(len(Q)) * 1.1 + s) * np.sin(np.linspace(0, np.pi, len(Q)))], 1), .24, 'rust', c, sides=3, caps=False, lod=0)
        for x in (24, 32): K.strap([(x, y0 - 14, 54.0), (x, y0, 53.4), (x, y0 + 14, 54.0)], 1.6, .3, 'rust', c, lod=0)
        for y in (-11, 11): K.box((19, y0 + y - .7, 46.2), (37, y0 + y + .7, 53.6), 'rust', c, lod=0, taper=lambda q_: q_ * np.stack([1 - .25 * (q_[..., 2] > 50), 1 + 0 * q_[..., 0], 1 + 0 * q_[..., 0]], -1))
        b = [(17, y0 - 13.6, 54), (13.8, y0 - 13.6, 77.4), (13.6 + 2 * (s > 0), y0, 78 - 2 * (s > 0)), (13.8, y0 + 13.6, 77.4), (17, y0 + 13.6, 54)]; K.tube(rnd(b, 4.5, 3), .8, 'rust', c, sides=5, crease=80, lod=1)
        for z in (61, 69): u = np.linspace(-1, 1, 12); wv = (np.stack([16.4 - (z - 54) * .15 - .5 * np.cos(u * 3), y0 + 13.6 * u, z - 1.4 * (1 - u ** 2) * rr.rand() + 1.1 * np.sin(u * 5 * np.pi) * (1 - u ** 6)], 1)); (z, s) == (69, -1) or K.tube(wv, .15, 'rust', c, sides=3, caps=False, lod=0)
    t = np.linspace(0, 2 * np.pi, 19); R = geo.rot('y', -50); o = np.array([42, 22.5, 79.]); W = np.stack([9 * np.cos(t), 9 * np.sin(t), .35 * np.sin(2 * t)], 1) @ R.T + o; W[-1] = W[0]; K.tube(W, .5, 'rust', c, sides=5, caps=False, lod=1); [K.tube([o, (o + W[k]) / 2 - [.5, 0, .3], W[k]], .36, 'rust', c, sides=5, caps=False, lod=0) for k in (2, 8, 14)]; lath(K, [(1.6, -1.4), (1.6, .5), (0, .8)], 'rust', c, o, R @ [0, 0, 1.], 10, lod=0); K.tube([o, (58, 22.5, 60)], 1.0, 'rust', c, sides=7, lod=1)
    K.tube([(44, 0, 52.6), (43, .6, 60), (38, 2, 68)], .55, 'rust', c, sides=6, lod=0); lath(K, [(.2, -1.2), (1.2, -.3), (1.1, .5), (0, 1.1)], 'rust', c, (37.8, 2.1, 68.4), (-.4, .1, 1), 9, lod=0); [K.tube([(38 + 4 * i, -5 - i, 52.6), (37 + 4 * i, -5.4 - i, 60 - 2 * i)], .5, 'rust', c, sides=5, lod=0) for i in range(2)]
    for y in (15, 20.4, 28): K.tube([(60.6, y, 60), (57, y, 55), (54, y, 50.4)], .45, 'rust', c, sides=5, lod=0); K.box((52.4, y - 1.4, 49), (53.2, y + 1.4, 52), 'rust', c, lod=0)


def _nose(K, f, rr):
    """hood lifted from the nose and buckled, louvred side panel (the other one lies on the ground), grille of bars, flat wings with aprons, lamps, bumper"""
    h = K.part(seed=40); yy = np.array([-29.4, -28.8, -26.6, -21, -11, 0, 11, 21, 26.6, 28.8, 29.4]); zz = np.array([-9, -5, -2.4, -.9, -.2, .5, -.2, -.9, -2.4, -5, -9.]); xx = np.array([0, 4, 16, 28, 38, 50, 57, 59.]); m0 = K.mark()
    P = np.array([[[x, y * (1 - .10 * x / 59) + 1.2 * np.sin(x * .1) * (abs(y) > 25), z - .02 * x - 3.8 * np.exp(-((x - 30) / 13) ** 2 - ((y - 4) / 17) ** 2) + .9 * np.sin(x * .13 + y * .09) - (x > 58) * 1.4] for y, z in zip(yy, zz)] for x in xx]); K.sheet(P, 'burnt', h, th=.5, out=(0, 0, 1), lod=3, dens=1.15)
    for y in (-14, 14): K.strap([(3, y, -1.4), (20, y, -2.4), (32, y, -4.0), (46, y, -2.4), (57, y, -2.4)], 2.4, .9, 'burnt', h, lod=0)
    a = 37; K.xform(m0, geo.rot('y', -a), (62.4, 0, 77.6)); K.tube([(118, -20, 73), (103, -20.4, 77 + 41 * np.sin(np.radians(a)) - 1.4)], .5, 'rust', h, sides=6, lod=1); K.tube([(62, -28, 77), (62, 28, 77)], .9, 'rust', h, sides=7, lod=0)
    for s in (-1, 1):
        q = K.part(seed=42 + s); m0 = K.mark(); us = np.array([0, .16, .2, .8, .84, 1]); _panel(K, (0, 0, 0), (56, -s * 2.4, 0), (0, 0, 19), 'cool', q, th=.6, us=us, vs=(0, .08, .92, 1), dent=.9, seed=31 + s, lod=3 if s > 0 else 2, dens=1.2, out=(0, s, 0)); G = K.items[m0]['P']; dent = lambda x, z, G=G: float(np.interp(z, G[2, :, 2], [np.interp(x, G[:, j, 0], G[:, j, 1] + s * 2.4 * G[:, j, 0] / 56) for j in range(G.shape[1])])); 
        for i in range(10):                                        # louvres: scoops pressed out of the sheet, open behind their free edge
            x = 12 + 3.4 * i; y = -s * 2.4 * x / 56 + s * .1 + dent(x, 9.6); K.grid(np.array([[[x + a, y + s * b * k, 9.6 + z] for z, k in ((-5.4, 0), (-4.4, 1), (4.4, 1), (5.4, 0))] for a, b in ((0, 0), (1.0, .42), (1.9, .74))]), 'cool', q, out=(0, s, 0), lod=0, crease=60, dens=1.5); K.grid(np.array([[[x + a, y + s * b, 9.6 + z] for z in (-4.7, 4.7)] for a, b in ((1.88, .60), (2.4, .03))]), 'void', q, out=(1, s, 0), lod=0)
        
        if s > 0: K.xform(m0, None, (62.6, 28.6, 56.6))
        else: K.xform(m0, geo.rot('z', 8) @ geo.rot('x', 86), (50, -47.5, GT(75) + 2.0)); K.deform(lambda V: V - np.stack([0 * V[:, 0], 0 * V[:, 0], .0559 * (75 - V[:, 0])], 1), m0)
        # wing: rolled lip outside, drooping nose, inner apron down to the frame
        w = K.part(seed=44 + s); X = np.array([62, 66, 74, 84, 94, 103, 108, 112, 115.5, 118.5, 121]); Z = np.array([57, 57.4, 58, 58.2, 58.2, 57.6, 56.4, 54.0, 50.6, 46.4, 41.]); e = 1.8 * np.exp(-((X - 100) / 9) ** 2) * (s < 0)
        K.sheet(np.array([[[x, s * y, max(z + dz, 37.6) - k * e_ * (y > 40) + .5 * np.sin(x * .2 + y)] for y, dz, k in ((26, -16, 0), (26.4, -.6, 0), (28, 0, 0), (37, .2, .5), (45, 0, 1), (46.8, -.5, 1), (47.6, -2.6, 1))] for x, z, e_ in zip(X, Z, e)]), 'burnt' if s > 0 else 'cool', w, th=.5, out=(0, 0, 1), lod=3)
        _lamp(K, h, (114.6, s * 35, 64), (1, 0, 0), 5.0, 18, 'rust', lod=2, seed=3 + s); _lamp(K, h, (116, s * 42.4, 61.4), (1, 0, 0), 2.6, 12, 'rust', lod=0, seed=8 + s, shards=0); K.tube([(113.6, s * 35, 60), (112.6, s * 35, 54)], 1.2, 'rust', h, sides=7, lod=0); K.tube([(114.6, s * 42.4, 59.6), (113.6, s * 42.4, 53)], .7, 'rust', h, sides=5, lod=0)
        K.tube(rnd([(110.5, s * 29.6, 54.4), (120.6, s * 29.6, 57), (120.8, s * 29.6, 71), (120.8, s * 45.6, 71), (120.6, s * 45.6, 57), (110.5, s * 45.6, 54.2)], 3.2, 2), .5, 'rust', h, sides=5, caps=False, lod=1); K.tube([(121.2, s * 29.6, 63), (121.4, s * 45.6, 63)], .5, 'rust', h, sides=5, caps=False, lod=0)
        K.tube([(127, s * 20, 32.6), (130, s * 20, 33), (131, s * 20, 36), (129.4, s * 20, 38.6), (126.6, s * 20, 38)], 1.0, 'rust', h, sides=6, lod=0); K.strap([(127, s * 16.8, 31.2), (113, s * 16.8, 31.2)], 6, 1.0, 'burnt', h, up=(0, s, 0), lod=0)
    # grille: the brush guard's bars, three of them pushed in
    bow = lambda k: (lambda q: q + np.stack([-(2.6 if k == 5 else 1.5 if k in (4, 6) else 0) * np.sin(np.clip((q[..., 2] - 43) / 31, 0, 1) * np.pi), 0 * q[..., 0], 0 * q[..., 0]], -1))
    for k in range(11): z = np.linspace(43.5, 74, 5 if k in (4, 5, 6) else 2); y = -21 + 4.2 * k; K.strap(np.stack([119.6 + (bow(k)(np.stack([0 * z, 0 * z, z], -1))[:, 0]), 0 * z + y, z], 1), .8, 2.4, 'burnt', h, up=(1, 0, 0), lod=1); bar = K.items[-4]['chart']
    K.box((118.8, -25.6, 41.6), (122.4, 25.6, 44), 'burnt', h, bev=.4, lod=2); K.box((118.8, -25.6, 73.4), (122.4, 25.6, 76), 'burnt', h, bev=.5, lod=2); [K.box((118.3, s * 26, 41.2), (122.0, s * 23.4, 75.6), 'burnt', h, bev=.4, lod=2) for s in (-1, 1)]; K.raw([(120, -23.6, 43.6), (120, 23.6, 43.6), (120, 23.6, 73.6), (120, -23.6, 73.6)], [(0, 1, 2), (0, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], 'radiator', h, None, chart=next(i['chart'] for i in K.items if K.charts[i['chart']]['mat'] == 'radiator' and np.ptp(i['P'][..., 0]) < .01), out=(1, 0, 0), minlod=2)
    for k in range(6): y = -21 + 8.4 * k; K.raw([(121.6, y - 1.9, 43.8), (121.6, y + 1.9, 43.8), (121.6, y + 1.9, 73.6), (121.6, y - 1.9, 73.6)], [(0, 1, 2), (0, 2, 3)], [(0, 0), (0, 1), (1, 1), (1, 0)], 'burnt', h, None, chart=bar, out=(1, 0, 0), minlod=2)          # far off: half as many bars, twice as wide
    # bumper: channel, one end pushed back, tow hooks' bolts
    b = K.part(seed=47); Y = np.array([-46.6, -40, -28, -18, -8, 8, 20, 34, 46.6]); K.sheet(np.array([[[x - 3.0 * L.sstep(-24, -47, np.array([y]))[0] + .5 * np.sin(y * .11), y, z] for x, z in ((123.4, 30.2), (127.2, 30.2), (128, 31), (128, 38.8), (127.2, 39.6), (123.4, 39.6))] for y in Y]), 'cool', b, th=.6, out=(1, 0, 0), lod=3); bolts(K, [(128, y, z) for y in (-14, -11, 11, 14) for z in (32.6, 37)], (1, 0, 0), .8, .8, 'rust', b, sides=5)


# ---------------------------------------------------------------- materials
SOOT = dict(m113_hulk=((-97, 0, 66, 46, 30, .85), (-53, 0, 74, 34, 20, .5), (10, -53, 55, 7, 26, .95), (35, 30, 75, 12, 12, .8), (43, -39, 73, 14, 10, .7), (12, -13, 80, 15, 14, .5), (-97, -44, 44, 16, 34, .6)),   # x, y, z, radius, height of the plume, amount
            truck_wreck=((92, 0, 58, 26, 30, .7), (34, 0, 52, 30, 44, .55), (12, 0, 60, 30, 40, .6), (-20, 0, 44, 30, 30, .55), (-72, 37, 26, 20, 26, .65), (-24, 37, 26, 20, 26, .65), (-72, -37, 26, 20, 26, .65), (-24, -37, 26, 20, 26, .65), (92, 40, 26, 14, 28, .7), (92, -40, 26, 14, 28, .7)))


def _soot(P, S):
    o = np.zeros(len(P), np.float32); n = M.nz(P, .09, 3, 601); st = M.nz(P, (.35, .35, .05), 3, 602)
    for x, y, z, r, h, k in S:
        dz = P[:, 2] - z; w = r * (1 + .5 * np.clip(dz / h, 0, 1)) * (1 + .35 * n); d = np.hypot(P[:, 0] - x, P[:, 1] - y) / w; o = np.maximum(o, k * smoothstep(1.15, .35, d) * smoothstep(-r * .55, r * .1, dz) * smoothstep(h * (1 + .5 * st), h * .1, dz))
    return o


def scorched(c, od, heat, soot, alu=False, fields=True, chip=1.0, dirt=1.0):
    """sheet metal at the edge of a fire. heat 0..1: olive paint - browned - charred black rim - bare burnt metal (chalky aluminium, or flash rust
    in broad zones: purple-brown, brown, orange dust, pale residue of the paint). Large zones first, small marks only where a slow noise lets them;
    the finest noise stays above two texels, else the masks step like pixels"""
    P, N = c.P, c.N; F = M.Fields(c, c.d) if fields else None; up = np.clip(N[:, 2], 0, 1); wall = 1 - np.abs(N[:, 2]); n1 = M.nz(P, .022, 3, 611); n2 = M.nz(P, .10, 4, 612); n3 = M.nz(P, .50, 3, 613); n4 = M.nz(P, float(np.clip(c.d / 3.4, .6, 1.9)), 2, 614); n5 = M.nz(P, float(np.clip(c.d / 2.3, .9, 2.9)), 2, 622); drip = M.nz(P, (.45, .45, .022), 4, 615); g = F.groove if F is not None else 0 * n1; riv = F.rivet if F is not None else g
    zone = M.nz(P, .0085, 2, 617); gate = smoothstep(.02, .34, M.nz(P, .026, 2, 618) + .3 * zone); sd = hash01(np.round(part_param(c, 'seed') * 13).astype(np.int64), 7) * 2 - 1; run = smoothstep(.02, .42, M.nz(P, (.24, .24, .008), 4, 620)) * wall ** 1.5
    e = M.edge_wear(c, .5) * smoothstep(-.25, .25, n3) * (1 - part_param(c, 'noedge')); h = heat + .34 * n1 + .17 * n2 + .09 * n3 + .03 * n4 + .08 * drip * wall
    # paint: chalked olive, dirt runs, chips down to the primer and metal
    pc = np.asarray(od) * (1 + .10 * n2 + .07 * n3)[:, None]; pc = mix(pc, pc * 1.22 + .045, np.clip(.35 + .5 * up + .6 * n1, 0, 1)); pc = mix(pc, pc * _c(.66, .60, .52), smoothstep(.0, .5, drip) * wall * .7 * dirt); ch = smoothstep(.31, .43, n3 * .8 + .35 * n4 + .30 * e + .10 * n1 - .05) * chip; metalc = _c(.50, .49, .46) if alu else mix(_c(.33, .19, .12), _c(.45, .29, .18), n4 + .5); pc = mix(pc, metalc, ch * .85)
    # browned and blistered, then the charred rim
    a1 = smoothstep(.27, .40, h); pc = mix(pc, mix(_c(.235, .19, .125), _c(.15, .12, .09), n3 + .5), a1 * .9); a2 = smoothstep(.38, .47, h); pc = mix(pc, _c(.095, .087, .078) * (1 + .4 * n4[:, None]), a2 * .88)
    # bare metal
    if alu:                                                             # chalk over the rolling direction, brown wash, slow dark clouds, rain-washed pale runs
        roll = M.nz(P, (.018, .9, .9), 3, 621); t = np.clip(.5 + .8 * n2 + .35 * n3 + .22 * roll + .10 * n5, 0, 1); b = mix(_c(.390, .385, .365), _c(.575, .57, .545), t); b = mix(b, _c(.43, .375, .30), smoothstep(.05, .5, n1 + .5 * n2 + .3 * drip) * .6); fl = smoothstep(.06, .30, n3 + .3 * n4 + .3 * n2) * gate; b = mix(b, b * .72, fl * .55)
        b = mix(b, _c(.68, .675, .64), smoothstep(.20, .62, n3 * .5 + .4 * n4 + .35 * up + .25 * run) * .5); b = mix(b, _c(.22, .21, .195), smoothstep(.05, -.36, n1 + .35 * n2 + .25 * drip) * .45); b = mix(b, _c(.64, .635, .61), run * .20); b = mix(b, b * _c(.58, .55, .51), smoothstep(.12, .52, drip + .4 * n1) * wall * .42)
    else:
        t = np.clip(.5 + .65 * n2 + .60 * n3 + .15 * n4, 0, 1); b = mix(_c(.240, .164, .130), _c(.405, .272, .190), t) * (1 + .14 * n5)[:, None]; b = mix(b, _c(.468, .306, .190) * (1 + .12 * n4 + .08 * n5)[:, None], smoothstep(-.20, .50, .75 * n1 + .5 * n2 + .45 * n3 + .5 * up + .22 * sd - .10) * .68)
        b = mix(b, _c(.450, .405, .345) * (1 + .10 * n3[:, None]), smoothstep(.10, .48, .9 * zone + .45 * n2 + .22 * run - .02 + .14 * sd) * .62); b = mix(b, _c(.165, .138, .130), smoothstep(.02, .44, -.8 * zone - .5 * n2 - .4 * n3 - .10 * sd - .20 * up) * .62)          # what the paint left, and scale by the hottest places
        fl = np.maximum(smoothstep(.12, .36, -n3 * .8 + .3 * n4 + .45 * n2), .8 * smoothstep(.10, .30, M.nz(P, .20, 3, 619) + .10 * n3)) * gate * (1 - .5 * up); b = mix(b, _c(.180, .148, .132), fl * .42)
        b = mix(b, b * _c(.60, .50, .43), smoothstep(.04, .46, drip) * wall * .55); b = mix(b, _c(.50, .325, .195), run * .30)
    a3 = smoothstep(.45, .54, h + .02 * n4); col = mix(pc, b, a3); lip = smoothstep(.06, 0, np.abs(h - .485)) * (1 - a3 * .3)
    pit = smoothstep(.30, .50, n4 + .2 * n3) * a3 * (.25 + .75 * gate); col = mix(col, col * .60, pit * .5)
    # joints, bolt heads and the runs below them, edges rubbed by weather and boots
    col = mix(col, col * .38, g * .85); col = mix(col, _c(.17, .115, .08), np.clip(riv * 6, 0, 1) * (1 - np.clip(riv * 2.2 - .5, 0, 1)) * .8); col = mix(col, _c(.40, .27, .19) * (1 + .3 * n4[:, None]), np.clip(riv * 2 - .7, 0, 1) * .75); col = mix(col, (_c(.66, .65, .62) if alu else _c(.47, .32, .215)) * (1 + .2 * n4[:, None]), e * .5)
    cr = smoothstep(.012, .004, np.abs(M.nz(P, (.09, .09, .5), 2, 616))) * smoothstep(.1, .3, n2); col = mix(col, col * 1.35 + .04, cr * .4)                    # scratches
    so = np.clip(soot * (1 + .55 * n2 + .3 * n3) - .06 * up, 0, 1); col = mix(col, _c(.075, .071, .067) * (1 + .45 * n3[:, None]), so * .88)
    ash = smoothstep(.72, .96, up) * smoothstep(.0, .40, n2 + .4 * n3 + .2 * n1) * a3 * (.55 if alu else .38); col = mix(col, _c(.57, .55, .51) * (1 + .12 * n4[:, None]), ash)
    ht = .05 * a3 * n3 + .04 * fl * a3 - .05 * pit + .04 * lip + .035 * n4 + .045 * n5 * a3 + (F.h + .30 * np.sqrt(np.clip(riv, 0, 1)) if F is not None else 0) - .035 * ch * (1 - a3) + .03 * ash
    met = np.clip((a3 * (.38 if alu else .06) + ch * (1 - a3) * (.5 if alu else .1)) * (1 - so) * (1 - ash), 0, 1); r = np.clip(.60 + .10 * n3 + .22 * a1 + (.05 if not alu else -.08) * a3 + .3 * so + .12 * ash, .35, 1)
    return dict(color=np.clip(M.ao_tint(col, c, .42), 0, 1), rough=r, metal=met, height=ht)


def shaders(kind):
    OD = _c(.268, .270, .190); land = kind == 'm113_hulk'; S = SOOT[kind]; ST = _c(.262, .268, .185)
    def heat(P, N):                                                     # where the fire was
        if land: return np.clip(.60 + .20 * smoothstep(30, 74, P[:, 2]) - .52 * smoothstep(48, 92, P[:, 0]) - .30 * smoothstep(44, 20, P[:, 2]) + .10 * smoothstep(-40, -96, P[:, 0]), 0, 1)
        return np.clip(.74 - .22 * smoothstep(-70, -138, P[:, 0]) - .25 * smoothstep(100, 126, P[:, 0]) - .16 * smoothstep(46, 30, P[:, 2]) * smoothstep(40, 46, np.abs(P[:, 1])) + .12 * smoothstep(60, 90, P[:, 2]), 0, 1)
    fl = lambda col, r=.9: (lambda c: dict(color=np.clip(np.asarray(col) * (1 + .5 * M.nz(c.P, .4, 3, 9)[:, None]), 0, 1), rough=np.full(c.n, r), metal=np.zeros(c.n), height=.05 * M.nz(c.P, 1.2, 2, 10)))
    def silted(c, o, top=8.0, mossy=.30, mh=26):
        """splashed mud low down, some moss only near the ground"""
        n = M.nz(c.P, .14, 4, 501); f = M.nz(c.P, .9, 3, 503); s = smoothstep(top, top * .1, c.P[:, 2] + 6 * n + 2.5 * f) * .85; s = np.maximum(s, smoothstep(.30, .42, f + .3 * n) * smoothstep(top * 3.2, top * .7, c.P[:, 2]) * .7); o['color'] = mix(o['color'], mix(_c(.37, .30, .205), _c(.255, .195, .13), n + .5) * (1 + .15 * f[:, None]), s); o['metal'] = o['metal'] * (1 - s); o['rough'] = o['rough'] * (1 - s) + .95 * s; o['height'] = o['height'] + s * (.06 + .10 * f); return M.moss(c, o, mossy, zref=0., h=mh)
    ao = lambda c, x: x * (.55 + .45 * c.ao[:, None])
    def alu(c):
        P = c.P; o = scorched(c, OD, heat(P, c.N), _soot(P, S), alu=True); d = np.hypot(P[:, 0] - 11, P[:, 2] - 54); a = np.arctan2(P[:, 2] - 54, P[:, 0] - 11); on = smoothstep(-51.5, -52.5, P[:, 1]) * (d < 30)         # the shaped charge: bright splash with rays, blued ring, fragments' pocks
        if on.any():
            ray = M.nz(np.stack([np.cos(a) * 3.1, np.sin(a) * 3.1, 0 * a], 1), 1.6, 3, 541); jet = smoothstep(.02, .30, ray) * smoothstep(15 + 14 * ray, 3, d) * on; ck = smoothstep(4.6 + 1.8 * ray, 2.6, d) * on; sp = smoothstep(.36, .46, M.nz(P, 1.1, 2, 542) - .012 * d) * smoothstep(13, 5, d) * on          # dark jets, a heat-tinted ring, a few splash pits
            o['color'] = mix(o['color'], _c(.085, .080, .074), jet * .62); o['color'] = mix(o['color'], _c(.40, .375, .345) * (1 + .2 * ray[:, None]), ck * .6); o['color'] = mix(o['color'], _c(.56, .555, .535), sp * .5); o['metal'] = np.maximum(o['metal'] * (1 - .7 * jet), .45 * sp); o['height'] = o['height'] - .10 * sp + .05 * ck * ray
        for k, (x, y, z, r) in enumerate(POCK):                     # each its own oval; metal bared on the side the round came to, a crumbled edge, now and then a graze
            q = np.nonzero((np.abs(P[:, 0] - x) < 7 * r) & (np.abs(P[:, 2] - z) < 5 * r) & (np.abs(P[:, 1] - y) < 3))[0]
            if not len(q): continue
            t = k * 2.4; dx, dz = P[q, 0] - x, P[q, 2] - z; e1, e2 = dx * np.cos(t) + dz * np.sin(t), dz * np.cos(t) - dx * np.sin(t); w = 1 + .5 * M.nz(P[q], 1.3, 2, 545 + k); dd = np.hypot(e1 / (1 + .25 * (k % 3)), e2) / r / w; sd_ = np.clip(.5 + .7 * e1 / (r * np.maximum(dd, .5)), 0, 1)
            o['color'][q] = mix(mix(o['color'][q], _c(.60, .595, .575), smoothstep(1.55, 1.15, dd) * sd_ * .75), _c(.10, .096, .092), smoothstep(1.0, .72, dd)); o['height'][q] += .16 * smoothstep(1.7, 1.2, dd) * sd_ - .5 * smoothstep(1.05, .5, dd)
            if k % 4 == 1: g = smoothstep(.34 * r, .12 * r, np.abs(e2 + .1 * e1)) * smoothstep(5.5 * r, 3 * r, e1) * (e1 > .6 * r); o['color'][q] = mix(o['color'][q], _c(.58, .575, .555), g * .7); o['height'][q] -= .12 * g
        return silted(c, o)
    def steelb(c, k=0.0): return silted(c, scorched(c, ST, heat(c.P, c.N) + k, _soot(c.P, S)))
    def rust(c): return silted(c, scorched(c, ST, np.full(c.n, .85), _soot(c.P, S) * .7, fields=False), 10)
    def disc(c):
        """road wheel: ring of bolts and eight lightening pits, by the chart (u round, v outside in)"""
        o = scorched(c, ST, np.full(c.n, .72), _soot(c.P, S) * .5, fields=False); u, v, w, h = M.uv(c); a = u / w; t = v / h; d = np.hypot(((a * 8) % 1 - .5) * 4.1, (t - .575) * 9.9); b = smoothstep(.75, .55, d); o['height'] = o['height'] + .4 * b; o['color'] = mix(o['color'], o['color'] * 1.35, b * .6); o['color'] = mix(o['color'], o['color'] * .45, smoothstep(.5, 0, np.abs(d - 1.0)) * .7); return silted(c, o, 10)
    def lug(c): o = scorched(c, ST, np.full(c.n, .9), 0 * c.P[:, 0], fields=False); e = M.edge_wear(c, .5); o['color'] = mix(o['color'], _c(.47, .42, .37), e * .5); o['metal'] = np.maximum(o['metal'], e * .4); return silted(c, o, 5, .1)
    def shoe(c):
        """web of a shoe, by the chart (long side across the track): two sunk windows each side for the sprocket's teeth, ribs between"""
        o = scorched(c, ST, np.full(c.n, .9), 0 * c.P[:, 0], fields=False); u, v, w, h = M.uv(c); a, b = (u, v) if w[0] > h[0] else (v, u); W, H = np.maximum(w, h), np.minimum(w, h); big = (H > 3) & (W > 10); q = np.abs(a - W / 2)
        s = np.minimum(smoothstep(2.4, 2.1, np.abs(q - 4.2) + .35), smoothstep(1.25, .95, np.abs(b - H / 2))) * big; o['color'] = mix(o['color'], _c(.07, .06, .052), s * .92); o['height'] = o['height'] - .55 * s; o['metal'] = o['metal'] * (1 - s); return silted(c, o, 5, .1)
    def shoelow(c):
        """shoes trodden into the bed: mud over most of the steel"""
        o = shoe(c); n = M.nz(c.P, .30, 4, 505); f = M.nz(c.P, 1.1, 3, 506); k = np.clip(.50 + .9 * n + .4 * f - .5 * M.edge_wear(c, .5), 0, .92) * (.45 + .55 * np.clip(c.N[:, 2], 0, 1)); o['color'] = mix(o['color'], mix(_c(.37, .30, .205), _c(.26, .20, .135), n + .5) * (1 + .15 * f[:, None]), k); o['metal'] = o['metal'] * (1 - k); o['height'] = o['height'] * (1 - .6 * k) + k * (.08 + .08 * f); return o | dict(ao=np.maximum(.30 + .70 * c.ao, .5))
    def pad(c): n = M.nz(c.P, .5, 4, 551); f1, f2, _ = cells(c.P[:, 0] * .8, c.P[:, 1] * .8, c.P[:, 2] * .8); k = smoothstep(.10, .02, f2 - f1); col = mix(_c(.125, .12, .112), _c(.26, .25, .235), n + .45); return silted(c, dict(color=ao(c, mix(col, _c(.045, .043, .04), k)), rough=.92 + 0 * n, metal=0 * n, height=.05 * n - .22 * k), 4, .1)
    def char(c): n = M.nz(c.P, .35, 4, 552); f = M.nz(c.P, 1.8, 2, 553); return silted(c, dict(color=ao(c, mix(_c(.085, .08, .076), _c(.36, .35, .33), smoothstep(.0, .55, n + .3 * f + .25 * np.clip(c.N[:, 2], 0, 1)))), rough=.95 + 0 * n, metal=0 * n, height=.14 * n + .05 * f), 7, .15)
    def ashy(c):
        """floor under ash: fine grey powder over dark char, chips, boot scuffs down to the plate"""
        P = c.P; n = M.nz(P, .07, 4, 511); f = M.nz(P, .8, 4, 512); g = M.nz(P, 3.0, 2, 514); col = mix(_c(.285, .272, .252), _c(.455, .44, .415), smoothstep(-.50, .45, n + .45 * f)); side_ = smoothstep(24, 35, np.abs(P[:, 1])); col = mix(col, _c(.14, .13, .12), smoothstep(.12, .34, f * .7 - .7 * n + .12 * g - .15 * side_) * smoothstep(.0, .3, M.nz(P, .035, 2, 516)) * .55); col = mix(col, _c(.56, .545, .515), np.clip(side_ * .5 + smoothstep(.22, .44, g * .5 + .6 * f) * .3, 0, 1) * smoothstep(-.4, .3, n)); col = mix(col, _c(.34, .245, .165), smoothstep(.15, .5, M.nz(P, .045, 3, 515)) * .45)
        return dict(color=ao(c, col), rough=.96 + 0 * n, metal=0 * n, height=.16 * f + .05 * g)
    def inside(c):
        """the hull from within: pale zinc-green paint left low down, soot thick under the roof, streaked and flaking to bare metal"""
        P = c.P; z = smoothstep(26, 68, P[:, 2]); o = scorched(c, _c(.43, .455, .37), np.clip(.40 + .32 * z + .1 * smoothstep(20, -60, P[:, 0]), 0, 1), np.clip(.10 + .62 * z + .25 * M.nz(P, .035, 3, 513), 0, .85), alu=True); return o
    def ramp(c):
        """inner face of the ramp: burnt pale, boots have scuffed lanes bright, dirt gathers at the foot"""
        P = c.P; o = scorched(c, _c(.36, .37, .28), .50 + .10 * smoothstep(-140, -100, P[:, 0]), .45 * smoothstep(-118, -99, P[:, 0]), alu=True); n = M.nz(P, .5, 3, 561); f = M.nz(P, (.12, .55, .55), 3, 562); w = smoothstep(26, 8, np.abs(np.abs(P[:, 1]) - 18)) * smoothstep(.0, .42, f + .35 * n); e = M.edge_wear(c, .5) * (np.minimum(*M.uv(c)[2:]) < 4); w = np.maximum(w, e * .9); o['color'] = mix(o['color'], _c(.62, .615, .59), w * .34); o['metal'] = np.maximum(o['metal'], w * .5); o['rough'] = o['rough'] - .2 * w; return silted(c, o, 5.5, .22, 14)
    def wood(c, lo=_c(.078, .071, .066), hi=_c(.205, .190, .172), A=None):
        """charred timber, grain along the part's x: alligator char (blocks between long splits and short cross checks) where the board burnt deep, raised
        grey-brown grain where it did not; how deep goes by the part"""
        A = c.L if A is None else A; w = A[:, 1] + A[:, 2]; g = M.nz(A, (.05, 1.5, 1.5), 3, 521); f = M.nz(A, .8, 3, 522); sd = part_param(c, 'seed'); burn = smoothstep(-.25, .35, M.nz(A, (.022, .10, .10), 3, 524) + .55 * (hash01(np.round(sd * 7).astype(np.int64), 5) - .35) + .10 * f)
        y = w / 1.75 + .85 * M.nz(A, (.09, .30, .30), 2, 525) + sd * .37; ln = np.floor(y); x = A[:, 0] / 1.9 + 9 * hash01(ln.astype(np.int64) + 40, 3) + .85 * M.nz(A, (.30, .5, .5), 2, 526); cell = hash01((np.floor(x) * 57 + ln * 131).astype(np.int64), 9); dy, dx = (.5 - np.abs(y % 1 - .5)) * 1.75, (.5 - np.abs(x % 1 - .5)) * 1.9; k = np.maximum(smoothstep(.36, .10, dy), smoothstep(.32, .08, dx) * .75 * (cell > .30)) * burn; dome = np.minimum(np.minimum(dx, dy) / .8, 1)
        col = mix(mix(_c(.150, .125, .098), _c(.285, .250, .205), np.clip(.5 + g * 1.3 + .3 * f, 0, 1)), mix(lo, hi, np.clip(.18 + .22 * dome + .30 * cell + .5 * g, 0, 1)), burn); up = np.clip(c.N[:, 2], 0, 1); col = mix(col, _c(.40, .385, .36), smoothstep(.02, .42, M.nz(c.P, .10, 3, 523) + .4 * g + .06 * dome) * np.clip(up * .8 + .12, 0, 1) * .7); sp = smoothstep(.055, .015, np.abs(g - .12)) * smoothstep(-.1, .2, f); col = mix(col, _c(.034, .031, .028), np.maximum(k * .85, sp * .6))
        return dict(color=ao(c, col), rough=.9 + 0 * g, metal=0 * g, height=.09 * g * (1 - .4 * burn) + burn * .07 * dome - .15 * k - .06 * sp)
    def vane(c):
        """plywood of the trim vane: olive below, browned, charred along the burnt-off edge"""
        P = c.P; u, v, w, h = M.uv(c); t = (v / h if w[0] > h[0] else u / w); t = np.where(P[:, 0] > 60, (P[:, 0] - 78) / 14, 0.); a = wood(c, A=np.stack([P[:, 1], P[:, 0] * 1.2, 0 * P[:, 0]], 1)); n = M.nz(P, .12, 4, 571) + .3 * M.nz(P, .9, 3, 572); q = smoothstep(.05, .16, t * .55 + .5 * n + .05); s = smoothstep(.16, .5, t * .55 + .5 * n + .05); g = M.nz(P, (.4, 5., .4), 2, 573)
        o = mix(_c(.25, .19, .125) * (1 + .3 * g[:, None]), OD * 1.08 * (1 + .12 * g[:, None] + .1 * n[:, None]), s); pe = smoothstep(.30, .36, M.nz(P, .5, 4, 574)); o = mix(o, _c(.42, .36, .27) * (1 + .25 * g[:, None]), pe * .7); return silted(c, dict(color=mix(a['color'], ao(c, o), q), rough=.85 + 0 * g, metal=0 * g, height=mix(a['height'][:, None], (.03 * g - .05 * pe)[:, None], q)[:, 0]), 5, .15)
    def weld(c): u, v, w, h = M.uv(c); L_ = np.where(w > h, u, v); r = np.abs((L_ / .9) % 1 - .5) * 2; o = scorched(c, OD, heat(c.P, c.N), _soot(c.P, S), alu=True, fields=False); o['height'] = o['height'] + .06 * r; o['color'] = o['color'] * (.90 + .14 * r[:, None]); return o
    def gun(c): o = scorched(c, _c(.12, .12, .12), np.full(c.n, .60), .25 * smoothstep(-.1, .3, M.nz(c.P, .15, 3, 581)), fields=False); o['color'] = o['color'] * _c(.66, .72, .78); return o
    def melt(c): n = M.nz(c.P, .9, 3, 531); return dict(color=mix(_c(.50, .495, .48), _c(.17, .16, .15), np.clip(.42 + n, 0, 1)), rough=.38 + .2 * np.abs(n), metal=np.full(c.n, .7), height=.15 * n)
    def tyre(c):
        """burnt tyre, by the chart (u round from +x over the top, v across): staggered lugs, wall rings; above, char with fine checks along the walls,
        ash only in patches, the cords bared where the rubber is gone; below, rubber and mud"""
        u, v, w, h = M.uv(c); a = u / w; t = v / h; P = c.P; n = M.nz(P, .16, 4, 591); f3 = M.nz(P, .9, 3, 592); top = smoothstep(-.25, .70, np.sin(a * 2 * np.pi) + .5 * n); wall = 1 - smoothstep(.30, .36, t); crown = smoothstep(.335, .37, t) * smoothstep(.74, .70, t)
        z = a * 18 + .5 * smoothstep(.50, .56, t); lug_ = np.clip((.31 - np.abs((z + .5) % 1 - .5)) / .07 + .5, 0, 1) * crown; rings = np.maximum(smoothstep(.020, .008, np.abs(t - .085)), smoothstep(.018, .007, np.abs(t - .235))) * wall
        f1, f2, _ = cells(u * .42, v * .95, 0 * u + 3.3); k = smoothstep(.13, .02, f2 - f1) * smoothstep(.35, .8, top + .5 * n); col = mix(_c(.092, .088, .085), _c(.165, .158, .150), np.clip(.5 + f3 + .4 * n, 0, 1)); ash = smoothstep(.10, .42, M.nz(P, .09, 3, 593) + .25 * f3) * smoothstep(.45, .9, top); col = mix(col, _c(.315, .302, .285) * (1 + .15 * f3[:, None]), ash * .75); col = mix(col, col * .55, k * .6)
        gv = crown * (1 - lug_); col = mix(col, col * .62, gv * .7); cm = smoothstep(.15, .30, M.nz(P, .11, 3, 594) - .10 * (1 - top) + .05 * f3) * top * smoothstep(.10, .18, t); cw = np.cos((u * .8 + v * .9) * 2 * np.pi / 1.05) * .5 + .5; col = mix(col, mix(_c(.105, .082, .068), _c(.245, .182, .140) * (1 + .4 * f3[:, None]), cw), cm * .85)
        return silted(c, dict(color=ao(c, col), rough=.93 + 0 * n, metal=0 * n, height=(.05 * f3 + .30 * lug_ - .22 * gv) * (1 - .8 * cm) - .07 * k + .10 * rings * (1 - top * .5) + cm * (.12 * cw - .16)), 9, .15)
    def rag(c, back=False):
        """canvas: scorched olive, browned, black where it burnt through; slack folds, no thread pattern (it would be finer than the texels).
        Thin cloth in the open: hardly any occlusion; its underside (back) glows warm with the daylight behind it, darker along the folds"""
        c = copy.copy(c); c.ao = np.maximum(c.ao, .85); o = M.fabric(c, _c(.285, .275, .19), 1.1); u, v, w, h = M.uv(c); wv = np.cos(u * 6.5) * np.cos(v * 6.5); o['color'] = o['color'] / (1 + .05 * wv)[:, None]; n = M.nz(c.P, .08, 4, 595) + .35 * M.nz(c.P, .5, 3, 596); e = smoothstep(7, 0, np.minimum(np.minimum(u, w - u), np.minimum(v, h - v)) + 5 * n); fo = M.nz(np.stack([c.P[:, 0] + .5 * c.P[:, 1], c.P[:, 2], c.P[:, 1]], 1), (.26, .07, .07), 3, 597)
        o['color'] = mix(o['color'], _c(.22, .165, .105), smoothstep(-.1, .2, n) * .9); o['color'] = mix(o['color'], _c(.080, .073, .066), np.maximum(smoothstep(.14, .32, n), e)); o['color'] = o['color'] * (1 + .30 * fo)[:, None]; o['height'] = .30 * fo + .04 * M.nz(c.P, .9, 2, 598); o['ao'] = c.ao
        if back: g = o['color'].mean(1, keepdims=True); o['color'] = np.clip(mix(mix(o['color'], g * _c(1.08, 1.05, .84), .45), _c(.19, .18, .145), .30) * (1.85 * (1 + .55 * fo))[:, None], 0, 1)
        return o
    def leafd(c): u, v, w, h = M.uv(c); a, b = u / w, v / h - .5; n = M.nz(c.P, .25, 3, 471); col = mix(_c(.095, .15, .05), _c(.20, .25, .095), n + .5); vein = np.maximum(smoothstep(.05, .02, np.abs(b)), .7 * smoothstep(.09, .03, np.abs((a * 5 - np.abs(b) * 4) % 1 - .5) * .5)); return dict(color=mix(col, col * 1.45, vein * .5), rough=.62 + 0 * n, metal=0 * n, height=-.08 * vein)
    def case(c): n = M.nz(c.P, .8, 3, 582); return dict(color=mix(_c(.34, .25, .12), _c(.17, .14, .11), n + .5), rough=.6 + .2 * n, metal=np.full(c.n, .4), height=0 * n)
    def glassb(c): n = M.nz(c.P, .5, 3, 583); k = smoothstep(.05, .02, np.abs(M.nz(c.P, .5, 2, 584))); return dict(color=mix(_c(.07, .075, .078), _c(.22, .21, .19), smoothstep(-.1, .5, n)) + .16 * k[:, None], rough=.22 + .5 * smoothstep(-.1, .4, n), metal=0 * n, height=.05 * k)
    def radiator(c): o = rust(c); g = np.cos(c.P[:, 2] * 5) * .5 + .5; o['color'] = mix(o['color'], M.BLACK, .45 + .35 * g); o['height'] = o['height'] + .1 * g; return o
    S_ = {'alu': alu, 'rust': rust, 'disc': disc, 'lug': lug, 'shoe': shoe, 'shoelow': shoelow, 'pad': pad, 'burnt': steelb, 'cool': lambda c: steelb(c, -.22), 'inside': inside, 'ashy': ashy, 'char': char, 'ramp': ramp, 'vane': vane, 'charwood': wood, 'weld': weld, 'gun': gun, 'case': case, 'glassb': glassb, 'melt': melt, 'void': fl((.012, .012, .012), 1.0), 'radiator': radiator, 'soot': fl((.050, .046, .043), .95), 'tyre': tyre, 'rag': rag, 'ragb': lambda c: rag(c, True), 'wire': lug, 'leafd': leafd, 'stem': fl((.20, .175, .105))}
    # corners the voxels call fully closed would be pitch black in the shade: every part keeps some sky
    lit = lambda fn: (lambda c: dict(ao=.30 + .70 * c.ao) | fn(c)); return {k: lit(v) for k, v in S_.items()}


POCK = [(-44, 53, 62, .45), (-41.5, 53, 58, .8), (-36.5, 53, 64, .6), (-34, 53, 56, .95), (32, 53, 52, .5), (21, -53, 62, .75), (2, -53, 47, .4), (25, -53, 49, .65), (17, -53, 67, .35), (-3, -53, 61, .85), (-60, -53, 55, .9), (-54, -53, 59.5, .5), (-51, -53, 53, .75), (-70, -53, 62, .35)]          # bullet and splinter marks on the side plates


def spec(kind, hulls, targets=None):
    K = m113() if kind == 'm113_hulk' else truck(); tg = (10000, 3900, 985) if targets is None else targets; at = {'main': dict(size=2048, fill=.92)}
    if any(c.get('atlas') == 'int' for c in K.charts): at['int'] = dict(size=1024 if kind == 'm113_hulk' else 2048, fill=.90)
    return dict(lods=[K.mesh(0)] if not tg else K.lods(tg), lod_thresholds=[0.0, 3.0, 8.0, 19.0], size=2048, ground=0.0, res=1.4, surface='metal', metal=True, shaders=shaders(kind), decal_imgs={}, hulls=hulls, stock={}, normal_strength=.95, atlases=at)
