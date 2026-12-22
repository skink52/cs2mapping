"""Materials of the gunships, painted in code in the aircraft's own coordinates, and the baker: one atlas for one or several models, with
damage skins that share the normal map. Normal maps are OpenGL (+Y up), as kit/modelio.py writes them for CS2."""
import numpy as np
from scipy import ndimage
import bake
from noise import hash01, smoothstep as ss

NS = 128
_vol = {}


def vol(seed, beta=1.75):
    """periodic 3D fractal noise, about -1..1"""
    if (seed, beta) not in _vol:
        r = np.random.RandomState(seed); f = np.fft.fftfreq(NS) * NS; k = np.sqrt(f[:, None, None] ** 2 + f[None, :, None] ** 2 + f[None, None, :] ** 2); k[0, 0, 0] = 1e9
        v = np.fft.ifftn(np.fft.fftn(r.normal(size=(NS,) * 3)) * k ** -beta * (k >= 2.0)).real; _vol[seed, beta] = (v / v.std() * .36).astype(np.float32)
    return _vol[seed, beta]


def nz(P, size, seed=1, beta=1.75):
    """noise whose largest blobs are about `size` units (one number or one per axis)"""
    c = np.asarray(P, np.float32) / np.broadcast_to(np.asarray(size, np.float32), (3,)) * (NS / 4.0) + seed * 13.7
    return ndimage.map_coordinates(vol(seed % 5, beta), c.T, order=1, mode='grid-wrap')


def mix(a, b, t): t = np.asarray(t); t = t[:, None] if t.ndim == 1 else t; return a + (np.asarray(b, np.float32) - a) * t
def C(*a): return np.array(a, np.float32)


ALU, STEEL, SOOT, PRIMER = C(.60, .61, .60), C(.27, .27, .265), C(.045, .042, .04), C(.42, .45, .24)
PAL = dict(w=dict(top=C(.36, .35, .265), low=C(.60, .59, .53), alt=C(.29, .295, .23), dome=C(.17, .17, .155), trim=C(.21, .21, .18), gun=C(.25, .26, .21), room=C(.40, .44, .37), num=C(.80, .78, .68), stripe=C(.42, .12, .09)),
           e=dict(top=C(.41, .455, .315), low=C(.52, .575, .585), alt=C(.335, .37, .235), dome=C(.63, .64, .60), trim=C(.33, .36, .28), gun=C(.33, .37, .29), room=C(.40, .46, .435), num=C(.66, .13, .10), stripe=C(.62, .13, .09)))


def uv(ctx):
    ci = ctx.info; rot = np.array([c.get('rot', False) for c in ci])[ctx.chart]; k = np.array([c.get('k', 1.0) for c in ci])[ctx.chart]; w = np.array([c['w'] for c in ci])[ctx.chart] / k; h = np.array([c['h'] for c in ci])[ctx.chart] / k
    a, b = ctx.S[:, 0] / k, ctx.S[:, 1] / k; return np.where(rot, b, a), np.where(rot, a, b), np.where(rot, h, w), np.where(rot, w, h)


def edge(ctx, r=.5): u, v, w, h = uv(ctx); return ss(r, 0, np.minimum(np.minimum(u, w - u), np.minimum(v, h - v)))


def line(x, at, w, aa):
    """1 on lines at the given places"""
    at = np.sort(np.asarray(at, np.float32)); i = np.clip(np.searchsorted(at, x), 1, max(len(at) - 1, 1)); d = np.minimum(np.abs(x - at[i - 1]), np.abs(x - at[min(1, len(at) - 1) if len(at) == 1 else i])); return np.clip((w / 2 + aa - d) / (2 * aa), 0, 1)


def every(x, step, w, aa, off=0.0): d = np.abs((x - off + step / 2) % step - step / 2); return np.clip((w / 2 + aa - d) / (2 * aa), 0, 1)


def inpoly(x, y, poly):
    p = np.asarray(poly, float); r = np.zeros(len(x), bool); j = len(p) - 1
    for i in range(len(p)):
        a, b = p[i], p[j]; r ^= ((a[1] > y) != (b[1] > y)) & (x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1] + 1e-12) + a[0]); j = i
    return r


def dpoly(x, y, poly):
    """distance to a polygon's outline, negative inside"""
    p = np.asarray(poly, np.float32); d = np.full(len(x), 1e9, np.float32)
    for i in range(len(p)):
        a, b = p[i - 1], p[i]; e = b - a; t = np.clip(((x - a[0]) * e[0] + (y - a[1]) * e[1]) / (e @ e + 1e-9), 0, 1); d = np.minimum(d, np.hypot(x - a[0] - t * e[0], y - a[1] - t * e[1]))
    return np.where(inpoly(x, y, poly), -d, d)


def rrect(x, y, c, s, r):
    dx, dy = np.abs(x - c[0]) - s[0] + r, np.abs(y - c[1]) - s[1] + r; return np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - r


GLYPH = {'1': [[(.16, .76), (.42, 1), (.42, 0)]], '2': [[(.03, .76), (.10, .93), (.32, 1), (.54, .93), (.61, .75), (.52, .55), (.02, 0), (.64, 0)]], '4': [[(.50, 0), (.50, 1), (.0, .32), (.68, .32)]], '7': [[(.0, 1), (.64, 1), (.26, 0)]]}


def digits(x, y, txt, h, t=.17):
    """distance (units) to painted figures `h` high, negative inside; x runs in reading direction, 0 = the middle of the word"""
    d = np.full(len(x), 99., np.float32); w = .92 * h; near = np.flatnonzero((np.abs(x) < h * len(txt)) & (y > -h * .4) & (y < h * 1.4)); X, Y = x[near] + (len(txt) * w - .26 * h) / 2, y[near]
    for i, ch in enumerate(txt):
        for ln in GLYPH[ch]:
            for (ax, ay), (bx, by) in zip(ln[:-1], ln[1:]):
                a, e = np.array([i * w + ax * h, ay * h]), np.array([(bx - ax) * h, (by - ay) * h]); u = np.clip(((X - a[0]) * e[0] + (Y - a[1]) * e[1]) / (e @ e), 0, 1); d[near] = np.minimum(d[near], np.hypot(X - a[0] - u * e[0], Y - a[1] - u * e[1]) - h * t / 2)
    return d


