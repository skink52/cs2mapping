"""The C-123 crash site: fuselage section (walk-through) and outer wing, rebuilt on the old props' own section, crumple field, floor
height, openings and resting pose, so that their fitted hulls (data/veh_hulls.json) stay true. Fire came from the front; the rear has
lain open for a few wet seasons: silt, moss, creepers.

Layout of the hold: ring frames every 23.33 u, stringers between them, five round windows a side in the middle of every third bay.
Skin coordinates: x along the hull, s = girth in units from the keel (0) over the chine (about 60) and the wall (92..170) to the crown
(261). skin(x, s, side, off) gives points; everything that sits on or hangs from the hull is placed with it, so nothing floats."""
import numpy as np
from scipy.interpolate import PchipInterpolator
import geo
import p_veh_lib as L
import p_veh_mat as M
from p_veh_lib import Kit, pane, lerp, sstep, airfoil
from shaders import _c, mix, ao_tint
from noise import fbm, smoothstep

HW, ZLO, ZHI, ZF, SEED = 76.0, -14.0, 134.0, 12.0, 131
PITCH, FR = 23.33, -338.3 + 23.33 * np.arange(30)                 # ring frames
WINX = -326.63 + PITCH * np.arange(10, 23, 3)                     # windows: middle of every third bay, 18 u openings
DOOR = (-232.0, -158.0)                                           # troop door, +y side; its twin on the -y side is closed
SB = 58.0                                                         # girth where the belly pan ends (SC: the crown, below)
STR = np.array([75.5, 104, 131, 168, 189, 202, 219, 240])          # stringers
IN, FD = -3.6, 6.9                                                # depth of the hold's lining below the outer skin, and of the frames' inner flanges: the wall is as thick as
ID = -.7 - IN                                                     # the fitted hulls (6..9 u), so nobody bumps into air; ID: how far things on the lining moved in with it
# how far the hulls reach at each girth: the torn edges follow it. s -> x at the front, x at the rear
REACH = {1: ([58, 68, 86, 110, 140, 158, 170, 182, 194, 206, 214, 226, 231, 236, 242, 248, 252, 254, 262], [337, 343, 344, 343, 342, 341, 342, 347, 347, 345, 343, 341, 305, 301, 298, 294, 280, 274, 273], [-349, -345, -348, -348, -346, -340, -343, -349, -347, -345, -344, -342, -342, -341, -340, -339, -338, -338, -337]),
         -1: ([58, 68, 86, 110, 134, 140, 146, 152, 158, 166, 171, 176, 182, 194, 200, 212, 218, 224, 230, 236, 248, 254, 262], [340, 348, 349, 348, 347, 334, 319, 321, 331, 329, 319, 306, 318, 305, 310, 314, 315, 311, 294, 285, 276, 275, 273], [-347, -348, -343, -346, -349, -348, -347, -346, -344, -346, -346, -347, -349, -348, -347, -345, -344, -343, -343, -342, -339, -337, -337])}


# ---------------------------------------------------------------- the hull's surface
def up(x): return 22.0 * np.maximum(0.0, (-150 - x) / 200.0) ** 1.5


def sec(x, t):
    """half section: t 0 (keel) .. 1 (crown) -> y, z; the old rrect_section(…, 3.2, flat_bottom 0.45) as a function"""
    a = np.pi * (t - .5); c, s = np.cos(a), np.sin(a); e = 2 / 3.2; y = np.abs(c) ** e * HW; z = np.sign(s) * np.abs(s) ** e; z = np.where(s < 0, -1 + .55 * (z + 1), z); lo = ZLO + up(x); return y, (lo + ZHI) / 2 + z * (ZHI - lo) / 2


def crumple(V):
    """the old skin's crumple (same seeds)"""
    V = np.asarray(V, float).copy(); c = fbm(V[:, 0] * .012, V[:, 1] * .02, V[:, 2] * .02, 3, seed=SEED + 2); k = sstep(1.5, 12, np.abs(V[:, 1])); V[:, 1] += c * 3.0 * np.sign(V[:, 1]) * k; V[:, 2] += c * 3.5 * sstep(56, 64, V[:, 2]); return V


_t = np.linspace(0, 1, 4001); _y, _z = sec(np.zeros(4001), _t); _s = np.r_[0, np.cumsum(np.hypot(np.diff(_y), np.diff(_z)))]; SC = float(_s[-1])
def girth(x, s): lo = ZLO + up(x); return np.interp(s, _s, _y), (lo + ZHI) / 2 + (np.interp(s, _s, _z) * 2 - ZLO - ZHI) / (ZHI - ZLO) * (ZHI - lo) / 2        # y, z at girth s (the section is straight between z 26 and 60, where t jumps)
def sz(z): return float(np.interp(z, _z, _s))                     # girth of a height on the side wall
def sy(y): return float(np.interp(-y, -_y[2000:], _s[2000:]))     # girth of a distance from the centre line, on the roof


def atz(x, z): g = np.linspace(40, 200, 400); return np.array([np.interp(b, girth(np.full(400, float(a)), g)[1], g) for a, b in np.broadcast(np.ravel(x), z)])      # girth where the skin crosses height z at x


def sag(x, s): return 2.6 * sstep(212, 250, x) * np.abs(np.sin(np.pi * (x - FR[0]) / PITCH)) ** .8 * sstep(170, 196, s)      # heat let the roof sink between the frames


def sagw(x, s): b = np.floor((x - FR[0]) / PITCH); return 2.0 * sstep(228, 246, x) * np.abs(np.sin(np.pi * (x - FR[0]) / PITCH)) ** .8 * np.interp(s, [90, 104, 117, 131, 150, 168, 176], [0, .3, 1, .35, 1, .3, 0]) * (.75 + .45 * np.sin(b * 2.3))      # and the wall panels in between


def skin(x, s, side=1, off=0.0):
    """points on the outer skin, off units outward"""
    x, s, off = np.broadcast_arrays(np.asarray(x, float), np.asarray(s, float), np.asarray(off, float)); s = s.clip(0, SC); y, z = girth(x, s); h = .6; (y0, z0), (y1, z1) = girth(x, np.clip(s - h, 0, SC)), girth(x, np.clip(s + h, 0, SC))
    n = np.stack([z1 - z0, y0 - y1], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); n = np.where((s > SC - .1)[..., None], [0, 1.], n)
    P = np.stack([x, (y - sagw(x, s)) * side, z - sag(x, s)], -1); P = crumple(P.reshape(-1, 3)).reshape(P.shape); return P + np.stack([0 * x, n[..., 0] * side, n[..., 1]], -1) * off[..., None]


BROKEN = {(1, 186.7), (-1, 186.7), (1, 46.7), (-1, -23.3)}           # (side, x) of the windows whose pane is gone
GRID = {}                                                         # side -> (x stations, girth stations, points) of the skin as it is meshed


def wall(x, s, side=1, off=0.0):
    """like skin(), but on the flat facets of the LOD0 mesh: for what lies tight against it. Beyond the whole skin it is skin()"""
    x, s = np.broadcast_arrays(np.asarray(x, float), np.asarray(s, float)); A = skin(x, s, side, 0.); n = nrm(x, s, side)
    if side in GRID:
        xs, ss, P = GRID[side]; i, j = np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2), np.clip(np.searchsorted(ss, s) - 1, 0, len(ss) - 2); a, b = ((x - xs[i]) / (xs[i + 1] - xs[i]))[..., None], ((s - ss[j]) / (ss[j + 1] - ss[j]))[..., None]; B = lerp(lerp(P[i, j], P[i + 1, j], a), lerp(P[i, j + 1], P[i + 1, j + 1], a), b); A = np.where(((a >= 0) & (a <= 1) & (b >= 0) & (b <= 1)), B, A)
    return A + n * np.asarray(off, float)[..., None]


def _under(x, s, side, off=.8):
    """points along the hull at girth s whose straight pieces stay `off` below the skin's facets"""
    s_ = np.full(len(x), float(s)); V = wall(x, s_, side, -off); q = np.linspace(x[0], x[-1], 240); g = wall(q, np.full(240, float(s)), side, -off); n = nrm(q, np.full(240, float(s)), side); d = np.zeros(len(x))
    for _ in range(4):
        k = np.clip(np.searchsorted(x, q) - 1, 0, len(x) - 2); w = (q - x[k]) / (x[k + 1] - x[k]); e = ((lerp(V[k], V[k + 1], w[:, None]) - g) * n).sum(1)
        for i in range(len(x)): m = (np.abs(k - i + .5) < 1) & (e > 0); d[i] = e[m].max() if m.any() else 0
        V = V - nrm(x, s_, side) * d[:, None] * .7
    return V


def nrm(x, s, side): return skin(x, s, side, 1.) - skin(x, s, side, 0.)


# ---------------------------------------------------------------- torn metal
def torn(K, surf, blocks, ax, mats, part, sg, charts, uvf, seed, th=.7, pitch=5.6, curl=7.0, step=40., rim='torn', rim_kw={}, in_kw={}, lap=.8, lod=3, thick=None, bite=5., tuck=None, at=None):
    """a torn edge made of separate sheets, each split from its neighbours along a rivet row. surf(l, s, off) -> points; l runs along the
    unit axis `ax`; blocks = [(s0, s1, root l, edge l, curl in degrees)]. Every sheet has small teeth and a curled lip and is closed by a
    rim. charts: (outer, inner) with uvf(l, s) -> T. thick: how thick the double wall is where the sheet starts; it runs out towards the edge.
    tuck: how far the sheets reach under the whole skin; at: stations of that skin along s, so that both have the same facets at the joint"""
    tuck = (3.2 if abs(blocks[0][2]) > 150 else 0) if tuck is None else tuck
    r = np.random.RandomState(seed); ax = np.asarray(ax, float); its = []
    for i_, (s0, s1, root, edge, cu) in enumerate(blocks):
        sk = -.25 * (i_ % 2); s0, s1 = (max(s0 - lap, blocks[0][0]), min(s1 + lap, blocks[-1][1])) if i_ % 2 else (s0, s1)                                  # every other sheet laps under its neighbours
        d = np.sign(edge - root); m = max(2, int(round((s1 - s0) / pitch))); s = np.linspace(s0, s1, m + 1); s[1:-1] += r.uniform(-.25, .25, m - 1) * pitch
        if at is not None: s = np.r_[s0, [q for q in at if s0 + .022 < q < s1 - .022], s1]; m = len(s) - 1
        tooth = np.where(r.rand(m + 1) < .45, r.uniform(2.0, bite, m + 1), r.uniform(0, 1.1, m + 1)); e = edge - d * tooth + (np.linspace(-1, 1, m + 1) * r.uniform(-.13, .13) * abs(edge - root) if abs(edge) < 340 or abs(edge) > 400 else 0)
        c = min(curl, .5 * abs(edge - root)); k = max(1, int(np.ceil((abs(edge - root) - c) / step))); col = np.linspace(root - d * .6, edge - d * (c + 1), k + 1)
        a = np.radians(cu) * r.uniform(.75, 1.15, m + 1); a = .6 * a + .4 * np.roll(a, 1); n = surf(np.full(m + 1, edge - d * c), s, 1.) - surf(np.full(m + 1, edge - d * c), s, 0.)
        P = [surf(np.full(m + 1, x - (d * tuck if i == 0 else 0)), s, sk - (.60 if i == 0 else 0.)) for i, x in enumerate(col)]; N = [n] * (k + 1); X = [np.full(m + 1, x) for x in col]; q = P[-1]; ln = np.abs(e - col[-1])
        for f0, f1 in ((0, .5), (.5, 1)): b = a * (.45 if f0 == 0 else 1.0); q = q + (ax * d * np.cos(b)[:, None] + n * np.sin(b)[:, None]) * (ln * (f1 - f0))[:, None]; P.append(q); N.append(n * np.cos(b)[:, None] - ax * d * np.sin(b)[:, None]); X.append(col[-1] + d * ln * f1)
        P, N, X = np.stack(P), np.stack(N), np.stack(X); Q = P - N * ((th + .1) if thick is None else np.r_[thick - 1.2, np.full(k, thick), .5 * thick, th + .1][:, None, None]); T = uvf(X, np.repeat(s[None], len(X), 0)); o = N.reshape(-1, 3).mean(0)
        a_ = K.grid(P, mats[0], part[0], T=T, chart=charts[0], sg=sg[0], crease=42, out=None, lod=lod); _face(a_, N); b_ = K.grid(Q, mats[1], part[1], T=T, chart=charts[1], sg=sg[1], crease=42, lod=lod, **in_kw); _face(b_, -N)
        g = lambda A: np.concatenate([A[:, 0], A[-1, 1:-1], A[::-1, -1]]); C = P[1:].reshape(-1, 3).mean(0); K.grid(np.stack([g(P), g(Q)], 1), rim, part[0], out=('c', C), lod=min(lod, 1), crease=30, **rim_kw); its.append((P, Q, s, X))
    return its


def _face(it, N):
    """turn a grid's faces to the side of the normals N"""
    P = it['P']; n = np.cross(P[1:, :-1] - P[:-1, :-1], P[:-1, 1:] - P[:-1, :-1]); it['flip'] = bool((n * N[:-1, :-1]).sum() < 0); return it


def thin(K, P, mat, part, th=.15, out=None, chart=None, dens=1.0, **kw):
    """two-sided sheet without a rim, both sides on one chart that others may share"""
    a = K.grid(P, mat, part, out=out, chart=chart, dens=dens, **kw); P = a['P']; n = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)); n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-9; n = -n if a['flip'] else n; K.grid(P - n * th, mat, part, T=a['T'], chart=a['chart'], flip=not a['flip'], **kw); K.items[-2:] = K.items[:-3:-1]; return a          # the front comes last: its texels win


def share_small(K, zone, amb, area=150.):
    """small parts of one material and about one size share a chart (bolts, brackets, tubes ...): fewer gutters, so more texels for all. Parts in
    the fire zone(x), and faces that lie much deeper in shade, keep charts of their own"""
    use, light = {}, {}
    for it in K.items:
        if 'P' in it: P = it['P']; n = np.cross(P[1:, :-1] - P[:-1, :-1], P[:-1, 1:] - P[:-1, :-1]) * (-1 if it['flip'] else 1); q = (P[1:, 1:] + P[:-1, :-1]) / 2
        else: P = it['V'][it['F']]; n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); q = P.mean(1)
        n, q = n.reshape(-1, 3), q.reshape(-1, 3); light.setdefault(it['chart'], []).append(amb(q, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)).mean())
    for it in K.items: use.setdefault(it['chart'], []).append((it.get('P', it.get('V')).reshape(-1, 3)[:, 0].mean(), it['part']))
    rep, mp, keep = {}, {}, []
    for i in sorted(use, key=lambda i: -K.charts[i]['w'] * K.charts[i]['h']):
        c = K.charts[i]; key = (c['mat'], c.get('atlas'), c['rot'], round(np.log(c['w'] + .3) / .30), round(np.log(c['h'] + .3) / .30), int(zone(np.mean([a for a, _ in use[i]]))), use[i][0][1], int(np.mean(light[i]) * 4), c.get('tone')) if c['w'] * c['h'] < area and c['mat'] not in ('pane', 'crazed', 'panein', 'placard', 'exit', 'melt', 'boxgrey', 'quilt') else i
        if key not in rep: rep[key] = len(keep); keep.append(c)
        mp[i] = rep[key]
    for it in K.items: it['chart'] = mp[it['chart']]
    K.charts[:] = keep


def splits(lo, hi, seed, wmin, wmax, snap=()):
    """block borders along a torn edge, drawn to the rivet rows `snap`"""
    r = np.random.RandomState(seed); s = [lo]
    while s[-1] < hi - wmin: s.append(s[-1] + r.uniform(wmin, wmax))
    s = np.array(s[1:-1] if len(s) > 2 and hi - s[-1] < wmin * .7 else s[1:]); s = s[s < hi - wmin * .5]
    if len(snap): s = np.array([snap[np.argmin(np.abs(snap - q))] if np.abs(snap - q).min() < 5 else q for q in s])
    return np.unique(np.r_[lo, s, hi])


