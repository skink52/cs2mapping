"""Rotors as separate props, origin on the hub: Mi-8 main (five blades, clockwise from above) and tail, UH-1 main (teetering, stabiliser
bar, counter-clockwise) and tail. Radii, droop and boxes are the old models' (mv_models rotor_r, mv_stock bounds), so the Mi-8's tail rotor
keeps two blades (the real one has three: see tail_hip). Blades are lofted airfoils; everything bolted to a blade (doublers, trim tabs) is
sampled from the blade's own surface, so it follows the twist without a gap."""
import numpy as np
import geo
import p_veh_lib as L
import p_veh_mat as M
from shaders import _c, mix
from noise import smoothstep

Z = (0, 0, 1)


class Kit(L.Kit):
    def box(self, lo, hi, mat, part, bev=0.0, lod=3, **k):
        """corners sorted (the kit's box is a sheet when lo > hi); from LOD2 on a bevelled box is drawn plain on the same charts"""
        lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
        if not bev or lod < 2: return super().box(lo, hi, mat, part, bev=bev, lod=lod, **k)
        m = len(self.items); super().box(lo, hi, mat, part, bev=bev, lod=1, **k); n, c = len(self.items), len(self.charts); super().box(lo, hi, mat, part, lod=lod, minlod=2, **k)
        for a, b in zip(self.items[n:], self.items[m:]): a['chart'] = b['chart']
        del self.charts[c:]

    def _item_mesh(self, it, tol, lod):
        """grids that share a loft (the charts of one blade, a lathe and the disc closing it) drop the same rows in every LOD: no hole opens between them"""
        return super()._item_mesh(dict(it, hard_i=L._dp(it['loft'], tol, (0, len(it['loft']) // 2), True)) if tol > 0 and 'loft' in it else it, tol, lod)


def lath(K, prof, mat, part, c, ax=Z, sides=16, **kw):
    """lathe facing outward; a pole of some size gets a planar chart of its own (on the lathe's chart it would show a star of seams)"""
    q = np.asarray(prof, float); c, ax = np.asarray(c, float), np.asarray(ax, float); o = ('a', c, c + ax); u = ax / np.linalg.norm(ax); m = lambda p: (np.diff(p[:, 1]) * (p[1:, 0] + p[:-1, 0]) ** 2).sum(); a, b = (1 if q[0, 0] == 0 else 0), (len(q) - 1 if q[-1, 0] == 0 else len(q)); r = q[a:b]
    if sides < 8 or (a == 0 and b == len(q)) or len(r) < 2 or q[:, 0].max() < 1.2: return K.lathe(prof, mat, part, c, ax, sides=sides, out=o, **kw)
    kw.setdefault('sg', K.sg()); it = K.lathe(r, mat, part, c, ax, sides=sides, out=o, **kw); it['flip'] ^= m(r) * m(q) < 0; it['loft'] = it['P']
    for on, j, p, e in ((a, 0, q[0], -1), (b < len(q), -1, q[-1], 1)):
        if on: K.fan(it['P'][:, j], c + u * p[1], mat, part, u * e * np.sign(m(q)), **{x: y for x, y in kw.items() if x not in ('wh', 'hard_j')})['loft'] = it['P']
    return it
def bolts(K, pts, n, r, h, part, mat='steel', sides=6, lod=0, washer=True):
    """bolt heads with a washer; one chart for all"""
    m = K.mark(); lath(K, [(r * 1.45, 0), (r * 1.02, h * .26), (r * .95, h), (0, h * 1.03)] if washer else [(r, -.05), (r * .9, h), (0, h * 1.03)], mat, part, (0, 0, 0), n, sides=sides, lod=lod, crease=35); K.inst(m, [(None, p) for p in pts])


def rod_end(K, c, ax, r, w, part, mat='steel', lod=0): K.lathe([(0, -w * .56), (r, -w * .5), (r, w * .5), (0, w * .56)], mat, part, c, ax, sides=7, out=('a', np.asarray(c, float), np.asarray(c, float) + np.asarray(ax, float)), lod=lod)


def link(K, a, b, r, part, ax=(0, 0, 1), re=1.0, lod=1):
    """pitch link: tube with turnbuckle collars between two rod ends whose bolts lie along ax"""
    a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; K.tube([a + d * .02, a + d * .24, a + d * .25, a + d * .75, a + d * .76, a + d * .98], [r * .62, r * .62, r, r, r * .62, r * .62], 'chrome', part, sides=6, lod=lod, caps=False, crease=65); lath(K, [(r * .9, -.5), (r * 1.45, -.2), (r * .9, .5)], 'steel', part, a + d * .7, d, sides=6, lod=0)
    for p in (a, b): rod_end(K, p, ax, re, re * 1.1, part)


def blade(K, X, chord, lead, part, R, droop=10.0, tw=(7, -2), t=.115, m=7, axis=.25, c=None, th=None, le=False, tip=.12, mat='blade'):
    """airfoil blade along +x with stations X, leading edge toward lead (+-1) y; droops with the square of the radius. c: chord per station (share),
    th: thickness per station (share), le: the leading edge stays straight where the chord is cut. Returns the loft (2m+1, n, 3)"""
    A = L.airfoil(m, t); X = np.asarray(X, float); P = np.zeros((len(A), len(X), 3)); s = (X - X[0]) / (X[-1] - X[0]); c = np.ones(len(X)) if c is None else np.asarray(c, float); th = np.ones(len(X)) if th is None else np.asarray(th, float)
    for j, x in enumerate(X):
        cc = chord * c[j]; a = np.radians(np.interp(s[j], [0, 1], tw)); k = tip if j == len(X) - 1 else 1; y = (axis * chord - A[:, 0] * cc if le else (axis - A[:, 0]) * cc) * lead; z = A[:, 1] * chord * th[j] * k
        P[:, j] = np.stack([np.full(len(A), x), y * np.cos(a), z + y * lead * np.sin(a) - droop * (x / R) ** 2], 1)
    sg = K.sg(); n = len(X) - 1; cut = [0] + [int(np.argmin(np.abs(X - (X[0] + (X[-1] - X[0]) * f)))) for f in (.34, .67)] + [n]
    for a, b in zip(cut, cut[1:]): K.grid(P[:, a:b + 1], mat, part, out=('a', (X[0], 0, 0), (R, 0, -droop)), crease=42, sg=sg)['loft'] = P                          # three charts: a 24-ft one would set the texel size
    K.fan(P[:, 0], P[:, 0].mean(0), mat, part, (-1, 0, 0), lod=1); K.fan(P[:, -1], P[:, -1].mean(0), mat, part, (1, 0, 0), lod=1); return P


def on_blade(P, X, x, f, top):
    """point and outward normal on a blade loft at span x and chord share f (0 leading .. 1 trailing edge), upper or lower face"""
    m = (len(P) - 1) // 2; f = np.clip(np.asarray(f, float), 0, 1); u = np.arccos(1 - 2 * f) / np.pi * m; i = m - u if top else m + u; i0 = np.clip(np.floor(i).astype(int), 0, 2 * m - 1); a = i - i0; j = np.clip(np.searchsorted(X, x, side='right') - 1, 0, len(X) - 2); b = (x - X[j]) / (X[j + 1] - X[j])
    # the loft is linear between its stations and chord points: so is this
    g = lambda i_, j_: P[i_, j_]; q0 = g(i0, j) * (1 - b)[..., None] + g(i0, j + 1) * b[..., None]; q1 = g(i0 + 1, j) * (1 - b)[..., None] + g(i0 + 1, j + 1) * b[..., None]; p = q0 * (1 - a)[..., None] + q1 * a[..., None]
    n = np.cross(g(i0, j + 1) - g(i0, j), q1 - q0); n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9; n = np.where((n[..., 2:] > 0) == bool(top), n, -n); return p, n


def doubler(K, P, X, xs, f0, f1, off, part, top, mat='doubler', lod=0, m=4):
    """bonded plate that follows the blade: spans xs, chord shares f0..f1 per span station, `off` proud, its edge rolled down to the skin"""
    xs = np.asarray(xs, float); x = np.r_[xs[0], xs, xs[-1] + .2]; F0, F1 = np.r_[f0[0], f0, f0[-1]], np.r_[f1[0], f1, f1[-1]]; v = np.r_[0, np.linspace(0, 1, m), 1]; f = F0[:, None] + (F1 - F0)[:, None] * v[None]; h = np.full(f.shape, off, float); h[[0, -1]] = -.16; h[:, [0, -1]] = -.16; f[:, 0] -= .012; f[:, -1] += .012
    p, n = on_blade(P, X, np.repeat(x[:, None], f.shape[1], 1), f, top); K.grid(p + n * h[..., None], mat, part, out=(0, 0, 1 if top else -1), lod=lod, crease=30)


def tab(K, P, X, x0, x1, w, part, lead, lod=0):
    """trim tab: a thin plate riveted over the trailing edge, bent a little down"""
    x = np.linspace(x0, x1, 2); T, _ = on_blade(P, X, x, np.ones(2), True); a, na = on_blade(P, X, x, np.full(2, .91), True); b, nb = on_blade(P, X, x, np.full(2, .91), False); o = np.array([0, -lead * w, -.25]); K.grid(np.stack([a + na * .07, T + [0, 0, .14], T + o + [0, 0, .05], T + o - [0, 0, .05], T - [0, 0, .14], b + nb * .07], 1), 'doubler', part, out=('a', T[0] + o / 2, T[-1] + o / 2), lod=lod, crease=30)
    for e in (0, -1): q = np.array([a[e] + na[e] * .07, T[e] + [0, 0, .14], T[e] + o + [0, 0, .05], T[e] + o - [0, 0, .05], T[e] - [0, 0, .14], b[e] + nb[e] * .07]); K.raw(q, [(0, 1, 5), (1, 4, 5), (1, 2, 4), (2, 3, 4)], (q[:, 1:] - q[:, 1:].min(0)) / (np.ptp(q[:, 1:], 0) + 1e-6), 'doubler', part, (w + 2, 1), out=(1 if e else -1, 0, 0), lod=lod)


def hip_main():
    """Mi-8: star with offset flapping, drag and feathering hinges, hydraulic drag dampers, swash plate below. 21.3 m, chord 52 cm"""
    K = Kit(); R = 344.4; p = K.part(seed=1, blade=(52, R, 20.5), wear=[]); h = K.part(seed=2, wear=[(0, 0, 6, 14, .6)]); m0 = K.mark()
    X = np.array([50, 55, 60, 65, 71, 79, 145, 213, 284, 342.6, R]); P = blade(K, X, 20.5, -1, p, R, m=5, tw=(6, -1), axis=.40, c=[.42, .52, .69, .86, .97, 1, 1, 1, 1, .98, .86], th=[1.12, 1.10, 1.07, 1.04, 1.02, 1, 1, 1, 1, .9, .3], tip=1)
    for a, b in ((256, 279), (285, 303)): tab(K, P, X, a, b, 2.1, p, -1)
    q, n = on_blade(P, X, np.array([341.]), np.array([.35]), True); K.lathe([(1.5, -.2), (1.2, .6), (0, .95)], 'lens', h, q[0], n[0], sides=6, out=('a', q[0], q[0] + n[0]), lod=0)                     # contour light
    for top in (True, False): doubler(K, P, X, (57, 66, 80, 92), (.16, .12, .12, .22), (.80, .66, .52, .34), .16, p, top)
    # root cuff: forked plates with two bolts each side of the shank, the de-icing lead over them
    for s in (1, -1): K.box((40, -4.6, 1.0 if s > 0 else -2.9), (61, 4.6, 2.3 if s > 0 else -1.6), 'hub', h, bev=.45 if s > 0 else 0, lod=3 if s > 0 else 2, taper=lambda c_: c_ * np.stack([1 + 0 * c_[..., 0], 1 - .22 * (c_[..., 0] > 50), 1 + 0 * c_[..., 0]], -1))
    K.box((38.6, -4.3, -2.8), (45, 4.3, 2.1), 'hub', h, lod=3); K.box((44.5, -4.1, -1.7), (63.5, 3.9, 1.1), 'hub', h, skip='-x', lod=1, taper=lambda c_: c_ * np.stack([1 + 0 * c_[..., 0], 1 - .10 * (c_[..., 0] > 50), 1 - .5 * (c_[..., 0] > 50)], -1))          # solid root between the tangs, running out into the blade
    for x in (49.5, 56): bolts(K, [(x, -2.4, 2.3), (x, 2.4, 2.3)], Z, .85, 1.1, h, washer=x > 50); bolts(K, [(x, 2.4 if x > 50 else -2.4, -2.9)], (0, 0, -1), .95, 1.0, h, washer=False)
    # feathering housing with its seal ring, flange bolts and oil cup; drag hinge pin, flapping hinge pin, the fork between them
    lath(K, [(0, 21.0), (4.6, 21.6), (4.6, 24.6), (4.1, 25.1), (3.9, 35.6), (4.8, 36.2), (4.8, 37.6), (3.0, 38.6)], 'hub', h, (0, 0, -.6), (1, 0, 0), sides=12, lod=3)
    K.lathe([(.8, .2), (1.0, .4), (1.0, 2.4), (0, 2.7)], 'cup', h, (31, 0, 3.1), Z, sides=8, out=('a', (31, 0, 0), (31, 0, 1.)), lod=0); K.box((9, -2.2, -2.6), (24, 2.2, 1.4), 'hub', h, skip='-x+x', minlod=2)          # (far off: one core from the star to the housing)
    K.tube([(17.5, 0, -5.9), (17.5, 0, 4.2)], 2.5, 'steel', h, sides=8, lod=1); lath(K, [(3.0, .1), (1.6, .9), (1.4, 1.9), (0, 2.0)], 'steel', h, (17.5, 0, 4.0), Z, sides=6, lod=0); K.tube([(12.4, -5.1, -.6), (12.4, 5.1, -.6)], 2.4, 'steel', h, sides=10, lod=1); [lath(K, [(1.7, 0), (1.7, .9), (0, 1.0)], 'steel', h, (12.4, s * 5.0, -.6), (0, s, 0), sides=6, lod=0) for s in (-1, 1)]
    for s in (1, -1): K.box((11, -3.7, 1.0 if s > 0 else -4.2), (21.4, 3.7, 3.0 if s > 0 else -2.2), 'hub', h, bev=.4 if s > 0 else 0, lod=3 if s > 0 else 1)
    K.box((10.6, -3.6, -2.7), (15, 3.6, 1.5), 'hub', h, lod=2)
    # drag damper: cylinder with ribs and hose, chromed rod to the feathering housing
    a, b = np.array([8.8, 9.4, 1.4]), np.array([33.6, 7.4, .4]); d = b - a; u = d / np.linalg.norm(d); lath(K, [(0, 0), (2.1, .4), (1.85, 12.8), (2.25, 13.2), (2.25, 14.6), (.8, 15.2)], 'hub', h, a + u * .6, u, sides=9, lod=1, crease=55); K.tube([a + d * .6, b - u * .7], .8, 'chrome', h, sides=9, lod=1, caps=False); rod_end(K, b, Z, 1.5, 1.8, h)
    for z in (-1.5, 1.5): K.strap([(33.6, 3.6, .1 + z), (33.6, 9.0, .1 + z)], 2.8, .7, 'hub', h, lod=0)
    K.box((5.6, 6.6, -1.1), (10.4, 10.8, -.4), 'hub', h, lod=0); K.box((5.6, 6.6, 3.2), (10.4, 10.8, 3.9), 'hub', h, lod=0); K.tube([a + u * 3 + [0, 0, 1.8], a + u * 3 + [0, 0, 3.4], (9, 6, 6.4), (6, 3.4, 6.4)], .32, 'black', h, sides=4, caps=False, lod=0)
    # pitch horn and link down to the swash plate's rim
    from scipy.interpolate import CubicSpline
    q = CubicSpline([0, .38, .72, 1], [(30.6, -3.2, -.8), (30.4, -8.0, -1.3), (28.0, -11.4, -1.8), (23.4, -12.7, -2.0)], axis=0)(np.linspace(0, 1, 6)); K.strap(q, np.linspace(3.5, 2.3, 6), 1.6, 'hub', h, up=Z, lod=1); hc, av = np.array([24.3, -12.5, -3.3]), np.array([.55, -.835, 0]); R_ = np.stack([np.cross(av, Z), av, Z], 1)
    for e in (-1, 1): K.prism([(-1.25, 1.7), (-1.2, -.6), (0, -1.3), (1.2, -.6), (1.25, 1.7)], e * .75, e * 1.25, 'hub', h, R=R_, t=hc, lod=0)          # clevis under the horn's tip, its pin through the rod end
    K.tube([hc - av * 1.75, hc + av * 1.75], .5, 'steel', h, sides=5, lod=0); link(K, hc, (10.6, -8.4, -9.4), .72, h, ax=(.55, -.83, 0)); K.box((-1.3, -1.0, -1.1), (1.3, 1.0, 1.1), 'steel', h, R=geo.rot('z', -38), t=(9.9, -7.7, -10.2), lod=0)
    w_, nw = on_blade(P, X, np.array([68.]), np.array([.22]), True); w_, nw = w_[0], nw[0]; q = CubicSpline([0, .14, .32, .5, .68, .85, 1], [(6, -2.5, 5.2), (13.5, -4.0, 5.8), (24, -4.7, 4.6), (36, -4.6, 3.9), (47, -3.6, 2.75), (58.5, -3.3, 2.75), w_ + nw * .1], axis=0)(np.linspace(0, 1, 10)); K.tube(q, .3, 'black', h, sides=5, caps=False, lod=0); K.lathe([(.8, -.1), (.62, .4), (0, .62)], 'black', h, w_, nw, sides=6, out=('a', w_, w_ + nw), lod=0)          # de-icing lead into its boot on the skin
    [K.box((x - .4, y - .7, z), (x + .4, y + .7, z + .5), 'steel', h, skip='-z-x', lod=0) for x, y, z in ((42.5, -4.0, 2.6), (57, -3.3, 2.6))]
    K.inst(m0, [(geo.rot('z', 72 * k), (0, 0, 0)) for k in range(5)])
    # star body with its bolted cap, collector pot, mast, swash plate (turning and still ring), drive fork
    ax = (0, 0, 0); lath(K, [(4.6, -5.6), (8.4, -5.6), (11, -3.8), (11, 2.2), (10.1, 3.4), (7.0, 4.75), (6.6, 5.4), (5.6, 5.5)], 'hub', h, ax, sides=24, lod=3); lath(K, [(5.8, 5.4), (5.7, 6.4), (3.6, 6.8), (3.3, 7.6), (0, 8.0)], 'steel', h, ax, sides=18, lod=2)
    bolts(K, [(7.9 * np.cos(t), 7.9 * np.sin(t), 4.5) for t in np.radians(36 * np.arange(10) + 18)], Z, .7, 1.0, h, washer=False); bolts(K, [(5.0 * np.cos(t), 5.0 * np.sin(t), 6.45) for t in np.radians(60 * np.arange(6))], Z, .5, .6, h, washer=False)
    lath(K, [(5.0, -12.6), (5.0, -5.4)], 'chrome', h, ax, sides=18, lod=2); lath(K, [(4.9, -12.7), (11.8, -12.5), (12.6, -11.2), (12.6, -9.5), (12.0, -9.0), (7.2, -8.5), (6.4, -7.3), (5.0, -7.3)], 'steel', h, ax, sides=24, lod=2)
    for t in (20, 200): m0 = K.mark(); K.strap([(5.4, 0, -6.0), (9.0, 0, -6.6), (10.4, 0, -8.8)], 2.0, .8, 'hub', h, up=(-.4, 0, 1), lod=0); bolts(K, [(9.6, 0, -8.9)], Z, .5, .8, h); K.xform(m0, geo.rot('z', t))
    return K


def huey_main():
    """UH-1: teetering yoke on a trunnion, forked grips with one blade bolt, drag braces, stabiliser bar in its frame, scissors below. 14.6 m, chord 53 cm"""
    K = Kit(); R = 292.0; p = K.part(seed=5, blade=(30, R, 21.0)); h = K.part(seed=6, wear=[(0, 0, 4, 16, .6)]); m0 = K.mark()
    X = np.array([29, 36, 45, 54, 63, 90, 130, 178, 225, 262, 284, 290.6, R]); P = blade(K, X, 21.0, 1, p, R, tw=(6, -2), c=[.44, .52, .68, .86, 1, 1, 1, 1, 1, 1, 1, 1, .94], th=[1.12, 1.10, 1.06, 1.02, 1, 1, 1, 1, 1, 1, 1, .9, .35], le=True, tip=1)
    for top in (True, False):                                      # three doublers bonded one on the other, each shorter
        for k, (xe, w) in enumerate(((86, .0), (70, .05), (56, .10))): xs = np.array([36.6, 45, 54, 63, xe]) if xe > 63 else np.array([36.6, 45, 54, xe]); g = np.linspace(0, 1, len(xs)); doubler(K, P, X, xs, .06 + w + .22 * g ** 2.2, (.80 - 1.1 * w) * (1 - g) + (.52 - w * .5) * g, .15 + .16 * k, p, top, m=7)
    tab(K, P, X, 232, 254, 2.0, p, 1)
    # grip: barrel from the yoke, two tangs round the blade root, the retention bolt, brace fitting
    lath(K, [(3.0, 6.6), (5.0, 7.4), (5.0, 9.2), (4.6, 9.6), (4.6, 14.6), (5.1, 15), (5.1, 16.6), (4.2, 17.4), (0, 17.6)], 'hub', h, (0, 0, 0), (1, 0, 0), sides=20, lod=3)
    for s in (1, -1): K.box((15.6, -5.6, 1.7 if s > 0 else -3.1), (37.4, 5.6, 3.1 if s > 0 else -1.7), 'hub', h, bev=.5, lod=3 if s > 0 else 1, taper=lambda c_: c_ * np.stack([1 + 0 * c_[..., 0], 1 - .26 * (c_[..., 0] > 30), 1 + 0 * c_[..., 0]], -1))
    K.box((15.4, -5.2, -2.4), (23.6, 5.2, 2.4), 'hub', h, bev=.8, lod=2); K.box((16, -4.4, -2.0), (31, 4.4, 1.8), 'hub', h, skip='-x+x', minlod=2); K.tube([(32, .6, -4.3), (32, .6, 4.3)], 1.9, 'steel', h, sides=14, lod=1); bolts(K, [(32, .6, 4.3)], Z, 1.35, 1.3, h); bolts(K, [(32, .6, -4.3)], (0, 0, -1), 1.35, 1.2, h); bolts(K, [(x, y, 3.1) for x in (20, 25.4) for y in (-3.4, 3.4)], Z, .55, .7, h)
    q, n = on_blade(P, X, np.array([61.]), np.array([.88]), True); e = q[0]; K.box((22, -7.6, -1.3), (27, -4.6, 1.3), 'hub', h, bev=.4, lod=0); a, b = np.array([25.4, -8.0, 0.]), np.array([59.5, e[1] - 1.4, e[2] - .1]); d = b - a; K.tube([a + d * .01, a + d * .2, a + d * .21, a + d * .82, a + d * .83, a + d * .99], [.62, .62, .95, .95, .62, .62], 'steel', h, sides=9, lod=1, caps=False); rod_end(K, a, Z, 1.25, 1.5, h); rod_end(K, b, Z, 1.1, 1.2, h)
    for s in (1, -1): K.box((56.8, e[1] - 2.6, e[2] + (.55 if s > 0 else -1.15)), (62.4, e[1] + 1.8, e[2] + (1.15 if s > 0 else -.55)), 'steel', h, bev=.15, lod=0)
    # pitch horn, link to the mixing lever's end below
    K.strap([(19.4, 4.6, -.6), (19, 8.4, -.4), (17, 11.6, -.2), (13.4, 13.6, 0)], [4.4, 3.4, 2.6, 2.4], 1.5, 'hub', h, up=Z, lod=1); link(K, (13.4, 13.4, -.9), (6.2, 6.6, -9.8), .62, h, ax=(-.7, .7, 0), re=.95)
    K.box((3.4, 3.6, -11.2), (7.4, 7.6, -9.9), 'hub', h, bev=.3, lod=0, R=None)
    # stabiliser bar: tapered tube out of a sleeve, sliding tip weight with its lock nuts
    K.tube([(0, 0, 7.2), (0, 60, 7.2), (0, 104.6, 7.2)], [1.2, 1.0, .85], 'steel', h, sides=10, lod=3, caps=False); lath(K, [(0, 103.6), (1.4, 103.8), (2.8, 106.2), (3.2, 109), (3.2, 112), (2.7, 115), (1.5, 117.4), (0, 118)], 'weight', h, (0, 0, 7.2), (0, 1, 0), sides=16, lod=3); lath(K, [(1.6, 0), (1.9, .2), (1.9, 1.6), (1.6, 1.8)], 'steel', h, (0, 101.2, 7.2), (0, 1, 0), sides=6, lod=0)
    lath(K, [(1.4, 6.6), (2.3, 6.8), (2.4, 7.6), (2.4, 14.6), (1.9, 15.4), (1.9, 19), (1.2, 19.4)], 'hub', h, (0, 0, 7.2), (0, 1, 0), sides=14, lod=1); K.tube([(-5.0, 9.6, 7.2), (5.0, 9.6, 7.2)], 1.05, 'steel', h, sides=10, lod=0)
    for s in (-1, 1): K.box((s * 3.4, -.5, 5.3), (s * 4.4, 12.8, 9.0), 'hub', h, bev=.35, lod=1, taper=lambda c_: np.stack([c_[..., 0], c_[..., 1], 7.2 + (c_[..., 2] - 7.2) * (1 - .35 * (c_[..., 1] > 8))], -1)); bolts(K, [(s * 5.0, 9.6, 7.2)], (s, 0, 0), .7, .7, h)
    K.strap([(5.6, 7.4, 7.0), (6.4, 12.4, 5.4), (7.4, 15, 3.6)], 1.6, .8, 'hub', h, up=(1, 0, 0), lod=0); K.tube([(5.0, 7.4, 7.0), (6.4, 7.4, 7.0)], .8, 'steel', h, sides=7, lod=0); link(K, (7.8, 14.9, 3.4), (13.0, 14.6, .3), .42, h, ax=(0, 1, 0), re=.7, lod=0)
    K.inst(m0, [(None, (0, 0, 0)), (geo.rot('z', 180), (0, 0, 0))])
    # yoke and trunnion on the mast, mast nut, frame block, swash sleeve with the scissors
    ax = (0, 0, 0); K.box((-8.4, -5.2, -2.7), (8.4, 5.2, 2.7), 'hub', h, bev=1.3, lod=3); K.tube([(0, -8.2, 0), (0, 8.2, 0)], 2.7, 'steel', h, sides=16, lod=1); [lath(K, [(4.0, 5.0), (4.0, 7.2), (3.2, 7.8), (2.0, 7.9)], 'hub', h, ax, (0, s, 0), sides=16, lod=1) for s in (-1, 1)]; [bolts(K, [(3.1 * np.cos(a), s * 7.7, 3.1 * np.sin(a)) for a in np.arange(4) * np.pi / 2 + .78], (0, s, 0), .4, .5, h) for s in (-1, 1)]
    lath(K, [(0, -12.35), (3.3, -12.35), (3.3, 5)], 'chrome', h, ax, sides=18, lod=2); K.box((-3.4, -4.6, 4.6), (3.4, 4.6, 8.6), 'hub', h, bev=.7, lod=1); K.box((-3.4, -4.6, 2.0), (3.4, 4.6, 8.6), 'hub', h, skip='-z', minlod=2); lath(K, [(4.4, 2.4), (4.6, 3.0), (4.6, 4.7), (4.2, 5.0)], 'steel', h, ax, sides=16, lod=1); lath(K, [(2.9, 8.5), (2.9, 9.7), (2.3, 10), (1.5, 10.1), (1.5, 11), (1.1, 11.3), (0, 11.3)], 'steel', h, ax, sides=6, lod=1)
    lath(K, [(3.4, -12.4), (6.6, -12.3), (7.0, -11.8), (7.0, -10.4), (5.0, -9.8), (4.6, -8.2), (3.4, -8.0)], 'steel', h, ax, sides=22, lod=1)
    lath(K, [(3.3, -5.5), (4.5, -5.3), (4.8, -4.9), (4.8, -3.7), (4.4, -3.3), (3.3, -3.2)], 'hub', h, ax, sides=16, lod=0)          # drive collar the scissors hang from; the mast closed below
    for s in (-1, 1): K.strap([(s * 4.2, 0, -4.4), (s * 7.0, 0, -6.4), (s * 6.2, 0, -10.2)], 1.8, .7, 'hub', h, up=(s, 0, .3), lod=0); K.tube([(s * 7.0, -1.3, -6.2), (s * 7.0, 1.3, -6.2)], .6, 'steel', h, sides=7, lod=0)
    return K


def tail_hip():
    """Mi-8 tail rotor. The real one has THREE blades; the prop's box (and the hull made from it) is that of a two-bladed one, so two it stays"""
    K = Kit(); R, chord = 76.0, 10.6; p = K.part(seed=11, blade=(14, R, chord), tail=1); h = K.part(seed=12); m0 = K.mark()
    X = np.array([15, 18, 21, 25, 40, 56, 69, 74.6, R]); P = blade(K, X, chord, 1, p, R, droop=0, tw=(9, 3), t=.12, axis=.5, m=6, c=[.46, .62, .85, 1, 1, 1, 1, 1, .9], th=[1.25, 1.2, 1.1, 1, 1, 1, 1, .9, .3], tip=1)
    for top in (True, False): doubler(K, P, X, (19, 22, 27, 31), (.2, .14, .16, .3), (.8, .72, .55, .4), .1, p, top)
    lath(K, [(1.6, 3.6), (2.5, 4.1), (2.5, 6.6), (2.2, 6.9), (2.2, 8.4), (2.55, 8.7), (2.55, 11.3), (2.2, 11.6)], 'hub', h, (0, 0, 0), (1, 0, 0), sides=22, lod=3); K.box((11.4, -2.75, -1.5), (12.7, 2.75, 1.5), 'hub', h, lod=3)
    for s in (1, -1): K.box((12.6, -2.5, .55 if s > 0 else -1.35), (19.4, 2.5, 1.35 if s > 0 else -.55), 'hub', h, bev=.25, lod=3 if s > 0 else 1, taper=lambda c_: c_ * np.stack([1 + 0 * c_[..., 0], 1 - .25 * (c_[..., 0] > 15), 1 + 0 * c_[..., 0]], -1))
    bolts(K, [(x, y, 1.35) for x, y in ((14.4, -1.2), (14.4, 1.2), (17.6, 0))], Z, .42, .6, h); bolts(K, [(x, y, -1.35) for x, y in ((14.4, -1.2), (14.4, 1.2), (17.6, 0))], (0, 0, -1), .5, .5, h, washer=False)
    K.strap([(7.6, 2.0, .2), (7.6, 4.0, .4), (6.4, 5.0, .8)], [2.2, 1.7, 1.4], .8, 'steel', h, up=Z, lod=1); link(K, (6.3, 4.8, 1.7), (3.9, 2.7, 3.2), .32, h, ax=(-.66, .75, 0), re=.55); K.strap([(0, .2, 3.0), (2.4, 1.8, 3.0), (4.2, 2.9, 2.9)], [2.2, 1.5, 1.1], .5, 'hub', h, up=Z, lod=1)
    K.tube([(3.4, -1.7, 1.7), (4.6, -2.3, 2.35), (7, -2.6, 2.3), (10.5, -2.2, 2.2), (13.4, -2.0, 1.75), (17, -1.8, 1.6), (20.5, -1.5, .75)], .2, 'black', h, sides=5, caps=False, lod=0); lath(K, [(.42, -.2), (.42, .5), (0, .6)], 'steel', h, (3.6, -1.8, 1.85), (.8, -.35, .45), 6, lod=0); K.inst(m0, [(None, (0, 0, 0)), (geo.rot('z', 180), (0, 0, 0))])
    ax = (0, 0, 0); lath(K, [(0, -4), (2.6, -4), (3.0, -3.7), (3.2, -2.6), (4.4, -2.3), (4.9, -1.9), (4.9, 1.7), (4.4, 2.2), (3.0, 2.5), (2.6, 2.7), (0, 2.8)], 'hub', h, ax, sides=26, lod=3); lath(K, [(1.5, 2.7), (1.5, 3.6), (1.1, 3.8), (.5, 3.9), (0, 4)], 'steel', h, ax, sides=12, lod=1); bolts(K, [(3.9 * np.cos(a), 3.9 * np.sin(a), 2.25) for a in np.arange(8) * np.pi / 4 + .39], Z, .34, .5, h)
    K.xform(0, geo.rot('x', 90)); return K


def tail_huey():
    """UH-1 tail rotor: slim teetering yoke on a trunnion, two grips, a cross head on the pitch rod outboard with a link to each horn"""
    K = Kit(); R, chord = 70.0, 8.4; p = K.part(seed=13, blade=(14, R, chord), tail=1); h = K.part(seed=14); m0 = K.mark()
    X = np.array([12.5, 15, 18, 22, 36, 52, 64, 68.8, R]); P = blade(K, X, chord, 1, p, R, droop=0, tw=(9, 3), t=.12, axis=.5, m=6, c=[.62, .76, .92, 1, 1, 1, 1, 1, .9], th=[1.1, 1.1, 1.05, 1, 1, 1, 1, .9, .3], tip=1)
    for top in (True, False): [doubler(K, P, X, (14.8, 17, 21, xe), (.16 + w, .14 + w, .16 + w, .36), (.84 - w, .80 - w, .62 - w, .46), o, p, top, m=6) for xe, w, o in ((30, 0, .09), (25, .06, .18))]
    for s in (1, -1): K.box((9.9, -2.2, .55 if s > 0 else -1.2), (17.6, 2.2, 1.2 if s > 0 else -.55), 'hub', h, bev=.22, lod=3 if s > 0 else 1, taper=lambda c_: c_ * np.stack([1 + 0 * c_[..., 0], 1 - .3 * (c_[..., 0] > 13), 1 + 0 * c_[..., 0]], -1))
    lath(K, [(1.1, 5.0), (1.7, 5.1), (1.85, 5.6), (1.85, 7.6), (1.6, 8.0), (1.6, 9.2)], 'hub', h, (0, 0, 0), (1, 0, 0), sides=20, lod=3); K.box((9.0, -2.35, -1.35), (10.1, 2.35, 1.35), 'hub', h, bev=.18, lod=3); bolts(K, [(15.6, 0, 1.2), (11.2, 1.2, 1.2), (11.2, -1.2, 1.2)], Z, .4, .55, h); bolts(K, [(15.6, 0, -1.2), (11.2, 1.2, -1.2), (11.2, -1.2, -1.2)], (0, 0, -1), .48, .5, h, washer=False)
    K.strap([(8.0, 1.4, .1), (8.0, 3.2, .3), (6.8, 4.1, .7)], [2.0, 1.4, 1.1], .7, 'steel', h, up=Z, lod=1); link(K, (6.8, 4.0, 1.5), (2.7, 1.5, 3.3), .26, h, ax=(-.5, .85, 0), re=.48); K.inst(m0, [(None, (0, 0, 0)), (geo.rot('z', 180), (0, 0, 0))])
    ax = (0, 0, 0); K.box((-6.6, -2.4, -.8), (6.6, 2.4, .8), 'hub', h, bev=.35, lod=3, taper=lambda c_: c_ * np.stack([1 + 0 * c_[..., 0], 1 - .22 * (np.abs(c_[..., 0]) > 5), 1 + 0 * c_[..., 0]], -1)); K.tube([(0, -3.3, 0), (0, 3.3, 0)], 1.35, 'steel', h, sides=12, lod=1); [bolts(K, [(0, s * 3.3, 0)], (0, s, 0), .7, .5, h) for s in (-1, 1)]
    lath(K, [(0, -4), (1.5, -4), (1.7, -3.6), (1.7, -1.6), (2.9, -1.3), (3.1, -.9), (3.1, .9), (2.8, 1.2), (1.6, 1.4), (1.5, 2.2), (0, 2.3)], 'steel', h, ax, sides=24, lod=3); K.tube([(0, 0, 2.2), (0, 0, 3.1)], .6, 'chrome', h, sides=10, lod=0)
    K.box((-3.3, -.75, 2.9), (3.3, .75, 3.6), 'hub', h, bev=.2, lod=1, R=geo.rot('z', 29)); lath(K, [(1.4, 2.7), (1.5, 3.0), (1.5, 3.65), (.7, 3.75), (.65, 3.98), (0, 4.0)], 'steel', h, ax, sides=12, lod=1); K.xform(0, geo.rot('x', 90)); return K


# ---------------------------------------------------------------- materials
def _blade(col, tip, strip, pockets, nb=1):
    """painted blade: metal (or rubber) strip on the leading edge, sand-blasted streaks behind it that thicken towards the tip, pocket joints,
    tip band and tracking stripes square to the blade, dust and oil combed back over the whole chord; the lower face, the one mostly seen, is paler and dirtier"""
    def sh(c):
        b = c.parts[int(c.part[0])]; r0, R, ch = b['blade']; P = c.P; tail_ = bool(b.get('tail')); py = P[:, 2] if tail_ else P[:, 1]; a = np.round(np.arctan2(py, P[:, 0]) / (2 * np.pi) * nb) * 2 * np.pi / nb; r = P[:, 0] * np.cos(a) + py * np.sin(a); u, v, w, h = M.uv(c); e = np.abs(u / w - .5) * 2; r = np.where(e > 1.01, 0, r)          # r: along the span; e: 0 at the leading edge, 1 at the trailing edge
        k = smoothstep(r0 + 6, r0 + 24, r); c.ao = c.ao * (1 - k) + .94 * k          # the thin drooping blade steps through the voxels of the ambient occlusion: past the root it is open sky
        low = smoothstep(.1, -.3, c.N[:, 1] if tail_ else c.N[:, 2]) * (0 if tail_ else 1); face = np.sign(u / w - .5)
        Q = np.stack([r, e * ch + 60 * face, 0 * r], 1); st = M.nz(Q, (1.2, .05, 1), 2, 7); st2 = M.nz(Q, (.42, .018, 1), 2, 17); n = M.nz(Q, (.06, .05, 1), 3, 9); f = M.nz(Q, 1.6, 2, 8)                                   # st: streaks along the airflow, longer than the chord
        fr = smoothstep(r0 + 12, r0 + 45, r) if not tail_ else 1.; st, st2 = st * fr, st2 * fr                                                                             # calm where the chord narrows to the root
        o = M.paint(c, col, wear=.5, streak=.0, fields=False, rough=.55); C = o['color'] * (1 + .10 * n + .05 * st + .42 * low)[:, None]; m = o['metal'].copy(); hgt = o['height'].copy(); rg = o['rough'] + .06 * st
        out = smoothstep(.45 * R, R, r)
        if pockets: g = smoothstep(.20, .07, np.abs((r - r0 - 14) % 13.2 - 6.6)) * (e > .34) * (r > r0 + 20) * (r < R * .985); hgt = hgt - .09 * g; C = mix(C, C * .55, g * .8)
        sp = smoothstep(.12, .04, np.abs(e - .34) * w / 2); hgt = hgt - .05 * sp; C = mix(C, C * .70, sp * .6); rv = np.clip(1 - (((r / 3.0) % 1 - .5) * 3.0) ** 2 / .06 - ((e - .37) * w / 2) ** 2 / .06, 0, 1) * (r > r0 + 22); hgt = hgt + .05 * np.sqrt(rv)          # spar joint with its row of screws
        k = smoothstep(strip + .012, strip - .012, e); C = mix(C, mix(_c(.13, .13, .128) * (1 + .15 * f[:, None]), _c(.56, .555, .54) * (1 + .10 * st[:, None]), np.clip(out * 1.1 + .35 * st2 - .1, 0, 1)), k); m = m * (1 - k) + k * np.clip(out, .15, 1) * .75; rg = rg * (1 - k) + k * (.34 + .12 * st); hgt = hgt + .035 * k
        du = smoothstep(-.25, .45, st2 + .5 * n - .1 + .25 * out) * smoothstep(.75, .15, e) * (.30 + .30 * low) * (1 - k); C = mix(C, _c(.42, .40, .35), du * (.55 if not tail_ else .45)); rg = rg + .10 * du                                                       # dust, thickest behind the strip
        er = smoothstep(.05, .55, st2 + .45 * st + .9 * out - .50 - 3.0 * np.clip(e - strip, 0, 1)) * (1 - k) * smoothstep(.40, .10, e); C = mix(C, _c(.47, .465, .44) if col[0] < .25 else _c(.60, .595, .57), er * (.45 + .15 * low)); rg = rg + .12 * er                               # erosion: soft, only the first tenth of the chord, denser outboard
        band = smoothstep(R * (1 - tip[0]) - .1, R * (1 - tip[0]) + .1, r) * (r < R * .9985); C = mix(C, np.asarray(tip[1]) * (1 + .08 * n[:, None]) * (1 - .25 * np.clip(st2 + .1, 0, 1))[:, None], band * (1 - .85 * k)); sc = smoothstep(.36, .54, f * .6 + .5 * st + .25 * out - .10 * e) * out; C = mix(C, _c(.55, .545, .52), sc * .5 * (1 - k) * smoothstep(.5, .15, e))
        for d in (.36, .372) if not tail_ else (): C = mix(C, _c(.70, .68, .60) * (1 + .1 * n[:, None]), smoothstep(1.2, 1.0, np.abs(r - R * d)) * (.8 - .3 * np.clip(st2, 0, 1)))
        so = np.clip(smoothstep(-.05, .65, st2 + .45 * n + .3 * (e - .5)), 0, 1) * smoothstep(.95 * R, .25 * R, r) * .30; C = mix(C, C * _c(.62, .57, .50), so)                                                                                    # oil and dust combed back
        return dict(color=np.clip(C, 0, 1), rough=np.clip(rg, .15, 1), metal=np.clip(m, 0, 1), height=hgt, ao=c.ao)
    return sh
def _hub(col):
    def sh(c):
        """painted forging: grease round the joints, bright rubbed edges, grey-green primer in the chips"""
        P = c.P; o = M.paint(c, col, fields=False, rough=.46, wear=.8, streak=0, fade=.2); n = M.nz(P, .35, 4, 31); f = M.nz(P, 1.6, 3, 32); gr = np.clip(smoothstep(.25, .8, (1 - c.ao) * 1.25 + .45 * n) + .5 * smoothstep(.25, .5, n), 0, 1); o['color'] = mix(o['color'], o['color'] * _c(.36, .30, .23), gr * .75); o['rough'] = np.clip(o['rough'] * (1 - .5 * gr) + .13 * gr + .05 * f, .15, 1)
        e = M.edge_wear(c, .28) * smoothstep(-.15, .25, f); o['color'] = mix(o['color'], _c(.60, .60, .57), e * .65); o['metal'] = np.maximum(o['metal'], e * .6); return o
    return sh


def shaders(hip, nb=1):
    C = _c; fl = lambda col, r: (lambda c: dict(color=np.clip(np.broadcast_to(col, (c.n, 3)) * (1 + .15 * M.nz(c.P, .8, 3, 9)[:, None]), 0, 1), rough=np.full(c.n, r), metal=np.zeros(c.n), height=np.zeros(c.n)))
    def weight(c):
        """faded yellow over cast iron: chipped bare at both ends, greasy"""
        o = M.paint(c, C(.46, .36, .11), fields=False, wear=1.0, rough=.66, streak=.6); n = M.nz(c.P, .7, 3, 41); y = np.abs(np.abs(c.P[:, 1]) - 110.8); b = smoothstep(.0, .5, n + .16 * (y - 3.6)); o['color'] = mix(o['color'], C(.20, .19, .175) * (1 + .3 * n[:, None]), b * .9); g = smoothstep(.0, .5, M.nz(c.P, .22, 3, 42)); o['color'] = mix(o['color'], o['color'] * C(.55, .48, .38), g * .7); o['metal'] = np.maximum(o['metal'], .5 * b); return o
    def cup(c):
        """sight glass of an oil cup: steel caps above and below, dark oil to its line"""
        u, v, w, h = M.uv(c); z = c.P[:, 2] - 3.1; s = np.maximum(smoothstep(.75, .65, z), smoothstep(1.95, 2.05, z)); o = M.steel(c, C(.36, .365, .36), .4, .5, .4); q = mix(C(.16, .095, .03), C(.42, .37, .27), smoothstep(1.55, 1.62, z)); o['color'] = mix(q, o['color'], s); o['rough'] = o['rough'] * s + .12 * (1 - s); o['metal'] = o['metal'] * s; return o
    return {'blade': _blade(C(.29, .31, .30) if hip else C(.165, .170, .155), (.045, C(.62, .50, .15)), .13 if hip else .16, hip, nb), 'doubler': lambda c: M.paint(c, C(.255, .27, .26) if hip else C(.165, .17, .155), fields=False, wear=.6, rough=.5, streak=.3), 'hub': _hub(C(.30, .32, .30) if hip else C(.25, .275, .20)), 'steel': M.steel, 'chrome': lambda c: M.steel(c, C(.66, .66, .65), .18, 0, .5),
            'black': lambda c: M.steel(c, C(.07, .07, .068), .62, .35, .1) | dict(metal=np.zeros(c.n)), 'weight': weight, 'lens': fl(C(.62, .60, .50), .15), 'cup': cup}


def spec(kind, r):
    hip = 'hip' in kind; K = {'rotor_hip': hip_main, 'rotor_huey': huey_main, 'tailrotor_hip': tail_hip, 'tailrotor_huey': tail_huey}[kind]()
    tg = {'rotor_hip': (3900, 1600, 620), 'rotor_huey': (3000, 1200, 420)}.get(kind, (1150, 480, 230)); lods = K.lods(tg)
    return dict(lods=lods, lod_thresholds=[0.0, 3.0, 8.0, 19.0], size=1024, ground=None, res=.8 if kind.startswith('t') else 1.6, surface='metal', metal=True, shaders=shaders(hip, 5 if kind == 'rotor_hip' else 2), stock={}, hulls=None, normal_strength=.9)