class Paint:
    """skin of one aircraft. A = its module (west / east)"""
    def __init__(s, A, side):
        s.A, s.side, s.c = A, side, PAL[side]; s.I = A.INFO; s.eng = A.ENG; I = lambda S: np.array([(abs(le[1]), le[0], c, le[2]) for le, c, t in S]); s.w, s.t = I(A.WING), I(A.TAIL); s.f = np.array([(le[2], le[0], c) for le, c, t in A.FIN])
        r = np.random.RandomState(7 if side == 'w' else 11); s.r = r

    # -- lines: returns groove mask, faint rivet mask, panel id, extra colour marks
    def lines(s, ctx, aa):
        P = ctx.P; n = len(P); g = np.zeros(n, np.float32); rv = np.zeros(n, np.float32); pid = np.zeros(n, np.int64); hinge = np.zeros(n, np.float32)
        for p in np.unique(ctx.part):
            m = np.flatnonzero(ctx.part == p); q = P[m]; x, y, z = q.T; kd = ctx.parts[p].get('kind', 'fus')
            if kd == 'fus':
                a = np.degrees(np.arctan2(z, np.abs(y) + 1e-6)); X = np.arange(-352, 360, 44.0); L = np.array([-68, -44, -18, 8, 36, 62.0])
                on = ((np.abs(y) < 53) & (np.hypot(y, z) < 56)).astype(np.float32); g[m] = np.maximum(line(x, X, .5, aa), .8 * line(a * .9, L * .9, .45, aa)) * on; rv[m] = np.maximum(every(x, 11.0, .5, aa), every(a * .9, 9, .4, aa)) * on
                pid[m] = np.searchsorted(X, x) * 17 + np.searchsorted(L, a) * 5 + (y > 0) * 3; 
            elif kd in ('wing', 'tail'):
                T = s.w if kd == 'wing' else s.t; ay = np.abs(y); f = (np.interp(ay, T[:, 0], T[:, 1]) - x) / np.interp(ay, T[:, 0], T[:, 2]); Y = np.arange(12, 480, 40.0) if kd == 'wing' else np.arange(14, 200, 34.0); cc = np.interp(ay, T[:, 0], T[:, 2])
                g[m] = np.maximum(line(ay, Y, .5, aa) * (f < .73), line(f * cc, np.array([0]), .01, aa) * 0); g[m] = np.maximum(g[m], np.maximum.reduce([np.clip((.25 + aa - np.abs((f - k) * cc)) / (2 * aa), 0, 1) for k in (.14, .40, .60)]) * .8)
                hi = np.clip((.5 + aa - np.abs((f - (.74 if kd == 'wing' else .68)) * cc)) / (2 * aa), 0, 1); Yc = [57, 132, 288, 296, 380, 462] if kd == 'wing' else [16, 100, 178]; hinge[m] = np.maximum(hi, line(ay, Yc, .9, aa) * (f > .74)); rv[m] = every(ay, 10, .45, aa) * (f < .73)
                pid[m] = np.searchsorted(Y, ay) * 17 + (f > .14) * 3 + (f > .40) * 5 + (f > .6) * 7 + (f > .74) * 11 + 900
            elif kd in ('fin', 'plate'):
                if kd == 'fin': f = (np.interp(z, s.f[:, 0], s.f[:, 1]) - x) / np.interp(z, s.f[:, 0], s.f[:, 2]); c = np.interp(z, s.f[:, 0], s.f[:, 2]); Z = np.arange(60, 200, 30.0); hf = .70
                else: f = (x + 353) * -1; f = np.clip((-291 - x) / 57, 0, 1); c = np.full(len(x), 57.0); Z = [8, 35, 62]; hf = .68
                g[m] = np.maximum(line(z, Z, .5, aa) * (f < hf), np.clip((.25 + aa - np.abs((f - .16) * c)) / (2 * aa), 0, 1)); hinge[m] = np.clip((.5 + aa - np.abs((f - hf) * c)) / (2 * aa), 0, 1); rv[m] = every(z, 10, .45, aa) * (f < hf); pid[m] = np.searchsorted(Z, z) * 7 + (f > hf) * 3 + 1700
            elif kd == 'nac':
                xx = x - ctx.parts[p]['c'][0]; X = [140, 118, 96, 60, 20]; yy = y - ctx.parts[p]['c'][1]; a = np.degrees(np.arctan2(z - s.A.PROP_Z, np.abs(yy)))
                g[m] = np.maximum(line(xx, X, .5, aa), line(a * .28, [-12, 6], .45, aa) * (xx > 60)); rv[m] = every(xx, 9, .4, aa) * .7; pid[m] = np.searchsorted(np.sort(X), xx) * 5 + (a > 20) * 2 + 2600
            elif kd == 'tank': g[m] = line(x, [104, 70, 14, -8], .5, aa); pid[m] = 3300
        return g, rv, pid, hinge

    def plume(s, P, x, y, z, L, r, sink=.0, spread=1.4):
        t = (x - P[:, 0]) / L; rr = r * (1 + spread * np.clip(t, 0, 1)); d = np.hypot((P[:, 1] - y) / rr, (P[:, 2] - z + sink * np.clip(t, 0, 1)) / rr); return ss(-.02, .04, t) * (1 - ss(.1, 1, t)) * ss(1.2, .15, d)

    def skin(s, ctx, base=None, plain=False):
        P, N, c = ctx.P, ctx.N, s.c; aa = .5 / ctx.d; g, rv, pid, hg = s.lines(ctx, aa); n = len(P); x, y, z = P.T; ay = np.abs(y); kinds = np.array([p.get('kind', 'fus') for p in ctx.parts])[ctx.part]
        n1, n2, n3 = nz(P, 160, 1), nz(P, 28, 2), nz(P, 5, 3)
        if s.side == 'w': up = ss(-.1, .3, N[:, 2] + .25 * n1); col = mix(np.tile(c['low'], (n, 1)), c['top'], up * .8); col = mix(col, mix(np.tile(c['low'] * .70, (n, 1)), c['alt'], up), ss(.02, .10, nz(P, (150, 150, 110), 7)) * .75)
        else:
            edge_ = np.where(kinds == 'fus', z - np.interp(-x, [-q[0] for q in s.A.FUS], [q[2] for q in s.A.FUS]) * (x < 200) + 14 + 9 * n1, np.where(np.isin(kinds, ('fin', 'plate')), 99, np.where(kinds == 'nac', z - 34 + 5 * n1, N[:, 2] * 40))); up = ss(-1.5, 1.5, edge_); col = mix(np.tile(c['low'], (n, 1)), mix(np.tile(c['top'], (n, 1)), c['alt'], ss(-.01, .06, nz(P, (130, 130, 90), 8))), up)
        tone = hash01(pid, 5).astype(np.float32); col = col * (.93 + .14 * tone[:, None]); fade = np.clip(.35 + .65 * np.clip(N[:, 2], 0, 1), 0, 1) * np.clip(.5 + n1, 0, 1); col = mix(col, col * 1.14 + .03, .5 * fade); col *= (1 + .07 * n2 + .05 * n3)[:, None]
        r = .58 + .08 * n1 + .07 * n2; met = np.zeros(n, np.float32); h = .02 * n3 - .16 * g - .3 * hg + .03 * rv + .05 * np.sin(np.pi * ((x / 11) % 1)) * (kinds == 'fus')
        # air-flow dirt and rain streaks, then dark lines
        flow = ss(.02, .5, nz(P, (130, 9, 9), 4)); col = mix(col, col * C(.66, .63, .56), .45 * flow * (.6 + .4 * (N[:, 2] < .2)))
        side = 1 - np.abs(N[:, 2]); rain = ss(.05, .55, nz(P, (7, 7, 90), 5)) * side; col = mix(col, col * C(.70, .67, .60), .4 * rain * (kinds != 'wing'))
        col = mix(col, col * .38, np.clip(g * .8 + hg * .95, 0, 1)); col = mix(col, col * .78, rv * .4)
        # paint worn off leading edges and round panels
        le = ss(.72, .97, N[:, 0]) * (x < 140); bare = np.clip(ss(.12, .30, n3 * .7 + n2 * .5 + .45 * le - .25) * le + ss(.62, .72, n3 * .8 + n2 * .4 + .22 * np.clip(g + hg, 0, 1)) * .7, 0, 1)
        col = mix(col, ALU * .9, bare * .7); met = np.maximum(met, bare * .7); r = r - .15 * bare
        # exhaust soot over the wing underside, flaps and tail
        for ey, dx, dz in s.eng:
            for sg in (1, -1): so = s.plume(P, 26 + dx, sg * ey, 28 + dz, 150, 13, -6, 1.0) * np.clip(.85 + .6 * nz(P, (60, 8, 8), 6), 0, 1.2); so = so * (P[:, 0] < 30) * .9; so = np.clip(so, 0, .92); col = mix(col, SOOT * 1.4, so); r = r * (1 - so) + .85 * so; met *= 1 - so
        for k, (px, py, pz) in s.I['pivots'].items():                               # gun soot aft of each port
            so = np.clip(s.plume(P, px + 8, 54, pz, 70 if k == 'g25' else 110, 13 if k == 'g25' else 17, -3) * (.8 + .7 * nz(P, (40, 10, 10), 9)), 0, .85) * (y > 20); col = mix(col, SOOT * 1.5, so); r = r * (1 - so) + .85 * so; met *= 1 - so
        for ox, oz, ln in ((70, -52, 160), (-40, -52, 120), (150, -50, 90)):              # oil along the belly
            so = np.clip(s.plume(P, ox, 6, oz, ln, 7, 0, .8) * (.6 + 1.2 * nz(P, (50, 3, 3), 10)), 0, .8); col = mix(col, col * C(.35, .28, .2), so); r = r * (1 - so) + .3 * so
        if not plain: col, r, met, h = s.marks(ctx, kinds, col, r, met, h, aa)
        ao = ctx.ao; col = mix(col, col * C(.45, .42, .38), ss(.75, .15, ao) * .6); return dict(color=col, rough=r, metal=met, height=h)

    def marks(s, ctx, kinds, col, r, met, h, aa):
        """glass, hatches, doors, warning stripes, invented numbers"""
        P, N, c = ctx.P, ctx.N, s.c; x, y, z = P.T; ay = np.abs(y); f = np.flatnonzero((kinds == 'fus') & (np.hypot(y, z) < 58)); W = s.side == 'w'
        X, Y, Z, AY, NX = x[f], y[f], z[f], ay[f], N[f, 0]
        # panes: polygons in side view, and in front view for the wind shield
        side = ([[(260, 24), (260, 42), (249.5, 43.5), (249.5, 24)], [(247, 24), (247, 43.5), (236, 43.5), (236, 24)], [(276, 4), (274, 17), (262, 19), (262, 3)], [(259, 3), (259, 19), (247, 19), (247, 4)]] if W else
                [[(284, 30), (274, 43), (262, 44.5), (262, 29)], [(259.5, 29), (259.5, 44.5), (247, 44), (247, 30)], [(350.5, -23), (350.5, 1), (335, 4), (335, -24)], [(332, -24), (332, 5), (319, 7), (319, -20)]])
        front = ([[(1.5, 24), (1.5, 42), (15, 41), (17, 24)], [(19.5, 24), (17.5, 40.5), (29, 37), (33.5, 24)]] if W else [[(2, 25), (2, 43), (15, 42), (17, 25)], [(19.5, 25), (17.5, 41.5), (29, 37), (33, 25)]])
        d = np.full(len(f), 99., np.float32)
        for q in side: d = np.where((NX < .75) & (X > 230), np.minimum(d, dpoly(X, Z, q)), d)
        d1 = np.full(len(f), 99., np.float32); lo, hi = (264.5, 290) if W else (276, 303)
        for q in front: d1 = np.where((X > lo - 3) & (X < hi + 2), np.minimum(d1, dpoly(AY, Z, q)), d1)
        if not W:                                                                        # glazed nose cap in front
            for q in ([(1, -26), (1, -4), (8.5, -4), (9.5, -26)], [(11.5, -26), (10.5, -4), (40, 0), (40, -23)]): d1 = np.where(X > 352, np.minimum(d1, np.maximum(dpoly(AY, Z, q), 354 - X)), d1)
        if not W: d1 = np.where((X < -381) & (Z > 33), np.minimum(d1, dpoly(AY, Z, [(1, 34), (1, 40), (7, 38), (8.5, 34)])), d1)
        d = np.minimum(d, d1); gl = np.clip(.5 - d / (2 * aa), 0, 1); fr = np.clip(.5 - (d - 1.1) / (2 * aa), 0, 1) - gl; sky = np.clip(.5 + .5 * N[f, 2], 0, 1); col[f] = mix(col[f], c['trim'] * .8, fr); col[f] = mix(col[f], mix(np.tile(C(.035, .045, .05), (len(f), 1)), C(.13, .165, .185), sky ** 2 * .8), gl); r[f] = r[f] * (1 - gl) + .07 * gl; met[f] *= 1 - gl; h[f] += .5 * fr - .2 * gl
        # hatches: (x, z or y, half sizes, plane)
        H = ([('s', (243, -22), (13, 20), 4), ('s', (-116, 0), (21, 23), 4), ('s', (62, 22), (9, 9), 3), ('s', (-220, 22), (8, 7), 2), ('b', (200, 0), (18, 14), 3), ('b', (30, 34), (44, 9), 2), ('b', (-165, 0), (78, 33), 5), ('b', (118, 12), (8, 8), 2)] if W else
             [('s', (222, -12), (12, 27), 4), ('s', (74, 18), (8, 8), 7.9), ('s', (30, 18), (8, 8), 7.9), ('s', (-190, 22), (8, 7), 2), ('b', (212, 0), (20, 12), 3), ('b', (0, 32), (52, 10), 2), ('b', (-158, 0), (84, 34), 5), ('b', (-158, 0), (84, .4), .3), ('b', (110, 14), (8, 8), 2)])
        for pl, cc, sz, rr in H:
            m = (N[f, 2] < -.35) if pl == 'b' else (np.abs(N[f, 2]) < .8); q = rrect(X, AY if pl == 'b' else Z, cc, sz, rr); e = np.clip((.35 + aa - np.abs(q)) / (2 * aa), 0, 1) * m; ins = (q < 0) & m; col[f] = mix(col[f], col[f] * .3, e * .9); h[f] -= .25 * e; col[f] = mix(col[f], col[f] * 1.06, ins * .8)
        for i, xx in enumerate((108, 84, 60, 36, 12) if W else (92, 6)):                         # round cabin windows, painted over from inside
            q = np.hypot(X - xx, Z - (20 if W else 6)) - 4.4; m = np.abs(N[f, 2]) < .7; gl = np.clip(.5 - q / (2 * aa), 0, 1) * m; fr = np.clip(.5 - (q - 1.2) / (2 * aa), 0, 1) * m - gl; col[f] = mix(col[f], c['trim'], fr); col[f] = mix(col[f], C(.06, .07, .075), gl); r[f] = r[f] * (1 - gl) + .12 * gl
        # propeller plane warning, walkways, step marks
        wn = nz(P[f], 6, 12); px = s.I['props'][0][0]; b = np.clip(.5 - (np.abs(X - px) - 1.9) / (2 * aa), 0, 1) * (np.abs(Z - 6) < 44) * ss(-.42, -.2, wn); col[f] = mix(col[f], c['stripe'], b * .85)
        # radome tip and anti-glare panel
        if W: q = ss(318.5, 319.5, X); col[f] = mix(col[f], c['dome'], q); m = (X > 288) & (Z > 8 + 0 * X) & (AY < 22); col[f] = mix(col[f], c['dome'] * .9, m * .8)
        else: m = (X > 302) & (Z > 6) & (AY < 21); col[f] = mix(col[f], C(.10, .11, .10), m * .9)
        # numbers: fin and nose, worn
        def number(k, u, v, hh, ok):                                                     # pale edge round East's red figures, so that they show on green
            q = digits(u, v, '47' if W else '12', hh); wn = .85 - .5 * ss(.30, .45, nz(P[k], 6, 12)); e = (np.clip(.5 - (q - hh * .055) / (2 * aa), 0, 1) if not W else 0 * q) * ok * wn; f_ = np.clip(.5 - q / (2 * aa), 0, 1) * ok * wn; col[k] = mix(mix(col[k], C(.80, .79, .72), e), c['num'], f_)
        k = np.flatnonzero(kinds == 'fin'); sg = np.where(P[k, 1] >= 0, -1., 1.); number(k, sg * (P[k, 0] + (257 if W else 308)), P[k, 2] - (108 if W else 120), 27 if W else 20, 1)                          # read from nose to tail on the left, tail to nose on the right
        sg = np.where(Y >= 0, -1., 1.); number(f, sg * (X - 216), Z - (15 if W else 20), 15, np.abs(N[f, 2]) < .8)
        k = np.flatnonzero(kinds == 'wing'); T = s.w; ff = (np.interp(ay[k], T[:, 0], T[:, 1]) - x[k]); cc = np.interp(ay[k], T[:, 0], T[:, 2]); wl = np.clip((.6 + aa - np.abs(ff - cc * .70)) / (2 * aa), 0, 1) * (N[k, 2] > .5) * (ay[k] < 290); col[k] = mix(col[k], c['trim'] * .5, wl * .7)
        bt = ss(cc * .035, cc * .01, ff) * ss(-.05, .25, nz(P[k], 3, 13)); col[k] = mix(col[k], ALU * .8, bt * .55); met[k] = np.maximum(met[k], bt * .4)                                     # hot-air de-iced: only paint worn by rain
        k = np.flatnonzero((kinds == 'nac')); xx = x[k] - np.array([p.get('c', (0, 0, 0))[0] for p in ctx.parts])[ctx.part[k]]; q = np.clip(.5 - (np.abs(xx - (149 if W else 160)) - 1.5) / (2 * aa), 0, 1); col[k] = mix(col[k], c['trim'] * .6, q * .8)
        return col, r, met, h

    # -- the small materials
    def flat(s, ctx, base, rough=.6, metal=0., wear=.5, ed=.35):
        P = ctx.P; n2, n3 = nz(P, 14, 2), nz(P, 3, 3); col = np.tile(np.asarray(base, np.float32), (len(P), 1)) * (1 + .10 * n2 + .08 * n3)[:, None]; e = edge(ctx, ed) * ss(-.15, .3, n3 + .3 * n2) * wear; col = mix(col, ALU * .85, e * .7); col = mix(col, col * .5, ss(.8, .2, ctx.ao) * .7)
        return dict(color=col, rough=np.clip(rough + .1 * n2 - .12 * e, .05, 1), metal=np.clip(np.maximum(metal, e * .7), 0, 1), height=.01 * n3)

    def shaders(s):
        c = s.c
        def steel(x):
            o = s.flat(x, STEEL, .40, .55, .9); n = nz(x.P, 6, 4); o['color'] = mix(o['color'], C(.17, .17, .17), ss(-.1, .6, n) * .3); return o
        def blade(x):
            o = s.flat(x, C(.09, .092, .09), .52, 0, 0); R = np.hypot(x.P[:, 1], x.P[:, 2]) / s.A.PROP_R; yl = C(.72, .52, .10); o['color'] = mix(o['color'], yl if s.side == 'w' else C(.66, .15, .10), ss(.925, .935, R) * .95); e = ss(.0, .5, nz(x.P, 4, 3) + .3 * R - .35); o['color'] = mix(o['color'], ALU * .6, e * .5); return o
        def spin(x):
            o = s.flat(x, c['trim'] * (1.0 if s.side == 'w' else 1.5), .5, 0, .3); m = ss(-.1, 0, x.P[:, 0] - (6 if s.side == 'w' else 99)); o['color'] = mix(o['color'], c['num'] if s.side == 'w' else c['stripe'], m * .85) if s.side == 'e' else o['color']; return o
        def disc(x):
            Y, Z = x.P[:, 1], x.P[:, 2]; R = np.hypot(Y, Z) / s.A.PROP_R; a = np.arctan2(Z, Y); bl = .5 + .5 * np.cos(a * 4 + R * 1.5); al = (.10 + .13 * bl ** 3) * ss(1.0, .985, R) * ss(.13, .22, R) * (1.15 - .35 * R); tip = ss(.915, .95, R)
            col = mix(np.tile(C(.10, .10, .10), (len(R), 1)), C(.80, .60, .16) if s.side == 'w' else C(.70, .2, .14), tip); al = al * (1 - .35 * tip); return dict(color=col, rough=.6 + 0 * R, metal=al, height=0 * R)
        def hot(x):
            o = s.flat(x, C(.23, .20, .175), .55, .55, .2); n = nz(x.P, 18, 5); o['color'] = mix(o['color'], C(.20, .17, .22), ss(0, .5, n) * .5); o['color'] = mix(o['color'], SOOT * 1.3, np.clip(ss(.7, .3, x.ao) + ss(-10, -45, x.P[:, 0]) * .75, 0, 1)); return o
        def lens(x):
            o = s.flat(x, C(.05, .06, .075), .08, 0, 0); return o
        def torn(x):
            o = s.flat(x, C(.36, .36, .35), .5, .7, .6); n = nz(x.P, 16, 6); o['color'] = mix(o['color'], SOOT * 1.6, ss(-.25, .35, n) * .8); o['color'] = mix(o['color'], PRIMER * .7, ss(.2, .4, nz(x.P, 20, 9)) * .6); return o
        def inside(x):
            o = s.flat(x, c['room'] * .42, .8, 0, .2); o['color'] *= (1 - .5 * ss(44, 28, np.abs(x.P[:, 1])))[:, None]; return o
        def quilt(x):
            """padded lining: diamonds stitched down, press studs, oil and scuffs low down"""
            u, v, w, h = uv(x); P = x.P; a, b = (u + v) / 7.5, (u - v) / 7.5; q = np.abs(np.sin(np.pi * a)) * np.abs(np.sin(np.pi * b)); st = ss(.14, .02, np.minimum(np.abs(np.sin(np.pi * a)), np.abs(np.sin(np.pi * b)))); n1, n2, n3 = nz(P, 60, 1), nz(P, 12, 2), nz(P, 2.5, 3)
            col = np.tile(c['room'] * 1.0, (len(P), 1)) * (1 + .10 * n1 + .09 * n2 + .05 * n3)[:, None]; col = mix(col, col * .55, st * .8); knob = ss(.16, .10, np.hypot((a + .5) % 1 - .5, (b + .5) % 1 - .5)); col = mix(col, ALU * .55, knob * .8)
            low = ss(-8, -34, P[:, 2] + 8 * n2); col = mix(col, col * C(.5, .45, .38), low * .7); col = mix(col, C(.10, .095, .085), ss(.25, .5, n2 * .8 + n3 * .4) * .35); col = mix(col, col * .45, ss(.85, .25, x.ao) * .7); return dict(color=col, rough=.88 - .1 * knob, metal=knob * .5, height=.75 * q ** .6 + .05 * n3)
        def deck(x):
            P = x.P; a, b = P[:, 0] / 1.6, P[:, 1] / 1.6; q = (np.floor(a) + np.floor(b)) % 2; X, Y = a % 1 - .5, b % 1 - .5; e = np.where(q > 0, np.hypot((X + Y) * .75, (X - Y) * 2.6), np.hypot((X - Y) * .75, (X + Y) * 2.6)); bar = ss(.42, .30, e); n2, n3 = nz(P, 16, 2), nz(P, 3, 3); wr = ss(-.1, .4, n2 + .3 * n3) * bar
            col = np.tile(C(.21, .22, .205), (len(P), 1)) * (1 + .12 * n2)[:, None]; col = mix(col, ALU * .85, wr * .75); col = mix(col, C(.11, .095, .075), ss(.05, .45, n2 * .7 - .4 * bar + .2) * .7); g = np.maximum(every(P[:, 0], 43, .5, .15), every(P[:, 1], 16, .4, .15)); col = mix(col, col * .3, g); col = mix(col, col * .5, ss(.8, .25, x.ao) * .7); return dict(color=col, rough=.55 - .2 * wr, metal=.3 + .5 * wr, height=.22 * bar - .2 * g)
        def frame(x):
            """painted bare structure: rivets in a row down the middle, chips on the edges"""
            u, v, w, h = uv(x); L, S_, W_ = np.where(w > h, u, v), np.where(w > h, v, u), np.where(w > h, h, w); o = s.flat(x, c['room'] * .92, .55, 0, .8, .22); wide = W_ > 1.8
            off = np.minimum(S_, W_ - S_); rr = np.hypot((L / 2.4 + .5) % 1 * 2.4 - 1.2, off - .55); b = ss(.30, .16, rr) * wide; o['color'] = mix(o['color'], o['color'] * .55, ss(.46, .32, rr) * wide * (1 - b) * .8); o['color'] = mix(o['color'], o['color'] * 1.15, b * .6); o['height'] = o['height'] + .10 * b
            o['color'] = mix(o['color'], o['color'] * C(.5, .45, .38), ss(-.05, .4, nz(x.P, 14, 5)) * .5); return o
        def pad(x):
            u, v, w, h = uv(x); L = np.where(w > h, u, v); o = s.flat(x, C(.085, .08, .07), .78, 0, 0); k = every(L, 7.5, .25, .08); o['height'] = -.25 * k + .1 * nz(x.P, 5, 3) + .10 * np.abs(np.sin(np.pi * L / 7.5)); o['color'] = mix(o['color'], C(.24, .21, .16), ss(.05, .5, nz(x.P, 9, 2)) * .6); o['color'] = mix(o['color'], o['color'] * .4, k); return o
        def gunp(x):
            o = s.flat(x, c['gun'], .5, 0, .9, .45); n = nz(x.P, 9, 6); o['color'] = mix(o['color'], o['color'] * C(.55, .5, .42), ss(-.1, .6, n) * .4); o['rough'] = o['rough'] - .15 * ss(0, .4, n); return o
        def brass(x):
            o = s.flat(x, C(.60, .45, .20), .34, .85, 0); m = ss(6.6, 6.9, x.L[:, 0]) if 0 else 0; return o
        def dials(x):
            u, v, w, h = uv(x); o = s.flat(x, C(.085, .095, .09), .55, 0, .3); col = o['color']; D = [d for p in x.parts for d in p.get('dials', ())]
            for i, (a, b, rr) in enumerate(D):
                dx, dy = u - a * w / 20, v - b * h / 22; q = np.hypot(dx, dy); th = np.arctan2(dy, dx); fa = q < rr * .86; col[fa] = C(.028, .03, .033); o['rough'] = np.where(fa, .12, o['rough']); tk = fa & (q > rr * .62) & (np.abs((th / 6.2832 * 12) % 1 - .5) > .36); col[tk] = C(.75, .76, .68); t0 = hash01(np.array([i * 7]), 3)[0] * 5 - 2.5
                nd = fa & (np.abs(dx * np.sin(t0) - dy * np.cos(t0)) < .16) & (dx * np.cos(t0) + dy * np.sin(t0) > -.2) & (q < rr * .7); col[nd] = C(.8, .55, .2) if i % 3 == 0 else C(.78, .8, .72); bz = (q >= rr * .86) & (q < rr * 1.1); col[bz] = C(.2, .21, .2); o['height'] = np.where(bz, .2, o['height'])
            return o
        return dict(skin=s.skin, trim=lambda x: s.flat(x, c['trim'], .6, 0, .5), radome=lambda x: s.flat(x, c['dome'], .5, 0, .1), inside=inside, torn=torn, hot=hot, intake=lambda x: s.flat(x, C(.055, .055, .055), .6, .3, .4, .6), lens=lens, steel=steel, gunpaint=gunp, blade=blade, spin=spin, disc=disc,
                    quilt=quilt, deck=deck, frame=frame, pad=pad, cable=lambda x: s.flat(x, C(.07, .07, .075), .55, 0, 0), brass=brass, web=lambda x: s.flat(x, C(.33, .31, .22), .9, 0, 0), red=lambda x: s.flat(x, C(.42, .07, .055), .4, 0, .4), lamp=lambda x: s.flat(x, C(.60, .30, .16), .25, 0, .2), dials=dials)

    # -- damage: works on the finished colours of the body
    def damage(s, o, ctx, stage):
        """stage 1: hits and smoke (half the hit points gone); stage 2: engine one and the wing behind it on fire (a quarter left)"""
        P, N = ctx.P, ctx.N; r = np.random.RandomState(40); col, ro, me = o['color'].copy(), o['rough'].copy(), o['metal'].copy(); mats = ctx.mats; hull = np.isin(mats, ('skin', 'radome', 'trim')); kinds = np.array([p.get('kind', 'fus') for p in ctx.parts])[ctx.part]
        E = s.eng[1]; e = (E[1], E[0], E[2]); shared = np.array([p.get('kind') == 'nac' and not p.get('burn') for p in ctx.parts])[ctx.part]
        cand = np.flatnonzero(hull & (P[:, 1] > -10) & (N[:, 2] < .45) & (kinds != 'nac')); pts = P[r.choice(cand, 26 if stage == 1 else 48)]; n3 = nz(P, 6, 3); n2 = nz(P, 22, 2)
        for i, q in enumerate(pts):
            R = r.uniform(1.4, 2.8) if i % 4 else r.uniform(4.0, 6.5); d = np.linalg.norm(P - q, axis=1) / R; near = np.flatnonzero(d < 6)
            if not len(near): continue
            dd = d[near] * (1 + .5 * n3[near]); hole = dd < 1; rim = (dd >= 1) & (dd < 1 + .9 / R) & (nz(P[near], 3.5, 4) > -.02); burn = ss(5.5, 1.2, dd) * .9; ok = hull[near] & ~shared[near]
            c_ = mix(col[near], SOOT * 1.5, burn * ok); c_[rim & ok] = ALU * .55; c_[hole & ok] = C(.018, .017, .016); col[near] = c_; ro[near] = np.where(ok, np.where(rim, .4, np.maximum(ro[near], burn * .9)), ro[near]); me[near] = np.where(ok & rim, .8, me[near] * (1 - burn * ok))
        tears = []; nose = 150 if s.side == 'w' else 166
        so = np.zeros(len(P), np.float32)
        def pl(x, y, z, L, rr, k, sink=-4, spread=1.2): so[:] = np.maximum(so, k * np.clip(s.plume(P, x, y, z, L, rr, sink, spread) * (.95 + .8 * nz(P, (70, 12, 12), 6)), 0, 1))
        pl(nose - 25 + e[0], e[1], 40 + e[2], 200, 20, .85); pl(60, 40, 0, 230, 30, .8); pl(110 + e[0], e[1] - 8, 36 + e[2], 170, 42, .8); pl(-150, 34, 18, 190, 34, .75); pl(262, 44, -8, 120, 22, .7)
        if stage == 2: pl(nose + e[0], e[1], 42 + e[2], 330, 34, 1.0, -8, 1.7); pl(60, 170, 44, 170, 34, .8); pl(-60, 48, -8, 300, 40, .95); pl(-250, 0, 60, 160, 40, .7)
        for q in P[r.choice(np.flatnonzero(hull & (kinds == 'wing') & (P[:, 1] > 60) & (N[:, 2] < -.6)), 2 + stage)].tolist() + P[r.choice(np.flatnonzero(hull & (kinds == 'fus') & (P[:, 0] < -60) & (P[:, 0] > -300) & (P[:, 1] > 15)), 1 + stage)].tolist():      # long tears, bright from far away
            L_ = r.uniform(20, 32); u = (P[:, 0] - q[0]) / L_; d = np.hypot(P[:, 1] - q[1], P[:, 2] - q[2]) + 3.0 * n3; w_ = 5.5 * np.sqrt(np.clip(1 - (u * 2) ** 2, 0, 1)); a = (d < w_) & hull; b = (d < w_ * .45) & hull; tears.append((a, b))
        so = np.clip(so, 0, .97) * ~shared; peel = ss(.02, .14, n3 * .6 + n2 * .5) * ss(.40, .80, so) * (stage == 2); col = mix(col, SOOT * (1.1 + .5 * n2[:, None]), so); rib = every(np.where(np.isin(kinds, ('wing', 'tail')), P[:, 1], P[:, 0]), 11, 2.0, .3); col = mix(col, mix(np.tile(C(.40, .39, .37), (len(P), 1)), C(.30, .17, .09), ss(-.1, .4, nz(P, 14, 9))) * (.55 + .45 * rib)[:, None], peel * .8); ro = ro * (1 - so) + .9 * so; me = me * (1 - so) + .35 * peel
        for a, b in tears: col[a] = ALU * 1.05; ro[a] = .5; me[a] = .35; col[b] = C(.02, .019, .018); me[b] = 0
        return dict(color=col, rough=ro, metal=me)


    def wreck_shaders(s, scale):
        """the same paint, burnt. scale: how much larger than the flying aircraft the piece is"""
        A = s.A; base = s.shaders(); hub = np.array([A.PROP_X, 0, A.PROP_Z], np.float32); x1 = A.NAC.k[0][0]
        def heat(x):
            P = x.P; n1, n2 = nz(P, 60, 1), nz(P, 16, 2); d = (P[:, 0] + (166 if s.side == 'w' else 222)) / 40 if x.model == 0 else (312 - P[:, 1]) / 24 if x.model == 1 else (x1 - 34 - P[:, 0]) / 24
            return ss(-.5, 1.1, d + 1.5 * n1 + 1.1 * n2)
        def char(x, o, b, rust=.6):
            """burnt: soot, then bare greyed aluminium with ash and a little rust-brown scale"""
            P = x.P; n1, n2, n3 = nz(P, 34, 3), nz(P, 10, 4), nz(P, 2.6, 2); c = mix(np.tile(SOOT * 1.3, (len(P), 1)), C(.36, .35, .335), ss(-.12, .38, n1 + .5 * n2)); c = mix(c, C(.58, .57, .55), ss(.15, .5, n2 + .5 * n3) * .22); c = mix(c, C(.20, .165, .135), ss(.2, .5, nz(P, 20, 7)) * .5 * rust * ss(16, 6, x.Z / scale))
            o['color'] = mix(o['color'], c * (1 + .10 * n3)[:, None], b); o['rough'] = o['rough'] * (1 - b) + (.82 + .1 * n2) * b; o['metal'] = o['metal'] * (1 - b) + .35 * b * ss(-.1, .4, n1); o['height'] = o['height'] + b * (.10 * n3 + .10 * n2); return o
        def skin(x):
            o = s.skin(x); P = x.P; aa = .5 / x.d; g, rv, _, _ = s.lines(x, aa); b = heat(x); wing = np.array([p.get('kind') in ('wing', 'tail') for p in x.parts])[x.part]; al = np.where(wing, P[:, 1], P[:, 2] * .8 + P[:, 1] * .6)                                       # seen from 60 u: single rivets
            row = np.where(wing, P[:, 0], P[:, 0]); q = np.hypot((al / 2.2 + .5) % 1 * 2.2 - 1.1, (row / 11 + .5) % 1 * 11 - 5.5) if True else 0; rr = ss(.34, .20, q); o['height'] = o['height'] + .07 * rr; o['color'] = mix(o['color'], o['color'] * .6, ss(.6, .3, q) * (1 - rr) * .8)
            o['color'] = mix(o['color'], o['color'] * .55 + SOOT * .4, ss(-.2, .4, nz(P, (90, 30, 40), 5)) * .55); n = nz(P, (4, 60, 60), 8); sc = ss(.42, .48, n + .22 * nz(P, 7, 2)) * .6 * (np.array([p.get('kind') in ('nac', 'wing') for p in x.parts])[x.part] * .7 + .3); o['color'] = mix(o['color'], ALU * .8, sc); o['metal'] = np.maximum(o['metal'], .7 * sc); return mud(x, char(x, o, b))
        def mud(x, o):
            z = x.Z / scale; n = nz(x.P, 14, 9) + .5 * nz(x.P, 3, 4); m = (ss(16, 3, z + 13 * n) if x.model != 1 else ss(5, 1, z + 5 * n) * (1 - .75 * np.clip(x.N[:, 2], 0, 1))) * .85; o['color'] = mix(o['color'], mix(np.tile(C(.25, .19, .13), (len(z), 1)), C(.36, .29, .20), ss(-.3, .4, n)), m); o['rough'] = o['rough'] * (1 - m) + .93 * m; o['metal'] = o['metal'] * (1 - m); o['height'] = o['height'] + .12 * m * n; return o
        def burnt(x):
            o = s.flat(x, C(.33, .36, .25), .7, .1, 0); return mud(x, char(x, o, ss(-.35, .1, nz(x.P, 40, 6) + .6 * heat(x) - .1)))
        def torn(x):
            o = s.flat(x, ALU * .75, .45, .8, .3); return mud(x, char(x, o, ss(-.3, .3, nz(x.P, 20, 6)) * .85))
        def st(x):
            o = s.flat(x, C(.20, .19, .185), .5, .7, .6); P = x.P; o['color'] = mix(o['color'], C(.30, .17, .10), ss(.0, .45, nz(P, 9, 3)) * .6); o['color'] = mix(o['color'], C(.34, .27, .33), ss(.2, .5, nz(P, 24, 5)) * .5); return mud(x, o)
        def blade(x):
            y = Ctx(**dict(x.__dict__, P=x.P - hub)); o = base['blade'](y); n = nz(x.P, 5, 3); o['color'] = mix(o['color'], ALU * .6, ss(.1, .4, n) * .6); return mud(x, o)
        def w(f): return lambda x: mud(x, char(x, f(x), .6 * heat(x)))
        out = {k: w(f) for k, f in base.items()}; out.update(skin=skin, burnt=burnt, torn=torn, steelburnt=st, blade=blade, spin=lambda x: mud(x, char(x, base['spin'](Ctx(**dict(x.__dict__, P=x.P - hub))), .45 + 0 * x.ao)), deckburnt=lambda x: mud(x, char(x, base['deck'](x), .55 + .0 * x.ao))); return out