# ---------------------------------------------------------------- small fittings
def leafy(K, pts, r, part, seed=0, n=8, size=6.5, sides=4, lod=1, dense=None, share={}, atlas='int', seg=19.):
    """creeper: tapered stem and clusters of 2..4 folded, pointed leaves. dense(t) weights where they grow"""
    from scipy.interpolate import CubicSpline
    g = np.random.RandomState(seed); pts = np.asarray(pts, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; f = CubicSpline(s, pts, axis=0); m = max(4, int(s[-1] / seg)); q = f(np.linspace(0, s[-1], m + 1)); q[1:-1] += g.normal(0, .35, (m - 1, 3))
    t = np.linspace(0, 1, m + 1); K.tube(q, r * (1 - .85 * t ** 1.6) * np.minimum(1, .35 + t * 5), 'stem', part, sides=sides, caps=False, lod=lod, atlas=atlas); key = (id(K), atlas); ch = share.get(key)
    if ch is None: share.clear(); ch = share[key] = K.chart(9, 7, 'leaf', atlas)
    for c in range(n):
        t = g.uniform(.03, 1.)
        if dense is not None:
            for _ in range(4):
                if g.rand() < dense(t): break
                t = g.uniform(.03, 1.)
        i = t * m; b = q[int(i)] + (q[min(int(i) + 1, m)] - q[int(i)]) * (i % 1); a0 = g.uniform(0, 6.3)
        for j in range(g.randint(2, 4)):
            a = a0 + j * 1.9 + g.normal(0, .35); l = size * (g.uniform(.72, 1.05) if j < 1 else g.uniform(.45, .8)); d = np.array([np.cos(a), np.sin(a), g.uniform(-.8, .25)]); d /= np.linalg.norm(d); w = np.cross(d, [0, 0, 1.]); w /= np.linalg.norm(w); u = np.cross(w, d); o = b + d * l * .03
            uv = np.array([[0, .5], [.20, .86], [.58, .80], [1, .5], [.58, .20], [.20, .14], [.42, .5]]); lift = np.array([0, .09, .02, -.26, .02, .09, -.07]); F = np.array([[0, 6, 1], [1, 6, 2], [2, 6, 3], [3, 6, 4], [4, 6, 5], [5, 6, 0]])
            if j: k_ = [0, 1, 3, 5, 6]; uv, lift, F = uv[k_] + np.array([[0, 0], [.14, 0], [0, 0], [.14, 0], [0, 0]]), lift[k_], np.array([[0, 4, 1], [1, 4, 2], [2, 4, 3], [3, 4, 0]])            # the small ones are plain
            V = o + np.outer(uv[:, 0], d) * l + np.outer((uv[:, 1] - .5) * .84, w) * l + np.outer(lift, u) * l; sg = K.sg()
            nn = np.cross(V[-1] - V[0], V[1] - V[0]); K.raw(V - nn / np.linalg.norm(nn) * .07, F[:, ::-1], uv, 'leaf', part, None, chart=ch, lod=lod, sg=sg, crease=70, out=-nn); K.raw(V, F, uv, 'leaf', part, None, chart=ch, lod=lod, sg=sg, crease=70, out=nn)


def cable(K, a, b, r, mat, part, sagz=0., n=5, wob=.0, seed=0, sides=5, **kw):
    """hanging line between two points"""
    t = np.linspace(0, 1, n); g = np.random.RandomState(seed); P = lerp(np.asarray(a, float)[None], np.asarray(b, float)[None], t[:, None]); P[:, 2] -= sagz * 4 * t * (1 - t); P[1:-1] += g.normal(0, 1, (n - 2, 3)) * wob; return K.tube(P, r, mat, part, sides=sides, **kw)


XR, XF = float(FR[1]) + 11.7, float(FR[26])                       # where the whole skin ends: rear, front


def _outline(side):
    """how far the skin still reaches: [(s0, s1, root x, edge x, curl)] of the torn sheets, front and rear"""
    r = np.random.RandomState(SEED + (5 if side > 0 else 9)); F, B = [], []; g, ef, er = REACH[side]; at = lambda e, a, b, f: f(np.interp(np.linspace(a, b, 9), g, e))
    snap = np.r_[STR, 230., 246] if side > 0 else np.r_[STR, 142, 174, 226, 240]                                     # the front edge steps where the hulls do
    q = np.unique(np.r_[splits(SB, 189, SEED + side, 13, 30, snap), splits(189, SC, SEED + 3 * side, 9, 18, snap)])
    for a, b in zip(q[:-1], q[1:]): F.append((a, b, XF, min(at(ef, a, b, np.mean) + r.uniform(.5, 4), 349.3), r.choice([-14, 12, 28, 45, 60]) * (.6 if a > 189 else 1) + r.uniform(-6, 6)))
    q = splits(SB, SC, SEED + 7 * side, 18, 42, STR)
    for i, (a, b) in enumerate(zip(q[:-1], q[1:])): B.append((a, b, XR, -349.6 if i in (3, 8) else max(at(er, a, b, np.mean) - r.uniform(-3, 3), -349.6), r.choice([-20, 10, 25, 40, 55]) + r.uniform(-6, 6)))
    F, B = [list(q) for q in F], [list(q) for q in B]                                                            # a few sheets are bitten off well short of their neighbours
    for bl, s, d in ((F, (124., 96.)[side < 0], -11), (F, (176., 112.)[side < 0], -7), (B, (116., 150.)[side < 0], 11), (B, (212., 92.)[side < 0], 9)): q = next(b for b in bl if b[0] <= s <= b[1]); q[3] += d
    return F, B


class HullKit(Kit):
    """a Kit whose door leaf takes its normals from the surface it was laid on, so no patch in it shades differently from its neighbours"""
    def mesh(self, *a, **k):
        m = super().mesh(*a, **k)
        for it, fn in getattr(self, 'smooth', ()):
            f = m.F[m.FC == it['chart']]; i = np.unique(f)
            if len(i) and len(f): n = fn(m.V[i]); d = (n * m.N[i]).sum(1); i, n, d = i[np.abs(d) > .8], n[np.abs(d) > .8], d[np.abs(d) > .8]; m.N[i] = n * np.sign(d)[:, None]
        return m


def fuselage():
    GRID.clear(); K = HullKit(); g0, g1 = K.sg(), K.sg(); wl = [w + d for w in WINX for d in (-9, 9)]
    laps = [dict(ax='x', at=FR[::2], al='v', st='lap', sp=3.4, r=.62, off=(1.3,), both=False, w=.13), dict(ax='x', at=FR[1::2], al='v', st='rivet', sp=3.4, r=.62, both=False), dict(ax='x', at=FR, sp=0, st='rivet', q=-.30, cell=False)]
    rows = lambda o: [dict(ax='v', at=[104 - o, 168 - o, 219 - o], al='x', st='lap', sp=3.6, r=.62, off=(1.3,), both=False, w=.13), dict(ax='v', at=[q - o for q in STR if q not in (104, 168, 219)], al='x', st='rivet', sp=3.6, r=.62)]
    xs = np.unique(np.round(np.r_[XR, FR[3], DOOR, -204, -186, -126, -70, -58.3, 11.7, 81.7, 151.7, wl, np.arange(FR[24] - PITCH / 2, XF, PITCH / 2), XF], 2)); ix = {float(x): i for i, x in enumerate(xs)}; at = lambda x: int(np.argmin(np.abs(xs - x)))
    ss = np.r_[SB, 67, 75.5, sz(ZF - 1.5), sz(18), 116, sz(66), sz(84), 168, sz(104), 189, 202, 219, 240, SC]; js = lambda s: int(np.argmin(np.abs(ss - s))); jd, jw, jin = (js(sz(18)), js(sz(104))), (js(sz(66)), js(sz(84))), 3
    segs = [0, at(-126), at(70), len(xs) - 1]; end = {}; K.side = {}
    for side in (1, -1):
        hat = [dict(ax='xz', c=(23.3, 40), s=(13, 10)), dict(ax='xz', c=(-60, 30), s=(9, 7)), dict(ax='xz', c=(233, 60), s=(9, 12))] if side > 0 else [dict(ax='xz', c=(-140, 32), s=(8, 11)), dict(ax='xz', c=(105, 50), s=(12, 8)), dict(ax='xz', c=(226, 44), s=(9, 12)), dict(ax='xz', c=(-195, 61), s=(37, 43), r=5, w=.5, sp=2.2), dict(ax='xz', c=(-195, 61), s=(34.5, 40.5), r=4, w=.18, sp=0)]
        win = list(WINX) + ([-195.] if side < 0 else []); win_ = [(w, float(skin(w, (sz(66) + sz(84)) / 2, side)[2])) for w in win]
        ka = dict(seed=1, side=side, lines=laps + rows(SB), burnt=1, wins=win_, shots=[('xz', a, b, c) for a, b, c in (((-14, 52, .7), (-4, 55, .75), (7, 53, .7), (19, 58, .8), (33, 57, .7), (58, 63, .75), (-290, 70, .8), (-276, 74, .7)) if side > 0 else ((-128, 88, .7), (-119, 91, .8), (-108, 89, .7), (20, 34, .75), (31, 37, .7), (43, 36, .8), (57, 41, .7), (-246, 40, .8)))], hatches=hat, wear=[(-195, 76, 16, 34, .9), (-232, 76, 60, 12, .5), (-158, 76, 60, 12, .5)] if side > 0 else [(-166, 76, 56, 12, .7)], skin=1); kb = dict(seed=2, lines=[dict(ax='x', at=FR[::2] + 6, al='v', st='lap', sp=3.4, r=.6)], burnt=1, mir=1, wins=win_); sk, si = K.part(**ka), K.part(**kb)
        X, S = np.meshgrid(xs, ss, indexing='ij'); P, Q = skin(X, S, side), skin(X, S, side, IN); mk = np.ones((len(xs) - 1, len(ss) - 1), bool)
        if side > 0: mk[at(DOOR[0]):at(DOOR[1]), jd[0]:jd[1]] = False
        low = mk.copy(); melt = [(at(FR[24] + 11.7), jw[0], jw[1]), (at(FR[24] + 23.3), js(116), jw[0]), (at(FR[24] - 11.7), js(104), js(116))] if side > 0 else []      # holes the fire melted through the wall: (column, girth rows)
        for w in win: mk[at(w - 9), jw[0]:jw[1]] = False
        for i, a, b in melt: mk[i, a:b] = False
        mk[at(37.7):at(107.6), 1:jin] = False; K.pod = (xs[at(11.7):at(125.6) + 1], ss[1:jin + 1])                        # the main-gear bay, open to the space below the floor
        GRID[side] = (xs, ss, P)
        S2 = lambda a, b, side=side: skin(np.interp(a, np.arange(len(xs)), xs), np.interp(b, np.arange(len(ss)), ss), side)
        wp = K.part(seed=3, burnt=1)
        def texels(i, i0, i1, ja, jb, kind):
            """what the closed holes of LOD1..3 show: a tiny quad out of sight covers their part of both charts"""
            x0, x1 = xs[i0], xs[i1]; w, s_ = (xs[i] + xs[i + 1]) / 2, (ss[ja] + ss[jb]) / 2; c_ = np.array([-120. + 9 * i + 3 * kind, side * (20 + 7 * (ja % 3)), ZF - .45]); n_ = nrm(w, s_, side); e1, e2 = np.array([.15, 0, 0]), np.array([0, 0, .15]); V = np.array([c_ - e1 - e2, c_ + e1 - e2, c_ + e1 + e2, c_ - e1 + e2])
            for k_, src, sb in ((ka, it, SB), (kb, ii, ss[jin])): q = K.part(**{**k_, 'mir': 0}, fill=kind, fo=(x0, sb, side, -1 if src is ii else 1), fc=(w, s_, (xs[i + 1] - xs[i]) / 2, (ss[jb] - ss[ja]) / 2)); u0, u1, v0, v1 = (xs[i] - x0) / (x1 - x0), (xs[i + 1] - x0) / (x1 - x0), (ss[ja] - sb) / (SC - sb), (ss[jb] - sb) / (SC - sb); K.raw(V, [(0, 1, 2), (0, 2, 3)], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], None, q, None, chart=src['chart'], lod=0, out=n_)
        for h, (i0, i1) in enumerate(zip(segs[:-1], segs[1:])):
            sl = np.s_[i0:i1 + 1]; x0, x1 = xs[i0], xs[i1]; T = np.stack([(X[sl] - x0) / (x1 - x0), (S[sl] - SB) / (SC - SB)], -1); T1 = np.stack([T[..., 0], ((S[sl] - ss[jin]) / (SC - ss[jin])).clip(0)], -1); m1 = mk[i0:i1].copy(); m1[:, :jin] = False; l1 = low[i0:i1].copy(); l1[:, :jin] = False
            it = K.grid(P[sl], 'camo', sk, T=T, wh=(x1 - x0, SC - SB), mask=mk[i0:i1], mask_low=low[i0:i1], fill_lod=1, sg=g0, crease=50); _face(it, nrm(X[sl], S[sl], side)); ii = K.grid(Q[sl], 'zinc', si, T=T1, wh=(x1 - x0, SC - ss[jin]), chart=end.get(('in', h)), atlas='int', dens=.88, mask=m1, mask_low=l1, fill_lod=1, sg=g1, crease=50); _face(ii, -nrm(X[sl], S[sl], side)); end['in', h] = ii['chart']
            if h:                                                         # LOD1..3 thin out each length by itself: a backing behind the joint keeps it shut
                for it_, o, j in ((it, -.25, 0), (ii, IN + .25, jin)): xb = np.array([x0 - 3, x0 + 3]); Xb, Sb = np.meshgrid(xb, ss[j:], indexing='ij'); Tb = np.stack([((Xb - x0) / (x1 - x0)).clip(.002), (Sb - ss[j]) / (SC - ss[j])], -1); b_ = K.grid(wall(Xb, Sb, side, o), None, it_['part'], T=Tb, chart=it_['chart'], minlod=1, crease=50); _face(b_, nrm(Xb, Sb, side) * (1 if j == 0 else -1))
            if side < 0:                                                  # and one behind the joint along the crown
                for it_, o, u in ((it, -.35, 1), (ii, IN + .25, -1)): xb = np.unique(np.r_[xs[i0:i1 + 1:3], x1]); e = np.full(len(xb), SC - 6); V = np.stack([wall(xb, e, 1, o), wall(xb, e, -1, o)], 1); K.grid(V, None, it_['part'], T=np.stack([np.stack([(xb - x0) / (x1 - x0), 0 * xb + .97], 1)] * 2, 1), chart=it_['chart'], minlod=1, crease=50, out=(0, 0, u))
            if h == 0:                                                    # the tail sweeps up: there the inner skin goes on down behind the floor's edge
                n = at(DOOR[1]) + 1; q = K.grid(Q[:n, :jin + 1], 'zinc', si, chart=end.get('foot'), atlas='int', dens=.8, sg=g1, crease=50, lod=2); _face(q, -nrm(X[:n, :jin + 1], S[:n, :jin + 1], side)); end['foot'] = q['chart']
            for w in win:
                i = at(w - 9)
                if not i0 <= i < i1: continue
                gone = any(s_ == side and abs(w - x_) < 1 for s_, x_ in BROKEN); texels(i, i0, i1, jw[0], jw[1], 2 if gone else 1)
                pane(K, it, lambda a, b: S2(a + i0, b), i - i0, i - i0 + 1, jw[0], jw[1], wp, inset=(.16, .16), r=1.0, m=3, inner=ii, inner_off=-IN, mirror=False, lod=0, frame=False, open_=True)
                _window(K, w, side, wp, gone, (2.75 if w < -190 else 1.75) + ID)
            for i, a, b in melt:
                if not i0 <= i < i1: continue
                texels(i, i0, i1, a, b, 3); m0 = K.mark(); pane(K, it, lambda a, b: wall(np.interp(a + i0, np.arange(len(xs)), xs), np.interp(b, np.arange(len(ss)), ss), side), i - i0, i - i0 + 1, a, b, wp, inset=(.04, .06), r=.9, m=5, inner=ii, inner_off=-IN, mirror=False, lod=0, frame=False, open_=True, jag=L.ragged(20, 70 + i, .66, 1.0, .35))
                q, g_ = K.items[m0:m0 + 2], np.random.RandomState(i); e = nrm(xs[i] + 5, (ss[a] + ss[b]) / 2, side) * np.r_[g_.uniform(-.4, 1.5, 20), 0][:, None]; e[-1] = e[0]; q[0]['T'] = np.stack([q[0]['T'][:, 0], lerp(q[0]['T'][:, 0], q[0]['T'][:, 1], .74), q[0]['T'][:, 1]], 1); q[0]['P'] = np.stack([q[0]['P'][:, 0], lerp(q[0]['P'][:, 0], q[0]['P'][:, 1], .74), q[0]['P'][:, 1] + e], 1); q[1]['P'][:, 1] += e
                o, u = q[0]['P'][:, 2], q[1]['P'][:, 1]; K.grid(np.stack([o, u], 1), 'torn', wp, atlas='int', lod=0, flip=bool(np.cross(o[1] - o[0], u[0] - o[0]) @ (o.mean(0) - o[0]) < 0))
        # torn sheets at both ends, on one chart per end
        F, B = _outline(side); zp = 'zinc'
        for k, (bl, x0, x1) in enumerate(((F, XF, 349.5), (B, -349.9, XR))):
            uv = lambda x, s, x0=x0, x1=x1: np.stack([(x - x0) / (x1 - x0), (s - SB) / (SC - SB)], -1); co = K.chart(x1 - x0, SC - SB, 'camo', None, 1.0 if k else .8); ci = end.get(('t', k)) or K.chart(x1 - x0, SC - SB, zp, 'int', .6); end['t', k] = ci
            torn(K, lambda l, s, o, side=side: skin(l, s, side, o), bl, (1, 0, 0), ('camo', zp), (sk, si), (g0, g1), (co, ci), uv, SEED + 40 + k * 2 + side, rim_kw=dict(atlas='int', dens=.6), pitch=8.4, thick=-IN, bite=9.); K.side[side, k] = bl
        # belly: low detail, it lies on the ground
        bp = K.part(seed=1, side=side, lines=laps[:2], burnt=1); xb = np.r_[-338, XR, -200, -60, 100, 210, XF, 331]; sb = np.r_[0, 22, 40, 50, SB]; Xb, Sb = np.meshgrid(xb, sb, indexing='ij'); n_ = nrm(Xb, Sb, side); r = np.random.RandomState(7 + side); Xb[0] += r.uniform(-8, 6, 5); Xb[-1] += r.uniform(-12, 6, 5)
        _face(K.grid(np.concatenate([skin(Xb, Sb, side, -.6 * (Sb == SB)), skin(Xb[:, -1:], Sb[:, -1:] + 5, side, -.9)], 1), 'camo', bp, dens=.35, sg=g0, crease=50), np.concatenate([n_, n_[:, -1:]], 1))          # its top row is tucked under the wall
        for sl in (np.s_[:2], np.s_[-2:]): _face(K.grid(skin(Xb, Sb, side, -.7)[sl], 'zinc', si, dens=.35, atlas='int', lod=1), -n_[sl])
        _frames(K, side); _stringers(K, side)
    _door(K); _jammed(K); _rags(K); _shutdoor(K); _pod(K); _floor(K); _seats(K); _fitout(K); _overhead(K); _cans(K); _stub(K); _ash(K); _jungle(K)
    K.deform(lambda V: np.column_stack([V[:, 0].clip(-350, 349.5), V[:, 1], V[:, 2].clip(-14.0, 151.4)])); K.amb = Ambient(K.mesh(0), 0.0); share_small(K, lambda x: np.clip((x - 130) // 22, 0, 6), K.amb); return K


def _window(K, w, side, p, gone, back):
    """a round window: domed alloy ring, the pane (clear outside, milky against the daylight inside) or what is left of it"""
    n_ = 16; t = np.linspace(0, 2 * np.pi, n_ + 1); c_, s_ = np.cos(t), np.sin(t); sm, k_ = (sz(66) + sz(84)) / 2, dict(atlas='int', lod=0); at = lambda r, o: skin(w + r * c_, sm + r * s_, side, o); c = skin(w, sm, side, 0.); n = nrm(w, sm, side)
    P = np.stack([at(9.05, -.05), at(7.75, .42), at(7.2, -back + .05), at(8.7, -back)], 1); it = K.grid(P, 'winring', p, crease=50, **k_); it['flip'] = not L._rim_ok(P, c, n)
    r = np.random.RandomState(int(w) % 97 + 5 * (side > 0)); R = np.full(n_ + 1, 0.) if not gone else np.r_[np.where(r.rand(n_) < .3, r.uniform(1.5, 4.2, n_), r.uniform(5.2, 6.9, n_)), 0]; R[-1] = R[0]
    for m, o, d in (('crazed', -.62, 1), ('panein', -.78, -1)): r1 = lerp(7.75, 7.2, (.42 - o) / (.37 + back)) + .15; P = np.stack([at(r1, o), at(R, o)], 1); T = np.stack([np.stack([.5 + q * c_ / 2 / r1, .5 + q * s_ / 2 / r1], 1) for q in (np.full(n_ + 1, r1), R)], 1); K.grid(P, m, p, T=T, wh=(2 * r1, 2 * r1), out=n * d, crease=80, dens=.9, **k_)


def _frames(K, side):
    """pressed Z frames: a web with flanged lightening holes (texture), an inner flange, a foot on the floor's edge. Bent and snapped at the fire"""
    p = K.part(seed=4, burnt=1, frame=1); r = np.random.RandomState(SEED + side); sh = K.__dict__.setdefault('_sh', {}); base = np.r_[0, 92, 164, 178, 191, 205, 224, SC]
    for k, x in enumerate(FR):
        s = base.copy(); s[0] = atz(x, ZF + .05)[0]; tag = 'a' if x < 195 else 'f'; cut = False
        if s[0] < 85: s = np.insert(s, 1, 85.5)
        if x > 255: s = np.unique(np.r_[s, 128, 170])
        if k == 28: s = s[s < (178 if side < 0 else 236)]; cut = True; s[-1] = min(s[-1] + 5, SC)                  # two whole hoops (27, 29) stand over the burnt end, the others are cut short
        if x < -330: s = s[s < (200 if side < 0 else 186)]; cut = True
        runs = [(s, tag + str(len(s)) + ('w' if k < 2 or x > 255 else ''))]
        if k == 29 and side < 0: runs = [(np.r_[s[s < 139], 139.], 'low'), (np.r_[162., s[s > 168]], 'arch')]          # bitten off beside the hole in the wall
        if DOOR[0] < x < DOOR[1]: runs = [(np.r_[178., 191, 205, 224, SC], 'top')]
        for q, key in runs:
            n = nrm(np.full(len(q), x), q, side); full = k < 2 or x > 255; a0 = -.75 if full else IN + .5; w = (FD + a0) * np.where(np.arange(len(q)) == 0, .9, 1.); d = np.zeros((len(q), 3))
            if x > 250: h_ = 1. if k in (27, 29) else 2.; d[:, 0] = 1.6 * h_ * np.sin(q * .021 + k * 2) * sstep(120, 190, q) * sstep(SC, 235, q); d[:, 2] = -2 * h_ * r.rand() * sstep(165, 235, q) - 1.2 * np.abs(np.sin(q * .09 + k)) * sstep(180, 225, q)
            if x > 250 and side < 0: d[:, 1] = 1.5 * h_ * r.rand() * sstep(120, 180, q) * sstep(SC, 235, q)
            if k in (27, 29): d[:, 2] = (-3.2 if k == 29 else -2.) * sstep(165, SC, q) - 1.3 * np.sin(q * .13 + k + side) * sstep(180, 215, q) * sstep(SC, 245, q)      # both halves meet at the crown
            a = wall(np.full(len(q), x), q, side, a0) + d; b = a - n * w[:, None]; c = b + [1.9, 0, 0]; e = c + n * .7
            bands = [((a, b), (-1, 0, 0), 'zframe'), ((a, b), (1, 0, 0), 'zframe'), ((b, c), None, 'zflange')] + ([((b + n * .3, c + n * .3), 'n', 'zflange')] if full else [])
            for (u, v), o, mt in bands: it = K.grid(np.stack([u, v], 1), mt, p, chart=sh.get((key, mt)), atlas='int', lod=1, crease=35, sg=None, dens=.9); sh[key, mt] = it['chart']; _face(it, np.broadcast_to(np.asarray(o, float), u.shape)[:, None].repeat(2, 1) if isinstance(o, tuple) else (n if o == 'n' else -n)[:, None].repeat(2, 1))
            if q[0] < 95 and -260 < x < 330: f = b[0]; K.box((x - .2, min(f[1], f[1] + side * 4.5), ZF), (x + 3.4, max(f[1], f[1] + side * 4.5), ZF + .5), 'zflange', p, lod=0, atlas='int', skip='-z-x+x+y-y', dens=.6)
            if cut or key == 'low': _snapped(K, a[-1], b[-1], c[-1], a[-1] - a[-2], p, r)
            if key == 'arch': _snapped(K, a[0], b[0], c[0], a[0] - a[1], p, r)
            if x > 285 or k < 2 or side > 0 and x > 255: V = np.stack([a, b, c], 1)[np.r_[0, 2:len(q) - 1:2, len(q) - 1]]; T = np.stack([np.repeat(np.linspace(0, 1, len(V))[:, None], 3, 1), np.tile([.05, .9, .97], (len(V), 1))], -1); it = K.grid(V, 'zframe', p, chart=sh[key, 'zframe'], T=T, atlas='int', minlod=2, lod=3); _face(it, np.broadcast_to([-1., 0, 0], V.shape)); K.grid(V, 'zframe', p, chart=it['chart'], T=T, atlas='int', minlod=2, lod=3, flip=not it['flip'])          # LOD2 and 3 keep the free ribs as folded strips


def _snapped(K, a, b, c, t, p, r, atlas='int'):
    """the torn end of a Z section: web a-b in uneven tongues, flange b-c ripped off it, longer and twisted"""
    t = t / np.linalg.norm(t); x = np.array([1., 0, 0]); w = np.stack([a, lerp(a, b, .5), b]); l = r.permutation([1.2, 3.4, 5.6]) * r.uniform(.8, 1.2, 3); bd = r.uniform(-.5, .5); k_ = dict(th=.13, atlas=atlas, lod=0, dens=.8)
    thin(K, np.stack([w - t * .02, w + t * l[:, None] * .55 + x * bd, w + t * l[:, None] + x * bd * 3.2 + (b - a) * .04 * np.array([1, 0, -1.])[:, None]], 0), 'torn', p, **k_)
    f = c - b; n = np.cross(t, f); n /= np.linalg.norm(n); s, L_ = r.choice([-1, 1]), r.uniform(4., 7.5); P = []
    for v, wd in ((0, 1.), (.45, .85), (1, .38)): an = s * v * r.uniform(.35, .8); m = (b + c) / 2 + t * L_ * v + n * s * L_ * .32 * v ** 2; h = (f * np.cos(an) + n * np.linalg.norm(f) * np.sin(an)) / 2 * wd; P.append([m - h, m + h])
    thin(K, np.array(P) - t * .25, 'torn', p, **k_)


def _stringers(K, side):
    """hat sections on the inside of the skin; they show past the torn sheets, bent"""
    p = K.part(seed=5, burnt=1); r = np.random.RandomState(77 + side); sh = K.__dict__.setdefault('_shs', {})
    ext = {k: (lambda s, bl=bl: next((b[3] for b in bl if b[0] - .1 <= s <= b[1] + .1), bl[0][3])) for k, bl in ((k, K.side[side, k]) for k in (0, 1))}
    for i, s in enumerate(STR):
        xe, xb = min(ext[0](s) + r.uniform(3, 14 if s < 180 else 24), 349.), max(ext[1](s) - r.uniform(1, 14), -349.4); xe = 349.3 if i == 3 else xe
        for u0, u1 in (((xb, DOOR[0] - 1 - 3 * (side < 0)), (DOOR[1] + 1 + 3 * (side < 0), xe)) if sz(18) < s < sz(104) else ((xb, xe),)):
            x = np.r_[u0, np.arange(np.ceil((u0 + 14) / 46.66), np.floor((u1 - 14) / 46.66) + 1) * 46.66, u1]
            if i == 0: u0 = -212.; x = np.r_[u0, x[x > u0 + 10]]                                                   # the tail sweeps up: further back it would lie on the floor
            if u1 > 300: x = np.unique(np.r_[x[:-1], u1 - 22, u1 - 9, u1])
            if u0 < -300: x = np.unique(np.r_[u0, u0 + 9, x[1:]])
            n = nrm(x, np.full(len(x), s), side); V = _under(x, s, side, .8 + ID)
            if u1 > 300: b = r.normal(0, 3.4, 2); V[-1, 1:] += b * 1.6; V[-2, 1:] += b * .35
            if u0 < -300: V[0, 1:] += r.normal(0, 1.8, 2)
            t = np.cross([1., 0, 0], n); key = (u0 < -300, u1 > 300); top = V - n * 1.4                               # pressed section, two flanks
            sk = {o: V + t * o * .95 for o in (-1, 1)}
            for j, on in ((-1, u1 > 300), (0, u0 < -300)):                                                         # torn off at an angle, one flank longer
                if on: g = 1 if j else -1; sk[1][j, 0] -= g * r.uniform(0, 4.5); sk[-1][j, 0] -= g * r.uniform(0, 4.5); sk[1][j, 0] = 349.3 if i == 3 and j else sk[1][j, 0]; top[j, 0] -= g * r.uniform(1.5, 6.); top[j] += n[j] * r.uniform(-.3, .7)
            for o in (-1, 1): it = K.grid(np.stack([sk[o], top], 1), 'strg', p, chart=sh.get(key), atlas='int', lod=1, dens=.7, crease=30); sh[key] = it['chart']; _face(it, np.stack([t * o - n * .6] * 2, 1))
            for on, sl in ((u1 > 300, np.s_[-3:]), (u0 < -300, np.s_[:2])):                                         # beyond the skin one sees them from outside too
                if on: V_ = np.stack([sk[-1], sk[1]], 1)[sl]; q_ = ((x[sl] - x[0]) / (x[-1] - x[0])); _face(K.grid(V_, 'strg', p, chart=sh[key], T=np.stack([np.stack([q_, 0 * q_ + a], 1) for a in (.1, .9)], 1), atlas='int', lod=1), np.stack([n[sl]] * 2, 1))
    # sheets peeled off the stringers, hanging in curls
    for j in range(3):
        fr = j < 2; s = STR[(3 * j + (4 if side > 0 else 6)) % 8]; x = (ext[0](s) if fr else ext[1](s)) + (-10 if fr else 10); l = r.uniform(13, 24); d = 1 if fr else -1; n = nrm(x, s, side); w = r.uniform(1.8, 4); t = np.linspace(0, 1, 5); a = np.cumsum(np.r_[0, np.full(4, r.uniform(18, 48))]) * np.pi / 180; st = np.stack([np.cos(a) * d, np.sin(a)], 1) * l / 4; q = np.vstack([[0, 0], np.cumsum(st[:-1], 0)]); V = skin(x, s, side, -.4) + q[:, :1] * [1, 0, 0] + q[:, 1:] * (n * (1 if s > 160 or r.rand() < .5 else -.6)) - np.outer(t ** 2 * l * .3, [0, 0, 1.]); y = np.cross(n, [1., 0, 0]); W = np.stack([V - y * w * (1 - .5 * t)[:, None], V + y * w * (1 - .3 * t)[:, None]], 1); thin(K, W, 'torn', p, th=.12, atlas='int', lod=0)


def _dloop(g, r):
    """rounded rectangle (x, z) g units inside a troop door's cut-out; its sides follow the skin's facets"""
    a0, a1, b0, b1 = DOOR[0] + g, DOOR[1] - g, 18 + g, 104 - g; o = []
    for cx, cz, q in ((a1 - r, b1 - r, 0), (a0 + r, b1 - r, 90), (a0 + r, b0 + r, 180), (a1 - r, b0 + r, 270)): t = np.radians(np.linspace(q, q + 90, 4)); o += list(np.stack([cx + r * np.cos(t), cz + r * np.sin(t)], 1)) + ([(a0, z) for z in (84., 66, 44)] if q == 90 else [(a1, z) for z in (44., 66, 84)] if q == 270 else [])
    o = np.array(o); return np.vstack([o, o[:1]])


def _door(K):
    """the open troop door: riveted doubler and rubber seal round a rounded cut-out, deep jamb, the rail above it; the leaf is in _jammed"""
    p = K.part(seed=6, burnt=0, side=1, wear=[(-195, 76, 18, 42, 1.0), (-232, 76, 60, 22, .8), (-158, 76, 60, 22, .8)]); x0, x1 = DOOR; s0, s1 = sz(18), sz(104); sc = lambda z: np.interp(z, _z, _s)
    loop = _dloop; pt = lambda l, off: wall(l[:, 0], sc(l[:, 1]), 1, off); c = wall(-195., sc(61.), 1, 0); I, O_ = loop(.9, 5.0), loop(-5.5, 7.0); mid = loop(-2., 6.)
    P = np.stack([pt(O_, .0), pt(O_, .75), pt(mid, .65), pt(I, .5)], 1); it = K.grid(P, 'doubler', p, lod=2, crease=50, dens=1.0); it['flip'] = not L._rim_ok(P, c, np.array([0, 1., 0]))
    J = np.stack([pt(I, .5), pt(I, -1.0), pt(loop(1.6, 4.6), -1.0), pt(loop(1.6, 4.6), -2.2), pt(I, -2.2), pt(I, -5.9)], 1); it = K.grid(J, 'jamb', p, atlas='int', lod=2, crease=40); it['flip'] = it['flip'] ^ (not L._rim_ok(J[:, [0, 0, 1]], c, np.array([0, 1., 0]))); it['flip'] = _inward(it, c)
    R = np.stack([pt(I, -5.9), pt(mid, -5.9), pt(mid, -.7)], 1); it = K.grid(R, 'zflange', p, atlas='int', lod=1, crease=40); it['flip'] = L._rim_ok(R, c, np.array([0, 1., 0]))
    K.box((x0 + 5, 64.2, 17.4), (x1 - 5, 75.9, 19.3), 'tread', p, atlas='int', lod=1, bev=.35, dens=1.2)
    for y, z in ((67.4, 104.5),): K.strap([(x0 - 2, y, z), (-120, y, z), (-76, y, z)], 1.6, 2.2, 'alub', p, up=(0, 0, 1), atlas='int', lod=1, sides='tblr')
    for x in (-226, -180, -134, -84): K.box((x - 1.4, 67.9, 103.2), (x + 1.4, 70.4, 105.2), 'zflange', p, atlas='int', lod=0, dens=.6)


def _bil(G, a, b): a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); from scipy.ndimage import map_coordinates; return np.stack([map_coordinates(G[..., k], [a.ravel(), b.ravel()], order=1, mode='nearest').reshape(a.shape) for k in range(3)], -1)


def _jammed(K):
    """the leaf of the troop door: slid shut by the crash and wedged in its frame, buckled along the stiffeners, its window and three of its
    panels torn out. It fills the opening where the hulls stand (posts at x -232..-214, -193..-172 and -170..-158, a bar at z 44): one looks through
    the holes, nobody gets through"""
    q = K.part(seed=8, burnt=0, wear=[(-205, 76, 58, 22, .8), (-170, 76, 40, 14, .7)]); g, gi = K.sg(), K.sg(); k_ = dict(atlas='int'); xc, zc, tl = -195., 57.5, np.radians(2.3); r = np.random.RandomState(6)
    gx, gz = np.array([-34.6, -26.5, -14, 0.5, 6.5, 14, 32.5, 34.6]), np.array([-39., -35, -15.8, -10.8, 3, 19.5, 25, 36., 41.5])
    U, V = np.meshgrid(gx, gz, indexing='ij'); lw, lh = gx[-1] - gx[0], gz[-1] - gz[0]
    fold = lambda u, v: 3.0 * np.exp(-((u - 3.5 + .10 * v) / 7.) ** 2) - 1.5 * np.exp(-((u + 20) / 9.) ** 2) * np.exp(-((v + 12) / 16) ** 2) + 1.4 * np.sin(v * .075 + .6) + 2.6 * sstep(33, 42, v) * sstep(-20, 20, u) - .9 * sstep(18, 34, u)       # inward: the crash folded it round its middle post
    def place(u, v, o=0.): u, v, o = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(o, float)); x, z = xc + u * np.cos(tl) + v * np.sin(tl), zc + v * np.cos(tl) - u * np.sin(tl); return wall(x, np.interp(z, _z, _s), 1, 0.) * [1, 0, 1] + np.stack([0 * x, wall(-195., np.interp(z, _z, _s), 1, -4.1)[..., 1] - fold(u, v) + o, 0 * x], -1)
    P, Q = place(U, V, .45), place(U, V, -.45); T = np.stack([(U - gx[0]) / lw, (V - gz[0]) / lh], -1); mk = np.ones((len(gx) - 1, len(gz) - 1), bool); cells = [(1, 3, 3, 5), (1, 3, 1, 2), (5, 6, 3, 5), (1, 3, 6, 7)]          # window and torn panels: columns, rows
    for i0, i1, j0, j1 in cells: mk[i0:i1, j0:j1] = False
    lo = np.ones_like(mk); lo[1:3, 3:5] = False                                       # far off only the middle hole stays open
    kw = dict(mask=mk, mask_low=lo, fill_lod=2, crease=34, dens=1.1, wh=(lw, lh), **k_); a = K.grid(P, 'doorskin', q, T=T, out=(0, 1, 0), sg=g, **kw); b = K.grid(Q, 'leafin', q, T=T, out=(0, -1, 0), sg=gi, **kw)
    def smooth(P):
        """the leaf's own normals, one field for its panels and for the patches round the holes"""
        d = P - [xc, 0, zc]; u, v = d[:, 0] * np.cos(tl) - d[:, 2] * np.sin(tl), d[:, 0] * np.sin(tl) + d[:, 2] * np.cos(tl); n = np.cross(place(u, v + 2.) - place(u, v - 2.), place(u + 2., v) - place(u - 2., v)); return n / np.linalg.norm(n, axis=1, keepdims=True)
    K.smooth = [(a, smooth), (b, smooth)]
    e = lambda A: np.vstack([A[:, 0], A[-1, 1:], A[-2::-1, -1], A[0, -2::-1]]); it = K.grid(np.stack([e(P), e(Q)], 1), 'torn', q, lod=1, crease=40, out=('c', P.reshape(-1, 3).mean(0)), **k_)
    for h, (i0, i1, j0, j1) in enumerate(cells):
        if h:                                                         # the others are painted on: a tiny quad out of sight brings their dark texels
            c_ = np.array([-66. - 6 * h, 44., ZF - .45]); e1, e2 = np.array([.15, 0, 0]), np.array([0, 0, .15]); f_ = K.part(seed=8, burnt=0, fill=3, fxz=1, fc=((gx[i1] - gx[i0]) / 2, (gz[j1] - gz[j0]) / 2)); pc = place((gx[i0] + gx[i1]) / 2, (gz[j0] + gz[j1]) / 2); K.parts[f_]['fp'] = pc
            for I_, sy_ in ((a, 1), (b, -1)): K.raw(np.array([c_ - e1 - e2, c_ + e1 - e2, c_ + e1 + e2, c_ - e1 + e2]), [(0, 1, 2), (0, 2, 3)], [T[i0, j0], T[i1, j0], T[i1, j1], T[i0, j1]], None, f_, None, chart=I_['chart'], lod=0, out=(0, sy_, 0))
        m = 5 if h in (0, 2) else 4; n_ = 4 * m; m0 = K.mark(); pane(K, a, lambda i, j: _bil(P, i, j), i0, i1, j0, j1, q, inset=(.02, .03), r=.75, m=m, inner=b, inner_off=.9, mirror=False, lod=1, frame=False, open_=True, jag=L.ragged(n_, 31 + h, .82, 1.0, .3)); A, B = K.items[m0:m0 + 2]
        if h == 0: K.items += [dict(I_, lod=3, minlod=2, hard_i=(0, 3, 5, 10, 13, 15)) for I_ in (A, B)]
        cu = r.uniform(-.3, 1.3, n_) * np.where(r.rand(n_) < .35, 2.6, 1.); cu = np.r_[cu, cu[:1]][:, None] * [0, -1., 0]; o, u = A['P'][:, 1] + cu, B['P'][:, 1] + cu; f = .72
        for I_ in (A, B): I_['P'], I_['T'] = np.stack([I_['P'][:, 0], lerp(I_['P'][:, 0], I_['P'][:, 1], f)], 1), np.stack([I_['T'][:, 0], lerp(I_['T'][:, 0], I_['T'][:, 1], f)], 1)
        G = np.stack([A['P'][:, 1], o, u, B['P'][:, 1]], 1); G = G[:, [0, 1, 3]] if h not in (0, 2) else G; R_ = K.grid(G, 'torn', q, lod=1, crease=60, dens=1.2, **k_); D = np.zeros(G.shape) + [0, 1., 0]; D[:, 1:] = [0, -1., 0]; _face(R_, D)                 # the lip: bare metal, bent in
    # pressed stiffeners on the inside, the door's edge channel; hangers, the bent rail end, lever
    bar = lambda pts, w, th, lod=1: K.strap(place(*np.array(pts, float).T, -.4), w, th, 'zflange', q, up=(0, -1, 0), sides='tlr', lod=lod, dens=.9, **k_)
    bar([(3.4, v) for v in (-38, -13, 4, 22, 37)], 5.4, 2.2); bar([(u, -13.4) for u in (-34, -14, .7)], 3.6, 1.8); bar([(u, -13.4) for u in (6.1, 20, 34)], 3.6, 1.8); bar([(u, 22.4) for u in (-34, -14, .7)], 3.6, 1.8, 0); bar([(u, 22.4) for u in (6.1, 20, 34)], 3.6, 1.8, 0)
    for u in (-31., 32.6): bar([(u, v) for v in (-38, -13, 4, 22, 36)], 3.2, 1.5)
    for v in (-37.3, 38.8): bar([(u, v) for u in (-30, -14, 3, 20, 32)], 2.6, 1.4, 0)
    for u, z in ((-22, 104.9), (22, 104.7)): c = place(u, 39.); K.strap([c + [0, -.5, 0], c * [1, 0, 1] + [0, 67.2, 3.4 - .02 * u], [c[0], 66.4, z]], 2.4, .35, 'alub', q, up=(0, 1, 0), lod=0, **k_); K.lathe([(0, -.9), (1.5, -.9), (1.5, .3), (0, .3)], 'alub', q, (c[0], 66.6, z + .8), (0, 1, 0), sides=8, out=('c', (c[0], 66.3, z + .8)), lod=0, **k_)
    c = place(-30.5, -6., -1.8); K.box(c + [-1.5, -.7, -2.6], c + [1.5, 0, 2.6], 'alub', q, bev=.2, lod=0, **k_); K.tube([c + [0, -.6, 0], c + [.2, -2., .2], c + [2.5, -2.4, -3], c + [6, -2.2, -7.4]], [.7, .65, .55, .6], 'alub', q, sides=6, lod=0, **k_)
    c = place(-29., -7., .9); K.box(c + [-3, -.8, -2], c + [3, .15, 2], 'winring', q, bev=.12, lod=0, skip='-y', **k_)
    K.shade = K.grid(place(np.array([[24., 24], [26, 26]]), np.array([[-30., -28], [-30, -28]]), -.6), 'shade', q, out=(0, -1, 0), lod=0, dens=.5, **k_)['chart']
    # the sill below it: tread crushed down, its skin rolled up in front of the leaf
    x = np.array([-231., -222, -213, -204, -194, -183, -172, -161]); h = np.array([24.2, 23.6, 21.5, 19.6, 20.8, 22.5, 21., 19.4]); V = np.stack([np.stack([x, y + dy * np.sin(x * .3 + i), lerp(np.full(8, 17.2), h, f)], 1) for i, (y, dy, f) in enumerate(((74.6, 0, 0), (73.4, .5, .55), (71.4, .7, 1.), (69.4, .5, .72)))], 1); thin(K, V, 'torn', q, th=.15, out=(0, 1, .4), lod=1, dens=.9, crease=30, **k_)


def _rags(K):
    """what still hangs at the burnt end: scraps of the roof between the last hoop and the hole, a length of frame dangling from hoop 27, and the
    burst fuel line along the outside under the wing"""
    p = K.part(seed=44, burnt=1); r = np.random.RandomState(9); k_ = dict(atlas='int')
    for side, ss, xa in ((-1, (199., 206, 213, 220, 227), (336, 330.5, 326, 321, 328)), (1, (231., 237, 243, 249), (309, 318, 327, 336))):
        n = len(ss); ss, xa = np.array(ss), np.array(xa, float); S = np.repeat(ss[None], 4, 0); X = lerp(xa[None], np.full((1, n), 341.), np.array([0, .4, .75, 1])[:, None]); X[-1] += r.uniform(-2.5, .3, n); d = -2.2 - 1.4 * np.sin((X - 318) * .16) - 1.2 * r.rand(4, n); P = wall(X, S, side, 0.) + np.stack([0 * d, 0 * d, d - 1.6 * sstep(338, 316, X)], -1); thin(K, P, 'torn', p, th=.16, lod=2, out=(0, 0, 1), dens=1., crease=35, **k_)
    x = FR[27] + 1.6; V = np.array([(x, -23.6, 125.6), (x + 1.5, -26.6, 116), (x + 2.6, -24.4, 106), (x + 4.6, -23.4, 97.5), (x + 3.6, -25.4, 91.5)]); W = np.array([(.3, 1, .1), (.55, .8, 0), (.85, .5, 0), (.95, -.1, 0), (.7, -.6, 0.)]); W /= np.linalg.norm(W, axis=1, keepdims=True); a, b = V - W * 2.6, V + W * 2.6; n = np.cross(W, np.gradient(V, axis=0)); n /= np.linalg.norm(n, axis=1, keepdims=True); c = b + n * 2.0
    for u, v, m in ((a, b, 'zframe'), (b, c, 'zflange')): thin(K, np.stack([u, v], 1), m, p, th=.14, lod=2 if m == 'zframe' else 1, crease=30, **k_)
    _snapped(K, a[-1], b[-1], c[-1], V[-1] - V[-2], p, r)
    x = np.array([26., 48, 74, 102, 130, 156, 183]); z = np.array([112.8, 109.8, 108.6, 109.4, 107.6, 109., 104.5]); y = -78.2 + .5 * np.sin(x * .07); K.tube(np.stack([x, y, z], 1), 1.0, 'alub', p, sides=4, lod=1, **k_)
    for x_ in (39., 88, 144): z_ = float(np.interp(x_, x, z)); c = wall(x_, sz(z_ - 1), -1, 0.); K.strap([c + [0, .3, 0], [x_, -78.3, z_ - 1.1], [x_, -79.0, z_ + .9]], 2.0, .3, 'zflange', p, up=(0, 0, 1), lod=0, **k_)


