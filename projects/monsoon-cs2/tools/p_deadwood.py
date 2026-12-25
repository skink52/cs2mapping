"""mg_monsoon: the fallen log and the rotted stump, modelled again (fix round after skink52's second live test, 24 Dec 2026: "laying log ...
look under-detailed and poor", "stump ... is a bit under-detailed and odd too"). They were a smooth tube with sticks in it.

Both are one modelled body each (a signed distance field meshed and unwrapped, as the guardian lion), so roots run into the trunk instead of
sticking in it:
  log_fallen    a trunk that snapped: a long splintered break at one end with the rot eaten into it, the torn root plate with its clump
                of laterite at the other, three limbs broken off short, a strip where the bark has come off over a split, bracket
                fungus on the shady side, moss along the top, earth and leaves banked up against it on both sides
  root_tangle   the stump of a big buttress-rooted tree: ten roots running out of it, some forked, each going into the ground; the break on
                top in long splinters, higher on one side, hollow inside; bark off round the break; bracket fungus; soil and leaves
                between the roots
Same names, places and about the same outside sizes as before; collision fitted to the new shape (tools/hull_fit.py).
The shader knows for every texel which limb it lies on, how far along and how far round, so the bark's furrows follow every root.
Hooked into p_jungle.specs(); MV_DEADWOOD=0: the old models.
Build: build_all_props.py --no-preview log_fallen root_tangle, then mv_lodfar.py --write log_fallen root_tangle (map.sh's lodfar step does it)
AI-generated (Claude) for skink52. Rendered with our own GPU preview, not compiled, not seen in CS2.
"""
import os
import numpy as np
import geo, sculpt as SC
from noise import fbm, ridged, smoothstep
from shaders import mix, _c, ao_tint

ON = os.environ.get('MV_DEADWOOD', '1') != '0'
CACHE = {}


def F3(P, f, o=3, seed=0):
    f = (f, f, f) if np.isscalar(f) else f
    return fbm(P[:, 0] * f[0], P[:, 1] * f[1], P[:, 2] * f[2], o, seed=seed)


def spline(pts, n):
    from scipy.interpolate import PchipInterpolator as PI
    pts = np.asarray(pts, float); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]); return PI(s / s[-1], pts)(np.linspace(0, 1, n))


class Limb:
    """a bent, tapering round body: pts (n, 3), radii (n,); flute(theta, t) -> radius factor"""
    def __init__(self, pts, radii, kind='bark', flute=None, k=3.0):
        self.p = np.asarray(pts, float); self.r = np.asarray(radii, float); self.kind, self.flute, self.k = kind, flute, k
        self.T, self.N, self.B = geo.path_frames(self.p); self.s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.p, axis=0), axis=1))])

    def at(self, P):
        """-> (distance to the surface, x, y across, s along)"""
        best = np.full(len(P), 1e9); out = np.zeros((len(P), 3)); rr = np.zeros(len(P))
        for i in range(len(self.p) - 1):
            a, b = self.p[i], self.p[i + 1]; ab = b - a; h = np.clip((P - a) @ ab / max(ab @ ab, 1e-9), 0, 1); q = P - a - h[:, None] * ab; d = np.linalg.norm(q, axis=1); r = self.r[i] + (self.r[i + 1] - self.r[i]) * h; m = d - r < best
            N = self.N[i] + (self.N[i + 1] - self.N[i]) * h[:, None]; B = self.B[i] + (self.B[i + 1] - self.B[i]) * h[:, None]
            best[m] = (d - r)[m]; out[m, 0] = np.einsum('ij,ij->i', q, N)[m]; out[m, 1] = np.einsum('ij,ij->i', q, B)[m]; out[m, 2] = (self.s[i] + h * (self.s[i + 1] - self.s[i]))[m]; rr[m] = r[m]
        if self.flute is not None: best = best - rr * (self.flute(np.arctan2(out[:, 1], out[:, 0]), out[:, 2] / self.s[-1]) - 1.0)
        return best, out[:, 0], out[:, 1], out[:, 2]