class Ctx:
    def __init__(s, **k): s.__dict__.update(k)


def pack(charts, size, g=bake.GUTTER):
    """skyline packing with less waste under each chart, several orders tried: (texels per unit, rects [x, y, w, h])"""
    def fit(d, key):
        dm = [(max(2, int(np.ceil(c['w'] * d))) + 2 * g, max(2, int(np.ceil(c['h'] * d))) + 2 * g) for c in charts]; sky = np.zeros(size, int); out = [None] * len(dm)
        for i in sorted(range(len(dm)), key=lambda i: key(*dm[i])):
            w, h = dm[i]
            if w > size: return None
            cs = np.r_[0, np.cumsum(sky)]; top = np.lib.stride_tricks.sliding_window_view(sky, w)[::4].max(1); x0 = np.arange(0, size - w + 1, 4); waste = top * w - (cs[x0 + w] - cs[x0]); sc = top + h + 1.0 * waste / w; sc = np.where(top + h > size, 1e9, sc); q = int(sc.argmin()); x, y = int(x0[q]), int(top[q])
            if y + h > size: return None
            sky[x:x + w] = y + h; out[i] = (x + g, y + g, w - 2 * g, h - 2 * g)
        return out
    top = float(np.sqrt(size * size / sum(c['w'] * c['h'] for c in charts))); best = (0, None)
    for key in (lambda w, h: (-h, -w), lambda w, h: (-w * h,), lambda w, h: (-max(w, h), -h), lambda w, h: (-w, -h)):
        lo, hi = best[0], top
        for _ in range(9):
            m = (lo + hi) / 2; r = fit(m, key)
            if r: lo = m; best = (m, r)
            else: hi = m
    return best