def _inward(it, c):
    """flip for a jamb: its faces look at the opening's middle"""
    P = it['P']; n = np.cross(P[1:, :-1] - P[:-1, :-1], P[:-1, 1:] - P[:-1, :-1]); m = (P[1:, 1:] + P[:-1, :-1]) / 2; d = (c - m) * [1, 0, 1]; w = np.abs(n[..., 1]) < .5 * np.linalg.norm(n, axis=2); return bool((n * d).sum(2)[w].sum() < 0)


def _shutdoor(K):
    """the closed twin on the -y side. Outside: rain gutter, hinge knuckles, a recessed handle (its outline is a hatch of the skin). Inside:
    a pressed jamb, the leaf with its stiffeners round the window, lever, hinges and placard"""
    p = K.part(seed=9, burnt=0, side=-1); f = lambda x, z, o: wall(x, sz(z), -1, o); k_ = dict(atlas='int')
    x = np.linspace(-236, -154, 6); K.strap(np.array([f(a, 107.5, .1) for a in x]), 1.0, 1.0, 'doubler', p, up=np.array([nrm(a, sz(107.5), -1) for a in x]), lod=1)
    for z in (30, 61, 94): c = f(-232., z, .5); K.tube([c - [0, 0, 3.4], c + [0, 0, 3.4]], .75, 'alub', p, sides=5, lod=0, **k_)
    c = f(-166., 56., .1); K.box(c + [-4, -.18, -2.4], c + [4, .1, 2.4], 'winring', p, bev=.15, lod=0, skip='+y', **k_); K.tube([c + [-2.6, -.2, 0], c + [-2.4, -1.0, 0], c + [2.4, -1.0, 0], c + [2.6, -.2, 0]], .35, 'alub', p, sides=6, lod=0, **k_)
    q = K.part(seed=8, burnt=0, ribbed=1, wear=[(-166, 73, 54, 13, .8), (-195, 73, 18, 26, .7)]); pt = lambda l, o: wall(l[:, 0], np.interp(l[:, 1], _z, _s), -1, o); A, B = _dloop(-4.2, 7.), _dloop(-.2, 5.2); c = wall(-195., sz(61.), -1, 0)
    P = np.stack([pt(A, IN - .05), pt(A, -3.7 - ID), pt(B, -3.7 - ID), pt(B, -1.8 - ID)], 1); it = K.grid(P, 'zflange', q, lod=1, crease=40, dens=.9, **k_); e = np.stack([A[:, 0] - c[0], 0 * A[:, 0], A[:, 1] - 61.], 1); _face(it, np.stack([e, 0 * e + [0, 1, 0], 0 * e + [0, 1, 0], -e], 1))
    xs, ss = np.array([DOOR[0], -204, -186, DOOR[1]]), np.r_[sz(18), 116, sz(66), sz(84), 168, sz(104)]; X, S = np.meshgrid(xs, ss, indexing='ij'); mk = np.ones((3, 5), bool); mk[1, 2] = False; sf = lambda a, b: wall(np.interp(a, np.arange(4), xs), np.interp(b, np.arange(6), ss), -1, -1.95 - ID)
    lf = K.grid(wall(X, S, -1, -1.95 - ID), 'leafin', q, mask=mk, lod=0, dens=1.1, out=(0, 1, 0), **k_); pane(K, lf, sf, 1, 2, 2, 3, q, inset=(.16, .16), r=1.0, m=3, mirror=False, lod=0, frame=False, open_=True)
    for u in (-212.5, -177.5): V = wall(np.full(5, u), np.r_[sz(24), 116, sz(66), sz(84), sz(98)], -1, -1.9 - ID); K.strap(V, 3.0, 1.1, 'zflange', q, up=(0, 1, 0), sides='tlr', lod=0, dens=.8, **k_)
    for z in (40., 96.5): V = wall(np.array([-227., -163.]), sz(z), -1, -1.9 - ID); K.strap(V, 3.0, 1.35, 'zflange', q, up=(0, 1, 0), sides='tlr', lod=0, dens=.8, **k_)
    c = wall(-166., sz(56.), -1, -1.95 - ID); K.box(c + [-2.2, 0, -3.4], c + [2.2, .8, 3.4], 'alub', q, bev=.25, lod=0, skip='-y', **k_); K.tube([c + [0, .6, 0], c + [0, 2.2, 0]], .9, 'alub', q, sides=8, lod=0, **k_); K.tube([c + [.4, 2.2, .3], c + [-3, 2.6, -1.4], c + [-9.5, 2.9, -3.6]], [.65, .55, .7], 'alub', q, sides=6, lod=0, **k_)
    for z in (30, 61, 92): c = wall(-233.2, sz(z), -1, -3.7 - ID); K.box(c + [-3.0, -.1, -2.6], c + [3.6, .55, 2.6], 'alub', q, lod=0, skip='-y', **k_); K.tube([c + [1.2, .65, -2.9], c + [1.2, .65, 2.9]], .6, 'alub', q, sides=5, lod=0, **k_)
    for m, xc, z, w, h in (('exit', -195., 89.2, 17., 5.), ('placard', -195., 52., 9., 5.)): V = np.array([[wall(xc + a, sz(z + b), -1, -2.2 - ID) for b in (-h / 2, h / 2)] for a in (-w / 2, w / 2)]); K.grid(V[::-1], m, q, lod=0, dens=2., out=(0, 1, 0), **k_)


def _pod(K):
    """where the main-gear fairings were: a bolted flange with rags of the fairing's skin, a primed bay with the broken ends of the gear beams"""
    a0, a1, b0, b1 = K.pod[0][0], K.pod[0][-1], SB, sz(18)
    for side in (1, -1):
        p = K.part(seed=14, burnt=1, side=side, pod=1); g = K.sg(); f = lambda x, s, o: wall(x, s, side, o); r = np.random.RandomState(31 + side); gx, hx, h0, h1 = K.pod[0], K.pod[0][1:-1], K.pod[1][0], K.pod[1][-1]; gs = np.r_[b0, K.pod[1], b1]; X, S = np.meshgrid(gx, gs, indexing='ij'); c = f((a0 + a1) / 2, (b0 + b1) / 2, 0); mk = np.ones((len(gx) - 1, 4), bool); mk[1:-1, 1:3] = False
        k = K.__dict__.setdefault('_podc', {}); it = K.grid(f(X, S, .62), 'podbay', p, sg=g, lod=2, mask=mk, fill_lod=1, chart=k.get(0), atlas='int', dens=.8); k[0] = it['chart']; _face(it, nrm(X, S, side)); fl = K.part(seed=3, fill=3); e = f(75., 75.5, -15.); K.raw(e + np.array([[0, 0, 0], [.2, 0, 0], [.2, 0, .2], [0, 0, .2]]), [(0, 1, 2), (0, 2, 3)], [((gx[i] - a0) / (a1 - a0), it['T'][0, j, 1]) for i, j in ((1, 1), (-2, 1), (-2, 3), (1, 3))], None, fl, None, chart=k[0], lod=0, out=(0, side, 0))
        T_, B_ = f(hx, h1, .6), f(hx, h0, .6); ti, bi = T_ * [1, 1, 0] + [0, -side * 17, 9.3], B_ - [0, side * 13, 5.5]; W = np.stack([T_, ti, bi, B_], 1); it = K.grid(W, 'podwell', p, lod=0, chart=k.get(2), atlas='int', crease=30, dens=.8); k[2] = it['chart']; _face(it, np.stack([[0, 0, -1.], [0, side, 0], [0, side, 0], [0, 0, 1.]])[None].repeat(len(hx), 0))
        for i, o in ((0, 1), (-1, -1)): it = K.grid(np.stack([W[i][:2], W[i][3:1:-1]], 1), 'podwell', p, lod=0, atlas='int', out=(o, 0, 0), dens=.6)
        rim = np.array([(x, b0) for x in np.linspace(a0, a1, 8)] + [(a1, s) for s in np.linspace(b0, b1, 5)[1:]] + [(x, b1) for x in np.linspace(a1, a0, 8)[1:]] + [(a0, s) for s in np.linspace(b1, b0, 5)[1:]]); cen = np.array([(a0 + a1) / 2, (b0 + b1) / 2]); q = rim - cen
        ring = lambda e, o: f(cen[0] + q[:, 0] * (1 + e / 53), cen[1] + q[:, 1] * (1 + e / ((b1 - b0) / 2)), o); P = np.stack([ring(2.2, 0), ring(2.2, 1.0), ring(-1.2, 1.0), ring(-1.2, .5)], 1); it = K.grid(P, 'flange', p, lod=1, chart=k.get(1), atlas='int', crease=40); k[1] = it['chart']; n = nrm(cen[0] + q[:, 0], cen[1] + q[:, 1], side); _face(it, np.stack([n] * 4, 1))
        # rags of the fairing left under the flange, standing off the hull
        for x, w, l, cu in ((32, 17, 5, 50), (84, 22, 6, 38)):
            m = 4; xx = np.linspace(x - w / 2, x + w / 2, m); n = nrm(xx, np.full(m, b1), side); u = f(xx, np.full(m, b1 - 3), 0) - f(xx, np.full(m, b1), 0); u /= np.linalg.norm(u, axis=1, keepdims=True); a = f(xx, np.full(m, b1), .72); ln = l * r.uniform(.5, 1.1, m); t = np.radians(cu); V = np.stack([a - u * 1.2, a, a + (u * np.cos(t * .5) + n * np.sin(t * .5)) * ln[:, None] * .5, a + (u * np.cos(t * .8) + n * np.sin(t * .8)) * ln[:, None]], 1); thin(K, V, 'rag', p, th=.15, lod=0, atlas='int', out=n.mean(0))
        for x, s, l in ((47, 74, 2.6), (73, 75, 3.4), (98, 74, 2.0)):                                          # broken gear beams with their end plates
            n = nrm(x, s, side); c = f(x, s, 0); R = geo.look_frame(n); K.box((-15, -2.3, -2.6), (l, 2.3, 2.6), 'torn', p, R=R, t=c, lod=1, atlas='int', skip='-x'); K.box((-6, -3.6, -4), (-5.3, 3.6, 4), 'flange', p, R=R, t=c, lod=0, atlas='int')
        for x, s in ((60, 82), (64, 82), (92, 81)): n = nrm(x, s, side); c = f(x, s, 0); K.tube([c - n * 12 + [0, 0, 1], c + n * 1.4, c + n * 2.2 + [1.6, 0, -1.4]], .45, 'cable', p, sides=3, lod=0, atlas='int')


def _floor(K):
    """aluminium plank floor on beams; the cups of the tie-down rings are painted, a third of the rings are real"""
    p = K.part(seed=20, burnt=1, silt=1, lines=[dict(ax='x', at=np.arange(-300, 341, 80.), al='y', st='gap', sp=4, r=.55, w=.2), dict(ax='y', at=[-42, -21, 0, 21, 42], al='x', st='lap', sp=8, r=.55)]); r = np.random.RandomState(4)
    gf = K.sg(); xs = np.r_[0, -290, -150, 0, 150, 260, 1.]; y = np.linspace(-1, 1, 9); xe, xb = 342 - 6 * r.rand(9) ** 1.5, -347.5 + 7 * r.rand(9) ** 1.5; X = np.stack([xb] + [np.full(9, x) for x in xs[1:-1]] + [xe]); hw = (girth(X[:, 4], atz(X[:, 4], ZF - 2.))[0] - 1.).clip(0, 64.5); P = np.stack([X, y[None] * hw[:, None], np.full(X.shape, ZF)], -1)
    for a, b, u0, u1 in ((0, 2, -340, -150), (2, 3, -150, 0), (3, 4, 0, 150), (4, 6, 150, 340)): sl = np.s_[a:b + 1]; T = np.stack([(X[sl] - u0) / (u1 - u0), np.repeat(y[None] * .5 + .5, b - a + 1, 0)], -1); K.grid(P[sl], 'floor', p, T=T, out=(0, 0, 1), atlas='int', dens=1.03, wh=(u1 - u0, 129), sg=gf)
    q = K.part(seed=21, burnt=1); k_ = dict(atlas='int', dens=.4); K.grid(P[[0, 1]] - [0, 0, 2.2], 'zinc', q, out=(0, 0, -1), lod=1, **k_); K.grid(P[[-2, -1]] - [0, 0, 2.2], 'zinc', q, out=(0, 0, -1), lod=1, **k_)
    for i, o in ((0, -1), (-1, 1)): K.grid(np.stack([P[i], P[i] - [0, 0, 2.2]], 1), 'torn', q, out=(o, 0, 0), atlas='int')
    # gutter between the floor and the hull, with the seat rail on it
    for s in (-1, 1):
        x = np.r_[-338, -315, -291.6, -232, -158, -70, 0, 70, 160, 260, 338]; a = np.stack([x, s * np.interp(x, X[:, 4], hw), np.full(len(x), ZF - .09)], 1); b = skin(x, atz(x, ZF), s, -1.4); b[:, 2] = ZF - .1; K.grid(np.stack([a, b], 1), 'zinc', q, out=(0, 0, 1), atlas='int', lod=3, dens=.8); K.strap(a + [0, s * .9, 0], 2.2, .9, 'zflange', q, atlas='int', lod=1, sides='tlr', dens=.7)
    for yb in (-46, -16, 16, 46):
        for a, b in ((-336, -296), (292, 334)): u0, u1 = a + 4 * r.rand(), b + 6 * r.rand(); K.strap([(u0, yb, -6.8), (u1, yb, -6.8)], .5, 16.4, 'zinc', q, sides='lr', atlas='int', lod=1, dens=.4); K.strap([(u0, yb, -6.8), (u1, yb, -6.8)], 3.4, .4, 'zinc', q, sides='tb', ends=False, atlas='int', lod=1, dens=.4)
    for x in (-326, -303, 303, 326): K.box((x - .4, -60, -7), (x + .4, 60, 9.6), 'zinc', q, atlas='int', lod=1, dens=.3, taper=lambda v: v * [1, 1, 1] - np.stack([0 * v[..., 0], np.where(v[..., 2] < 0, np.sign(v[..., 1]) * 10, 0), 0 * v[..., 0]], -1))
    for a, b, o in ((-332, -290, -1), (330, 288, 1)):                                            # LOD2 and 3: one dark box stands for the beams
        for V, u in (([[(a, -50, -12), (a, 50, -12)], [(a, -58, ZF - 2), (a, 58, ZF - 2)]], (o, 0, 0)), *(([[(a, s * 50, -12), (b, s * 50, -12)], [(a, s * 58, ZF - 2), (b, s * 58, ZF - 2)]], (0, s, 0)) for s in (-1, 1))): K.grid(np.array(V, float), 'shade', q, out=u, atlas='int', chart=K.shade, minlod=2)
    sh = {}; g = K.part(seed=22, burnt=1); k = 0
    for i, x in enumerate(np.arange(-330 + 20, 330, 40.)):
        for y0 in (-53.5, -32.5, -11.5, 11.5, 32.5, 53.5):
            k += 1; u = r.rand()
            if u > .085 or x > 290 or abs(y0) > 50 and x < -150: continue
            th = np.linspace(0, 2 * np.pi, 9) + np.pi / 8; o = lambda R, z: np.stack([x + R * np.cos(th), y0 + R * np.sin(th), np.full(9, ZF + z)], 1)
            it = K.grid(np.stack([o(3.6, .0), o(2.65, .26)], 1), 'ringlip', g, chart=sh.get(0), atlas='int', lod=0, crease=35); sh[0] = it['chart']; _face(it, np.broadcast_to([0, 0, 1.], it['P'].shape))
            a, tl = r.uniform(0, 6.3), np.radians(r.choice([4, 6, 28, 55])); R = geo.rot('z', np.degrees(a)) @ geo.rot('y', -np.degrees(tl)); t2 = np.radians(np.linspace(-75, 255, 6)); D = np.stack([1.9 + 1.7 * np.sin(t2) * 1., 1.7 * np.cos(t2), 0 * t2], 1); it = K.tube(D @ R.T + [x - 1.5 * np.cos(a), y0 - 1.5 * np.sin(a), ZF + .34], .33, 'alub', g, sides=3, caps=False, lod=0, atlas='int', **({'chart': sh[1]} if 1 in sh else {})); sh[1] = it['chart']


def _seats(K):
    """red nylon troop benches on the -y wall, each run one frame and one cloth: x -120..20 still stands; x 60..230 has come off the wall at
    its front end, the tube bent and on the floor, the cloth torn"""
    c = K.part(seed=30, burnt=1); g = K.part(seed=31, burnt=1); r = np.random.RandomState(8); k_ = dict(atlas='int')
    for run, (x0, x1) in enumerate(((-120., 20.), (60., 230.))):
        if run == 0: rail = lambda x: np.stack([x, 0 * x - 67.9, 0 * x + 58.6], -1); back = lambda x: np.stack([x, 0 * x - 67.0, 0 * x + 31.8], -1); tube = lambda x: np.stack([x, 0 * x - 54.4, 0 * x + 31.6], -1)
        else:
            u = lambda x: np.clip((x - 128) / 102, 0, 1); bend = lambda x: 2.2 * np.sin((x - 60) * .055)
            rail = lambda x: np.stack([x, -67.9 + 4 * u(x) ** 2, 57 - 38 * u(x) ** 1.25], -1); back = lambda x: np.stack([x, -67.0 + 6 * u(x), 31 - 17.6 * sstep(100, 200, x)], -1); tube = lambda x: np.stack([x, -52.5 + bend(x) * .8, 13.15 + (18.4 * sstep(92, 60, x)) + .5 * np.abs(bend(x)) * (x > 92)], -1)
        xt = np.linspace(x0 - 1.5, x1 + 1.5, 4 if run == 0 else 12); K.tube(tube(xt), .8, 'alub', g, sides=6, lod=1, **k_); K.tube(rail(xt), .7, 'alub', g, sides=5, lod=1, **k_); K.tube(back(xt) - [0, .5, .3], .55, 'alub', g, sides=5, caps=False, lod=0, **k_)
        # the cloth: one sheet, over the front tube and back under it; run 1 has two real rips
        n = int((x1 - x0) / 10); x = np.linspace(x0, x1, n + 1); leg = (x - x0) / (x1 - x0) * (4 if run == 0 else 5); B, T = back(x), tube(x); rows = []
        for v in (0, .28, .58, .86): q = lerp(B, T + [0, -.2, .8], v); q[:, 2] -= (1.6 + 1.7 * np.abs(np.sin(np.pi * leg)) + (3.5 * r.rand(n + 1) if run else 0)) * np.sin(np.pi * v) ** .8 + .35 * np.sin(x * .9) * np.sin(np.pi * v); rows.append(q)
        for a in (70, -30): rows.append(T + np.array([0, np.cos(np.radians(a)), np.sin(np.radians(a))]) * 1.05)
        rows.append(T + np.array([0, -1.6, -1.35])); P = np.stack(rows, 1)
        if run: P[..., 2] = np.maximum(P[..., 2], ZF + .45)
        mk = np.ones((n, len(rows) - 1), bool)
        if run: mk[5:7, 0:2] = False; mk[6:8, 1:3] = False; mk[12:14, 1:4] = False; mk[n - 1, 2:] = False
        thin(K, P, 'nylon', c, th=.12, out=(0, 0, 1), mask=mk, mask_low=mk, fill_lod=9, lod=1, dens=1.1, **k_)
        # the back: webbing sewn at the crossings, looped over the rail, down to the seat's rear edge
        shw, shl = {}, {}; xv = np.arange(x0 + 4, x1, 8.2); w = lambda q, f: lerp(rail(q), back(q), f) + np.stack([0 * q, .9 + .8 * np.sin(np.pi * f) + 0 * q, 0 * q], -1)
        for i, a in enumerate(xv):
            if run and r.rand() < .32: a_ = np.array([a]); f1 = r.uniform(.25, .7); V = np.vstack([rail(a_) + [0, 0, .85], w(a_, .2), w(a_, f1) + [0, 1.5 * r.rand(), 0], w(a_, f1) + [r.uniform(-3, 3), 2.5, -4]])
            else: a_ = np.array([a]); V = np.vstack([rail(a_) + [0, 0, .85], w(a_, .12), w(a_, .5) + [r.normal(0, .3), 0, 0], back(a_) + [0, 2.0, -.2]])
            V[:, 2] = np.maximum(V[:, 2], ZF + .5); q = rail(np.array([a]))[0]; h = np.radians([-15, 65, 140, 215]); lp = q + np.stack([0 * h, .95 * np.cos(h), .95 * np.sin(h)], 1); K.strap(np.vstack([lp, V[1] + [0, -.2, 1.2]]), 1.95, .02, 'web', c, up=np.array([*(lp - q), [0, -1, 0]]), sides='t', ends=False, share=shl.setdefault(int(np.searchsorted([140, 165, 190, 210], a)), {}), lod=0, dens=1.1, **k_)      # sewn back on itself round the tube
            V[0] = q + [0, .86, -.25]; K.strap(V, 1.9, .14, 'web', c, up=(0, 1, .05), sides='t', ends=False, share=shw.setdefault(int(np.searchsorted([150, 174, 198], a)), {}), lod=1, dens=1.1, **k_)
        for f in ((.22, .48, .74) if run == 0 else (.26, .66)):
            xh = np.r_[xv[0] - 1.05, xv[2:-2:2], xv[-1 if run == 0 else -2 - int(3 * f)] + 1.05]; V = w(xh, f) + np.stack([0 * xh, .72 + .12 * np.sin(xh), -.5 * np.abs(np.sin(xh * .45))], 1)
            for e, o in ((0, 1), (-1, -1)): K.strap([V[e] + [0, -.35, 0], V[e] + [-o * .12, .26, 0], V[e] + [o * 2.3, .30, 0]], 1.95, .06, 'web', c, up=(0, 1, 0), sides='t', ends=False, lod=0, dens=1.1, **k_)      # folded round the last upright and sewn
            K.strap(V, 1.9, .14, 'webh', c, up=(0, 1, .05), sides='t', ends=False, lod=1, dens=1.1, **k_)
        for i, a in enumerate(np.linspace(x0 + .8, x1 - .8, 5 if run == 0 else 6)):                             # legs with stud feet; the fallen run's lie folded
            f = tube(np.array([a]))[0]; b = np.array([a, f[1] - 2.4, ZF + .5]) if run == 0 or i == 0 else np.array([a + 13 * (-1) ** i, f[1] - 7, ZF + .7])
            K.tube([f, b], .6, 'alub', g, sides=6, caps=False, lod=1, **k_)
            if run == 0: K.lathe([(.6, .9), (1.4, .5), (1.6, 0)], 'alub', g, (b[0], b[1], ZF), (0, 0, 1), sides=7, out=('c', (b[0], b[1], ZF - 2)), lod=0, **k_); K.box((a - .9, -73.8, 57.4), (a + .9, -67.6, 60), 'zflange', g, lod=0, dens=.6, **k_)
        for i, a in enumerate(np.linspace(x0 + 10, x1 - 14, 6 if run == 0 else 4)):                             # lap belts
            z = lambda q, v: lerp(back(np.array([q]))[0], tube(np.array([q]))[0], v) + [0, 0, .25 + (0 if run == 0 else 1.2)]; o = r.uniform(-2, 2); V = np.array([back(np.array([a]))[0] + [0, .8, .6], z(a + o * .4, .35) + [0, 0, -.9], z(a + o, .75) + [0, 0, -.3], tube(np.array([a + o]))[0] + [0, .7, 1.3], tube(np.array([a + o * 1.2]))[0] + [0, 1.6, -4 - 3 * r.rand()]]); V[:, 2] = np.maximum(V[:, 2], ZF + .7)
            K.strap(V, 1.7, .16, 'beltw', c, up=(0, .25, 1), sides='t', ends=False, lod=0, **k_); b = V[-1] + [0, .1, -.3]; K.box(b + [-1.25, -.12, -2.6], b + [1.25, .22, .2], 'alub', g, lod=0, **k_); K.box(b + [-.75, .2, -1.7], b + [.75, .5, -.5], 'torn', g, lod=0, skip='-y', **k_); K.strap([b + [0, 0, -2.4], b + [.2, .3, -4.6]], 1.6, .12, 'beltw', c, up=(0, 1, 0), sides='t', ends=False, lod=0, **k_)


def _fitout(K):
    """what a transport's hold carries on its walls: quilted blankets, heater duct, line bundles, signal box, extinguisher bracket, first-aid
    pouches, placards. All of it within 6 u of the skin or above z 108, clear of where people walk"""
    b = K.part(seed=35, burnt=1); g = K.part(seed=36, burnt=1); r = np.random.RandomState(19); sh = {}; k_ = dict(atlas='int')
    walls = [(k, 1, 0) for k in (1, 2, 11, 14, 15, 18)] + [(k, -1, 0) for k in (1, 2, 3, 8, 11)] + [(k, s, 1) for s in (1, -1) for k in ((2, 5, 6, 9, 10, 14) if s > 0 else (1, 4, 7, 8, 11))]
    for k, side, roof in walls:                                       # bay k lies between frames k and k + 1
        s0, s1 = (206, 247) if roof else (sz(68) + r.uniform(-3, 2), sz(113)); x0, x1 = FR[k] + 2.6, FR[k + 1] - .6; nx, ns = 3, 3; u, v = np.linspace(0, 1, nx + 1), np.linspace(0, 1, ns + 1); U, V = np.meshgrid(u, v, indexing='ij'); X, S = lerp(x0, x1, U), lerp(s0, s1, V); pf = 1.0 * np.sin(np.pi * U).clip(0) ** .5 * np.sin(np.pi * V).clip(0) ** .4 + .25 * r.rand(*U.shape); P = wall(X, S, side, IN - .75 - pf); mode = r.rand()
        if mode < .45:                                                # its fasteners gave way: a corner or a whole edge hangs
            e = V[..., None] if not roof else (1 - V[..., None]); h = (e ** 2) * (np.ones_like(U) if mode < .15 else (U if r.rand() < .5 else 1 - U))[..., None]; P = P + h * (np.array([0, -side * 5.5, -13.]) if not roof else np.array([0, side * 2., -8.]))
        it = K.grid(P, 'quilt', b, chart=sh.get((roof, k % 3)), lod=1, dens=.75, out=tuple(-nrm((x0 + x1) / 2, (s0 + s1) / 2, side)), **k_); sh[roof, k % 3] = it['chart']
    # heater duct under the roof, crushed where the wing's beam came down
    x = np.r_[np.linspace(-312, 40, 8), 78, 98, 118]; th = np.linspace(0, 2 * np.pi, 9); P = np.zeros((9, len(x), 3))
    for j, a in enumerate(x): f = 1 - .62 * sstep(78, 112, a) - .30 * np.exp(-((a + 160) / 14) ** 2); y, z = 4.6 * np.cos(th) * (1.25 - .25 * f), 4.6 * np.sin(th) * f; P[:, j] = np.stack([np.full(9, a + 0.), -47 + y + .8 * np.sin(a * .03), 114.6 + z - 9 * sstep(60, 120, a) ** 2 - .6 * np.sin(a * .05)], 1)
    P[-1] = P[0]; it = K.grid(P, 'duct', g, lod=2, crease=50, dens=.9, **k_); _face(it, P - P.mean(0, keepdims=True)); Q = P * 1.; c = P.mean(0, keepdims=True); Q = c + (P - c) * .93; it = K.grid(Q[:, -3:], 'duct', g, lod=0, dens=.4, **k_); _face(it, -(Q - c)[:, -3:])
    for a in (-291.6, -221.7, -151.7, -81.7, -11.7, 58.3): K.strap([(a, -52.3, 112 + 0.), (a, -52.0, 118.6), (a, -46, 120.6), (a, -41.6, 118.2), (a, -41.8, 112)], 1.2, .25, 'alub', g, up=np.array([[0, -1, 0], [0, -1, .8], [0, 0, 1], [0, 1, .8], [0, 1, 0.]]), sides='tb', ends=False, lod=0, **k_)
    # four pipes and a loom along the +y wall over the door, clamped at every other frame
    sp = [sz(110) + d for d in (0, 1.7, 3.2, 4.9)]
    for i, s in enumerate(sp): e = (212, 236, 205, 226)[i]; x = np.linspace(-306, e, 7); P = wall(x, np.full(7, s), 1, -7.6); P[-1] += [0, -2 * i, -3 - 2 * i]; K.tube(P, (.55, .4, .55, .7)[i], ('alub', 'alub', 'pipe', 'cable')[i], g, sides=4, lod=1 if i in (0, 3) else 0, dens=.7, **k_)
    for k in range(3, 24, 2): c = wall(FR[k] + .9, sp[1] + .8, 1, -7.2); n = nrm(FR[k], sp[1], 1); t = np.cross([1., 0, 0], n); K.strap([c - t * 3.6 - n * .2, c + t * 3.6 - n * .2], 1.5, 1.0, 'cable', g, up=-n, sides='tlr', lod=0, dens=.6, **k_)
    # signal light box, interphone and handle by the door; conduit up to the loom
    f = lambda x, z, o: wall(x, sz(z), 1, o); m = K.part(seed=37, burnt=0, lamps_=1); c = np.array([-240.6, 69.4, 74.]); K.box(c + [-3, -2.4, -5], c + [3, 2.2, 5], 'boxgrey', m, bev=.35, lod=1, dens=1.4, **k_)
    for dz, mt in ((2.3, 'lampr'), (-2.0, 'lampg')): K.lathe([(1.75, 0), (1.75, .5), (1.35, 1.1), (0, 1.5)], mt, m, c + [0, -2.4, dz], (0, -1, 0), sides=8, out=('c', c + [0, 0, dz]), lod=0, **k_)
    K.tube([c + [0, 0, 5], c + [0, .3, 14], c + [2, 1.2, 26], c + [6, .6, 35]], .4, 'cable', m, sides=5, lod=0, **k_); K.tube([(-149, 71.8, 62), (-149, 66.6, 63), (-149, 66.6, 79), (-149, 71.8, 80)], .55, 'alub', m, sides=7, lod=0, **k_)
    c = np.array([-268., 67.5, 42.]); K.box(c + [-3.4, 0, -8], c + [3.4, 1.6, 8], 'boxgrey', m, bev=.2, lod=1, **k_)                                       # extinguisher bracket, bottle gone, one clamp open
    for dz, o in ((-5, 0), (4.4, 1)): K.strap(c + [[-3.1, 0, dz], [-3.6, -3, dz], [0, -5.4, dz], [3.6, -3, dz], [3.1, 0, dz]] if not o else c + np.array([[-3.1, 0, dz], [-3.8, -3, dz], [-2.2, -6, dz + .4], [1.6, -7.6, dz + 1.4]]), 1.3, .2, 'alub', m, up=np.array([[-1, 0, 0], [-1, -.4, 0], [0, -1, 0], [1, -.4, 0], [1, 0, 0.]])[:4 if o else 5], sides='tb', lod=0, **k_)
    for x, s, z in ((58.4, 1, 66), (35.0, -1, 88)): c = wall(x, sz(z), s, -FD - 2.05); K.box(c + [-5, -2.0, -4.5], c + [5, 2.0, 4.5], 'pouch', m, bev=1.0, lod=1, dens=1.4, **k_)
    for x, s, z, w, h in ((-243, 1, 90, 6, 4), (-150, 1, 90, 5, 7), (-118, -1, 96, 9, 3.2), (-11.7, 1, 60, 6, 4), (105, 1, 62, 9, 3.2)):   # placards: pale plates, marks too worn to read
        k = int(np.argmin(np.abs(FR + PITCH / 2 - x))); xc = FR[k] + PITCH / 2; q = np.array([[wall(xc + a, sz(z + b), s, IN - .6) for b in (-h / 2, h / 2)] for a in (-w / 2, w / 2)]); it = K.grid(q, 'placard', m, lod=0, dens=2., **k_); _face(it, -nrm(np.full((2, 2), xc), np.full((2, 2), sz(z)), s))
    # litter-strap brackets on the frames, a cargo strap with its ratchet on the floor, web scraps
    for k in (3, 13, 20):
        for s in (-1, 1):
            if s < 0 and k == 13 or s > 0 and 4 < k < 8: continue
            c = wall(FR[k] + 2.4, sz(92), s, -FD - .05); n = nrm(FR[k], sz(92), s); K.box((-.0, -1.1, -2.2), (1.0, 1.1, 2.2), 'alub', g, R=geo.look_frame(-n), t=c, lod=0, **k_)
    t = np.linspace(0, 1, 13); V = np.stack([-92 + 70 * t, 40 + 9 * np.sin(t * 7) * (1 - .4 * t), ZF + .35 + 1.6 * np.maximum(0, np.sin(t * 19)) ** 3], 1); up_ = np.stack([.25 * np.sin(t * 9), .2 * np.cos(t * 5), 1 + 0 * t], 1); K.strap(V, 1.9, .16, 'beltw', m, up=up_, sides='tb', ends=False, lod=0, **k_); e = V[-1]
    m0 = K.mark(); K.box((-4, -1.3, 0), (4, 1.3, .5), 'alub', m, lod=0, bev=.15, **k_); K.tube([(1.5, -1.5, 1.1), (1.5, 1.5, 1.1)], 1.0, 'alub', m, sides=8, lod=0, **k_); K.box((-5.5, -1.1, 1.1), (1.8, 1.1, 1.7), 'alub', m, lod=0, bev=.15, R=geo.rot('y', 12), **k_); K.xform(m0, geo.rot('z', 24), e + [3, 0, -.1])