class Body:
    """limbs + brackets + soil; field(P) and what lies at a texel"""
    def __init__(self, limbs, broke, soil, brackets=(), strip=None):
        self.limbs, self.broke, self.soil, self.brackets, self.strip = limbs, broke, soil, brackets, strip

    def bark(self, P):
        """-> (distance to the bark's outside, limb index, x, y, s)"""
        D = np.full(len(P), 1e9); near = np.full(len(P), 1e9); who = np.zeros(len(P), int); q = np.zeros((len(P), 3))
        for i, l in enumerate(self.limbs):
            d, x, y, s = l.at(P); m = d < near; near[m] = d[m]; who[m] = i; q[m] = np.stack([x, y, s], 1)[m]; D = d if i == 0 else SC.smin(D, d, l.k)
        return D, who, q

    def furrow(self, who, q, seed=5):
        """the bark's relief at limb coordinates: plates between long furrows"""
        a = q[:, 0] + 31.0 * (who % 7); b = q[:, 1]; s = q[:, 2]; f = ridged(a * .17, b * .17, s * .035 + who * 1.7, 4, seed=seed); c = np.abs(fbm(a * .13, b * .13, s * .12 + who, 3, seed=seed + 1)); return f - .45 * smoothstep(.06, .0, c)

    def bracket(self, P):
        d = np.full(len(P), 1e9); u = np.zeros(len(P))
        for (c, out, r, t) in self.brackets:
            c = np.asarray(c, float); o = np.asarray(out, float); o /= np.linalg.norm(o); w = np.cross([0, 0, 1.0], o); w /= np.linalg.norm(w); v = np.cross(o, w); q = P - c; x, y, z = q @ o, q @ w, q @ v
            e = np.sqrt((x / r) ** 2 + (y / (1.25 * r)) ** 2); z0 = -.35 * t * e ** 2; k = np.maximum((e - 1.0) * r * .8, np.maximum(z - z0 - .5 * t * (1.05 - e), z0 - z - .7 * t * (1.05 - e))); m = k < d; d = np.where(m, k, d); u = np.where(m, e, u)
        return d, u

    def field(self, P):
        D, who, q = self.bark(P); bk = self.broke(P); st = self.strip(P, who, q) if self.strip else 0.0
        D = D - .55 * self.furrow(who, q) * np.clip(1 - st, 0, 1) + .9 * st                    # (bark is about an inch thick: where it is gone the wood lies lower)
        up = smoothstep(.1, 1.2, fbm(P[:, 0] * .11, P[:, 1] * .11, P[:, 2] * .11, 3, seed=55) + .5) * .7; D = D - up * (who >= 0)
        D = np.maximum(D, bk); D = np.minimum(D, self.soil(P)); return np.minimum(D, self.bracket(P)[0])

    def mesh(self, lo, hi, h, tris):
        import mv_falls_rock as FR
        key = (id(self), tris)
        V, T = FR._mesh(self.field, lo, hi, h, tris, smooth=1)
        n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); c = V[T].mean(1); keep = c[:, 2] > lo[2] + 2.2 * h; T = T[keep]; n = n[keep]            # what lies deep in the ground goes
        used = np.unique(T); rm = np.full(len(V), -1); rm[used] = np.arange(len(used)); V, T = V[used], rm[T]
        e = .35; g = np.stack([self.field(V + e * d) - self.field(V - e * d) for d in np.eye(3)], 1); N = np.zeros_like(V)
        for k in range(3): np.add.at(N, T[:, k], n)
        N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9; g /= np.linalg.norm(g, axis=1, keepdims=True) + 1e-9; N = N + .5 * g * (np.einsum('ij,ij->i', N, g) > .3)[:, None]; N /= np.linalg.norm(N, axis=1, keepdims=True)
        m = SC.unwrap(V, N, T, 'wood', geo.frame(), min_chart_faces=6); return m

    # ---------------------------------------------------------------- the picture
    def shader(self, c):
        P = c.P; N = c.N; D, who, q = self.bark(P); ds = self.soil(P); db, ub = self.bracket(P); bk = self.broke(P); n1 = F3(P, .08, 4, 61); n2 = F3(P, .32, 4, 62); n3 = F3(P, 1.3, 3, 63)
        a = q[:, 0] + 31.0 * (who % 7); b = q[:, 1]; s = q[:, 2]; fu = self.furrow(who, q); fine = ridged(a * .9, b * .9, s * .13 + who, 3, seed=64); fib = fbm(a * 1.7, b * 1.7, s * .07, 4, seed=65); g2 = np.abs(fbm(a * .5, b * .5, s * .05 + 3, 3, seed=66))
        # bark: grey ridges, dark damp furrows, pale lichen
        k = np.clip(.40 + 1.75 * (fu - .52) + .34 * (fine - .5) + .16 * n3, 0, 1); col = mix(_c(.185, .155, .125), _c(.50, .455, .385), k); col = mix(col, col * _c(1.12, .92, .74), smoothstep(-.1, .5, n1) * .6)
        li = smoothstep(.16, .30, F3(P, .21, 4, 67) - .2 * (1 - k)) * smoothstep(-.4, .4, N[:, 2]); col = mix(col, _c(.62, .65, .54), li * .55); h = .9 * fu + .35 * fine + .10 * n3; ro = np.full(c.n, .92)
        # bare wood where the bark has come off: grey-brown fibres, checks along the grain, darker toward the bark's edge
        st = self.strip(P, who, q) if self.strip else np.zeros(c.n); wood = mix(_c(.37, .315, .25), _c(.67, .60, .50), np.clip(.5 + .9 * fib + .2 * n2, 0, 1)); wood = mix(wood, _c(.15, .12, .095), smoothstep(.05, .0, g2) * .85); wood = mix(wood, _c(.47, .485, .43), smoothstep(-.05, .35, n1) * .45)
        wh = .5 * fib - .8 * smoothstep(.05, .0, g2); col = mix(col, wood, st); h = h * (1 - st) + wh * st; ro = ro * (1 - st) + .84 * st; rim = 4 * st * (1 - st); col = col * (1 - .5 * rim[:, None])
        # the break: fresh-torn fibre at the tips, brown rot in the hollow
        br = smoothstep(-1.4, -.35, bk) * (D < -.25); deep = smoothstep(2.5, 9.0, -D); tipk = mix(_c(.70, .60, .44), _c(.42, .33, .23), np.clip(.5 + fib + .3 * n2, 0, 1)); rot = mix(_c(.32, .21, .13), _c(.15, .105, .078), np.clip(.5 + 1.2 * n2 + .5 * n3, 0, 1)); tw = mix(tipk, rot, np.clip(deep + .25 * n2, 0, 1)); col = mix(col, tw, br); h = h * (1 - br) + (.8 * fib + .3 * n3) * br; ro = ro * (1 - br) + .93 * br
        # moss: cushions on what looks up and is damp, thin threads down the furrows
        up = np.clip(.15 + .95 * N[:, 2], 0, 1); mo = smoothstep(.40, .62, up * (.62 + 1.0 * n1 + .35 * n2) + .10 * (1 - k)) * (1 - .75 * br) * (1 - .5 * st); mc = mix(_c(.145, .175, .065), _c(.345, .385, .145), np.clip(.5 + .9 * n3 + .5 * n2, 0, 1)); mc = mix(mc, _c(.42, .385, .20), smoothstep(.1, .4, F3(P, .16, 3, 68)) * .45)
        col = mix(col, mc, mo * .92); h = h * (1 - .6 * mo) + mo * (.55 + .45 * n3); ro = ro * (1 - mo) + .98 * mo
        # splashed earth low down
        z = P[:, 2] + 3.0 * n2 + 2.0 * n1; mu = smoothstep(7.5, 1.0, z) * .7; so = mix(_c(.37, .305, .235), _c(.235, .19, .148), np.clip(.5 + n2 + .4 * n3, 0, 1)); col = mix(col, so, mu * (1 - .6 * mo))
        # the banked soil: laterite with rotten leaves pressed into it
        se = smoothstep(.45, .05, ds - .15 * n3); lf = F3(P, (.42, .42, .42), 2, 69); cell = np.floor(4 * lf + 2.0 * F3(P, .9, 1, 70)) * 1.7; lc = mix(_c(.44, .345, .22), _c(.245, .185, .13), .5 + .5 * np.sin(cell * 2.1)); le = smoothstep(-.12, .12, F3(P, .55, 2, 71) + .12 * n1); sc_ = mix(so, lc, le * .8); sc_ = mix(sc_, _c(.24, .275, .11), smoothstep(.16, .36, n1 + .25 * n2) * .7)
        col = mix(col, sc_, se); h = h * (1 - se) + (.35 * le * (1 + .5 * np.sin(cell * 3)) + .3 * n3) * se; ro = ro * (1 - se) + .95 * se
        # bracket fungus: rings, pale growing rim, cream underneath
        f = smoothstep(.35, .0, db); ring = .5 + .5 * np.sin(ub * 17 + 2 * n2); fc = mix(_c(.43, .27, .15), _c(.62, .45, .28), ring); fc = mix(fc, _c(.84, .76, .61), smoothstep(.80, .97, ub)); fc = np.where((N[:, 2] < -.15)[:, None], _c(.74, .68, .56), fc); col = mix(col, fc, f); h = h * (1 - f) + .25 * ring * f; ro = ro * (1 - f) + .7 * f
        return dict(color=np.clip(ao_tint(col, c, .55), 0, 1).astype(np.float32), rough=ro.astype(np.float32), metal=np.zeros(c.n, np.float32), height=(.55 * h).astype(np.float32))