def bake_set(models, mats, size, gutter=bake.GUTTER, res=None, scales=(4, 9, 18, 36), skins=(), strength=1.0, grounds=None, atlas='main', undo=None):
    """models: list of LOD lists of kit meshes, packed into one atlas. -> (textures, [[uv per LOD] per model]); skins: functions(out, ctx) -> dict for the
    extra colour / roughness / metal sets"""
    use = [[i for i, c in enumerate(l[0].charts) if c.get('atlas', 'main') == atlas] for l in models]; charts = [l[0].charts[i] for l, u in zip(models, use) for i in u]; d, rects = pack(charts, size, gutter); R = np.array(rects, float); off = np.cumsum([0] + [len(u) for u in use]); uvs = []
    for l, u, o in zip(models, use, off):
        mp = np.full(len(l[0].charts), -1); mp[u] = np.arange(len(u)) + o; a = []
        for m in l: vc = np.zeros(len(m.V), np.int64); vc[m.F.ravel()] = np.repeat(mp[m.FC], 3); a.append(np.where((vc >= 0)[:, None], (R[vc, :2] + m.T * R[vc, 2:]) / size, 0))
        uvs.append(a)
    B = {k: np.zeros((size, size) + ((3,) if k[:3] == 'col' else ()), np.float32) for k in ['color', 'rough', 'metal', 'h', 'ao'] + ['%s%d' % (q, j + 1) for j in range(len(skins)) for q in ('color', 'rough', 'metal')]}; mask = np.zeros((size, size), bool)
    for mi, (l, u, o, uv_) in enumerate(zip(models, use, off, uvs)):
        m = l[0]; keep = np.isin(m.FC, u); s_ = m.copy(); s_.F, s_.FC, s_.FP = m.F[keep], m.FC[keep], m.FP[keep]
        if not len(s_.F): continue
        face, bary = bake.rasterise(s_, uv_[0], size); mk = face >= 0; fi = face[mk]; b = bary[mk]; Fv = s_.F[fi]; P = (m.V[Fv] * b[..., None]).sum(1).astype(np.float32); N = (m.N[Fv] * b[..., None]).sum(1); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9; T = (m.T[Fv] * b[..., None]).sum(1)
        ch = s_.FC[fi]; wh = np.array([[c['w'], c['h']] for c in m.charts]); lo, hi = m.bounds(); rs = res or max(.5, float(np.max(hi - lo)) / 200)
        ao, _, _ = bake.masks(m, P, N, res=rs, ground=grounds[mi] if grounds else None, scales=scales)
        Z = P[:, 2]
        if undo: ao = np.maximum(ao, .3)                                  # wrecks: what lies on the earth must not turn black
        if undo and undo[mi] is not None: P, N = undo[mi](P, N)
        names = np.array([c['mat'] for c in m.charts])[ch]; kd = np.array([c.get('k', 1.0) for c in m.charts])
        out = dict(color=np.zeros((len(P), 3), np.float32), rough=np.zeros(len(P), np.float32), metal=np.zeros(len(P), np.float32), height=np.zeros(len(P), np.float32)); full = Ctx(P=P, Z=Z, N=N.astype(np.float32), S=(T * wh[ch]).astype(np.float32), part=s_.FP[fi], chart=ch, ao=ao, parts=m.parts, info=m.charts, d=d, mats=names)
        for nm in np.unique(names):
            q = np.flatnonzero(names == nm); c = Ctx(P=P[q], Z=Z[q], N=full.N[q], S=full.S[q], part=full.part[q], chart=ch[q], ao=ao[q], parts=m.parts, info=m.charts, d=d, model=mi, mats=names[q]); r = mats[nm](c)
            for k in out: out[k][q] = r[k]
        out['color'] = np.clip(out['color'], .012, .95); out['rough'] = np.clip(out['rough'], .05, 1)
        for k, v in (('color', out['color']), ('rough', out['rough']), ('metal', out['metal']), ('h', out['height'] / np.maximum(kd[ch], .05) ** 0), ('ao', ao)): B[k][mk] = v
        for j, f in enumerate(skins):
            r = f(out, full)
            for q in ('color', 'rough', 'metal'): B['%s%d' % (q, j + 1)][mk] = np.clip(r[q], .012 if q == 'color' else 0, 1)
        mask |= mk
    _, (iy, ix) = ndimage.distance_transform_edt(~mask, return_indices=True); B = {k: v[iy, ix] for k, v in B.items()}; B['normal'] = bake.height_to_normal(ndimage.gaussian_filter(B.pop('h'), .5), d, strength); B['density'] = d; B['fill'] = mask.mean(); return B, uvs