def _overhead(K):
    """static-line cables on brackets, one snapped; control cables; looms that lie on the frames and hang through"""
    g = K.part(seed=38, burnt=1); r = np.random.RandomState(12); k_ = dict(atlas='int')
    for y in (-22, 22):
        a, e = FR[2], FR[23] if y > 0 else FR[19]; zc = lambda x: wall(x, sy(abs(y)), np.sign(y), -FD)[2]
        for x, o in ((a, 1), (e, -1)):
            if y < 0 and o < 0: continue
            z = zc(x); K.box((x - .3, y - 3.2, z - 3), (x + 2.2, y + 3.2, z + 1.6), 'zflange', g, lod=1, bev=.2, **k_); K.tube([(x + o * 1.0, y, z - 1.6), (x + o * 7.5, y, z - 2.2)], [.5, .75], 'alub', g, sides=6, lod=0, **k_)
        z0, z1 = zc(a) - 2.2, zc(e) - 2.2; x = np.linspace(a + 7, (e - 7) if y > 0 else 96, 8); t = (x - a) / (e - a); P = np.stack([x, np.full(8, float(y)), z0 + (z1 - z0) * t - 5 * 4 * t * (1 - t)], 1)
        if y < 0:
            P = np.vstack([P, [(118, -24, 101), (131, -30, 78), (139, -38, 46), (146, -44, 20), (152, -41, ZF + .4), (160, -33, ZF + .4), (158, -26, ZF + .5), (150, -27, ZF + 1.6)]])      # snapped at the front, curled up on the floor
            u_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; P = np.vstack([P[:7:3], PchipInterpolator(u_, P)(np.linspace(u_[7], u_[-1], 18))])
        K.tube(P, .32, 'wire', g, sides=3, lod=1, **k_)
        for x in (FR[8], FR[14]) + ((FR[20],) if y > 0 else ()): z = np.interp(x, P[:4, 0], P[:4, 2]) if y < 0 else np.interp(x, P[:, 0], P[:, 2]); zr = zc(x) - .2; K.strap([(x + .5, y, zr + .4), (x + .5, y, z - .6)], 1.3, .3, 'zflange', g, up=(1, 0, 0), sides='tb', ends=False, lod=0, **k_)
    # looms: down from a frame, sagging along to the next, ends frayed. The first four hang where the hulls expect them
    for i, (x, y, l) in enumerate(((-176, 6, 42), (-227, -20.5, 48), (158, -15, 36), (103, 38, 40))):
        k = int(np.argmin(np.abs(FR - x))); s = np.sign(y); zr = wall(FR[k], sy(abs(y)), s, -FD + .2)[2]; z = wall(x, sy(abs(y)), s, IN - .8)[2] if abs(FR[k] - x) > 6 else zr
        for j in range(3 if i < 2 else 2):
            o = np.array([.7 * np.cos(j * 2.1), .7 * np.sin(j * 2.1), 0]); h = l * (1, .76, .5)[j]; top = np.array([x, y, zr]) + o; p0 = np.array([FR[k] + (PITCH if x < FR[k] else -PITCH) * -1., y - s * 3, wall(FR[k], sy(abs(y)), s, -FD + .4)[2]]); w = r.normal(0, 1, (3, 2)) * 1.6; tie = np.array([x, y, zr]) - [*w[0], l * .3] if j == 0 else tie
            K.tube(np.vstack([p0 + o, lerp(p0, top, .5) + o - [0, 0, 2.6 + j], top, top - [*w[0], h * .3], top - [*(w[0] + w[1]), h * .65], top - [*(w[0] + w[1] + w[2]), h]]), [.5, .5, .5, .45, .4, .22], 'cable' if j != 1 else 'wirered', g, sides=3, caps=False, lod=1 if j == 0 else 0, **k_)
        K.strap([tie + [0, 0, .7], tie - [0, 0, .7]], 2.6, 1.2, 'cable', g, up=(1, 0, 0), lod=0, **k_)
    for i, (x, sd, y, l) in enumerate(((172.9, -1, 47, 20), (139.6, 1, 50, 17))):      # rags of burnt lining
        U, V = np.meshgrid(np.linspace(0, 1, 4), np.linspace(0, 1, 5), indexing='ij'); w = 13; top = wall(x + (U - .5) * w, sy(y), sd, IN - .7); P = top + np.stack([(U - .5) * -3 * V, -sd * 3 * V ** 2 + 1.6 * np.sin(U * 5 + i) * V, -V * l * (1 - .5 * np.abs(U - .35))], -1); thin(K, P, 'quilt', g, th=.3, lod=0, dens=.7, **k_)


def _cans(K):
    """ammunition cans where the old boxes stood (they are in the fitted hull): one closed, one on its side with the lid open, one burnt"""
    for k, (x, y) in enumerate(((-250, -20), (120, 30), (250, -34))):
        m0 = K.mark(); q = K.part(seed=60 + k, burnt=1, char=float(k == 2)); mt = 'can'; k_ = dict(atlas='int'); lid = (0, 158, 24)[k]
        K.box((-9, -5, 0), (9, 5, 7.6), mt, q, bev=.45, lod=2, skip='+z', dens=1.2, **k_)
        for s in (-1, 1): K.box((-9.25, s * 5.05 - .3, 6.3), (9.25, s * 5.05 + .3, 7.75), mt, q, lod=0, dens=.8, **k_)            # rolled rim
        for s in (-1, 1): K.strap([(-5.6, s * 5.0, 5.0), (5.6, s * 5.0, 5.0)], .8, .3, mt, q, up=(0, s, 0), lod=0, sides='tlr', dens=.8, **k_)
        if k: K.box((-8.6, -4.6, .5), (8.6, 4.6, 7.5), 'canin', q, lod=1, skip='+z', dens=.6, **k_); [it.update(flip=not it['flip']) for it in K.items[-5:]]
        m1 = K.mark(); K.box((-18.5, -5.3, -.15), (.3, 5.3, 1.35), mt, q, bev=.5, lod=2, dens=1.2, **k_); K.strap([(-13.6, 0, 1.3), (-13.2, 0, 2.2), (-5.4, 0, 2.2), (-5.0, 0, 1.3)], 1.3, .25, 'alub', q, sides='tblr', lod=0, **k_)
        for yy in (-3.4, 3.4): K.box((-.2, yy - 1, -.9), (.7, yy + 1, .9), 'alub', q, lod=0, **k_)
        K.xform(m1, geo.rot('y', lid), (9.1, 0, 7.6)); f = np.array([-9.0, 0, 0]); K.strap([(-9.1, 0, 2.2), (-9.9, 0, 4.4), (-9.9, 0, 7.4), (-9.3, 0, 8.2)], 2.4, .22, 'alub', q, up=(-1, 0, 0), lod=0, **k_)
        for yy in (-2.4, 2.4): K.tube([(-9.2, yy, 2.4), (-10.2, yy * .8, 5.4), (-9.6, yy * .8, 8.4)], .17, 'alub', q, sides=4, caps=False, lod=0, **k_)
        if k == 1: K.xform(m0, geo.rot('x', 90), (0, 4.5, 5.2)); K.xform(m0, geo.rot('z', 30), (x, y, ZF + .1))
        else: K.xform(m0, geo.rot('z', 30 * k + 15), (x, y, ZF))


# ---------------------------------------------------------------- wing structure, shared by the stub on the roof and the outer panel
def foil(q, ch, th):
    """closed section: q 0 (trailing edge, top) .. .5 (nose) .. 1 (trailing edge, below) -> chordwise offset from mid-chord (nose +), height"""
    q = np.asarray(q, float); a = np.abs(2 * q - 1); u = a ** 1.9; y = 5 * (.2969 * np.sqrt(u) - .126 * u - .3516 * u ** 2 + .2843 * u ** 3 - .1036 * u ** 4); return (.5 - u) * ch, np.where(q < .5, 1, -1) * y * 1.04 * th


def qof(d, ch, top=True): u = np.clip(.5 - np.asarray(d, float) / ch, 0, 1); a = u ** (1 / 1.9) / 2; return .5 - a if top else .5 + a      # the q of a chordwise offset
def fz(d, ch, th, top=True): return foil(qof(d, ch, top), ch, th)[1]


def ribweb(K, ds, zf, place, mat, part, share, r=.34, n=10, lod=1, both=True, **kw):
    """rib between the chordwise offsets ds: one cell per gap with a real flanged lightening hole. zf(d) -> (z low, z high), place(d, z) -> points"""
    t = np.linspace(-np.pi / 4, 7 * np.pi / 4, n + 1); c, s = np.cos(t), np.sin(t); k = np.maximum(np.abs(c), np.abs(s)); sq = np.stack([c / k, s / k], 1); ax = place(1., 0.) * 0
    for i, (a, b) in enumerate(zip(ds[:-1], ds[1:])):
        w = abs(b - a); lo, hi = zf((a + b) / 2); h = hi - lo; rr = min(r * w * 1.15, .36 * h, .42 * w)
        def cell(u, v): d = (a + b) / 2 + u * w / 2; l, g = zf(d); return d, (l + g) / 2 + v * (g - l) / 2
        O = np.stack(cell(sq[:, 0], sq[:, 1]), 1); I = np.stack([(a + b) / 2 + rr * c, (lo + hi) / 2 + rr * s], 1); P = np.stack([place(*O.T), place(*I.T)], 1); nn = np.cross(P[1, 0] - P[0, 0], P[0, 1] - P[0, 0]); nn /= np.linalg.norm(nn); F = np.stack([P[:, 1], P[:, 1] + nn * .7 - (P[:, 1] - P[:, 1].mean(0)) * .06], 1)
        T = np.stack([np.stack([(q[:, 0] - ds[0]) / (ds[-1] - ds[0]), (q[:, 1] + 12) / 24], 1) for q in (O, I)], 1); key = share.get(0); g = K.grid(P, mat, part, T=T, wh=(abs(ds[-1] - ds[0]), 24), chart=key, out=nn, lod=lod, **kw); share[0] = g['chart']
        if both: K.grid(P, mat, part, T=T, chart=g['chart'], out=-nn, lod=lod, **{k_: v for k_, v in kw.items() if k_ != 'dens'})
        f = K.grid(F, mat, part, chart=share.get(1), lod=0, crease=50, **kw); share[1] = f['chart']; _face(f, np.broadcast_to((P[:, 1].mean(0) - P[:, 1])[:, None], F.shape))


def spar(K, p0, p1, h0, h1, mat, part, up=(0, 0, 1.), cap=3.0, t=.35, brk=14., step=15., seed=0, lod=2, n=6, tear=False, **kw):
    """built-up spar p0 (inside) .. p1 (the break): web, angle caps, stiffeners, a row of bolts; the web is torn back at the break, the caps bent"""
    p0, p1, up = (np.asarray(v, float) for v in (p0, p1, up)); r = np.random.RandomState(seed); ln = np.linalg.norm(p1 - p0); d = (p1 - p0) / ln; sd = np.cross(d, up); tt = np.r_[0, .5 * (1 - brk / ln), 1 - brk / ln]; zz = np.linspace(-1, 1, n); H = lambda s: lerp(h0, h1, s) / 2
    x = np.concatenate([np.repeat((tt * ln)[:, None], n, 1), [ln - brk * r.uniform(.05, .85, n)]]); x[-1, 0] = x[-1, -1] = ln - brk * .45; W = p0 + x[..., None] * d + (zz[None] * H(x / ln))[..., None] * up; b = r.uniform(-2.2, 2.2); W[-1] += sd * b
    for o in (1, -1): _face(K.grid(W + sd * o * t / 2, 'sparweb', part, lod=lod, dens=.9, **kw), np.broadcast_to(sd * o, W.shape))
    for s in (1, -1):
        e = np.r_[0, .5, 1 - brk / ln * .6, 1.]; C = p0 + (e * ln)[:, None] * d + (s * H(e))[:, None] * up; C[-1] += up * r.uniform(-1.6, 1.6) + sd * r.uniform(-1.5, 1.5)
        K.strap(C - (up * .4 if s > 0 else 0), cap * 1.6, .4, 'zflange', part, up=up, lod=lod, dens=.8, **kw); K.strap(C + sd * .55 - up * s * cap * .5, cap * .8, .35, 'zflange', part, up=sd, sides='tb', ends=False, lod=1, dens=.6, **kw)
        if tear: _snapped(K, C[-1] - sd * cap * .8, C[-1] + sd * cap * .8, C[-1] + sd * .6 - up * s * cap * .9, C[-1] - C[-2], part, r, None)
    sh = {}
    for i, a in enumerate(np.arange(ln - brk - 3, ln * .3, -step)):
        for o in (1, -1): c = p0 + d * a + sd * o * t / 2; z = H(a / ln) - .5; K.strap([c - up * z, c + up * z], 1.5, .9, mat, part, up=sd * o, sides='tlr', ends=False, share=sh, lod=1 if o > 0 and i < 4 else 0, dens=.6, **kw)


# ---------------------------------------------------------------- centre wing on the roof
WX, WZ = 86.0, 141.0
def _wc(y): return np.interp(np.abs(y), [0, 60, 128], [134, 134, 128]), np.interp(np.abs(y), [0, 60, 128], [18.2, 18.2, 16.6])


def wingtop(y, q, off=0.):
    y, q = np.broadcast_arrays(np.asarray(y, float), np.asarray(q, float)); c, t = _wc(y); d, z = foil(q, c, t); d1, z1 = foil(np.clip(q + .004, 0, 1), c, t); d0, z0 = foil(np.clip(q - .004, 0, 1), c, t); n = np.stack([-(z1 - z0), 0 * d, d1 - d0], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); return np.stack([WX + d, y, WZ + z], -1) + n * np.asarray(off)[..., None]


def _stub(K):
    """centre wing on the roof, torn off outboard of both sides: ribs, spars, stringers and pipes stand out of the break; a fairing joins it to the hull"""
    ln = [dict(ax='y', at=[-104, -80, -56, -32, 32, 56, 80, 104], al='x', st='lap', sp=2.3, r=.5, off=(1., 2.3), both=False), dict(ax='y', at=[-92, -68, -44, 0, 44, 68, 92], al='x', st='rivet', sp=2.3, r=.5), dict(ax='x', at=[48, 66, 112, 134], al='y', st='lap', sp=2.6, r=.5)]
    p = K.part(seed=40, lines=ln, burnt=1, stub=1, wear=[(86, 40, 152, 60, .5)], hatches=[dict(ax='xy', c=(90, s * 60), s=(8, 8), r=8) for s in (-1, 1)] + [dict(ax='xy', c=(124, s * 78), s=(6, 9), r=2) for s in (-1, 1)]); q = K.part(seed=41, burnt=1); r = np.random.RandomState(12); g = K.sg(); gi = K.sg(); k_ = dict(atlas='int'); R0 = 97.
    ys = np.array([-R0, -46, 46, R0]); qs = np.r_[0, .1, .19, .27, .34, .40, .445, .477, .5, .523, .555, .60, .66, .73, .81, .9, 1.]; half = 8
    ch = {}
    for lo, (j0, j1) in enumerate(((0, half), (half, 16))):
        Y, Q = np.meshgrid(ys, qs[j0:j1 + 1], indexing='ij'); P = wingtop(Y, Q); T = lambda y, q_, j0=j0, j1=j1: np.stack([(y + 128) / 256, _arcq(q_, qs[j0], qs[j1])], -1); dn = .8 if lo == 0 else .5; ch[lo] = K.chart(256, 136, 'camo', None, dn); mk = None
        if lo: mk = np.ones((len(ys) - 1, j1 - j0), bool); mk[1:2, 1:6] = False                             # inside the fuselage
        it = K.grid(P, 'camo', p, T=T(Y, Q), chart=ch[lo], sg=g, crease=45, mask=mk, mask_low=mk); _face(it, wingtop(Y, Q, 1.) - P)
        for s in (-1, 1):
            b = splits(qs[j0], qs[j1], 60 + lo * 2 + s, .10, .19); bl = [(a, c, s * R0, s * r.uniform(112, 127), r.choice([-30, 10, 22, 34]) * (1 if lo == 0 else .7)) for a, c in zip(b[:-1], b[1:])]; ci = ch.get('in') or K.chart(32, 136, 'zinc', 'int', .6); ch['in'] = ci
            torn(K, lambda l, q_, o: wingtop(l, q_, o), bl, (0, 1, 0), ('camo', 'zinc'), (p, q), (g, gi), (ch[lo], ci), T, 300 + lo + s, pitch=.068, lap=.005, th=.5, rim_kw=dict(atlas='int', dens=.6), tuck=3.2, at=np.setdiff1d(qs[j0:j1 + 1], .40))
    zlim = lambda d, y: tuple(WZ + v for v in (fz(d, *_wc(y), top=False) + .5, fz(d, *_wc(y)) - .5)); sh = {}
    for s in (-1, 1):
        y = s * 98.5; ribweb(K, np.array([-46., -24, -4, 24, 46]), lambda d: zlim(d, y), lambda d, z: np.stack(np.broadcast_arrays(WX + d, y, z), -1), 'ribp', q, sh, both=True, n=8, **k_)
        for a, b in ((-62, -46), (46, 65)): D = np.linspace(a, b, 4); V = np.stack([np.array([[WX + d, y, z] for z in zlim(d, y)]) for d in D]); K.sheet(V, 'ribp', q, th=.12, edge=False, lod=1, dens=.8, out=(0, s, 0), **k_)
        yb = s * 78.; V = np.stack([np.array([[WX + d, yb, z] for z in zlim(d, yb)]) for d in np.linspace(-62, 65, 8)]); K.grid(V, 'rib', q, out=(0, s, 0), lod=3, dens=.7, **k_)
        for xo, e in ((112, 149.6), (62, 146)): z0, z1 = zlim(xo - WX, 80); m = (z0 + z1) / 2 - .2; spar(K, (xo, s * 80, m), (xo + r.normal(0, 1), s * e, m + r.normal(0, .8)), z1 - z0 - 2.6, z1 - z0 - 4.5, 'zinc', q, seed=int(xo) + s, brk=15, n=4, step=24., **k_)
        for i, d in enumerate(np.array([-50, -36, -15, -5, 7, 18, 38])):                              # stringers under the skin; they outlast it
            for tp in (True, False):
                if not tp and i % 2: continue
                y = np.array([99.5, 112, 121 + 18 * r.rand()]) * s; z = np.array([WZ + fz(d, *_wc(a), top=tp) - (1 if tp else -1) * .65 for a in y]); V = np.stack([WX + d + np.array([0, 0, r.normal(0, 3)]), y, z + np.array([0, 0, r.normal(0, 2.6) - (1.2 if tp else 0)])], 1); K.strap(V, 1.5, 1.0, 'zinc', q, up=(0, 0, -1 if tp else 1), sides='tlr', ends=False, lod=1 if tp else 0, dens=.7, **k_)
    for (x, z, e, rr, mt, s) in ((118, 143, 131, 1.2, 'alub', -1), (74, 138.5, 137, .75, 'pipe', -1), (99, 145, 124, .55, 'alub', -1), (120, 139, 128, 1.2, 'alub', 1), (78, 144, 139, .8, 'cable', 1), (55, 141, 129, .55, 'pipe', 1)):
        K.tube([(x, s * 78, z), (x + .6, s * (e - 12), z - .2), (x + r.normal(0, 2), s * (e - 4), z - 1.2), (x + r.normal(0, 4), s * e, z - 4 * r.rand() - 1.5)], rr, mt, q, sides=3, lod=0, caps=False, **k_)
    # fairing between the wing and the roof
    n = 27; a = np.linspace(0, 2 * np.pi, n); c, s_ = np.cos(a), np.sin(a); e = .28; X = np.sign(c) * np.abs(c) ** e; Y = np.sign(s_) * np.abs(s_) ** e; zr = lambda x, y: np.array([wall(xx, sy(abs(yy)), np.sign(yy) or 1, .12)[2] for xx, yy in zip(x, y)])
    yi, xi = 60 * Y, np.where(X > 0, WX + 64.5 * X, WX + 60 * X); zi = np.array([min(fz(np.clip(x - WX, -66, 66.5), *_wc(y), top=False), 0) + WZ - .1 for x, y in zip(xi, yi)]); xo_, yo_ = np.where(X > 0, WX + 80 * X, WX + 78 * X), 53 * Y; zo = zr(xo_, yo_); A = np.stack([xi, yi, zi], 1); B = np.stack([xo_, yo_, zo], 1); mid = lambda t, k: lerp(A, B, t) + np.array([0, 0, -1.]) * k * np.abs(A[:, 2:] - B[:, 2:])
    P = np.stack([A, mid(.3, .22), mid(.62, .22), B], 1); P[-1] = P[0]; fp = K.part(seed=42, burnt=1, stub=1, lines=[dict(ax='u', at=np.arange(8, 420, 15.), al='v', st='lap', sp=2.2, r=.45)]); it = K.grid(P, 'camo', fp, lod=2, crease=60, dens=.8); _face(it, np.stack([np.stack([X, Y, 0 * X + .6], 1)] * 4, 1))


def _arcq(q, q0, q1): t = np.linspace(q0, q1, 400); d, z = foil(t, 134., 18.); s = np.r_[0, np.cumsum(np.hypot(np.diff(d), np.diff(z)))]; return np.interp(q, t, s / s[-1])


def _ash(K):
    """what the fire left on the floor in front, all of it low and outside the walk line: run-out aluminium, a fallen rib, two sheets of skin, wire, ash"""
    m = K.part(seed=65, burnt=1); r = np.random.RandomState(45); k_ = dict(atlas='int')
    for x, y, a, b, h in ((262, 47, 13, 6, 1.5), (288, -45, 10, 5, 1.2), (236, -52, 8, 4.5, 1.0), (308, 42, 7, 4, .9), (277, 38, 3, 2.2, .7), (246, 55, 4.5, 3, .8)):      # puddles, thick at the rim
        n = 13 if a > 5 else 8; t = np.linspace(0, 2 * np.pi, n + 1); k = 1 + .22 * np.sin(2 * t + x) + .15 * np.sin(5 * t + y) + r.uniform(-.09, .09, n + 1); k[-1] = k[0]; rg = lambda f, z: np.stack([x + a * k * f * np.cos(t), y + b * k * f * np.sin(t), np.full(n + 1, ZF + z)], 1)
        P = np.stack([rg(1, -.05), rg(.84, h), rg(0, h * .5)], 1); it = K.grid(P, 'melt', m, lod=0 if a < 8 else 1, wh=(2 * a, 2 * b), T=np.stack([(P[..., 0] - x) / (3 * a) + .5, (P[..., 1] - y) / (3 * b) + .5], -1), crease=70, **k_); _face(it, np.broadcast_to([0, 0, 1.], P.shape))
    V = np.array([(248, 62, 12.6), (262, 59, 14.6), (278, 57.5, 14.9), (293, 60, 13.4), (301, 57, 12.7)]); U = np.stack([[0, -.5, 1]] * 3 + [[0, -.9, .6]] * 2).astype(float)                                                                # the fallen rib lies along the wall
    K.strap(V, 4.4, .16, 'zframe', m, up=U, sides='tb', ends=False, lod=1, dens=.9, **k_); K.strap(V + [0, -2.1, .9], 1.9, .16, 'zflange', m, up=np.cross(np.gradient(V, axis=0), U), sides='tb', ends=False, lod=0, **k_)
    _snapped(K, *(V[-1] + np.array([(0, 2, .7), (0, -2, -.7), (0, -2.2, .9)])), V[-1] - V[-2], m, r)
    for x, y, a, w, h, i in ((228, 47, 20, 15, 9.5, 0), (312, -51, -16, 14, 9, 1)):                       # sheets of the skin that fell in: buckled, corners curled off the floor, their edges melted bright
        q = K.part(seed=66 + i, burnt=1, lines=[dict(ax='u', at=[2.2, 2 * w - 2.5], al='v', st='rivet', sp=2.2, r=.42), dict(ax='v', at=[h * 1.15], al='u', st='lap', sp=2.4, r=.42)]); u, v = np.meshgrid(np.linspace(-1, 1, 6), np.linspace(-1, 1, 5), indexing='ij'); jg = r.uniform(-.13, .05, (2, 6, 5)) * (np.maximum(np.abs(u), np.abs(v)) > .99)
        z = .25 + 1.5 * np.exp(-((u + .25 - .3 * v) / .30) ** 2) + 3.0 * np.clip(u * .75 + v * .6 - .55, 0, 1) ** 1.4 * 1.3 + 2.4 * np.clip(-u * .8 - v * .5 - .6, 0, 1) ** 1.3 + .5 * np.clip(np.abs(v) - .6, 0, 1); P = np.stack([w * (u + jg[0] * np.sign(u)) + 1.2 * np.sin(v * 5 + i), h * (v + jg[1] * np.sign(v)) * (1 - .16 * np.sin(u * 3 + i)), z], -1) @ geo.rot('z', a).T + [x, y, ZF]
        thin(K, P, 'scrap', q, th=.16, out=(0, 0, 1), lod=1, dens=1.3, crease=60, **k_); e = np.concatenate([P[:, 0], P[-1, 1:], P[-2::-1, -1], P[0, -2::-1]]); o = np.gradient(e, axis=0); o = np.cross(o, [0, 0, 1.]); o /= np.linalg.norm(o, axis=1, keepdims=True); o[-1] = o[0]; K.grid(np.stack([e + o * .12 + [0, 0, .12], e + o * .1 - [0, 0, .32]], 1), 'melt', q, out=('c', P.reshape(-1, 3).mean(0)), lod=0, crease=60, dens=.8, **k_)
    t = np.linspace(0, 1, 12); K.tube(np.stack([268 + 7 * np.cos(t * 13) + 20 * t ** 3, -50 + 4.5 * np.sin(t * 13) - 6 * t ** 4, ZF + .5 + .9 * np.abs(np.sin(t * 17))], 1), .32, 'wire', m, sides=3, caps=False, lod=0, **k_)
    for s, x0, x1, h, wd in ((1, 218, 312, 2.6, 13), (-1, 226, 334, 3.0, 15)):                          # ash blown into the corners
        x = np.linspace(x0, x1, 8); v = np.array([0, .4, 1.]); X, V = np.meshgrid(x, v, indexing='ij'); e = np.sin(np.pi * (X - x0) / (x1 - x0)).clip(0) ** .7 * (.75 + .5 * np.sin(X * .13)); w0 = skin(X, atz(X.ravel(), ZF + 2).reshape(X.shape), s, IN - .1)[..., 1]; K.grid(np.stack([X, w0 - s * V * (wd * e + .2), ZF - .3 + (h * e + .2) * (1 - V) ** 1.6 - .1 * V], -1), 'silt', m, out=(0, 0, 1), lod=1, dens=1., **k_)