# ---------------------------------------------------------------- the log
def _log():
    rng = np.random.RandomState(24); xs = np.linspace(-114, 122, 13)
    ax = lambda x: np.stack([x, 4 * np.sin(np.asarray(x) * .012) + 1.6 * np.sin(np.asarray(x) * .05), 11.6 - 1.6 * (np.asarray(x) + 112) / 230 + 1.2 * np.sin(np.asarray(x) * .03)], -1)
    rad = 14.4 - 4.0 * (xs + 112) / 230; rad[0] = 17.5; rad[1] = 15.6
    fl = lambda th, t: 1 + .055 * np.sin(3 * th + 5 * t) + .035 * np.sin(5 * th - 9 * t) + .10 * np.exp(-((t - .37) / .028) ** 2) * np.exp(-((np.mod(th + 1.2, 2 * np.pi) - np.pi) / .7) ** 2)      # (and a burl)
    L = [Limb(ax(xs), rad, flute=fl)]
    for k in range(10):                                            # the torn-up root plate: across the trunk, bent back over it
        a = k * 2 * np.pi / 10 + rng.uniform(-.2, .2); l = rng.uniform(24, 43) * (.8 if np.sin(a) < -.5 else 1.0); d = np.array([0, np.cos(a), np.sin(a)]); u = np.array([0, -np.sin(a), np.cos(a)]) * rng.uniform(-9, 9); x0 = -110 + rng.uniform(-3, 3); o = np.array([x0, 0, 12.0])
        pts = spline([o + d * 6 + [8, 0, 0], o + d * 13, o + d * l * .62 + [rng.uniform(-9, -3), 0, 0] + u * .5, o + d * l + [rng.uniform(-14, 2), 0, 0] + u], 7); r0 = rng.uniform(4.6, 6.6); L.append(Limb(pts, r0 * np.array([1.25, 1.1, .86, .66, .5, .36, .2]), k=4.0))
        if k % 2 == 0: q = pts[3]; e = q + d * l * .35 + u * 1.6 + [rng.uniform(-8, 6), 0, 0]; L.append(Limb(spline([q, (q + e) / 2 + rng.normal(0, 1.5, 3), e], 4), r0 * np.array([.55, .42, .3, .16]), k=2.0))
    stubs = []
    for (x, d, l, r) in ((22, (.45, .55, .85), 24, 5.6), (72, (.40, -.86, .38), 21, 4.7), (-38, (.3, .8, .55), 9, 5.8)):        # limbs, broken off short
        o = ax(x); d = np.array(d, float); d /= np.linalg.norm(d); e = o + d * (10 + l); L.append(Limb(spline([o, o + d * 9, e - d * l * .4 + [0, 0, 1.0], e + d * 6], 6), r * np.array([1.5, 1.25, 1.0, .9, .85, .8]), k=4.5)); stubs.append((e, d, r))
    end = ax(112.0)

    def broke(P):
        q = P - end; th = np.arctan2(q[:, 2], q[:, 1]); r = np.hypot(q[:, 1], q[:, 2]); sp = ridged(q[:, 1] * .22, q[:, 2] * .22, P[:, 0] * .012, 3, seed=81); hi = .5 + .5 * np.cos(th - 2.0)       # long splinters below and on one side, torn away above
        x = -13 + 16 * hi + 9.0 * sp - .55 * np.clip(9 - r, 0, 9) * (1.6 + 1.0 * F3(P, .3, 2, 82)); d = (q[:, 0] - x) * .45
        hol = 5.6 + 1.6 * F3(P, .25, 3, 83) + .06 * (q[:, 0] + 10); d = np.maximum(d, np.where(q[:, 0] > -30, (hol - np.hypot(q[:, 1] + 1.0, q[:, 2] - 1.5)) * .8, -99.0) - np.clip(-22 - q[:, 0], 0, 20))
        for (e, dd, r_) in stubs:
            w = P - e; t = w @ dd; m = np.linalg.norm(w - t[:, None] * dd, axis=1) < 2.2 * r_ + 2; d = np.where(m & (t > -14), np.maximum(d, (t - 4.5 * ridged(w[:, 0] * .35, w[:, 1] * .35, w[:, 2] * .35, 2, seed=84) + .30 * np.linalg.norm(w - t[:, None] * dd, axis=1)) * .5), d)
        sl = np.abs(np.mod(np.arctan2(P[:, 2] - ax(P[:, 0])[:, 2], P[:, 1] - ax(P[:, 0])[:, 1]) - 1.0 - .006 * (P[:, 0] - 20) + np.pi, 2 * np.pi) - np.pi) * 11; ln = smoothstep(-44, -20, P[:, 0]) * smoothstep(100, 60, P[:, 0]); return np.maximum(d, (1.9 * ln * (1 + .5 * F3(P, .15, 2, 85)) - sl) * .8 - 40 * (np.linalg.norm(P[:, 1:] - ax(P[:, 0])[:, 1:], axis=1) < 6.5) - 40 * (ln < .02))      # the split

    def strip(P, who, q):
        th = np.arctan2(P[:, 2] - ax(P[:, 0])[:, 2], P[:, 1] - ax(P[:, 0])[:, 1]); a = np.mod(th - 1.0 - .006 * (P[:, 0] - 20) + np.pi, 2 * np.pi) - np.pi; w = (.62 * smoothstep(-66, -26, P[:, 0]) * smoothstep(118, 70, P[:, 0]) + .30 * smoothstep(80, 112, P[:, 0]) * 3) * (1 + .7 * F3(P, .07, 3, 86)); return smoothstep(.10, -.10, np.abs(a) - w) * (who == 0)

    def soil(P):
        x, y, z = P.T; c = ax(x); s = y - c[:, 1]; n = F3(P * [1, 1, 0], .055, 3, 87); f = F3(P * [1, 1, 0], .3, 3, 88); on = smoothstep(-124, -100, x) * smoothstep(118, 92, x); hs = -24.0 + on * (27.4 + 4.0 * n + (1.6 if True else 0) * np.tanh(s / 6)) * np.exp(-(np.clip(np.abs(s) - 9, 0, 99) / (13.0 + 4 * n)) ** 2) + .8 * f * on
        clump = np.linalg.norm((P - [-116, 0, 13.0]) / [9.5, 24, 21], axis=1); cl = (clump - 1.0 - .34 * F3(P, .07, 3, 89) - .16 * F3(P, .28, 3, 90)) * 8.0; return SC.smin((z - hs) * .85, cl, 2.0)
    br = []
    for (x, a, r) in ((47, -.10, 6.0), (54, -.32, 4.6), (41, -.42, 4.0), (60, .02, 3.6), (-62, 2.95, 5.4), (-69, 3.2, 4.2), (-56, 3.3, 3.6)):
        c = ax(x); rr = 14.4 - 4.0 * (x + 112) / 230; d = np.array([0, np.cos(a), np.sin(a)]); br.append((c + d * (rr - .8), [0, np.sign(d[1]), 0], r, 3.4))
    return Body(L, broke, soil, br, strip), (-142, -48, -17), (134, 48, 62)