def creeper(K, V, N, r, part, seed=0, gap=2.6, size=3.6, flat=True, dense=None, lod=1, atlas='int', seg=11., far=(7, 8.5), share={}):
    """creeper along V: a thin soft stem, single folded leaves close together, left and right in turn. flat: they lie on the surface with the
    normals N and show one side; else they hang and show both. dense(t): share of the leaves that grow there. far: how many LOD1 leaves, how big"""
    from scipy.interpolate import CubicSpline
    g = np.random.RandomState(seed); V, N = np.asarray(V, float), np.asarray(N, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(V, axis=0), axis=1))]; f = CubicSpline(s, V, axis=0) if len(V) > 2 else lambda q: np.stack([np.interp(q, s, V[:, i]) for i in range(3)], -1); L_ = s[-1]; m = max(4, int(L_ / seg)); t = np.linspace(0, L_, m + 1); q = f(t); q[1:-1] += g.normal(0, .25, (m - 1, 3))
    K.tube(q, r * (1 - .75 * (t / L_) ** 1.5), 'stem', part, sides=3, caps=False, lod=lod, atlas=atlas); key = (id(K), atlas); ch = share.get(key)
    if ch is None: share.clear(); ch = share[key] = K.chart(9, 7, 'leaf', atlas, 1.6)
    F = np.array([[0, 3, 2], [0, 2, 1]]); T = np.array([[0, .5], [.40, .98], [1, .5], [.40, .02]])
    def leaf(a, l, sd, k_):
        i = min(int(a / L_ * m), m - 1); w = a / L_ * m - i; o = lerp(q[i], q[i + 1], w); d = q[i + 1] - q[i]; d /= np.linalg.norm(d); n = np.array([np.interp(a, s, N[:, j]) for j in range(3)]) if flat else np.array([g.normal(0, .5), g.normal(0, .5), 1.]); n = n - d * (n @ d) * (1 if flat else 0); n /= np.linalg.norm(n); sdv = np.cross(d, n) if flat else np.array([np.cos(sd * 1.3 + a), np.sin(sd * 1.3 + a), 0])
        v = sdv * (sd if flat else 1) * g.uniform(.6, 1.) + (d if flat else 0 * d) * g.uniform(-.3, .6) + np.array([0, 0, -g.uniform(.2, .8)]) + n * (g.uniform(.05, .35) if flat else 0); v /= np.linalg.norm(v); b = np.cross(n, v); b /= np.linalg.norm(b); u = np.cross(v, b); Q = o + (n * r * .4 if flat else 0) + np.array([0 * v, v * .40 * l + b * .37 * l + u * .13 * l, v * l - u * .10 * l, v * .40 * l - b * .37 * l + u * .13 * l]); nn = np.cross(Q[3] - Q[0], Q[2] - Q[0])
        G = F if nn @ u > 0 else F[:, ::-1]; K.raw(Q, G, T, 'leaf', part, None, chart=ch, sg=K.sg(), crease=70, **k_)
        if not flat: K.raw(Q - u * .05, G[:, ::-1], T, 'leaf', part, None, chart=ch, sg=K.sg(), crease=70, **k_)
    a, sd = gap, 1
    while a < L_:
        if dense is None or g.rand() < dense(a / L_): leaf(a, size * g.uniform(.65, 1.2), sd, dict(lod=0))
        a += gap * g.uniform(.6, 1.4); sd = -sd
    if lod: [leaf(a, far[1] * g.uniform(.8, 1.2), (-1) ** i, dict(minlod=1, lod=lod)) for i, a in enumerate(np.linspace(.12, .97, far[0]) * L_)]


def _jungle(K):
    """silt drifted in along the walls and through the rear, leaf litter, creepers over the open rear and down from the torn roof"""
    s = K.part(seed=50, burnt=1); r = np.random.RandomState(21)
    for side, x0, x1, h in ((1, -326, -238, 4.6), (-1, -322, -150, 5.6), (1, -150, -40, 2.6)):                      # it ends short of the torn floor and runs out to nothing
        nx = 10; x = np.linspace(x0, x1, nx); v = np.array([0, .22, .5, 1.]); X, V = np.meshgrid(x, v, indexing='ij'); e = np.sin(np.pi * (X - x0) / (x1 - x0)).clip(0) ** .75; wd = 15 + 10 * fbm(X * .03, 0 * X, 3.0, 3, seed=5); zt = ZF - .3 + h * e * (1 + .5 * fbm(X * .06, 0 * X, 1.0, 3, seed=6)); w0 = np.abs(skin(X, atz(X.ravel(), zt.ravel()).reshape(X.shape), side, IN - .1)[..., 1]); y = side * (w0 - V * (wd * e + .3)); z = ZF - .3 + (zt - ZF + .3) * (1 - V) ** 1.7 * (1 + .25 * fbm(X * .09, V * 2, 1.0, 3, seed=8)) - .12 * (e < .05); K.grid(np.stack([X, y, z], -1), 'silt', s, out=(0, 0, 1), atlas='int', lod=2, dens=1.2)
    v = K.part(seed=51)
    def on(q, side, n=27): q = np.array(q, float); t = np.linspace(0, 1, len(q)); u = np.linspace(0, 1, n); X, S = np.interp(u, t, q[:, 0]), PchipInterpolator(t, q[:, 1])(u); return wall(X, S, side, .55), nrm(X, S, side)
    # over the outer skin: denser near the ground and on the roof, with side shoots
    runs = [([(-336, 40), (-318, 78), (-322, 130), (-296, 178), (-262, 224), (-214, 255)], -1, [((-319, 100), (-296, 118), (-282, 146)), ((-300, 172), (-276, 178), (-256, 196))]), ([(-330, 44), (-300, 94), (-276, 132), (-252, 186), (-238, 228), (-178, 254)], 1, [((-292, 105), (-312, 128), (-316, 156)), ((-250, 190), (-268, 212), (-276, 240)), ((-243, 214), (-222, 226), (-196, 228))]),
            ([(-118, 60), (-128, 88), (-108, 134), (-114, 192), (-70, 236)], -1, [((-124, 96), (-144, 112), (-150, 138)), ((-112, 150), (-94, 166), (-88, 188))]), ([(-140, 60), (-147, 92), (-134, 158), (-92, 208), (-30, 250)], 1, [((-146, 84), (-132, 98), (-126, 118)), ((-122, 176), (-138, 188), (-146, 196))])]
    for k, (q, side, sh) in enumerate(runs):
        creeper(K, *on(q, side), .52, v, seed=70 + k, gap=5.2, size=5.7, dense=lambda t: .95 - .62 * np.exp(-((t - .48) / .2) ** 2))
        for j, q_ in enumerate(sh): creeper(K, *on(q_, side, 5), (.3), v, seed=170 + 7 * k + j, gap=6.4, size=5.0, lod=0, seg=17.)
    # over the torn edges and down: they start on the outer skin
    for k, (sd, x0, s0, xe, y1, l) in enumerate(((1, -312, 238, -346, 20, 58), (-1, -316, 226, -347, -34, 72), (1, -314, 212, -345, 47, 42), (-1, -308, 250, -344, -8, 34))):
        a = wall(x0, s0, sd, .6); b = wall((x0 + xe) / 2, s0 + 3, sd, .8); c = np.array([xe, y1, wall(np.clip(xe, -330, 262), sy(abs(y1)), sd, 1.2)[2]]); dn = [c + [r.normal(0, 2), r.normal(0, 2), -l * f] for f in (.12, .45, 1.)]; creeper(K, [a, b, c] + dn, [[0, 0, 1]] * 6, .36, v, seed=90 + k, gap=3.7, size=4.5, flat=False, lod=1 if k < 2 else 0, seg=13., far=(8, 7.5))
    for k, (x, l) in enumerate(((-203, 34), (-177, 24), (-222, 18))): a = wall(x - 7, sz(112) + 22, 1, .4); b = wall(x - 2, sz(112) + 2, 1, .7); c = wall(x, sz(105), 1, 1.2); dr = [c + [q, 0, -l * f] for q, f in ((1, .5), (r.normal(0, 3), 1.))]; dr = [np.array([d[0], max(c[1], wall(d[0], sz(d[2]), 1, 0.)[1]) + .9, d[2]]) for d in dr]; creeper(K, [a, b, c] + dr, [[0, 0, 1]] * 5, .3, v, seed=100 + k, gap=2.4, size=3.8, flat=False, lod=1 if k == 0 else 0, seg=13., far=(7, 6.5))
    ch = [K.chart(5, 4, 'litter', 'int', 2., tone=t) for t in (0, .5, 1)]                                          # dead leaves on the floor, curled, in three browns
    for k in range(19):
        side = r.choice([-1, 1]); x = -330 + 325 * r.rand() ** 1.7; y = side * (62 - 48 * r.rand() ** 1.8) * (.9 if x < -300 else 1); a = r.uniform(0, 6.3); l = r.uniform(2.2, 4.4); d, w = np.array([np.cos(a), np.sin(a), 0]) * l, np.array([-np.sin(a), np.cos(a), 0]) * l * r.uniform(.24, .36); u = np.array([[0, .5], [.26, .92], [.68, .84], [1, .5], [.62, .10], [.22, .20]]); cu = r.uniform(.12, .5); V = np.array([x, y, ZF + .1]) + np.outer(u[:, 0], d) + np.outer(u[:, 1] * 2 - 1, w); V[:, 2] += l * cu * ((u[:, 1] * 2 - 1) ** 2 * .55 + .5 * u[:, 0] ** 2) + r.uniform(0, .2, 6) + (.25 if abs(y) > 50 else 0)
        K.raw(V, [(0, 3, 1), (1, 3, 2), (0, 5, 3), (5, 4, 3)] if k % 3 else [(0, 3, 1), (1, 3, 2), (0, 4, 3)], u, 'litter', s, None, chart=ch[k % 3], lod=0, out=(0, 0, 1), crease=15)


# ---------------------------------------------------------------- outer wing
WL = 600.0
def _ch(x): return 156 - 74 * (np.asarray(x, float) + 300) / WL
def _th(x): return 25 - 14 * (np.asarray(x, float) + 300) / WL
def hinge(x): return np.interp(x, [-300, -50, 60, 300], [-45, -45, -29, -29])           # chordwise line ahead of the flap bay and the aileron
AIL, TAB, FLP = (60., 268.), (130., 185.), (-200., -50.)
CREASES = [(209, 2.4, 1.9, 22), (226, 4.4, 7.6, 32), (243, 2.4, 2.3, 26), (257, 2.0, .9, 16)]          # where the bend buckled the nose: station, half width, depth at the nose, how far aft it runs
BURSTS = [(-51., 7., 13.), (217., 4., 8.), (-187., 9., 12.)]         # x, chordwise offset, radius of the skin dished in round the holes


def _fan(x): return np.interp(x, [170, 196, 209, 226, 243, 257, 274], [0, -.12, -.30, .10, .42, .24, 0])      # the creases spread like a hand from the nose: the stations of the panel follow them


def panel(x, q, off=0.):
    """outer panel, flat in its own frame (bent and pitched later): x along the span, q round the section"""
    x, q = np.broadcast_arrays(np.asarray(x, float), np.asarray(q, float)); x_ = x; nose = _ch(x) * (.5 - foil(q, 1., 1.)[0]); x = x + _fan(x) * nose * sstep(56, 26, nose); tip = np.sqrt(np.clip(1 - np.clip((x - 276) / 24.0, 0, 1) ** 2, 0, 1)); c, t = _ch(x), _th(x)
    def f(q): d, z = foil(q, c, t); return d * (.50 + .50 * tip) - 4 * (1 - tip), z * tip ** .8
    d, z = f(q); (d1, z1), (d0, z0) = f(np.clip(q + .004, 0, 1)), f(np.clip(q - .004, 0, 1)); n = np.stack([0 * d, -(z1 - z0), d1 - d0], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    b = 0 * x                                                         # buckles, and dents in the nose
    for a, w, dp, ln in CREASES: t = np.abs(x_ - a) / w; b = b - dp * (np.maximum(1 - t * .62, 0) ** 1.25 - .16 * np.exp(-((t - 2.5) / 1.0) ** 2)) * np.exp(-(nose / ln) ** 1.6) * np.where(q < .5, 1, .28 + .72 * np.exp(-((q - .5) / .012) ** 2))
    for a, dc, rd in BURSTS: b = b - 1.5 * np.exp(-(((x - a) ** 2 + (d - dc) ** 2) / rd ** 2) ** 1.5) * (q < .5)
    for a, w, dp in ((-90, 13, 3.0), (150, 9, 2.2)): b = b - dp * np.exp(-((x - a) / w) ** 2) * np.exp(-((q - .5) / .06) ** 2)
    return np.stack([x, d, z], -1) + n * (np.asarray(off) + b)[..., None]


def wing():
    """right outer panel, 600 u from the break (-x) to the tip; built flat, then bent, pitched and settled exactly as the old one"""
    K = Kit(); r = np.random.RandomState(33); rb = np.arange(-262, 300, 37.5); g, gi = K.sg(), K.sg(); R0 = -243.
    ln = [dict(ax='x', at=rb[::2], al='y', st='lap', sp=3.4, r=.60, off=(1.2,), both=False, w=.13), dict(ax='x', at=rb[1::2], al='y', st='rivet', sp=3.4, r=.60), dict(ax='x', at=rb + 18.7, sp=0, st='rivet', q=.22, cell=False), dict(ax='y', at=[-24, 6, 30], al='x', st='lap', sp=3.6, r=.60, both=False), dict(ax='y', at=[-36, -14, -4, 18, 42, 52], al='x', st='rivet', sp=3.6, r=.58)]
    p = K.part(seed=1, burnt=1, boot=1, shots=[('xy', -20 + a, -18 + b, r_) for a, b, r_ in ((0, 0, .8), (9, 5, .7), (17, 3, .85), (28, 11, .7), (40, 9, .8), (-160, 20, .8), (-149, 24, .7), (118, -12, .75), (129, -8, .8))], lines=ln, wear=[(0, 0, 9, 90, .4)], hatches=[dict(ax='xy', c=(x, -5), s=(6.5, 6.5), r=6.5) for x in (-150, -75, 75, 150)] + [dict(ax='xy', c=(-110, 18), s=(15, 7)), dict(ax='xy', c=(40, 18), s=(11, 6))]); q = K.part(seed=2, burnt=1)
    xs = np.unique(np.r_[R0, -200, -174, -125, -86, -90, -64, -50, -38, -12, 25, 60, 95, 130, 150, 165, 185, 188, 197, 203, 206.4, 209, 211.6, 216, 220, 223.4, 226, 228.6, 232.5, 237, 240.4, 243, 245.6, 250, 254.6, 257, 259.6, 263, 268, 276.]); xi = lambda x: int(np.argmin(np.abs(xs - x)))
    fore = np.array([0, .12, .25, .37, .48, .575, .66, .735, .80, .86, .912, .96, 1.])                 # share of q from the hinge line to the nose
    aft = np.array([0, .5]); nq = len(aft) + len(fore)
    def qrow(x, top): h = qof(hinge(x), _ch(x)); a = np.r_[h * aft, h + (.5 - h) * fore]; return a if top else 1 - a[::-1]
    QT, QB = np.stack([qrow(x, 1) for x in xs]), np.stack([qrow(x, 0) for x in xs]); X = np.repeat(xs[:, None], nq, 1); jh = len(aft); ch = {}
    SG = np.array([-300., -125, 25, 165, 300]); kt = K.part(seed=7, burnt=1, lines=[dict(ax='x', at=[277.0], al='y', st='rivet', sp=2.2, r=.45)]); xt = np.array([271., 275.7, 276, 281, 286, 290, 293.4, 296, 298, 299.3, 299.85, 300])
    def tmap(k): return lambda x, q_: np.stack([(x - SG[k]) / (SG[k + 1] - SG[k]), .5 + foil(q_, _ch(x), 1.)[0] / 158.], -1)
    for top, Q in ((1, QT), (0, QB)):
        mk = np.ones((len(xs) - 1, nq - 1), bool); s_a = np.s_[:jh] if top else np.s_[nq - 1 - jh:]; mk[xi(AIL[0]):xi(AIL[1]), s_a] = False
        if not top: mk[xi(FLP[0]):xi(FLP[1]), s_a] = False
        else: mk[xi(FLP[0]):xi(FLP[1]), 0] = False
        low = mk.copy()
        holes = [(xi(-64), xi(-38), jh + 1, jh + 3), (xi(210), xi(225), jh + 3, jh + 5), (xi(-200), xi(-174), jh + 2, jh + 4)] if top else []
        K.holes = holes or K.holes
        for h in holes: mk[h[0]:h[1], h[2]:h[3]] = False
        P = panel(X, Q); N = panel(X, Q, 1.) - P
        for k in range(4):
            i0, i1 = xi(SG[k]) if k else 0, xi(SG[k + 1]); s_ = np.s_[i0:i1 + 1]; ch[top, k] = K.chart(SG[k + 1] - SG[k], 158, 'camo', None, 1.0 if top else .62, span=(SG[k], SG[k + 1])); it = K.grid(P[s_], 'camo', p, T=tmap(k)(X[s_], Q[s_]), chart=ch[top, k], mask=mk[i0:i1], mask_low=low[i0:i1], fill_lod=2, sg=g, crease=48); _face(it, N[s_])
            if k:                                                     # LOD1..3 thin out each length by itself: a backing behind the joint keeps it shut
                xb, jb = np.array([SG[k] - 5, SG[k] + 5]), np.array([0, 2, 6, 9, 11, 13, 14]) if top else np.array([0, 1, 3, 5, 8, 12, 14]); Qb = np.stack([Q[i0][jb]] * 2); Xb = np.repeat(xb[:, None], len(jb), 1); b_ = K.grid(panel(Xb, Qb, -.3), None, p, T=tmap(k)(Xb.clip(SG[k] + .3), Qb), chart=ch[top, k], minlod=1, crease=48, mask=np.array([[bool(mk[i0, a:b].all()) for a, b in zip(jb[:-1], jb[1:])]]), fill_lod=9); _face(b_, panel(Xb, Qb, 1.) - panel(Xb, Qb))
            for h in holes:
                if i0 <= h[0] < i1: _burst(K, it, h, i0, xs, QT, p, q)
        # the tip cap: a piece of its own (no boot on it), its chart rolled off along the curve; its first row is tucked under the panel
        Xt, qt = np.meshgrid(xt, (0, .10, .22, .30, .36, .405, .44, .466, .484, .494, .5) if top else (.5, .506, .516, .534, .56, .595, .64, .70, .78, .90, 1), indexing='ij'); Pt = panel(Xt, qt, -.3 * (Xt < 276)); it = K.grid(Pt, 'camo', kt, sg=g, crease=75, dens=1.15); _face(it, panel(Xt, qt, 1.) - panel(Xt, qt))
        sl = [np.s_[:xi(-125) + 1]] if top else [np.s_[:xi(-200) + 1]]
        mi = mk.copy(); mi[xi(FLP[0]):, s_a] = False                          # (the flap bay has its own roof)
        for s_ in sl: ii = K.grid(panel(X, Q, -.5)[s_], 'zinc', q, lod=1, dens=.5, mask=mi[s_][:-1], mask_low=None, fill_lod=9, sg=gi, crease=48); _face(ii, P[s_] - panel(X, Q, 1.)[s_])
        # the break: torn sheets
        b = splits(.0 if top else .5, .5 if top else 1., 5 + top, .055, .11); bl = [(a, c, R0, r.uniform(-300, -262) if i % 4 else -299.5, r.choice([-25, 15, 40, 65]) * (1 if top else -.35)) for i, (a, c) in enumerate(zip(b[:-1], b[1:]))]; ci = ch.get('in') or K.chart(60, 158, 'zinc', None, .5); ch['in'] = ci
        torn(K, panel, bl, (1, 0, 0), ('camo', 'zinc'), (p, q), (g, gi), (ch[top, 0], ci), tmap(0), 500 + top, pitch=.016, lap=.004, th=.5, rim_kw=dict(dens=.6), step=22)
    _wingroot(K, q, r); _trailing(K, p, q, r)
    # a skin panel peeled back from the third hole, two fuel fillers
    x = np.linspace(-198, -178, 5); q0 = _bilin(QT, np.interp(x, xs, np.arange(len(xs))), np.full(5, jh + 4.)); a, n = panel(x, q0, .15), panel(x, q0, 1.) - panel(x, q0); u = np.array([0, -1., 0]); V = [a - u * 2.2]; pt = a; [V.append(pt := pt + (u * np.cos(t) + n * np.sin(t)) * (l_ * r.uniform(.6, 1.35, 5))[:, None]) for t, l_ in zip(np.radians([14, 30, 52, 88]), (3.6, 3.4, 3.0, 2.2))]; thin(K, np.stack(V, 1), 'camo', p, th=.14, lod=1, dens=1.0)
    K.caps = [(-20, 12), (112, 8)]; cp = K.part(seed=6, burnt=1)
    for x, d in K.caps:                                                    # a riveted collar round a cap that lies flush in it, its wing handle folded down
        q0 = float(qof(d, _ch(x))); c, n = panel(x, q0), panel(x, q0, 1.) - panel(x, q0); c = c + n * .12; K.lathe([(5.2, -.45), (4.9, .30), (3.95, .30), (3.8, -.02), (3.45, .10), (0, .16)], 'filler', cp, c, n, sides=20, out=('c', c - n * 6), lod=1, crease=40, dens=1.6, wh=(33, 7.5)); m0 = K.mark()
        K.box((-2.5, -.45, .12), (2.5, .45, .42), 'alub', q, bev=.12, lod=0); K.tube([(0, 0, 0), (0, 0, .6)], .8, 'alub', q, sides=8, lod=0); K.xform(m0, geo.look_frame(n)[:, [1, 2, 0]] @ geo.rot('z', 25 + x), c)
    # pitot, tip lamp under its broken cover, wicks
    K.tube([(279, 30, 0), (279, 44, -.6), (279, 52, -.8)], [1.1, .9, .55], 'alub', q, sides=8, lod=1); K.box((276.6, 31, -1.8), (281.4, 40, 1.4), 'alub', q, bev=.5, lod=0); _tiplamp(K, q)
    for x in (283, 288): c = panel(x, 0., 0.); K.tube([c + [0, .6, 0], c + [.6, -4.5, .2]], .16, 'cable', q, sides=4, caps=False, lod=0)
    v = K.part(seed=5); vq = lambda x, d, o=.55: panel(x, qof(d, _ch(x)), o)
    for k, w in enumerate(([(-248, -62), (-232, -30), (-214, 10), (-190, 46), (-178, 66)], [(22, -52), (32, -20), (60, 12), (74, 40)], [(-124, 66), (-108, 40), (-92, 16), (-88, -26)], [(-226, -16), (-206, -14), (-186, -26), (-172, -22)], [(-103, 31), (-120, 14), (-138, 8)], [(40, -9), (54, -20), (72, -24)])):
        t = np.linspace(0, 1, 7); w = PchipInterpolator(np.linspace(0, 1, len(w)), np.array(w, float))(t); V = [vq(*a) for a in w]; N = [vq(*a, 1.55) - vq(*a) for a in w]
        if k < 3: V = [V[0] - [4, 9, 12]] + V if k < 2 else [V[0] + [-6, 6, -12]] + V; N = [np.array([0, -1. if k < 2 else 1., .4])] + N
        creeper(K, V, N, .5 if k < 3 else .3, v, seed=k + 3, gap=3.2, size=4.6, atlas=None, seg=9., lod=1 if k < 3 else 0, dense=lambda t: 1.05 - .5 * t)
    def bend(V): V = V.copy(); V[:, 2] += np.clip((V[:, 0] - 190) / 110, 0, 1) ** 2 * 29 + 3.0 * fbm(V[:, 0] * .02, V[:, 1] * .03, 0.0, 3, seed=133); return V
    K.deform(bend); K.bend = bend; R = geo.euler(0, -2.5, 5.0); K.xform(0, R); K.dz = 24.506;           # the old wing's own offset (-3 - lowest point), so the hulls stay true
    K.xform(0, None, (0, 0, K.dz)); K.R = R; _tank(K); K.deform(lambda V: np.maximum(V, [-326.4, -1e9, -2.6]))
    p_ = K.parts[p]; c = [K.dz * np.array([0, 0, 1.]) + R @ panel((xs[h[0]] + xs[h[1]]) / 2, _bilin(QT, (h[0] + h[1]) / 2, (h[2] + h[3]) / 2)) for h in K.holes]; e = [((xs[h[1]] - xs[h[0]]) / 2, np.ptp(foil(QT[h[0], [h[2], h[3]]], _ch(xs[h[0]]), 1.)[0]) / 2) for h in K.holes]; p_['bare'] = [(a[0], a[1], *b) for a, b in zip(c, e)]; p_['stain'] = [(*(R @ panel(x, qof(d - 4, _ch(x))) + [0, 0, K.dz])[:2], 34, 3.4) for x, d in K.caps]
    K.amb = Ambient(K.mesh(0), 0.0); share_small(K, lambda x: x < -200, K.amb); return K


def _tiplamp(K, p, x0=287.5):
    """green lamp of the right wing let into the leading edge: a smooth drop of glass in a narrow alloy rim"""
    qs = np.linspace(.40, .60, 801); V = panel(np.full(801, x0), qs); a = np.r_[0, np.cumsum(np.linalg.norm(np.diff(V, axis=0), axis=1))]; a -= np.interp(.4975, qs, a); t = np.linspace(0, 2 * np.pi, 19)
    at = lambda r, o: panel(x0 + r * np.cos(t) * np.where(np.cos(t) > 0, 3.3, 6.6), np.interp(r * np.sin(t) * 2.7, a, qs), o); R = np.array([1.04, .97, .82, .6, .32, 0.]); N = at(.5, 1.) - at(.5, 0.); n = N.mean(0)
    for rr, oo, m in ((R, 1.75 * np.sqrt(np.clip(1.06 - R ** 2, 0, 1)) - .35, 'lampg'), (np.array([1.26, 1.20, 1.04, .98]), np.array([-.15, .22, .30, -.1]), 'alub')): P = np.stack([at(r, o) for r, o in zip(rr, oo)], 1); P[-1] = P[0]; K.grid(P, m, p, out=n, lod=1, crease=80, dens=1.4, wh=(20, 6) if m == 'alub' else (12, 8))


def _tank(K, x0=-27.):
    """what the lying wing rests on: the pylon tank of the outer panel, squashed between it and the ground, its folded pylon in front. World axes"""
    r = np.random.RandomState(17); p = K.part(seed=8, lines=[dict(ax='y', at=[-24., 22.], al='u', st='gap', w=.20, sp=2.6, off=(1.4, -1.4), both=False), dict(ax='y', at=[-47., -1., 44.], al='u', st='rivet', sp=2.8, r=.45)]); inv = K.R.T
    def under(x, y):
        """height of the wing's lower skin over a point of the ground"""
        u, d = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); u0, d0 = u, d
        for _ in range(3): V = panel(u, qof(np.clip(d, -_ch(u) / 2 + .5, _ch(u) / 2 - .3), _ch(u), False)).reshape(-1, 3); V = (K.bend(V) @ K.R.T).reshape(u.shape + (3,)) + [0, 0, K.dz]; u, d = u + u0 - V[..., 0], d + d0 - V[..., 1]
        return V[..., 2]
    ys = np.array([-61., -60, -57, -52, -46, -40, -34, -29, -24, -19, -14, -9, -4, 1, 6, 11, 16, 22, 27, 32, 37, 42, 47, 51, 55, 58.5, 61, 62.6, 63.2]); m = 28; t = np.linspace(0, 1, m + 1); P = np.zeros((m + 1, len(ys), 3))
    for j, y in enumerate(ys):
        f = (y - 1) / 62.3; rd = 15.5 * np.sqrt(max(1 - abs(f) ** (2.3 if f > 0 else 1.9), 0)) + .05; rd *= 1 - .16 * np.exp(-((y + 6) / 5.) ** 2) - .10 * np.exp(-((y - 29) / 4.) ** 2); rd = max(rd, .06) if 0 < j < len(ys) - 1 else .06; g = float(under(x0, y)) + .9; zc = 7.5 * (1 - .62 * abs(f) ** 3); zb, zt = max(-1.8, zc - rd), min(g, zc + rd); h = max(zt - zb, .1); w = np.pi * max(rd - h / 2, 0)      # a stadium of the same girth
        L_ = np.pi * h + 2 * w; u = t * L_; q = np.zeros((m + 1, 2)); c = h / 2                                    # from the middle of the right side over the top
        for k, a in enumerate(u):
            a = a % L_; b = np.pi * c / 2
            if a < b: e = a / c; q[k] = w / 2 + c * np.cos(e), c * np.sin(e)
            elif a < b + w: q[k] = w / 2 - (a - b), c
            elif a < 3 * b + w: e = np.pi / 2 + (a - b - w) / c; q[k] = -w / 2 + c * np.cos(e), c * np.sin(e)
            elif a < 3 * b + 2 * w: q[k] = -w / 2 + (a - 3 * b - w), -c
            else: e = -np.pi / 2 + (a - 3 * b - 2 * w) / c; q[k] = w / 2 + c * np.cos(e), c * np.sin(e)
        X = x0 + q[:, 0] + 1.5 * np.sin(y * .045); Z = (zb + zt) / 2 + q[:, 1]; k = np.clip(w / 14, 0, 1) * np.abs(np.cos(np.arctan2(q[:, 1], np.maximum(np.abs(q[:, 0]) - w / 2, 0) + 1e-6))) * (np.abs(q[:, 0]) > w / 2 - .5)             # the bulged sides folded into creases
        s_ = np.sign(q[:, 0]); X = X - s_ * k * (3.9 * np.abs(np.sin(y * .205 + s_ * .7 + .35 * np.sin(q[:, 1] * .5))) ** 1.3 - 1.6); P[:, j] = np.stack([X, y + k * .8 * np.sin(q[:, 1] * .6 + y), np.where((q[:, 1] > c * .97) & (zt < zc + rd), np.minimum(under(X, np.full(m + 1, y)) + .9, zt + 4), Z)], 1)
    P[-1] = P[0]; K.grid(P, 'tank', p, out=('a', (x0, 0, 7.), (x0, 1, 7.)), crease=44, dens=1.0)
    # the pylon: a thin fairing folded over on the tank's back, its nose still up against the leading edge
    y = np.array([26., 34, 42, 49, 54, 58]); zt = under(np.full(6, x0), y) + 1.2; top = np.array([P[:, int(np.argmin(np.abs(ys - a)))][:, 2].max() for a in y]) - 1.5; W = np.array([2.6, 3.0, 3.0, 2.6, 1.6, .12])
    G = np.stack([np.stack([np.stack([x0 + 1.5 + sd * W * (.8 + .3 * np.sin(f * 5)) + 3.2 * np.sin(np.pi * f), y - 2.5 * f, lerp(top, zt, f)], 1) for f in np.linspace(0, 1, 5)], 1) for sd in (-1, 1)])
    for k, o in ((0, -1), (1, 1)): K.grid(G[k], 'tank', p, out=(o, 0, 0), crease=50, lod=2)
    # a burst seam on the side: lips turned out, dark inside
    j = [int(np.argmin(np.abs(ys - a))) for a in (-14., -9, -4, 1)]; i = 27; a, b = P[i - 1, j], P[1, j]; c = (a + b) / 2 + [1.0, 0, 0]
    K.fan(np.vstack([a * [1, 1, 1] + [.35, 0, .6], (b * [1, 1, 1] + [.35, 0, -.6])[::-1], a[:1] + [.35, 0, .6]]), c.mean(0) - [.9, 0, 0], 'bore', p, out=(1, 0, 0), lod=1)
    for e, sz_ in ((a, -1), (b, 1)): V = np.stack([e + [-.2, 0, -sz_ * .3], e + np.outer([.3, 2.6, 2.2, .3], [1, 0, .25 * -sz_]) + np.outer(r.uniform(-.6, .6, 4), [0, 1, 0]), e + np.outer([.35, 5.0, 4.0, .35], [1, 0, .95 * sz_ * .5])], 1); thin(K, V, 'torn', p, th=.14, out=(1, 0, 0), lod=1)


def _burst(K, it, hole, off, xs, QT, p, q):
    """a burst in the top skin: a ragged hole with curled lips, a rib and stringers below it"""
    i0, i1, j0, j1 = hole; S = lambda a, b: panel(np.interp(a + off, np.arange(len(xs)), xs), _bilin(QT, a + off, b))
    # dark texels for the hole once LOD2 closes it: a tiny quad out of sight between the box below and the lower skin, painted before the lips
    a0, a1 = i0 - off, i1 - off; x, d = (xs[i0] + xs[i1]) / 2, foil(QT[i0, j0], _ch(xs[i0]), 1)[0]; T = it['T']; K.raw(np.array([x, d, fz(d, _ch(x), _th(x), False) + .4]) + np.array([[0, 0, 0], [.2, 0, 0], [.2, .2, 0], [0, .2, 0]]), [(0, 1, 2), (0, 2, 3)], [T[a0, j0], T[a1, j0], T[a1, j1], T[a0, j1]], None, K.part(seed=3, fill=3, burnt=1, fc=((xs[i1] - xs[i0]) / 2, abs(foil(QT[i0, j1], _ch(xs[i0]), 1)[0] - d) / 2)), None, chart=it['chart'], lod=0, out=(0, 0, 1))
    pane(K, it, S, i0 - off, i1 - off, j0, j1, p, r=.8, m=7, inset=(.06, .08), frame=False, open_=True, jag=L.ragged(28, 9 + i0, .74, 1.0, .3), curl=.5, mirror=False, lod=1)
    E = K.items[-1]['P'][:, 1]; m = E.mean(0); g = np.random.RandomState(i0); ch = [None, None]; i = 0                                  # tongues of skin folded back over the edge, primer side up; a few bent in, and so are those under the big flap of the first burst
    while i < 26:
        w = int(g.randint(3, 6)); k = np.arange(i, min(i + w, 28) + 1); i += w + int(g.randint(0, 3)); B = E[k]; n = np.array([0, 0, 1.]); o = B.mean(0) - m; o[2] = 0; o /= np.linalg.norm(o); an = np.radians(g.uniform(35, 78)) if g.rand() < .75 else np.radians(-130); an = np.radians(-130) if o[1] > .5 and xs[i0] < -190 else an; l = g.uniform(2.6, 5.4) * min(1, .5 + len(k) / 7); tw = g.uniform(-.5, .5) * np.cross(n, o)
        d1, d2 = o * np.cos(an * .6) + n * np.sin(an * .6) + tw * .3, o * np.cos(an * 1.15) + n * np.sin(an * 1.15) + tw; c = B.mean(0); s = np.linspace(-1, 1, len(k)); r1 = B + d1 * l * .5; r2 = c + (r1 - c - d1 * l * .5) * .42 + (d1 + d2) * l * .5 - d2 * (np.abs(s - g.uniform(-.5, .5)) ** 1.3 * l * .32)[:, None]; P = np.stack([B - o * .35 - n * .10, r1, r2], 1); u = -d1 * np.sin(an) + n + o * 1e-3
        for mt, sd in (('zinc', -1), ('camo', 1)): it_ = K.grid(P + (0 if sd < 0 else -.12 * np.cross(P[-1, 0] - P[0, 0], d1) / max(np.linalg.norm(np.cross(P[-1, 0] - P[0, 0], d1)), 1e-6)), mt, q if sd < 0 else p, lod=0, dens=.9, crease=50); nn = np.cross(P[-1, 0] - P[0, 0], P[0, 1] - P[0, 0]); up_ = nn if (nn @ (n - o * .8) > 0) == (an > 0) else -nn; it_['flip'] = bool((nn @ up_ > 0) == (sd > 0))
    x0, x1 = xs[i0], xs[i1]; X, D = np.meshgrid([x0 - 2.3, x1 + 1.8], [foil(QT[i0, j0], _ch(x0), 1)[0] - 3, foil(QT[i0, j1], _ch(x0), 1)[0] + 3], indexing='ij'); Z = np.array([[fz(d, _ch(x), _th(x), False) for d in D[0]] for x in X[:, 0]]) + 1.8; B = np.stack([X, D, Z], -1); T_ = np.stack([X, D, np.array([[fz(d, _ch(x), _th(x)) for d in D[0]] for x in X[:, 0]]) - 1.2], -1); K.grid(B, 'zinc', q, out=(0, 0, 1), lod=1, dens=.5); a = [(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)]; W = np.stack([np.array([B[i], T_[i]]) for i in a]); K.grid(W, 'zinc', q, out=None, flip=bool(np.cross(W[1, 0] - W[0, 0], W[0, 1] - W[0, 0])[1] < 0), lod=1, dens=.5, crease=30)
    for f in (.3, .72): d = lerp(D[0, 0], D[0, 1], f); K.strap([(x, d, fz(d, _ch(x), _th(x)) - 1.9) for x in (x0 - 1, (x0 + x1) / 2, x1 + 1)], 1.6, 1.1, 'zinc', q, up=(0, 0, -1), lod=0, dens=.6)


def _bilin(G, a, b):
    from scipy.ndimage import map_coordinates
    a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); return map_coordinates(G, [a.ravel(), b.ravel()], order=1, mode='nearest').reshape(a.shape)


def _jbar(K, V, up, part, r, lod=0):
    """stringer of J section along V, foot against the skin, web standing off it to `up` (-1 below the top skin); torn off at an angle, its strips parted"""
    n = len(V); s = r.choice([-1, 1]); pr = np.array([(-1.0 * s, 0), (.35 * s, 0), (.35 * s, 1.5 * up), (-.45 * s, 1.55 * up)]); tw = np.radians(np.array([0, 0, r.normal(0, 9), r.normal(0, 24), 0])[:n]); tw[-1] = tw[-2] * 1.5; P = []
    for i in range(n): c, a = np.cos(tw[i]), np.sin(tw[i]); y, z = pr[:, 0] * c - pr[:, 1] * a, pr[:, 0] * a + pr[:, 1] * c; P.append(V[i] + np.stack([0 * y, y, z], 1))
    P = np.array(P); P[-1, :, 0] += r.permutation([0, 1.6, 3.6, 5.2]) * r.uniform(.8, 1.1); P[-1] = lerp(P[-1], P[-1].mean(0) * [0, 1, 1] + P[-1] * [1, 0, 0], .18); P[-1, 0, 1:] += r.normal(0, .5, 2); thin(K, P, 'zinc', part, th=.15, lod=lod, dens=.7, crease=30)


def _pipe(K, pts, rr, mat, part, crush, sides):
    """broken pipe: open end with its bore, squashed to the share `crush` of its width"""
    pts = np.asarray(pts, float); it = K.tube(pts, rr, mat, part, sides=sides, caps=False, lod=0); P = it['P']; c = pts[-1]; d = c - pts[-2]; d /= np.linalg.norm(d)
    for j, k in ((-1, crush), (-2, .5 + .5 * crush)): o = P[:, j] - pts[j]; v = np.array([0, .35, .94]); v = v - d * (v @ d); v /= np.linalg.norm(v); P[:, j] = pts[j] + o - np.outer(o @ v, v) * (1 - k) + np.outer(o @ np.cross(d, v), np.cross(d, v)) * (1 - k) * .45
    P[:, -1] += np.outer((np.sin(np.linspace(0, 6.283, sides + 1) * 2 + rr) * .3), d) * rr
    if rr < .6: K.fan(P[:, -1], c, mat, part, out=d, lod=0); return
    o = P[:, -1] - c; w = 1 - .22 / rr; Q = np.stack([P[:, -1], c + o * w - d * .05, c + o * w - d * min(3., rr * 2.2)], 1); jt = K.grid(Q, 'bore', part, lod=0, dens=.7, crease=50); jt['flip'] = bool(np.cross(Q[1, 1] - Q[0, 1], Q[0, 2] - Q[0, 1]) @ (c - Q[0, 1]) < 0); K.fan(Q[:, 2], c - d * min(3., rr * 2.2), 'bore', part, out=d, lod=0, dens=.7)


def _wingroot(K, q, r):
    """the break: two spars, ribs with holes, stringers under the skin, fuel and control lines"""
    zl = lambda x: (lambda d: (fz(d, _ch(x), _th(x), False) + .6, fz(d, _ch(x), _th(x)) - .6)); sh = {}
    for i, (x, ds) in enumerate(((-270, (-22, 2, 30)), (-247, (-44, -22, 4, 30, 52)), (-212, (-44, -22, 4, 30, 52)))): ribweb(K, np.array(ds, float), zl(x), lambda d, z, x=x: np.stack(np.broadcast_arrays(x + (3 * np.sin(d * .08) if x < -260 else 0 * d), d, z), -1), 'ribp', q, sh, both=i < 2, n=16, lod=1)
    x = -168.; V = np.array([[[x, d, z] for z in zl(x)(d)] for d in np.linspace(-60, 66, 8)]); K.grid(V, 'rib', q, out=(-1, 0, 0), lod=3, dens=.7)
    for y, x0, s in ((30, -320.6, 3), (-22, -315, 8)): a, b = zl(-170)(y), zl(-290)(y); spar(K, (-170, y * .97, sum(a) / 2), (x0, y, sum(b) / 2), a[1] - a[0] - 1.4, b[1] - b[0] - 2.6, 'zinc', q, seed=s, brk=20, tear=True)
    for k, d in enumerate(np.array([-54, -42, -33, -12, -2, 10, 20, 40, 50])):
        for tp in (True, False):
            if not tp and k % 2: continue
            e = -326.8 if (k, tp) == (4, True) else -r.uniform(300, 324); b1 = -r.uniform(264, 280); b2 = lerp(b1, e, r.uniform(.4, .65)); x = np.array([-215, b1, b2, e + 5, e]); z = np.array([fz(d, _ch(a), _th(a), tp) - (1 if tp else -1) * .62 for a in np.maximum(x, -300)]); y1, y2, z1, z2 = r.normal(0, 1.6), r.normal(0, 2.6), r.normal(-1.0 if tp else .6, 1.0), r.normal(-1.6 if tp else 1., 2.0)
            _jbar(K, np.stack([x, d + np.array([0, 0, y1, y1 + y2, y1 + y2 * 1.4]), z + np.array([0, 0, z1, z1 + z2, z1 + z2 * 1.5])], 1), -1 if tp else 1, q, r, lod=1 if tp else 0)
    for y, z, e, rr, mt, cr in ((14, 3, -318, 1.6, 'alub', .35), (38, -3, -311, .9, 'pipe', .8), (36, 1.5, -303, .55, 'alub', 1), (-8, -2, -312, .7, 'cable', 1), (-10, 1, -322, .45, 'wirered', 1), (22, -4, -301, 2.0, 'alub', .9)): b1, b2 = e + r.uniform(22, 34), e + r.uniform(7, 13); y1, z1 = r.normal(0, 1.5), -r.uniform(.2, 1.6); _pipe(K, [(-168, y, z), (b1, y, z), (b2, y + y1, z + z1), (e, y + y1 * 1.6 + r.normal(0, 1.6), z + z1 * 2 - 2.5 * r.rand())], rr, mt, q, cr, 10 if rr > 1.5 else 6)
    # control pulley on the front spar
    for o in (0, 2.4): K.lathe([(0, 0), (2.6, 0), (2.1, .35), (2.6, .7), (0, .7)], 'alub', q, (-300, 34.4 + o, 0), (0, 1, 0), sides=12, out=('c', (-300, 34.75 + o, 0)), lod=0)
    K.box((-302.6, 33.2, -3.4), (-297.4, 33.8, 3.4), 'zinc', q, lod=0, dens=.7); cable(K, (-300, 34.8, 2.4), (-172, 34.8, 3.2), .16, 'wire', q, n=3, sides=4, caps=False, lod=0); cable(K, (-300, 34.8, -2.4), (-331 + 9, 36, -9.5), .16, 'wire', q, sagz=1.2, n=5, sides=4, caps=False, lod=0)