# ---------------------------------------------------------------- the stump
def _stump():
    rng = np.random.RandomState(25); n = 10; an = np.array([k * 2 * np.pi / n + rng.uniform(-.24, .24) for k in range(n)]); mid = lambda z: np.array([.02 * z + .0011 * z * z, .0008 * z * z])
    fl = lambda th, t: 1 + (.20 * np.exp(-((t - .1) / .32) ** 2) + .07) * np.max([np.exp(-((np.mod(th - a + np.pi, 2 * np.pi) - np.pi) / .21) ** 2) for a in an], axis=0) - .05
    zs = np.array([-10, 0, 12, 26, 42, 62.]); L = [Limb([(*mid(z), z) for z in zs], [18.5, 17.5, 15.6, 14.0, 13.0, 12.4], flute=None, k=6.0)]
    # (path_frames gives the trunk its own axes: the lobes go on in world angles)
    base = L[0].at
    def at(P):
        d, x, y, s = base(P); c = np.stack([.02 * P[:, 2] + .0011 * P[:, 2] ** 2, .0008 * P[:, 2] ** 2], 1); th = np.arctan2(P[:, 1] - c[:, 1], P[:, 0] - c[:, 0]); return d - 15.0 * (fl(th, P[:, 2] / 52.0) - 1.0), x, y, s
    L[0].at = at
    for k, a in enumerate(an):
        l = rng.uniform(50, 74); h = rng.uniform(17, 31); r0 = rng.uniform(4.8, 7.4); w = rng.uniform(-.42, .42); D = lambda r, b: np.array([np.cos(a + b) * r, np.sin(a + b) * r])
        pts = spline([(*D(7, 0), h + 7), (*D(15, 0), h * .74), (*D(24, .3 * w), h * .36 + 1), (*D(.62 * l, .8 * w), rng.uniform(1.0, 4.5)), (*D(.84 * l, 1.2 * w), rng.uniform(-3.5, -.5)), (*D(l, 1.7 * w), -11)], 11)
        L.append(Limb(pts, r0 * np.interp(np.linspace(0, 1, 11), [0, .25, .6, 1], [1.0, .92, .60, .17]), k=6.5))
        if k % 3 != 1: q = pts[6]; b = w + rng.choice([-1, 1]) * rng.uniform(.5, .8); e = np.array([*D(l * .95, b), -6.0]); m = (q + e) / 2 + [0, 0, 2.5]; L.append(Limb(spline([q, m, e], 5), r0 * np.array([.58, .48, .37, .25, .12]), k=3.0))

    def broke(P):
        c = np.stack([.02 * P[:, 2] + .0011 * P[:, 2] ** 2, .0008 * P[:, 2] ** 2], 1); q = P[:, :2] - c; th = np.arctan2(q[:, 1], q[:, 0]); r = np.hypot(q[:, 0], q[:, 1]); sp = ridged(q[:, 0] * .24, q[:, 1] * .24, P[:, 2] * .01, 3, seed=91)
        zb = 37 + 10 * (.5 + .5 * np.cos(th - 2.3)) ** 2 + 9.5 * sp - 1.1 * np.clip(9 - r, 0, 9); d = (P[:, 2] - zb) * .45
        hol = 7.6 + 2.0 * F3(P, .2, 3, 92) + .05 * (P[:, 2] - 40); d = np.maximum(d, (hol - r) * .8 - np.clip(19 - P[:, 2], 0, 30))
        a = np.abs(np.mod(th - .35 - .012 * P[:, 2] + np.pi, 2 * np.pi) - np.pi) * 13; ln = smoothstep(14, 26, P[:, 2]); return np.maximum(d, (1.7 * ln * (1 + .5 * F3(P, .16, 2, 93)) - a) * .8 - 40 * (r < 7) - 40 * (ln < .02) - 40 * (r > 21))      # rotten hollow, a split down one side

    def strip(P, who, q):
        c = np.stack([.02 * P[:, 2] + .0011 * P[:, 2] ** 2, .0008 * P[:, 2] ** 2], 1); th = np.arctan2(P[:, 1] - c[:, 1], P[:, 0] - c[:, 0]); lim = 33 - 15 * np.exp(-(np.abs(np.mod(th - .35 + np.pi, 2 * np.pi) - np.pi) / .6) ** 2) + 9 * F3(P, .09, 3, 94); return smoothstep(-1.2, 1.2, P[:, 2] - lim) * (who == 0)

    def soil(P):
        x, y, z = P.T; r = np.hypot(x, y); f = P * [1, 1, 0]; hs = -22.0 + (27.0 + 5 * F3(f, .05, 3, 95)) * np.exp(-(r / (36 + 9 * F3(f, .03, 2, 96))) ** 4) + .9 * F3(f, .3, 3, 97) * (r < 60); return (z - hs) * .8
    br = []
    for (a, z, r) in ((-1.25, 27, 6.2), (-1.02, 21, 5.0), (-1.5, 20, 4.4), (-1.28, 34, 3.8), (3.6, 24, 4.8), (3.42, 30, 3.6)):
        c = mid(z); d = np.array([np.cos(a), np.sin(a), 0]); br.append((np.array([*c, z]) + d * 14.0, d, r, 3.4))
    return Body(L, broke, soil, br, strip), (-82, -82, -15), (82, 82, 66)


LOG = dict(log_fallen=(_log, 1.55, 5200), root_tangle=(_stump, 1.45, 4600))


def spec(name):
    fn, h, tris = LOG[name]; body, lo, hi = fn(); lods = [body.mesh(lo, hi, h, tris)]          # its LODs: mv_lodfar.py (collapsed from LOD0, checked in pictures)
    return dict(lods=lods, lod_thresholds=[0.0], size=2048, ground=0.0, res=1.2, surface='wood', metal=False, shaders={'wood': body.shader}, decal_imgs={}, hulls='fit', stock={},
                normal_strength=1.7, atlases={'main': dict(size=2048, fill=.88)})


def specs(): return {n: (lambda n=n: spec(n)) for n in LOG}