def _trailing(K, p, q, r):
    """aileron with its trim tab, the empty flap bay with spar face, ribs and hinge arms, the flap hanging from them"""
    # spar face behind the gaps, end plates
    for (a, b), n in ((AIL, 7), (FLP, 6)):
        x = np.linspace(a, b, n) if n < 7 else np.r_[a, 95, 130, 165, 188, 203, 216, 226, 237, 250, b]; d = hinge(x) + .15; V = np.stack([np.array([[u, v, fz(v, _ch(u), _th(u), f) + (-.03 if f else -.05)] for f in (False, True)]) for u, v in zip(x, d)]); K.grid(V, 'sparweb', q, out=(0, -1, 0), lod=2, dens=.8)
        for u, o in ((a, 1), (b, -1)):
            D = np.linspace(hinge(u), -_ch(u) / 2 + .3, 4); V = np.stack([np.array([[u + o * .06, v, fz(v, _ch(u), _th(u), f)] for f in (False, True)]) for v in D]); K.grid(V, 'zinc', q, out=(o, 0, 0), lod=1, dens=.7)
    # shroud over the flap bay: underside of the top skin, rib ends
    x = np.linspace(*FLP, 6); d1 = lambda u: foil(qrowaft(u), _ch(u), _th(u))[0]; V = np.stack([np.array([[u, v, fz(v, _ch(u), _th(u)) - .8] for v in np.linspace(hinge(u), d1(u), 3)]) for u in x]); K.grid(V, 'zinc', q, out=(0, 0, -1), lod=1, dens=.7)
    for u in np.linspace(-172, -78, 5):
        D = np.linspace(hinge(u), d1(u) + 1.5, 4); V = np.stack([np.array([[u, v, lerp(fz(v, _ch(u), _th(u)) - .5, fz(v, _ch(u), _th(u), False) + .4, f)] for f in (1 - .75 * i / 3, 0)]) for i, v in enumerate(D)]); K.sheet(V, 'ribp', q, th=.12, edge=False, lod=0, dens=.7)
    # aileron
    a0, a1 = AIL[0] + .9, AIL[1] - .9; dz = lambda u: fz(hinge(u) - 1.4, _ch(u), _th(u)); xs = np.r_[a0, 95, TAB[0], 158, TAB[1], 199, 210, 221, a1]; 
    ap = K.part(seed=3, burnt=1, lines=[dict(ax='x', at=np.arange(78, 268, 18.7), al='y', st='rivet', sp=2.2, r=.45)]); droop = np.radians(8.)
    def sect(u, tab=False):
        h = hinge(u) - .45; te = -_ch(u) / 2; zt, zb = fz(h - 2, _ch(u), _th(u)) - .2, fz(h - 2, _ch(u), _th(u), False) + .2; m, hh = (zt + zb) / 2, (zt - zb) / 2; nose = [(h - 1.5 * (1 - np.cos(t)), m + hh * np.sin(t)) for t in np.radians([0, 40, 75])]
        cut = -43.6; k = [te, lerp(te, cut, .45), cut, lerp(cut, h - 1.7, .5), h - 1.7]; top = [(v, fz(v, _ch(u), _th(u)) - .1) for v in k]; bot = [(v, fz(v, _ch(u), _th(u), False) + .1) for v in k]; lo_ = [(h - 1.5 * (1 - np.cos(t)), m - hh * np.sin(t)) for t in np.radians([40, 75])]; Z = np.array(top + nose[::-1] + lo_ + bot[::-1]); dent = 2.2 * np.exp(-((u - 210) / 6.) ** 2) * (Z[:, 0] < cut) * (cut - Z[:, 0]) / 12; Z[:, 1] += dent
        c, s = np.cos(droop), np.sin(droop); o = Z - [h - 1.5, m]; return np.stack([np.full(len(Z), u), h - 1.5 + c * o[:, 0] - s * o[:, 1], m + s * o[:, 0] + c * o[:, 1]], 1)
    P = np.stack([sect(u) for u in xs]); n = P.shape[1]; mk = np.ones((len(xs) - 1, n - 1), bool); mk[2:4, :2] = False; mk[2:4, -2:] = False; it = K.grid(P, 'camo', ap, mask=mk, mask_low=None, fill_lod=2, crease=48, wh=(207, 62), dens=.9); _face(it, P - P.mean(1, keepdims=True))
    for j, o in ((0, -1), (-1, 1)): K.grid(np.stack([P[j][:n // 2 + 1], P[j][::-1][:n // 2 + 1]], 1), 'camo', ap, out=(o, 0, 0), lod=1, dens=.7)
    W = np.stack([P[2:5, 2], P[2:5, -3]], 1); K.grid(W, 'zinc', q, out=(0, -1, 0), lod=1, dens=.7)                                                # wall ahead of the tab
    for j, o in ((2, 1), (4, -1)): K.grid(np.stack([P[j][:3], P[j][::-1][:3]], 1), 'zinc', q, out=(o, 0, 0), lod=1, dens=.7)
    c5, s5 = np.cos(np.radians(-9)), np.sin(np.radians(-9)); tx = np.array([TAB[0] + .7, 158, TAB[1] - .7]); Q = []
    for u in tx: s_ = sect(u); C = (s_[2] + s_[-3]) / 2; V = np.vstack([s_[:2], s_[2] + [0, -.8, 0], C + [0, .1, 0], s_[-3] + [0, -.8, 0], s_[-2:]]); o = V - C; Q.append(np.stack([V[:, 0], C[1] + c5 * o[:, 1] - s5 * o[:, 2], C[2] + s5 * o[:, 1] + c5 * o[:, 2]], 1))
    Q = np.stack(Q); it = K.grid(Q, 'camo', ap, crease=48, lod=1, dens=.9); _face(it, Q - Q.mean(1, keepdims=True)); [K.grid(np.stack([Q[j][:4], Q[j][::-1][:4]], 1), 'camo', ap, out=(o, 0, 0), lod=0) for j, o in ((0, -1), (-1, 1))]
    K.tube([sect(150.)[3] + [0, 2, .1], sect(150.)[3] + [0, 1, 1.3], sect(150.)[1] + [0, -1.5, 2.0], sect(150.)[1] + [0, -2.5, .3]], .28, 'alub', q, sides=5, lod=0)                                         # tab push rod
    for u in (84, 164, 244): h = hinge(u); zb = fz(h, _ch(u), _th(u), False); K.box((u - .6, h - 9, zb - 1.9), (u + .6, h + 6, zb + .4), 'zinc', q, bev=.3, lod=0, dens=.8); K.tube([(u - 1.4, h - 1.5, zb - .9), (u + 1.4, h - 1.5, zb - .9)], .7, 'alub', q, sides=6, lod=0)
    # the flap: thick nose, open torn end with its ribs, pitched down off its arms, one arm free
    fp = K.part(seed=4, burnt=1, lines=[dict(ax='x', at=np.arange(-190, -50, 28.), al='y', st='rivet', sp=2.2, r=.45), dict(ax='y', at=[-94], al='x', st='lap', sp=2.4, r=.45)]); qs = np.r_[0, .16, .3, .41, .47, .5, .53, .6, .75, 1.]; xs = np.array([-200, -186, -160, -125, -90, -64, -50.]); P = []
    for u in xs: d, z = foil(qs, 29.5, 6.6); tw = .02 * (u + 125) / 75; b = -1.2 * np.exp(-((u + 90) / 9) ** 2); P.append(np.stack([np.full(len(qs), u) + (2.5 * np.sin(qs * 21) if u < -199 else 0), -95 + d, -1.6 + d * (.29 + tw) + z + b * (qs < .5)], 1))
    P = np.stack(P); it = K.grid(P, 'camo', fp, crease=48, dens=.9); _face(it, P - P.mean(1, keepdims=True)); m = len(qs) // 2; K.grid(np.stack([P[-1][:m + 1], P[-1][::-1][:m + 1]], 1), 'camo', fp, out=(1, 0, 0), lod=1); I = P.copy(); C = P.mean(1, keepdims=True); I = C + (P - C) * [1, .985, .88]; I[:, 0], I[:, -1] = P[:, 0] + [0, .6, 0], P[:, -1] + [0, .6, 0]; it = K.grid(I[:3], 'zinc', q, lod=1, dens=.6); _face(it, -(I - C)[:3]); V = np.stack([I[1][:m + 1], I[1][::-1][:m + 1]], 1); K.grid(V, 'ribp', q, out=(-1, 0, 0), lod=1, dens=.8)
    for u, ok in ((-174, 1), (-125, 1), (-76, 1)):
        h = hinge(u); a = np.array([u, h + 1., -1.5]); b = np.array([u, -82.5, .3]); w = np.linspace(0, 1, 5); c = lerp(a, b, w[:, None]) - np.outer(np.sin(np.pi * w) * 4.2, [0, 0, 1]); hh = np.array([4.2, 3.6, 2.9, 2.1, 1.5]); G = np.stack([c - np.outer(hh, [0, 0, 1]), c + np.outer(hh, [0, 0, 1])], 1)
        for o in (-1, 1): K.grid(G + [o * .35, 0, 0], 'zinc', q, out=(o, 0, 0), lod=1, dens=.9)
        for j, o in ((0, -1), (1, 1)): K.grid(np.stack([G[:, j] - [.35, 0, 0], G[:, j] + [.35, 0, 0]], 1), 'torn', q, out=(0, 0, o), lod=1, dens=.6)
        for e in (a + [0, -2.5, 0], b + [0, 1, 0]): K.tube([e - [1.4, 0, 0], e + [1.4, 0, 0]], .85, 'alub', q, sides=6, lod=0)


def qrowaft(x): return qof(hinge(x), _ch(x)) * .5


# ---------------------------------------------------------------- ambient occlusion of the whole model
class Ambient:
    """smooth AO from the area density of the LOD0 mesh. The baker's own voxel AO samples long thin triangles too thinly and steps with its
    2 u voxels (bars on the floor, dashes on the skin); here every surface is splatted with its area, trilinearly, and what a flat plate would
    see of itself is subtracted. Built on the first call"""
    def __init__(self, mesh, ground=None, res=1.5, scales=((2.6, 1.0), (5, .9), (10, .75), (20, .6))): self.m, self.g, self.r, self.sc, self.v = mesh, ground, res, scales, None

    def build(self):
        from scipy.ndimage import gaussian_filter
        m, h = self.m, self.r; lo, hi = m.bounds(); lo = lo - 24; dim = np.ceil((hi + 24 - lo) / h).astype(int) + 1; A = m.V[m.F]; ar = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1) / 2; k = np.maximum(np.ceil(ar / (.30 * h * h)).astype(int), 1); f = np.repeat(np.arange(len(k)), k); j = np.arange(len(f)) - np.repeat(np.cumsum(k) - k, k)
        a, b = (.5 + j * .7548776662) % 1, (.5 + j * .5698402910) % 1; w = a + b > 1; a, b = np.where(w, 1 - a, a), np.where(w, 1 - b, b); P = A[f, 0] + (A[f, 1] - A[f, 0]) * a[:, None] + (A[f, 2] - A[f, 0]) * b[:, None]; W = (ar / k)[f] / h ** 3; q = (P - lo) / h; i = np.floor(q).astype(int); t = q - i; D = np.zeros(int(dim.prod()))
        for c in np.ndindex(2, 2, 2): D += np.bincount(np.ravel_multi_index((i + c).T, dim), W * np.prod(np.where(np.array(c) > 0, t, 1 - t), axis=1), minlength=len(D))
        D = D.reshape(dim).astype(np.float32)
        if self.g is not None: D[:, :, int(round((self.g - lo[2]) / h))] += 1 / h
        self.lo = lo; self.v = [gaussian_filter(D, s / 2 / h, mode='nearest') for s, _ in self.sc]

    def __call__(self, P, N):
        from scipy.ndimage import map_coordinates
        if self.v is None: self.build()
        o = np.zeros(len(P), np.float32); ws = sum(w for _, w in self.sc)
        for (s, w), v in zip(self.sc, self.v): o += w / ws * np.clip((s * map_coordinates(v, ((P + N * s - self.lo) / self.r).T, order=1, mode='nearest') - .23) * 1.1, 0, 1)
        return np.clip(1.04 - .92 * o, .2, 1).astype(np.float32)


def _lit(sh, amb):
    """the shaders with this AO in place of the baker's"""
    def wrap(f):
        def g(c):
            c.ao = amb(c.P, c.N); m = S_part(c, 'mir') > 0                      # both walls share these texels: take the lighter side, or one wall's seats darken the other
            if m.any(): f_ = np.array([1., -1, 1]); c.ao = np.where(m, np.maximum(c.ao, amb(c.P * f_, c.N * f_)), c.ao).astype(np.float32)
            c.edge = 0 * c.ao; o = f(c); o['ao'] = c.ao; return o
        return g
    return {k: wrap(f) for k, f in sh.items()}


# ---------------------------------------------------------------- materials
TAN, GRN, DGRN, GREY = _c(.470, .410, .300), _c(.275, .305, .190), _c(.165, .200, .135), _c(.50, .52, .505)
BARE, OXIDE, ASH, SOOT = _c(.55, .555, .55), _c(.47, .465, .445), _c(.60, .585, .555), _c(.070, .067, .063)


def _fire(c, x0, w): return smoothstep(-.12, .3, (c.P[:, 0] - x0 + 52 * (np.clip(c.P[:, 2] / 134, 0, 1.1) - .33)) / w + .62 * M.nz(c.P, .016, 4, 401) + .15 * M.nz(c.P, .12, 3, 402)) * S_part(c, 'burnt')          # it climbed: at the crown it reached further aft


def S_part(c, k): return np.array([p.get(k, 0.) for p in c.parts], np.float32)[c.part]


def _lift(f, lo):
    """inside parts: `f` with its occlusion kept above lo. It goes into both the colour and the AO map, so without a floor corners turn black"""
    def g(c): c.ao = np.maximum(lo + (1 - lo) * c.ao, lo).astype(np.float32); return f(c)
    return g


def _chips(c, a, k=1.0):
    """paint worn off where boots and hands go (the part's `wear`): few, large, dull oxidised metal with a rim of primer; scuffs round them"""
    w = M._near(c, 'wear')
    if w.max() <= 0: return a
    P = c.P; n, f = M.nz(P, .17, 4, 611), M.nz(P, .9, 3, 612); e = n * 1.15 + .16 * f + .85 * w * k; core, rim = smoothstep(.60, .64, e), smoothstep(.52, .56, e); sc = smoothstep(.10, .02, np.abs(M.nz(P, (.09, .9, 1.3), 3, 613))) * smoothstep(.12, .6, w) * smoothstep(-.1, .3, n)
    col = mix(a['color'], a['color'] * 1.22 + .03, sc * .5); col = mix(col, _c(.36, .365, .24) * (1 + .2 * f[:, None]), rim * .85); col = mix(col, _c(.445, .435, .405) * (1 + .22 * f[:, None] + .15 * n[:, None]), core); a['color'] = col; a['metal'] = np.maximum(a['metal'] * (1 - rim), core * .38); a['rough'] = mix_(a['rough'], .70 + .08 * f, core); a['height'] = a['height'] - .05 * core - .02 * rim; return a


def mix_(a, b, t): return a * (1 - t) + b * t


def _mixout(a, b, t):
    o = {}
    for k in ('color', 'rough', 'metal', 'height'): o[k] = a[k] * (1 - (t[:, None] if k == 'color' else t)) + b[k] * (t[:, None] if k == 'color' else t)
    return o


def _strip(c): u, v, w, h = M.uv(c); k = w >= h; return np.where(k, u, v), np.where(k, v, u), np.maximum(w, h), np.minimum(w, h)      # along, across, length, width of a chart, per texel


def _seg(u, v, a, b):
    d = np.array([b[0] - a[0], b[1] - a[1]]); t = np.clip(((u - a[0]) * d[0] + (v - a[1]) * d[1]) / max(d @ d, 1e-9), 0, 1); return np.hypot(u - a[0] - t * d[0], v - a[1] - t * d[1])


_GL = {'U': [[(0, 1), (0, .2), (.15, 0), (.45, 0), (.6, .2), (.6, 1)]], 'S': [[(.6, .82), (.45, 1), (.15, 1), (0, .85), (0, .64), (.13, .52), (.47, .48), (.6, .36), (.6, .15), (.45, 0), (.15, 0), (0, .18)]], 'A': [[(0, 0), (.3, 1), (.6, 0)], [(.12, .32), (.48, .32)]], 'I': [[(.05, 0), (.05, 1)]],
       'R': [[(0, 0), (0, 1), (.42, 1), (.58, .87), (.58, .63), (.42, .5), (0, .5)], [(.33, .5), (.6, 0)]], 'F': [[(0, 0), (0, 1), (.58, 1)], [(0, .52), (.46, .52)]], 'O': [[(.15, 0), (0, .2), (0, .8), (.15, 1), (.45, 1), (.6, .8), (.6, .2), (.45, 0), (.15, 0)]], 'C': [[(.6, .8), (.45, 1), (.15, 1), (0, .8), (0, .2), (.15, 0), (.45, 0), (.6, .2)]], 'E': [[(.58, 0), (0, 0), (0, 1), (.58, 1)], [(0, .52), (.46, .52)]], 'X': [[(0, 0), (.6, 1)], [(0, 1), (.6, 0)]], 'T': [[(.3, 0), (.3, 1)], [(0, 1), (.6, 1)]], '.': [[(.05, 0), (.05, .01)]]}


def lettering(u, v, text, h, th=.17):
    """signed distance (units, below 0 inside) of block capitals h high, centred on (0, 0); drawn from strokes, no font needed"""
    adv = [(.42 if ch in 'I.' else .5 if ch == ' ' else 1.) * .86 for ch in text]; x = -sum(adv) / 2 + .13; d = np.full(len(u), 1e3, np.float32); U, V = u / h, v / h + .5
    for ch, a in zip(text, adv):
        for ln in _GL.get(ch, ()):
            for p, q in zip(ln[:-1], ln[1:]): d = np.minimum(d, _seg(U - x, V, (p[0], p[1] * (1 - th) + th / 2), (q[0], q[1] * (1 - th) + th / 2)))
        x += a
    return (d - th / 2) * h


def insignia(u, v, R, aa):
    """US star and bar of 1947: star in a blue disc of radius R, white bars with a red stripe, blue border -> colour, cover"""
    BL, WH, RD = _c(.125, .150, .235), _c(.70, .69, .63), _c(.44, .15, .125); r = np.hypot(u, v); a = (np.arctan2(u, v) + np.pi / 5) % (2 * np.pi / 5) - np.pi / 5; k = np.cos(np.pi * .4) / np.cos(np.pi / 5) * 1.0; p, q = r * np.cos(a), r * np.abs(np.sin(a)); A, B = np.array([R, 0]), np.array([R * k * np.cos(np.pi / 5), R * k * np.sin(np.pi / 5)]); e = B - A; e = np.array([e[1], -e[0]]) / np.hypot(*e); star = (p - A[0]) * e[0] + q * e[1]; star = star if (0 - A[0]) * e[0] < 0 else -star
    bv = v - .059 * R; box = lambda x1, h: np.maximum(np.abs(u) - x1, np.abs(bv) - h); cov = lambda d: np.clip(.5 - d / (2 * aa), 0, 1); outer = np.minimum(r - 1.125 * R, box(2.125 * R, .375 * R)); c = np.broadcast_to(BL, (len(u), 3)); bars = np.maximum(box(2 * R, .25 * R), R - r + .125 * R * 0); c = mix(c, WH, cov(bars)); c = mix(c, RD, cov(np.maximum(bars, np.abs(bv) - .0833 * R))); c = mix(c, WH, cov(star)); return c, cov(outer)


def _scorch(c, b, f, F, up=None, plume=0., inner=False):
    """burnt aluminium: paint browned and blistered at the border, then soot, then pale oxide and ash washed by rain; seams and rivets stay"""
    P, N = c.P, c.N; n1, n2, n3 = M.nz(P, .02, 4, 501), M.nz(P, .13, 4, 502), M.nz(P, .8, 3, 503); up = np.clip(N[:, 2], 0, 1); steep = 1 - np.abs(N[:, 2]); soot = _c(.200, .193, .182) if inner else SOOT
    e = f + .16 * n2 + .05 * n3; z1, z2, z3 = smoothstep(.03, .25, e), smoothstep(.24, .42, e), smoothstep(.50, .74, e + .12 * up + .12 * n1)
    rain = smoothstep(.0, .6, .62 * M.nz(P, (.24, .24, .016), 4, 504) + .6 * M.nz(P, .07, 4, 507)) * steep; flake = smoothstep(-.12, .34, M.nz(P, .5, 3, 508) + .35 * n2); lick = smoothstep(.05, .6, M.nz(P, (.045, .045, .012), 4, 505) + .3 * n2)
    gb = b @ _c(.3, .5, .2).astype(np.float32); col = mix(b, (.25 * b + .75 * gb[:, None]) * _c(.62, .55, .47) + _c(.028, .023, .017), z1); bl = smoothstep(.30, .42, n3 * .75 + n2 * .5) * z1 * (1 - z2); col = mix(col, _c(.335, .325, .305) * (1 + .25 * n2[:, None]), bl * .85); ring = smoothstep(.20, .30, n3 * .75 + n2 * .5) * z1 * (1 - z2) - bl; col = mix(col, SOOT * 1.6, ring.clip(0) * .6)
    col = mix(col, soot * (1.15 + .5 * n2[:, None] + .3 * n3[:, None]), z2 * .93)
    ox = mix(_c(.275, .265, .25), OXIDE, np.clip(.45 + .6 * n2 + .30 * n3 + .3 * n1, 0, 1)); ox = mix(ox, ASH, smoothstep(.2, .7, n2 + .3 * up + .25 * n3) * .45); ox = mix(ox, _c(.235, .205, .175), smoothstep(.2, .55, M.nz(P, (.07, .07, .04), 4, 506)) * .5); ox = ox * (.86 + .24 * flake[:, None])
    k = z3 * np.clip(.30 + .60 * rain * steep + .42 * up + .30 * n1 + .12 * n2, 0, 1) * (1 - .75 * lick * (1 - .4 * rain) * (1 - .6 * up)); k = k * (1 - np.clip(plume, 0, .92)); 
    if inner:                                                         # sheltered from the rain: ash on every ledge, pale heat rings, runs only near the open end
        rg = M.nz(P, .035, 3, 509); rings = smoothstep(.06, .0, np.abs(np.abs(rg) - .15)) * .45 + smoothstep(.10, .36, rg) * 1.05; col = mix(col, _c(.225, .185, .150), smoothstep(.05, .35, M.nz(P, .05, 3, 510)) * z2 * .5); k = np.clip(k * (.55 + .5 * smoothstep(235, 300, P[:, 0])) + (.16 + rings * .75) * z3 * (.55 + .45 * flake) + smoothstep(.35, .85, up) * z2 * .72, 0, .92)
    col = mix(col, ox, k); col = mix(col, col * .72, flake * z2 * (1 - k) * .5); h = .05 * n3 + .05 * ring.clip(0) - .03 * bl - .06 * flake * z2
    g = riv = 0 * f
    if F is not None: h = h + F.h; g, riv = F.groove, F.rivet; col = mix(col, soot * .8, np.clip(g * .85 + np.clip(riv * 3, 0, 1) * (1 - np.clip(riv * 1.5, 0, 1)) * .45, 0, 1)); col = mix(col, ox * 1.15, smoothstep(.5, .9, riv) * .35 * z2); col = col * (.93 + .14 * F.tone[:, None])
    return dict(color=np.clip(ao_tint(col, c, .4), 0, 1), rough=np.clip(.80 - .12 * k + .06 * n3 - .1 * bl, .3, 1), metal=np.clip(.26 * k * (1 - .6 * up) + .25 * bl, 0, 1), height=h)


def _bares(c, out):
    """scraped metal round the bursts of the wing skin: the part's `bare` = [(x, y, rx, ry)]"""
    P = c.P
    for p in np.unique(c.part):
        for x, y, a, b in c.parts[p].get('bare', ()):
            s = np.nonzero((c.part == p) & (np.abs(P[:, 0] - x) < a * 1.6) & (np.abs(P[:, 1] - y) < b * 1.6) & (c.N[:, 2] > 0))[0]
            if len(s): d = np.hypot((P[s, 0] - x) / a, (P[s, 1] - y) / b); n = M.nz(P[s], .5, 4, 571); k = smoothstep(.98, .90, d + .34 * n); out['color'][s] = mix(out['color'][s], _c(.43, .425, .40) * (1 + .3 * n[:, None]), k * .8); out['metal'][s] = np.maximum(out['metal'][s], k * .35); out['rough'][s] = out['rough'][s] * (1 - .3 * k)
    return out


def _winrings(c, out):
    """the alloy rings of the round windows, for the lower LODs: at LOD0 the real ring lies over them"""
    P = c.P; aa = .5 / c.d
    for p in np.unique(c.part):
        for x, z in c.parts[p].get('wins', ()):
            s = np.nonzero((c.part == p) & (np.abs(P[:, 0] - x) < 10) & (np.abs(P[:, 2] - z) < 10))[0]
            if len(s): d = np.hypot(P[s, 0] - x, P[s, 2] - z); k = np.clip((8.45 - d) / (2 * aa) + .5, 0, 1); q = smoothstep(7.9, 7.5, d); out['color'][s] = mix(out['color'][s], mix(_c(.41, .42, .395), _c(.075, .075, .07), q) * (1 - .55 * smoothstep(0, .3, _fire(c, 205, 120)[s]))[:, None], k); out['metal'][s] *= 1 - k; out['rough'][s] = mix_(out['rough'][s], .55, k)
    return out


def _holes(c, out):
    """bullet and splinter holes: bent-in dark hole, bare ring, chipped paint"""
    P = c.P
    for p in np.unique(c.part):
        for ax, a, b, r in c.parts[p].get('shots', ()):
            i, j = 'xyz'.index(ax[0]), 'xyz'.index(ax[1]); d = np.hypot(P[:, i] - a, P[:, j] - b); s = np.nonzero((c.part == p) & (d < r * 5))[0]
            if not len(s): continue
            t = np.arctan2(P[s, j] - b, P[s, i] - a); q = d[s] / (r * (1 + .22 * np.sin(3 * t + a) + .13 * np.sin(5 * t + b))); chip = smoothstep(2.6, 1.7, q + .28 * np.sin(3 * t + a * 3) + .22 * np.sin(5 * t + b * 2) + .5 * M.nz(P[s], .9, 3, 572)); out['color'][s] = mix(mix(out['color'][s], BARE * .72, chip * .75), M.BLACK * .5, smoothstep(1.08, .92, q)); out['metal'][s] = np.maximum(out['metal'][s], chip * .7) * (q > 1); out['rough'][s] = out['rough'][s] * (1 - .35 * chip); out['height'][s] += -.5 * smoothstep(1.7, .7, q) + .12 * smoothstep(1.5, 1.2, q) * smoothstep(1., 1.2, q)
    return out


def shaders(fx, fw, sgn=1):
    """fx, fw: where along x the fire starts and how fast it takes over (sgn -1: the fire was at the -x end). 'leaf', 'stem' and 'crazed' are
    also used by the other wrecks"""
    fus = fx > 0; WIN = WINX if fus else []
    fire = lambda c: _fire(c, fx, fw) if sgn > 0 else smoothstep(-.12, .3, (fx - c.P[:, 0]) / fw + .38 * M.nz(c.P, .018, 4, 401) + .12 * M.nz(c.P, .12, 3, 402)) * S_part(c, 'burnt')
    def pattern(c):
        P = c.P; n = M.nz(P, (.0105, .0105, .015), 3, 421); m = M.nz(P, (.012, .012, .016), 3, 427); sp = .007 * M.nz(P, .9, 2, 423) + .010 * M.nz(P, .22, 2, 424); b = mix(DGRN, GRN, smoothstep(-.010, .010, m + sp)); b = mix(b, TAN, smoothstep(.104, .124, n + sp)); return mix(b, GREY, smoothstep(-.62, -.72, c.N[:, 2] + .05 * n))
    def camo(c):
        P, N = c.P, c.N; F = M.Fields(c, c.d); h0 = F.h; b = pattern(c); n2, n3 = M.nz(P, .16, 4, 12), M.nz(P, .9, 3, 13); aa = .6 / c.d; steep = 1 - np.abs(N[:, 2]); rain = smoothstep(.0, .6, M.nz(P, (.20, .20, .012), 4, 428)) * steep
        if fus:                                                       # repairs in fresher paint; star and bar behind the wing, service name below it
            sd = S_part(c, 'side')
            for x, z, w, h, s, t in ((-262, 74, 9, 6, 1, 1.13), (-78, 44, 7, 9, 1, .86), (118, 40, 11, 6, 1, 1.12), (-168, 114, 8, 5, -1, .85), (10, 38, 6, 9, -1, 1.14), (72, 92, 12, 5, -1, .87), (-300, 52, 7, 7, -1, 1.12)):
                a, e = np.abs(P[:, 0] - x) - w, np.abs(P[:, 2] - z) - h; d = np.maximum(a, e); m = (sd * s > 0) & (d < 1); b = np.where((m & (d < 0))[:, None], b * t + .006, b); F.h = F.h + np.where(m, .09 * smoothstep(aa, -aa, d), 0); F.groove = np.where(m, np.maximum(F.groove, smoothstep(2 * aa, 0, np.abs(d)) * .6), F.groove); al = np.where(a > e, P[:, 2] - z, P[:, 0] - x); q = np.clip(1 - ((d + 1.0) ** 2 + ((al / 3. + .5) % 1 * 3. - 1.5) ** 2) / .36, 0, 1) * m; F.rivet = np.maximum(F.rivet, q); F.h = F.h + .13 * np.sqrt(q)
            wall = (np.abs(N[:, 1]) > .3) & (sd != 0)
            for s, xc in ((1, -112.), (-1, -98.)):
                u, v = (P[:, 0] - xc) * -s, P[:, 2] - 48.; m = np.nonzero(wall & (sd == s) & (np.abs(u) < 36) & (np.abs(v) < 20))[0]
                if len(m): cl, a = insignia(u[m], v[m], 14.5, aa); fd = np.clip(.80 + .5 * n2[m] - .55 * rain[m] - .5 * smoothstep(.25, .5, n3[m]), 0, .92); b[m] = mix(b[m], cl, a * fd)
                u, v = (P[:, 0] - 104.) * -s, P[:, 2] - 99.; m = np.nonzero(wall & (sd == s) & (np.abs(u) < 84) & (np.abs(v) < 9))[0]
                if len(m): d = lettering(u[m], v[m], 'U.S. AIR FORCE', 12.5); b[m] = mix(b[m], _c(.055, .056, .058), np.clip(.5 - d / (2 * aa), 0, 1) * np.clip(.80 + .5 * n2[m] - .45 * rain[m], 0, .9))
        else:                                                         # right wing: star and bar below, black de-icer boot on the nose
            low = (N[:, 2] < 0) & (S_part(c, 'boot') > 0); th = np.radians(5.0); u0, v0 = P[:, 0] - 172., P[:, 1] - 4.; u, v = u0 * np.cos(th) + v0 * np.sin(th), -u0 * np.sin(th) + v0 * np.cos(th); m = np.nonzero(low & (np.abs(u) < 42) & (np.abs(v) < 24))[0]
            if len(m): cl, a = insignia(u[m], v[m], 18., aa); b[m] = mix(b[m], cl, a * np.clip(.82 + .5 * n2[m] - .4 * smoothstep(.2, .5, n3[m]), 0, .92))
            sp = np.array([q.get('span', (9e3, 9e3)) for q in c.chart_info])[c.chart]; u, v, w, h = M.uv(c); on = (sp[:, 0] < 9e3) * S_part(c, 'boot'); X = sp[:, 0] + u / w * (sp[:, 1] - sp[:, 0]); D = _ch(X) / 2 - (v / h - .5) * 158; bt = on * smoothstep(7.2, 6.9, D + .25 * n3); wrk = smoothstep(.06, .0, np.abs(M.nz(P, (.05, .5, .5), 3, 441))); b = mix(b, mix(_c(.082, .081, .078) * (1 + .45 * n2 + .5 * wrk)[:, None], _c(.19, .19, .175), smoothstep(.35, .5, n3 + .4 * n2)), bt); crk = 0 * D
            for a, wd, dp, ln in CREASES: crk = np.maximum(crk, smoothstep(.55, .15, np.abs(X - a + .35 * n3)) * np.exp(-(np.maximum(D, 0) / ln) ** 2) * min(1, dp / 4) * smoothstep(-.3, .1, n2 + .1))
            crk = crk * on * (N[:, 2] > -.6)
            for q in np.unique(c.part):                                    # fuel run aft from the fillers
                for x, y, l, wd in c.parts[q].get('stain', ()): t = (y - P[:, 1]) / l; sk = M.nz(P, (.55, .035, .55), 3, 442); e = smoothstep(1.25, .1, np.abs(P[:, 0] - x + 3.2 * M.nz(P, .06, 3, 443)) / (wd * (.55 + .9 * t.clip(0, 1)))) * smoothstep(-.12, .0, t) * smoothstep(1, .1, t + .35 * sk) * (N[:, 2] > 0) * (c.part == q); b = mix(b, b * _c(.46, .43, .37), np.clip(e * (.75 + 1.1 * sk), 0, .85))
        f = fire(c); wr = np.sin((P[:, 0] + P[:, 2]) * .52) * smoothstep(.05, .5, M.nz(P, .025, 3, 422)) * .10
        a = _chips(c, M.paint(c, b, rough=.74, wear=.0, dirt=1.15, mud=20, mudz=0 if fus else c.lo[2], fade=.55)); fine, dust = M.nz(P, (.8, 1.5, 1.5), 3, 431), M.nz(P, .055, 4, 432); scr = smoothstep(.030, .0, np.abs(M.nz(P, (.035, .8, .8), 3, 434))) * smoothstep(.05, .4, dust); a['color'] = mix(a['color'] * (1 + .06 * fine[:, None]), a['color'] * 1.16 + .035, np.clip(smoothstep(-.1, .5, dust + .3 * fine) * .5 + scr * .4, 0, 1)); a['height'] = a['height'] - h0 + F.h + wr + .10 * n2; a['color'] = mix(a['color'], a['color'] * .62, np.clip(np.clip(F.rivet * 3, 0, 1) * (1 - np.clip(F.rivet * 1.4, 0, 1)) + F.groove * .5, 0, 1) * .55)
        run = smoothstep(.12, .6, M.nz(P, (.33, .33, .014), 3, 429)) * steep; a['color'] = mix(a['color'], a['color'] * _c(.66, .60, .50), run * .45); a['color'] = mix(a['color'], a['color'] * 1.18 + .03, smoothstep(.1, .6, -n2 + .3 * N[:, 2]) * .22)
        a = M.moss(c, a, (.62 if fus else .34) * (1 - smoothstep(0, .3, f)) * (smoothstep(150, -120, P[:, 0]) * .7 + .3 if fus else 1), zref=0 if fus else None, h=70)
        if not fus: a['color'] = mix(mix(a['color'], M.BLACK, smoothstep(.0, .8, crk) * bt * .8), _c(.44, .435, .41), crk * (1 - bt) * .8); a['metal'] = np.maximum(a['metal'], crk * (1 - bt) * .4)
        if f.max() > 0:
            pl = 0 * f
            for x, k in zip(WIN[-2:], (.62, 1.)): z = P[:, 2] - 77; pl = np.maximum(pl, k * smoothstep(8 + np.abs(z) * .42, 1, np.abs(P[:, 0] - x + .55 * z) + 8 * n2) * smoothstep(-3, 6, z) * smoothstep(66, 14, z + 16 * n2) * (np.abs(N[:, 1]) > .1))          # smoke drawn out of the windows, up and aft
            if fus: ro = smoothstep(120, 235, P[:, 0] + 34 * M.nz(P, (.012, .05, .05), 3, 436)) * smoothstep(104, 132, P[:, 2]) * .8; pl = np.maximum(np.maximum(pl, ro), smoothstep(262, 330, P[:, 0] + 26 * n2) * smoothstep(20, 90, P[:, 2]) * .75)
            f = np.maximum(f, pl * .54 * S_part(c, 'burnt') * smoothstep(60, 110, P[:, 0]) if fus else f); a = _mixout(a, _scorch(c, a['color'], f, F, plume=pl), smoothstep(.0, .12, f))
        return _winrings(c, _holes(c, _bares(c, a)))
    def zinc(c, base=_c(.355, .368, .245)):
        F = M.Fields(c, c.d); a = M.paint(c, base, rough=.72, wear=.35, metalwear=.35, chip_to=_c(.45, .445, .42), dirt=1.3, mud=15, mudz=ZF if fus else c.lo[2], streak=.8, primer=_c(.5, .5, .4), fade=.15); f = fire(c); n = M.nz(c.P, .12, 4, 433); a['color'] = mix(a['color'], a['color'] * _c(.60, .56, .46), smoothstep(-.1, .5, n) * .4); return _winrings(c, _mixout(M.moss(c, a, .30 * (1 - f), h=40), _scorch(c, a['color'], f, F, inner=True), smoothstep(0, .1, f)))
    def zframe(c):
        """frame web: flanged lightening holes, a row of rivets along the skin side"""
        o = zinc(c, _c(.415, .43, .285)); u, v, w, h = M.uv(c); v = v / h; r = np.hypot((u + 3.) % 12 - 6, (v - .54) * 5.); fr = fire(c); e = smoothstep(.10, .03, np.minimum(np.abs(v - .97), 1)) * smoothstep(-.3, .3, M.nz(c.P, .4, 3, 437)); k = smoothstep(1.45, 1.30, r) * (u > 9) * (u < w - 6); g = smoothstep(.5, .15, np.abs(r - 1.75)) * (u > 9) * (u < w - 6); o['color'] = mix(mix(mix(o['color'], o['color'] * 1.35 + .03, g * .7), _c(.47, .465, .44), np.clip(e * .7 + g * .45 * smoothstep(.0, .3, M.nz(c.P, .5, 3, 438)), 0, 1) * (1 - .6 * fr)), M.BLACK * .8, k); o['metal'] *= 1 - k; o['height'] += .3 * g - .5 * k; q = np.clip(1 - (((u / 1.6) % 1 * 1.6 - .8) ** 2 + ((v - .12) * 5) ** 2) / .16, 0, 1); o['height'] += .15 * np.sqrt(q); o['color'] = mix(o['color'], o['color'] * .7, np.clip(q * 3, 0, 1) * (1 - np.clip(q * 1.5, 0, 1)) * .7); return o
    def zflange(c):
        """inner flange and small angles: paint worn along the edges, rivets down the middle"""
        o = zinc(c); u, v, w, h = M.uv(c); e = M.edge_wear(c, .38) * smoothstep(-.25, .25, M.nz(c.P, .5, 3, 435)) * (1 - smoothstep(0, .2, fire(c))); o['color'] = mix(o['color'], BARE * .85, e * .65); o['metal'] = np.maximum(o['metal'], e * .6); q = np.clip(1 - (((u / 2.4) % 1 * 2.4 - 1.2) ** 2 + (v - h * .3) ** 2) / .13, 0, 1) * (np.minimum(w, h) > 1.2); o['height'] += .13 * np.sqrt(q); return o
    def sparweb(c):
        o = zinc(c, _c(.40, .41, .25)); u, v, w, h = M.uv(c)
        for vv in (.9, h - .9, 2.2, h - 2.2): q = np.clip(1 - (((u / 1.7) % 1 * 1.7 - .85) ** 2 + (v - vv) ** 2) / .19, 0, 1); o['height'] += .2 * np.sqrt(q); o['color'] = mix(o['color'], o['color'] * .55, np.clip(q * 3, 0, 1) * (1 - np.clip(q * 1.5, 0, 1)) * .8)
        return o
    def floor(c):
        """aluminium planks: scoured grey metal and worn non-skid, scrapes from cargo skids, water and oil stains, a film of dried laterite"""
        P = c.P; F = M.Fields(c, c.d); x, y = P[:, 0], P[:, 1]; n = M.nz(P, .03, 4, 81); n2 = M.nz(P, .16, 4, 83); f_ = M.nz(P, .8, 3, 82); lane = smoothstep(50, 26, np.abs(y)); grit = smoothstep(.28, .52, .5 + .5 * n + .35 * n2 - .28 * lane + .15 * f_)
        col = mix(_c(.405, .40, .375), _c(.225, .230, .215), grit * .85) * (1 + .10 * n2 + .07 * f_)[:, None] * (.92 + .16 * F.tone[:, None]); sc = 0 * n
        for y0 in (-36, -18, 18, 36): sc = np.maximum(sc, smoothstep(5.5, .5, np.abs(y - y0 - 3 * M.nz(P, (.012, 0, 0), 2, 84 + y0))) * smoothstep(-.02, .28, M.nz(P, (.010, 2.6, 0), 3, 88)))
        fine = smoothstep(.30, .52, M.nz(P, (.020, 1.9, 0), 3, 89)) * .6; sc = np.maximum(sc, fine * lane); col = mix(col, _c(.58, .575, .55), sc * .65); a, b = x / 3.4, y / 3.4; q = (np.floor(a) + np.floor(b)) % 2; s, t = a % 1 - .5, b % 1 - .5; bar = smoothstep(.46, .32, np.where(q > 0, np.hypot((s + t) * .75, (s - t) * 2.6), np.hypot((s - t) * .75, (s + t) * 2.6))); col = mix(col, _c(.52, .515, .49), bar * (.25 + .4 * lane) * (1 - grit * .4))
        px, py = (x + 10) % 40 - 20, (np.abs(y) - 1) % 21 - 10.5; d = np.hypot(px, py); cup = smoothstep(2.75, 2.5, d); col = mix(col, _c(.09, .085, .075), cup * .9); col = mix(col, col * .55, smoothstep(5.5, 2.8, d) * .45); lipr = smoothstep(.45, .2, np.abs(d - 3.0)); col = mix(col, _c(.46, .455, .43), lipr * .55); rg = smoothstep(.32, .16, np.abs(np.hypot(px, py + .4) - 1.6)) * cup; col = mix(col, _c(.38, .37, .34), rg * .8)
        r = .60 + .10 * n + .06 * f_ - .16 * sc + .10 * grit; me = np.clip(.05 + .16 * sc + .06 * bar * lane - .1 * grit, 0, .22) * (1 - cup); oil = smoothstep(1.05, .55, np.hypot((x - 38) / 24, (y + 14) / 17) + .5 * n2) + .7 * smoothstep(1.05, .6, np.hypot((x + 92) / 15, (y - 22) / 10) + .5 * n2); col = mix(col, col * _c(.34, .30, .25), np.clip(oil, 0, 1) * .85); r = r - .22 * oil
        w0 = 64.; wet = smoothstep(.12, .42, n + .4 * smoothstep(-200, -330, x) + .7 * smoothstep(34, 6, np.abs(x - 258)) - .1); col = mix(col, col * _c(.66, .64, .60), wet * .6); tide = smoothstep(.09, .0, np.abs(n + .4 * smoothstep(-200, -330, x) - .16)) * (1 - smoothstep(150, 200, x)); col = mix(col, _c(.47, .42, .33), tide * .35); r = r - .22 * wet
        sl = S_part(c, 'silt'); film = smoothstep(-.35, .45, n + .3 * n2) * .55 * sl; thick = smoothstep(.40, .70, .5 + .55 * n + .22 * n2 + .8 * smoothstep(w0 - 17, w0 + 1, np.abs(y)) + .55 * smoothstep(-225, -335, x) + .35 * (cup > .5) * (n2 > -.1) - .32 - .18 * lane) * sl
        mud = mix(_c(.40, .345, .265), _c(.29, .235, .17), .5 + .8 * n2); col = mix(col, _c(.40, .355, .28), film * .55); col = mix(col, mud * (1 + .16 * f_[:, None]), thick * .94); m = np.maximum(film * .5, thick); r = r * (1 - m) + .93 * m; me = me * (1 - m); col = mix(col, col * .42, F.groove * (1 - thick * .7) * .85)
        crack = smoothstep(.022, .0, np.abs(M.nz(P, .10, 3, 90))) * smoothstep(.1, .35, M.nz(P, .04, 3, 91)) * thick; col = mix(col, col * .62, crack * .6); h = .09 * bar * (1 - thick) * (1 - cup) + F.h * (1 - .8 * thick) - .5 * cup * (1 - thick * .8) + .16 * lipr * (1 - thick) + .2 * rg + thick * (.10 + .10 * f_) - .10 * crack - .03 * sc
        o = dict(color=np.clip(ao_tint(col, c, .5), 0, 1), rough=np.clip(r, .18, 1), metal=np.clip(me, 0, 1), height=h); fr = fire(c); F.h = h; F.rivet = 0 * n; F.groove = F.groove * .5; b = _scorch(c, col * .8, fr, F, inner=True); as_ = smoothstep(-.1, .5, n + .5 * n2) * smoothstep(.4, .7, fr); b['color'] = mix(b['color'], _c(.50, .48, .45) * (1 + .15 * f_[:, None]), as_ * .55 * (1 - cup)); b['color'] = mix(b['color'], M.BLACK, cup * .5); b['metal'] = b['metal'] * .4; b['rough'] = np.maximum(b['rough'] - .3 * wet, .3); return _mixout(o, b, smoothstep(0, .12, fr))
    def cloth(base, sun=1.0, weave=6.5, stitch=True, cross=0.):
        def f(c):
            c.ao = np.maximum(.55 + .45 * c.ao, .6).astype(np.float32); P = c.P; u, v, w, h = M.uv(c); n, n2, n3 = M.nz(P, .05, 4, 441), M.nz(P, .22, 4, 442), M.nz(P, 1.1, 3, 443); wv = np.cos(u * weave) * np.cos(v * weave); col = np.broadcast_to(base, (c.n, 3)) * (1 + .10 * n2 + .05 * wv)[:, None]; col = mix(col, col * 1.32 + _c(.05, .045, .035), smoothstep(-.1, .5, n) * .5 * sun); col = mix(col, _c(.30, .25, .17), smoothstep(.0, .5, n2 + .3 * n) * .45); col = mix(col, _c(.105, .10, .075), smoothstep(.22, .5, M.nz(P, .4, 4, 444)) * .55)
            al, ac, _, lo = _strip(c); ed = np.minimum(ac, lo - ac); hg = .02 * wv + .05 * n3
            if stitch: st = smoothstep(.09, .04, np.abs(ed - np.where(lo < 3, .30, 1.0))) * (np.cos(al * 14) > -.35); fold = smoothstep(.42, .30, ed * np.where(lo > 3, 1, 2.6)); col = mix(col, _c(.62, .56, .46), st * .32); col = mix(col, col * .7, fold * .5); hg = hg - .05 * st + .05 * fold
            if cross: a_, b_ = np.abs((al - 1.05 + cross / 2) % cross - cross / 2), np.abs(ac - lo / 2); bx = np.maximum(a_, b_); st = np.maximum(smoothstep(.15, .05, np.abs(bx - .72)), smoothstep(.15, .05, np.abs(a_ - b_)) * (bx < .72)); col = mix(col, _c(.62, .54, .42), st * .6); hg = hg - .06 * st            # box stitches where it crosses the uprights
            o = dict(color=np.clip(ao_tint(col, c, .5), 0, 1), rough=.90 + .04 * n3, metal=0 * n, height=hg); fr = smoothstep(.02, .4, fire(c)); o['color'] = mix(o['color'], _c(.072, .062, .056) * (1 + .4 * n2[:, None]), fr * .95); return o
        return f
    def quilt(c):
        """quilted lining: diamonds held by buttons, mildewed, scorched towards the fire"""
        P = c.P; u, v, w, h = M.uv(c); a, b = u / 6.2, v / 6.2; p, q = (a + b) % 1 - .5, (a - b) % 1 - .5; l = np.minimum(.5 - np.abs(p), .5 - np.abs(q)); pf = np.sqrt(np.clip(l * 2, 0, 1)); n, n2 = M.nz(P, .09, 4, 451), M.nz(P, .5, 4, 452); col = _c(.36, .365, .285) * (1 + .12 * n[:, None] + .05 * n2[:, None]); col = mix(col, col * .55, smoothstep(.22, .0, pf) * .8); bt = np.hypot((np.abs(p) - .5), (np.abs(q) - .5)); col = mix(col, _c(.18, .18, .15), smoothstep(.10, .07, bt)); col = mix(col, _c(.17, .165, .11), smoothstep(.1, .55, n + .35 * n2) * .6); col = mix(col, _c(.46, .42, .33), smoothstep(.15, .6, -n + .2 * n2) * .35)
        ed = np.minimum(np.minimum(u, w - u), np.minimum(v, h - v)); col = mix(col, col * .72, smoothstep(1.0, .7, ed) * .8); fr = smoothstep(-.02, .22, fire(c)); col = mix(col, SOOT * (1.3 + .5 * n2[:, None]), fr * .92); return dict(color=np.clip(ao_tint(col, c, .5), 0, 1), rough=.88 + .05 * n2, metal=0 * n, height=.55 * pf * smoothstep(0, 1.2, ed) + .06 * n2)
    def crazed(c): u, v, w, h = M.uv(c); n = M.nz(c.P, .5, 4, 451); k = smoothstep(.06, .02, np.abs(M.nz(c.P, .35, 2, 452))); return dict(color=mix(_c(.16, .18, .165), _c(.40, .39, .33), np.clip(.5 + .8 * n, 0, 1)) + .15 * k[:, None], rough=.3 + .4 * np.clip(.5 + n, 0, 1), metal=0 * n, height=.05 * k)
    def pane_(c): n = M.nz(c.P, .22, 4, 455); f = M.nz(c.P, 1.2, 3, 456); k = smoothstep(.075, .0, np.abs(M.nz(c.P, .16, 2, 457))) * .7; g = np.clip(.30 + .8 * n + .2 * f, 0, 1); fr = fire(c) if fus else 0 * n; col = mix(_c(.085, .10, .10), _c(.33, .33, .27), g); col = mix(col, _c(.05, .047, .044), smoothstep(0, .3, fr) * .85); return dict(color=np.clip(col + .18 * k[:, None] * (1 - g[:, None]), 0, 1), rough=np.clip(.14 + .6 * g, 0, 1), metal=0 * n, height=-.04 * k)
    def filler(c):
        """collar and cap of a fuel filler in the wing's own paint: seam, screws, edges worn by the hose"""
        b = pattern(c); u, v, w, h = M.uv(c); n, f = M.nz(c.P, .5, 4, 651), M.nz(c.P, 1.8, 3, 652); a = M.paint(c, b * .94, rough=.7, wear=.0, dirt=1.2, fade=.4, fields=False); t = v / h * 6.05; seam = smoothstep(.30, .12, np.abs(t - 1.75)); q = np.clip(1 - (((u / w * 10) % 1 - .5) ** 2 * (w / 10) ** 2 + (t - .95) ** 2) / .16, 0, 1); e = np.clip(smoothstep(.5, .1, np.abs(t - .5)) + smoothstep(.35, .1, np.abs(t - 2.25)) + smoothstep(4.0, 5.6, t) * .8, 0, 1) * smoothstep(-.25, .15, n + .3 * f)
        a['color'] = mix(a['color'], _c(.46, .455, .43), e * .8); a['metal'] = np.maximum(a['metal'], e * .4); a['color'] = mix(a['color'], M.BLACK, seam); a['color'] = mix(a['color'], a['color'] * .5, np.clip(q * 3, 0, 1) * (1 - np.clip(q * 1.4, 0, 1))); a['height'] = a['height'] + .12 * np.sqrt(q) - .2 * seam; return a
    def tank(c):
        """pylon tank: thin grey lacquer over aluminium, scraped bright on its folds, muddy where it lies"""
        P = c.P; n, n2, n3 = M.nz(P, .10, 4, 661), M.nz(P, .4, 4, 662), M.nz(P, (.9, .12, .9), 3, 663); a = M.paint(c, _c(.365, .37, .34), rough=.62, wear=.8, dirt=1.4, mud=13, mudz=c.lo[2], fade=.5, streak=1.); k = smoothstep(.16, .40, n3 * .8 + .5 * n2) * smoothstep(-.2, .3, n); a['color'] = mix(a['color'], _c(.47, .47, .455) * (1 + .25 * n2[:, None]), k * .7); a['metal'] = np.maximum(a['metal'], .45 * k); a['rough'] = a['rough'] * (1 - .3 * k)
        a['color'] = mix(a['color'], a['color'] * _c(.50, .42, .32), smoothstep(.05, .5, M.nz(P, (.3, .3, .02), 4, 664)) * .6); return M.moss(c, a, .45, h=24)
    def panein(c):
        """the same pane from inside: milky old acrylic with the daylight behind it, grime at the rim, crazing as dark hair lines"""
        u, v, w, h = M.uv(c); P = c.P; r = np.hypot(u / w - .5, v / h - .5) * 2; n, f = M.nz(P, .22, 4, 455), M.nz(P, 1.2, 3, 456); fr = fire(c) if fus else 0 * n; col = mix(_c(.70, .725, .66), _c(.50, .52, .45), np.clip(.35 + .9 * n + .2 * f, 0, 1)); col = mix(col, _c(.27, .255, .19), smoothstep(.62, 1.02, r + .22 * n + .08 * f) * .85); k = smoothstep(.045, .0, np.abs(M.nz(P, .16, 2, 457))); col = mix(col, col * .42, k * .75); run = smoothstep(.15, .5, M.nz(P, (.5, .5, .03), 3, 459)); col = mix(col, col * _c(.72, .70, .60), run * .6); col = mix(col, _c(.16, .145, .125), smoothstep(.05, .5, fr) * .8); c.ao = np.ones_like(c.ao); return dict(color=np.clip(col, 0, 1), rough=.35 + .3 * smoothstep(.6, 1, r), metal=0 * n, height=-.03 * k)
    def melt(c):
        """aluminium that ran and set again: dull silver skin, wrinkled, dross and ash in the hollows"""
        P = c.P; n, n2, n3 = M.nz(P, .11, 4, 621), M.nz(P, .45, 4, 622), M.nz(P, 1.5, 3, 623); u, v, w, h = M.uv(c); wr = np.sin(9 * n + 4 * n2); col = mix(_c(.50, .50, .485), _c(.30, .295, .28), smoothstep(-.2, .5, n2 + .4 * n3)); col = mix(col, _c(.13, .125, .115), smoothstep(.25, .55, n2 - .3 * n)); col = mix(col, _c(.55, .54, .51), smoothstep(.2, .6, n3) * .3); return dict(color=np.clip(ao_tint(col, c, .35), 0, 1), rough=.52 + .2 * smoothstep(-.2, .5, n2), metal=np.clip(.55 - .6 * smoothstep(-.1, .5, n2 + .4 * n3), 0, 1), height=.10 * wr + .10 * n2)
    def exit_(c):
        """red plate with worn cream capitals"""
        u, v, w, h = M.uv(c); n, f = M.nz(c.P, .5, 4, 631), M.nz(c.P, 1.6, 3, 632); aa = .5 / c.d; d = lettering(u - w / 2, v - h / 2, 'EXIT', h * .62, .2); b = np.minimum(np.minimum(u, w - u), np.minimum(v, h - v)); col = np.broadcast_to(_c(.36, .085, .06), (c.n, 3)) * (1 + .2 * n[:, None]); k = np.maximum(np.clip(.5 - d / (2 * aa), 0, 1), np.clip((.22 - np.abs(b - .55)) / (2 * aa) + .5, 0, 1)) * np.clip(1 - 1.2 * smoothstep(.1, .5, n + .4 * f), .25, 1); col = mix(col, _c(.62, .58, .47), k); col = mix(col, _c(.25, .21, .15), smoothstep(.05, .5, n - .2 * f) * .5); return dict(color=np.clip(ao_tint(col, c, .3), 0, 1), rough=.62 + .1 * n, metal=0 * n, height=.02 * n)
    def winring(c):
        """window frame: bare alloy ring, twelve screws"""
        u, v, w, h = M.uv(c); n = M.nz(c.P, .5, 4, 458); f = fire(c); a = (u / w * 16) % 1 - .5; vv = v / h; col = mix(_c(.36, .37, .345), _c(.285, .305, .205), smoothstep(-.35, .25, n)); q = np.clip(1 - ((a * w / 16) ** 2 + ((vv - .27) * h) ** 2) / .14, 0, 1); col = mix(col, col * .5, np.clip(q * 3, 0, 1) * (1 - np.clip(q * 1.4, 0, 1))); col = mix(col, _c(.055, .055, .052), smoothstep(.50, .56, vv) * smoothstep(.72, .66, vv) * .8); o = dict(color=np.clip(ao_tint(col, c, .5), 0, 1), rough=.5 + .15 * n, metal=np.clip(.35 - .5 * n, 0, .6), height=.10 * np.sqrt(q) + .02 * n); return _mixout(o, _scorch(c, col, f, None), smoothstep(0, .12, f))
    def silt(c):
        """dried mud: fine grain, soft ripples left by the water, damp and mossy patches, here and there grit and bits of twig; ash where it burnt"""
        P = c.P; n, n2, g, g2 = M.nz(P, .07, 4, 461), M.nz(P, .3, 4, 462), M.nz(P, 1.1, 3, 463), M.nz(P, 2.6, 2, 465); fr = fire(c); rp = np.sin(P[:, 1] * 1.25 + 7 * n + .16 * P[:, 0] + 2.2 * n2) * smoothstep(-.15, .35, n); lot = smoothstep(.02, .4, M.nz(P, .045, 3, 466)); peb = smoothstep(.30, .40, g) * lot; tw = smoothstep(.05, .012, np.abs(M.nz(P, (.55, .16, .3), 2, 467))) * smoothstep(.22, .36, M.nz(P, .13, 2, 468))
        col = mix(_c(.335, .280, .205), _c(.455, .395, .300), np.clip(.5 + .9 * n + .3 * n2, 0, 1)) * (1 + .13 * g2 + .07 * rp + .06 * g)[:, None]; col = mix(col, col * _c(.60, .57, .52), smoothstep(.02, .42, -n + .25 * n2) * .75); col = mix(col, _c(.215, .245, .095), smoothstep(.12, .42, M.nz(P, .06, 4, 469) + .3 * n2) * .55); col = mix(col, _c(.40, .375, .325) * (1 + .5 * g2[:, None]), peb * .7); col = mix(col, _c(.17, .125, .08), tw * .75)
        ash = mix(_c(.22, .215, .205), _c(.50, .485, .455), np.clip(.5 + .9 * n2 + .5 * n, 0, 1)) * (1 + .12 * g2[:, None]); ash = mix(ash, _c(.07, .067, .062), smoothstep(.2, .55, .5 * g + n2) * .6); col = mix(col, ash, smoothstep(.1, .5, fr)); return dict(color=np.clip(ao_tint(col, c, .4), 0, 1), rough=.95 - .12 * smoothstep(.1, .5, -n), metal=0 * n, height=.10 * rp + .05 * g2 + .12 * n2 + .22 * peb + .16 * tw)
    def leaf(c): u, v, w, h = M.uv(c); a, b = u / w, v / h - .5; n = M.nz(c.P, .25, 3, 471); col = mix(_c(.13, .20, .055), _c(.30, .36, .12), n + .5); vein = np.maximum(smoothstep(.05, .02, np.abs(b)), .7 * smoothstep(.09, .03, np.abs((a * 5 - np.abs(b) * 4) % 1 - .5) * .5)); return dict(color=mix(col, col * 1.5, vein * .5), rough=.62 + 0 * n, metal=0 * n, height=-.08 * vein)
    def torn(c):
        n, n2 = M.nz(c.P, .6, 3, 481), M.nz(c.P, .12, 3, 482); f = fire(c); col = mix(_c(.42, .42, .41), _c(.23, .215, .19), np.clip(.5 + .8 * n + .5 * n2, 0, 1)); col = mix(col, col * _c(.75, .70, .58), smoothstep(-.1, .4, n2) * .5); k = smoothstep(.05, .5, f); col = mix(col, mix(_c(.145, .14, .13), _c(.37, .36, .34), smoothstep(-.15, .4, n2 + .5 * n)), k); return dict(color=np.clip(ao_tint(col, c, .4), 0, 1), rough=.55 + .25 * np.abs(n) + .15 * k, metal=np.clip(.55 - .4 * n.clip(0, 1) - .35 * k, 0, 1), height=.05 * n)
    def scrap(c):
        """a sheet of burnt skin seen from close by: the hull's soot and pale oxide, darker than the ash it lies in, rubbed bright on its ridges and edges"""
        a = camo(c); u, v, w, h = M.uv(c); n = M.nz(c.P, .35, 4, 671); f = M.nz(c.P, 1.4, 3, 672); a['color'] = a['color'] * .72 * (1 + .30 * n + .18 * f)[:, None]; k = np.clip(smoothstep(1.3, .2, np.minimum(np.minimum(u, w - u), np.minimum(v, h - v)) + .8 * n) * .9 + smoothstep(.22, .45, n * .8 + .4 * f) * .5, 0, 1); a['color'] = mix(a['color'], _c(.43, .42, .395) * (1 + .3 * f[:, None]), k * .75); a['metal'] = np.maximum(a['metal'], .3 * k); return a
    def rag(c): a = camo(c); n = M.nz(c.P, .35, 4, 483); k = smoothstep(.0, .35, n); a['color'] = mix(a['color'], _c(.36, .36, .345), k * .8); a['metal'] = np.maximum(a['metal'], k * .4); return a
    def rib(c):
        o = zinc(c); u, v, w, h = M.uv(c); d = np.hypot((u + 6) % 15 - 7.5, v - h / 2); k = smoothstep(4.0, 3.7, d) * (np.abs(u - w / 2) < w * .36); g = smoothstep(.7, .3, np.abs(d - 4.4)) * (np.abs(u - w / 2) < w * .38); o['color'] = mix(o['color'], M.BLACK, k); o['metal'] = o['metal'] * (1 - k); o['height'] = o['height'] + .4 * g - .5 * k; return o
    def alub(c):
        P = c.P; n, n2, n3 = M.nz(P, .4, 4, 61), M.nz(P, .08, 4, 62), M.nz(P, 2.0, 2, 63); col = _c(.44, .44, .425) * (1 + .15 * n[:, None]); col = mix(col, _c(.26, .235, .19), smoothstep(-.05, .45, n + .5 * n2) * .65); e = M.edge_wear(c, .3) * smoothstep(-.2, .3, n); col = mix(col, _c(.62, .615, .60), e * .5); o = dict(color=np.clip(ao_tint(col, c, .5), 0, 1), rough=np.clip(.55 + .14 * n3 + .1 * n, .2, 1), metal=np.clip(.55 - .5 * smoothstep(-.05, .45, n + .5 * n2), 0, 1), height=.02 * n3); f = fire(c); return _mixout(o, _scorch(c, col, f, None, inner=True), smoothstep(0, .12, f))
    def can(c):
        ch = S_part(c, 'char'); n, n2 = M.nz(c.P, .3, 4, 491), M.nz(c.P, 1.2, 3, 492); a = M.paint(c, _c(.22, .245, .15), fields=False, wear=1.3, rust=.35, chip_to=_c(.33, .19, .115), metalwear=.3); u, v, w, h = M.uv(c); e = M.edge_wear(c, .45) * smoothstep(-.25, .25, n2); a['color'] = mix(a['color'], _c(.31, .185, .12), e * .7)
        a['color'] = mix(a['color'], _c(.40, .345, .265), smoothstep(.1, .5, n + .3 * np.clip(c.N[:, 2], 0, 1)) * .45); st = (np.minimum(w, h) > 6) & (np.abs(c.N[:, 2]) < .5) & (np.abs(v - h * .62) < .55) & (np.abs(u - w / 2) < w * .28) & (M.nz(c.P, 1.6, 2, 493) > -.12) & ((u * 1.4) % 1 > .22); a['color'] = np.where(st[:, None], mix(a['color'], _c(.60, .54, .22), .55 + 0 * n), a['color'])
        bu = dict(color=np.clip(ao_tint(mix(mix(_c(.10, .085, .075), _c(.265, .165, .11), smoothstep(-.2, .45, n + .4 * n2)), _c(.45, .43, .40), smoothstep(.2, .6, n2 + .6 * np.clip(c.N[:, 2], 0, 1)) * .4), c, .5), 0, 1), rough=.9 + 0 * n, metal=0 * n, height=.06 * n2); return _mixout(a, bu, ch)
    def duct(c): u, v, w, h = M.uv(c); a = zinc(c, _c(.39, .395, .365)); al, ac, _, lo = _strip(c); s = np.abs((al / 1.8 + ac / lo) % 1 - .5) * 2; n = M.nz(c.P, .06, 4, 495); a['height'] = a['height'] + .16 * s; a['color'] = mix(a['color'], a['color'] * .72, smoothstep(.35, .0, s) * .6); a['color'] = mix(a['color'], _c(.23, .20, .14), smoothstep(.0, .4, n) * .45); return a
    def podbay(c):
        """what lies under a fairing: primer, never painted over; stringer rows, sealant, oil"""
        P = c.P; n, n2, n3 = M.nz(P, .05, 4, 511), M.nz(P, .3, 4, 512), M.nz(P, 1.2, 3, 513); sd = np.sign(P[:, 1]); col = _c(.345, .355, .225) * (1 + .12 * n2[:, None]); h = .03 * n3
        for x in np.arange(33.4, 125, 11.66): d = np.abs(P[:, 0] - x); q = np.clip(1 - (d ** 2 + ((P[:, 2] / 2.1) % 1 * 2.1 - 1.05) ** 2) / .2, 0, 1); h = h + .14 * np.sqrt(q) - .05 * smoothstep(2.2, .0, d); col = mix(col, col * .6, np.clip(q * 3, 0, 1) * (1 - np.clip(q * 1.5, 0, 1)))
        dt = smoothstep(-.3, .4, n + .35 * n2 - .012 * P[:, 2] + .15); col = mix(col, _c(.30, .255, .185), dt * .8); col = mix(col, _c(.10, .09, .07), smoothstep(.12, .5, M.nz(P, (.12, .12, .02), 4, 514)) * .6); br = smoothstep(.34, .48, n2 + .3 * n3); col = mix(col, BARE * .8, br * .7); return dict(color=np.clip(ao_tint(col, c, .5), 0, 1), rough=.74 + .1 * n2 - .25 * br, metal=br * .6, height=h)
    def flange(c): u, v, w, h = M.uv(c); n, n2 = M.nz(c.P, .3, 4, 521), M.nz(c.P, .05, 3, 522); col = mix(_c(.36, .37, .345), _c(.27, .28, .17), smoothstep(-.1, .1, n)); al, ac, _, hh = _strip(c); q = np.hypot((al / 3.2) % 1 * 3.2 - 1.6, ac - hh * .45); k = smoothstep(.48, .38, q); col = mix(col, M.BLACK, k); col = mix(col, col * .5, smoothstep(.9, .5, q) * .5 * (1 - k)); col = mix(col, _c(.33, .27, .19), smoothstep(.0, .5, n + n2) * .55); return dict(color=np.clip(ao_tint(col, c, .4), 0, 1), rough=.6 + .1 * n, metal=np.clip(.35 - .8 * n, 0, .6) * (1 - k), height=.02 * n - .35 * k)
    def doubler(c):
        """riveted plate round the troop door, in the skin's camouflage, two rivet rows"""
        b = pattern(c); u, v, w, h = M.uv(c); al, ac, _, hh = _strip(c); a = _chips(c, M.paint(c, b, rough=.7, wear=.0, dirt=1.2, fade=.4, fields=False))
        for o in (hh * .30, hh * .72): q = np.clip(1 - (((al / 3.2) % 1 * 3.2 - 1.6) ** 2 + (ac - o) ** 2) / .36, 0, 1); a['height'] += .16 * np.sqrt(q); a['color'] = mix(a['color'], a['color'] * .55, np.clip(q * 3, 0, 1) * (1 - np.clip(q * 1.4, 0, 1)) * .8)
        e = M.edge_wear(c, .5) * smoothstep(-.1, .3, M.nz(c.P, .6, 3, 531)); a['color'] = mix(a['color'], _c(.445, .435, .405), e * .7); a['metal'] = np.maximum(a['metal'], e * .35); return M.moss(c, a, .3, h=40)
    def jamb(c): o = zinc(c); u, v, w, h = M.uv(c); t = v / h; k = smoothstep(.16, .20, t) * smoothstep(.52, .48, t); k = k if k.mean() < .6 else 1 - k; o['color'] = mix(o['color'], _c(.05, .05, .048) * (1 + .4 * M.nz(c.P, .6, 3, 9)[:, None]), k * .92); o['rough'] = o['rough'] * (1 - k) + .85 * k; o['metal'] *= 1 - k; return o
    def tread(c): P = c.P; a, b = P[:, 0] / 1.5, P[:, 1] / 1.5; q = (np.floor(a) + np.floor(b)) % 2; s, t = a % 1 - .5, b % 1 - .5; bar = smoothstep(.5, .3, np.where(q > 0, np.hypot((s + t) * .75, (s - t) * 2.4), np.hypot((s - t) * .75, (s + t) * 2.4))) * (np.abs(c.N[:, 2]) > .7); n, n2 = M.nz(P, .08, 4, 541), M.nz(P, .6, 3, 542); col = mix(_c(.33, .33, .315), _c(.60, .60, .58), bar * smoothstep(30, 8, np.abs(P[:, 0] + 195)) * .8 + .1 * bar); m = smoothstep(-.1, .5, n + .3 * n2 + .15 * (1 - bar)); col = mix(col, _c(.36, .30, .215), m * .75); return dict(color=np.clip(ao_tint(col, c, .4), 0, 1), rough=np.clip(.45 + .45 * m, 0, 1), metal=.5 * (1 - m), height=.14 * bar * (1 - .5 * m))
    def leafpanel(inner):
        """troop door leaf: outside camouflage, inside zinc chromate; stiffened edge, screws"""
        def f(c):
            b = pattern(c) if not inner else np.broadcast_to(_c(.375, .388, .262), (c.n, 3)); a = _chips(c, M.paint(c, b, rough=.7, wear=.0, dirt=1.3, fields=False)); u, v, w, h = M.uv(c); d = np.minimum(np.minimum(u, w - u), np.minimum(v, h - v)); q = np.clip(1 - ((d - 1.8) ** 2 + (((np.where(np.minimum(u, w - u) < np.minimum(v, h - v), v, u)) / 3.4) % 1 * 3.4 - 1.7) ** 2) / .34, 0, 1); a['height'] += .15 * np.sqrt(q); a['color'] = mix(a['color'], a['color'] * .55, np.clip(q * 3, 0, 1) * (1 - np.clip(q * 1.4, 0, 1)) * .8)
            rb = S_part(c, 'ribbed') > 0; hx, hz = (np.where(rb, w * .5, w * .5 + 4), np.where(rb, h * .60, h * .5 + 16)); sd = np.full(c.n, 9.)
            for x0, x1, z0, z1 in ((.085, .915, .06, .28), (.085, .915, .33, .53), (.085, hx / w - .19, .59, .93), (hx / w + .19, .915, .59, .93)): X, Z = np.abs(u / w - (x0 + x1) / 2) * w - (x1 - x0) / 2 * w + 3., np.abs(v / h - (z0 + z1) / 2) * h - (z1 - z0) / 2 * h + 3.; sd = np.minimum(sd, np.where(rb, 9., np.hypot(X.clip(0), Z.clip(0)) + np.minimum(np.maximum(X, Z), 0) - 3.))           # pressed panels with a rolled edge all round
            bead = np.exp(-(sd / .75) ** 2); a['height'] += .42 * smoothstep(1.0, -1.0, sd) - .18 * bead; a['color'] = mix(a['color'], a['color'] * .55, smoothstep(.75, .15, np.abs(sd - .35)) * .75); a['color'] = mix(a['color'], a['color'] * 1.22 + .02, smoothstep(.6, .1, np.abs(sd + .75)) * .5); st = smoothstep(.9, .3, d) * rb; a['color'] = mix(a['color'], M.BLACK, st); r_ = smoothstep(9.6, 8.6, np.hypot(u - hx, v - hz)) * rb; a['color'] = mix(a['color'], a['color'] * .62, r_ * .6)
            return M.moss(c, a, .3, h=60)
        return f
    def placard(c): u, v, w, h = M.uv(c); n = M.nz(c.P, 1.1, 3, 551); col = np.broadcast_to(_c(.52, .505, .42), (c.n, 3)) * (1 + .12 * n[:, None]); ln = (((v / .95) % 1) > .52) & (v > .7) & (v < h - .7) & (u > .7) & (u < w - .7 - 2.2 * M.hash01(np.floor(v / .95).astype(int), 4)) & (M.nz(c.P, (1.9, 1.9, 0), 2, 552) > -.18); col = mix(col, _c(.14, .13, .115), ln * .62); col = mix(col, _c(.33, .25, .16), smoothstep(.1, .5, M.nz(c.P, .3, 4, 553)) * .6); return dict(color=np.clip(ao_tint(col, c, .3), 0, 1), rough=.6 + .1 * n, metal=0 * n, height=.02 * n)
    def litter(c): n = M.nz(c.P, .25, 3, 561); f = M.nz(c.P, 2., 2, 562); u, v, w, h = M.uv(c); t = np.array([q.get('tone') or 0. for q in c.chart_info])[c.chart]; vn = np.maximum(smoothstep(.07, .02, np.abs(v / h - .5)), .5 * smoothstep(.12, .04, np.abs((u / w * 5 - np.abs(v / h - .5) * 4) % 1 - .5))); return dict(color=np.clip(mix(mix(_c(.20, .135, .085), _c(.31, .225, .13), t), _c(.40, .32, .20), n * 1.1 + .3 + .2 * t) * (1 + .2 * f - .25 * vn)[:, None], 0, 1), rough=.85 + 0 * n, metal=0 * n, height=.05 * f)
    fl = lambda col, r=.8, k=.4: (lambda c: dict(color=np.clip(ao_tint(np.asarray(col) * (1 + k * M.nz(c.P, .4, 3, 9)[:, None]), c, .4), 0, 1), rough=np.full(c.n, r), metal=np.zeros(c.n), height=.04 * M.nz(c.P, 1.2, 2, 10)))
    def sooted(f, k=.95): return lambda c: (lambda o, t: dict(o, color=mix(o['color'], SOOT * 1.2, t * k)))(f(c), smoothstep(0, .3, fire(c)))
    return {'camo': camo, 'zinc': _lift(zinc, .38), 'zframe': _lift(zframe, .48), 'zflange': _lift(zflange, .42), 'sparweb': _lift(sparweb, .35), 'strg': _lift(zinc, .5), 'panein': panein, 'filler': filler, 'tank': tank, 'scrap': scrap, 'bore': fl(_c(.052, .05, .046), .85, .3), 'melt': melt, 'exit': exit_, 'seal': fl(_c(.062, .062, .058), .72, .3), 'shade': fl(_c(.050, .054, .040), .9, .3), 'frame': lambda c: M.moss(c, M.paint(c, GRN, wear=1.4, fields=False), .4), 'floor': floor, 'nylon': cloth(_c(.385, .125, .085)), 'web': cloth(_c(.40, .135, .09), .8), 'webh': cloth(_c(.41, .14, .095), .8, cross=8.2), 'beltw': cloth(_c(.33, .31, .215), .6), 'crazed': crazed, 'pane': pane_, 'winring': winring, 'silt': silt, 'leaf': leaf, 'stem': _lift(fl(_c(.245, .215, .135)), .5), 'litter': litter,
            'torn': _lift(torn, .45), 'rib': rib, 'ribp': _lift(zinc, .35), 'alub': alub, 'ringlip': alub, 'cable': fl(_c(.075, .072, .066), .7), 'wire': sooted(fl(_c(.30, .295, .275), .5)), 'wirered': sooted(fl(_c(.30, .13, .085), .7)), 'pipe': sooted(fl(_c(.26, .28, .245), .55)), 'quilt': quilt, 'can': can, 'canin': fl(_c(.20, .165, .12), .85), 'duct': duct, 'podbay': podbay, 'podwell': lambda c: (lambda o: dict(o, color=o['color'] * _c(.62, .58, .50)))(zinc(c)), 'rag': rag, 'flange': flange, 'doubler': _lift(doubler, .45), 'jamb': jamb, 'tread': tread,
            'doorskin': leafpanel(False), 'leafin': leafpanel(True), 'boxgrey': lambda c: M.paint(c, _c(.21, .215, .205), fields=False, wear=1.4, rust=.2), 'pouch': cloth(_c(.285, .29, .19), .5), 'placard': placard, 'lampr': fl(_c(.34, .07, .05), .22, .2), 'lampg': fl(_c(.07, .30, .17), .2, .2)}


def _faded(im, a=.85): im = im.copy(); h, w = im.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]; im[..., 3] *= np.clip(a + .25 + .9 * fbm(xx * .03, yy * .03, 2.0, 4, seed=17), 0, 1); return im


def spec(kind, hulls, targets=None):
    fus = kind == 'c123_fuselage'; K = fuselage() if fus else wing(); tg = dict(c123_fuselage=(10500, 3500, 960), c123_wing=(4300, 1550, 560))[kind] if targets is None else targets
    lods = [K.mesh(0)] if not tg else K.lods(tg); ground = -14.0 if fus else 0.0
    sh = shaders(205, 120) if fus else shaders(-215, 90, -1); fill = sh['pane']
    def filled(f):
        """windows and holes as the lower LODs show them, painted where the skin's chart runs across: 1 pane, 2 pane gone, 3 hole. The texels come from a
        tiny hidden quad; `fo` gives them back their place on the hull, `fc` is the opening (middle and half sizes)"""
        def g(c):
            kd = S_part(c, 'fill'); w = kd > 0
            if not w.any(): return f(c)
            u, v, cw, ch = M.uv(c); P0, N0 = c.P, c.N; P, N = P0.copy(), N0.copy(); r = np.full(c.n, 9., np.float32); inn = np.zeros(c.n, bool); c.ao = np.where(w, .85, c.ao).astype(np.float32)
            for p in np.unique(c.part[w]):
                q, s = c.parts[p], c.part == p
                if 'fo' in q: x, g_ = q['fo'][0] + u[s], q['fo'][1] + v[s]; P[s] = skin(x, g_, q['fo'][2]); N[s] = nrm(x, g_, q['fo'][2]) * q['fo'][3]; r[s] = np.hypot(x - q['fc'][0], g_ - q['fc'][1]) / 7.4 if q['fill'] < 3 else (np.abs((x - q['fc'][0]) / q['fc'][2]) ** 2.6 + np.abs((g_ - q['fc'][1]) / q['fc'][3]) ** 2.6) ** (1 / 2.6); inn[s] = q['fo'][3] < 0
                elif 'fc' in q: a, b = u[s] - u[s].min(), v[s] - v[s].min(); a, b = a / max(a.max(), 1e-6) * 2 - 1, b / max(b.max(), 1e-6) * 2 - 1; r[s] = (np.abs(a) ** 2.6 + np.abs(b) ** 2.6) ** (1 / 2.6) * 1.04; P[s] = (q['fp'] if 'fxz' in q else P0[s]) + np.stack([a * q['fc'][0], 0 * a, b * q['fc'][1]] if 'fxz' in q else [a * q['fc'][0], b * q['fc'][1], 0 * a], 1); N[s] = [0, 1., 0] if 'fxz' in q else [0, 0, 1.]
                else: r[s] = .5
            c.P, c.N = P, N; o = f(c); r = r + np.where(kd > 1, .16 * M.nz(P, .35, 3, 641), 0); k = np.where(kd > 1, smoothstep(1.0, .93, r), smoothstep(1.03, .97, r)) * w; rim = smoothstep(1.22, 1.08, r) * (kd == 3); pa, pi = fill(c), sh['panein'](c); c.P, c.N = P0, N0
            col = np.where((kd == 1)[:, None], np.where(inn[:, None], pi['color'], pa['color']), np.where(inn[:, None] & (kd > 1)[:, None], _c(.55, .60, .62), _c(.036, .037, .030))).astype(np.float32); o['color'] = mix(mix(o['color'], _c(.36, .355, .33), rim * .8), col, k); o['metal'] = o['metal'] * (1 - k); o['rough'] = mix_(o['rough'], np.where(kd == 1, pa['rough'], .95), k); o['height'] = o['height'] * (1 - k); return o
        return g
    sh.update({k: filled(sh[k]) for k in ('camo', 'zinc', 'podbay', 'doorskin', 'leafin')}, crazed=sh['pane'])
    return dict(lods=lods, lod_thresholds=[0.0, 3.0, 8.0, 19.0], size=2048, decal_size=512, ground=ground, res=2.0, surface='metal', metal=True, shaders=_lit(sh, K.amb), decal_imgs={}, hulls=hulls, stock={}, normal_strength=.95,
                atlases={'main': dict(size=2048, fill=.90), 'int': dict(size=2048, fill=.90)} if fus else {'main': dict(size=2048, fill=.90)})
