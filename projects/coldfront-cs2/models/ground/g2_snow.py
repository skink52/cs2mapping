"""g2_snow.py: the white layers of the winter ground: snow (clean, wind settled), trod (trodden and driven), slush, ice. 512 u each, painted once, no direction preferred.

Shapes come from what happened: wind lays drifts and breaks the crust; wheels pack the snow to plates, people walk over it, it thaws, freezes, more people walk; wheels squeeze slush and water fills the ruts up to one level; puddles freeze in plates, crack, and dust blows over them.
AI-generated for skink52. Rendered in software, not seen in CS2."""
import math
import numpy as np, numba as nb
import gtex as GT
from gtex import C, F, mix, sat, ss


# ---------------------------------------------------------------- tools
def even_h(h, k=.7):
    """height for the blend: same order of low and high, but spread evenly over its range (k = 1: every value equally often)"""
    q = np.percentile(h[::4, ::4], np.linspace(0, 100, 129)); lo, hi = np.interp([.2, 99.8], np.linspace(0, 100, 129), q); r = np.interp(h, q, np.linspace(0, 1, 129)).astype(F); return (lo + (hi - lo) * (r * k + (1 - k) * sat((h - lo) / (hi - lo)))).astype(F)
def flat_tone(t, col, u=11.0, keep=.35, n=1):
    for _ in range(n): col = t.even(col, u, keep)
    return col
def crumbs(t, key, h, n, size, where=None, high=.7, z=(-.2, .3), spread=.3):
    """lumps of `size` units lying on h -> (h, share covered). Broken bits with corners, never balls"""
    x, y = t.rng('chip', key).uniform(0, t.N, (2, n)).astype(int) % t.N; keep = np.ones(n, bool) if where is None else t.rng('chipw', key).random(n) < where[y, x]         # the same places as in T.chips
    D, I = t.chips(key, n, size, spread, z, 6, .35); on = (I >= 0) & keep[np.maximum(I, 0)]; z = np.where(on, np.maximum(D, 0) * high, 0).astype(F); z = t.blur(z, .22); return (h + z).astype(F), sat(z / (size * .3))
def crust(t, key, lo, hi, edge=1.0, ragged=.25, patch=.0):
    """one torn crust: 1 where the plate lies, 0 where it is gone, a steep ragged edge `edge` units wide, fading out where the snow has drifted against it"""
    n = t.noise(key, lo, hi, 2.1) + ragged * .16 * t.noise(key + 'r', 2.5, 30, 1.7); a, b = t.ang(t.blur(n, 1.5)); g = np.sqrt(a * a + b * b) + .012; d = n / g; k = ss(-.5, .7, t.noise(key + 'p', hi * .4, hi * 1.2, 1) + patch); w = edge * (1 + 14 * (1 - k)); return ss(-w, w, d), np.exp(-(d / 2.2) ** 2) * k
def done(t, col, h, rough, n=None, k=1.2, ao=(1.0, 3, 8), dark=.8, even=.7, unit=512): return dict(unit=unit, col=col.astype(F), nrm=t.normal(h, k) if n is None else n, rough=rough.astype(F), h=even_h(h, even), ao=t.ao(h, ao, dark))


@nb.njit(fastmath=True, cache=True)
def _boots(H, FR, X, Y, A, SIDE, DEP, SZ, KIND, PRO, NEW, W, N, S):
    """presses soles into H one after the other: the floor takes the mean height of the place less the depth, snow is pushed up round it. PRO: what is left of the sole's profile (0..1), NEW: how fresh the print is, FR: the same for each texel"""
    cu = (-4.5, -1.2, 2.3, 4.5); cv = (0., .25, .35, .1); cr = (1.9, 1.5, 2.3, 1.75)
    for k in range(len(X)):
        c, s, z = math.cos(A[k]), math.sin(A[k]), SZ[k]; R = int(9.5 * z * S); x0, y0 = int(X[k]), int(Y[k]); m = 0.; q = 0
        for a in range(-5, 6):
            for b in (-1.4, 0., 1.4): m += H[int(y0 - (a * s + b * c) * S) % N, int(x0 + (a * c - b * s) * S) % N]; q += 1
        m /= q
        for j in range(-R, R + 1):
            for i in range(-R, R + 1):
                dx, dy = i / S / z, -j / S / z; u, v = dx * c + dy * s, (-dx * s + dy * c) * SIDE[k]
                if abs(u) > 9 or abs(v) > 5: continue
                d = 1e9
                for e in range(3):
                    ax, ay, bx, by = cu[e], cv[e], cu[e + 1], cv[e + 1]; ex, ey = bx - ax, by - ay; f = min(max(((u - ax) * ex + (v - ay) * ey) / (ex * ex + ey * ey), 0), 1); r = cr[e] + (cr[e + 1] - cr[e]) * f; d = min(d, math.sqrt((u - ax - ex * f) ** 2 + (v - ay - ey * f) ** 2) - r)
                yy, xx = (y0 + j) % N, (x0 + i) % N; w = W[yy, xx]; d += .30 * w
                if d > 2.4: continue
                if d < .35:
                    arch = math.exp(-((u + 1.5) / .8) ** 2) * .5
                    if KIND[k] == 0: g = math.sin(u * 4.2 + abs(v) * 1.6)
                    elif KIND[k] == 1: g = math.sin(u * 3.6) if abs(v) > .55 else -.6
                    elif KIND[k] == 2: g = math.sin(u * 4.4) * math.sin(v * 4.4) * 1.3
                    else: g = 0.
                    fl = m + .22 * (H[yy, xx] - m) - DEP[k] * (1 - arch) + .15 * PRO[k] * min(max(g * 1.6, -1), 1) + .05 * w + .035 * u * SIDE[k] * DEP[k]; t = min(max((.35 - d) / .75, 0), 1); t = t * t * (3 - 2 * t); H[yy, xx] += (fl - H[yy, xx]) * t; FR[yy, xx] += (NEW[k] - FR[yy, xx]) * t
                else: H[yy, xx] += DEP[k] * .36 * math.exp(-((d - .7) / .7) ** 2) * (1 + .7 * w); FR[yy, xx] *= .75


def walk(t, key, H, FR, n, steps=(6, 16), depth=(.5, 1.2), W=None, free=None):
    """n people cross the picture, each with an own boot and stride, in any direction. Each step sinks in differently and most profiles are filled with fine snow; no steps where `free` (0..1) is high"""
    r = t.rng('walk', key); L = []
    for i in range(n):
        x, y, a, z, kd = r.uniform(0, t.U), r.uniform(0, t.U), r.uniform(0, 2 * math.pi), r.uniform(.86, 1.06), r.integers(0, 4); st, side = r.uniform(24, 34), 1; dep = r.uniform(*depth)
        for _ in range(r.integers(*steps)):
            a += r.normal(0, .13); x += math.cos(a) * st + r.normal(0, 1.5); y += math.sin(a) * st + r.normal(0, 1.5); side = -side; f = r.uniform(.2, 1); c = r.random(); L.append((x - math.sin(a) * 3.6 * side, y + math.cos(a) * 3.6 * side, a + side * r.uniform(.05, .25), side, dep * f, z, kd, 1.0 if c < .15 else r.uniform(.5, .8) if c < .33 else r.uniform(0, .5), f))
    q = np.array(L); q = q[r.permutation(len(q))]; X, Y = q[:, 0] % t.U * t.S, (t.U - q[:, 1]) % t.U * t.S
    if free is not None: k = r.random(len(q)) > free[Y.astype(int) % t.N, X.astype(int) % t.N]; q, X, Y = q[k], X[k], Y[k]
    _boots(H, FR, X, Y, q[:, 2], q[:, 3], q[:, 4], q[:, 5], q[:, 6].astype(np.int64), q[:, 7], q[:, 8], W, t.N, t.S)


@nb.njit(fastmath=True, cache=True)
def _tyres(H, FR, X, Y, A, L, RAD, HW, DEP, KIND, W, N, S):
    """rolls pieces of wheel track into H: flat bottom with tread, a ridge squeezed up on both sides. (X, Y) start, A heading, RAD radius of the bend (either sign)"""
    for k in range(len(X)):
        nx, ny = -math.sin(A[k]), math.cos(A[k]); ox, oy = nx * RAD[k], ny * RAD[k]; hw = HW[k]; ln = L[k]; R = abs(RAD[k]); sg = 1. if RAD[k] > 0 else -1.; P = ln + hw + 6; r = int(P * S)
        for j in range(-r, r + 1):
            for i in range(-r, r + 1):
                dx, dy = i / S, -j / S
                if dx * math.cos(A[k]) + dy * math.sin(A[k]) < -hw - 6: continue
                qx, qy = dx - ox, dy - oy; rho = math.sqrt(qx * qx + qy * qy); v = rho - R
                if abs(v) > hw + 5: continue
                f = math.atan2(qy, qx) - math.atan2(-oy, -ox); f = (f + math.pi) % (2 * math.pi) - math.pi; u = f * R * sg
                if u < -4 or u > ln + 4: continue
                yy, xx = (int(Y[k]) + j) % N, (int(X[k]) + i) % N; w = W[yy, xx]; en = min(max(min(u, ln - u) / 14 + .3, 0), 1); en = en * en * (3 - 2 * en); d = abs(v) - hw + .5 * w
                if d < .6:
                    if KIND[k] == 0: g = math.sin(2.1 * u + 1.3 * abs(v))
                    elif KIND[k] == 1: g = math.sin(1.5 * u) if abs(v) > hw * .35 else math.cos(v * 3.2)
                    else: g = math.sin(1.9 * u + 1.9 * v) * .8
                    t = min(max((.6 - d) / 1.3, 0), 1); t = t * t * (3 - 2 * t) * en; H[yy, xx] += (H[yy, xx] * .30 - DEP[k] + .22 * min(max(1.7 * g, -1), 1) - H[yy, xx]) * t * .9; FR[yy, xx] += (1 - FR[yy, xx]) * t
                else: H[yy, xx] += en * DEP[k] * .62 * math.exp(-((d - 1.7) / 1.25) ** 2) * (1 + .75 * w)


def drive(t, key, H, FR, n, length=(40, 150), hw=(3.6, 5.6), depth=(.6, 1.4), W=None):
    r = t.rng('drive', key); _tyres(H, FR, r.uniform(0, t.N, n), r.uniform(0, t.N, n), r.uniform(0, 2 * math.pi, n), r.uniform(*length, n), r.uniform(90, 420, n) * r.choice([-1, 1], n), r.uniform(*hw, n), r.uniform(*depth, n), r.integers(0, 3, n), W, t.N, t.S)


# ---------------------------------------------------------------- clean snow
def snow():
    """soft drifts, two faint lips of older drifts, a wind crust broken off in places with crumbs of it at the foot of the edge"""
    t = GT.T(512, 2048, 'g2snow'); fine = t.noise('f', .6, 3, .6); mid = t.noise('m', 3, 14, 1.2); h = 2.3 * t.noise('d', 48, 160, 1.9); e = np.zeros_like(h)
    for i, (lo, hi, up, w, rag, pat) in enumerate(((45, 170, .8, 2.6, .1, .1), (26, 130, .85, .9, .6, 0), (20, 110, .65, .8, .6, 0), (16, 90, .5, .7, .6, 0))): p, q = crust(t, 'c%d' % i, lo, hi, w, rag, pat); h += up * p; e = np.maximum(e, q * (i > 0))
    h += .11 * mid * (1 - .5 * e) + .032 * fine; h, cr = crumbs(t, 'k', h, 15000, 1.4, .014 + .5 * e ** 2 * ss(-.8, .8, t.noise('kw', 6, 40, 1)), .8)
    low = sat(.5 + (t.blur(h, 9) - t.blur(h, .8)) * .55); rel = t.blur(h, 2.5) - h; col = mix(C('#DEDEE4'), C('#D2D5E0'), low) * (1 - .07 * sat(rel * 1.6) + .05 * sat(-rel * 2) - .012 * fine)[..., None]
    return dict(snow=done(t, flat_tone(t, col), h, sat(.78 + .05 * fine - .08 * e + .05 * low), k=1.25, dark=.7))


# ---------------------------------------------------------------- trodden, driven snow
def grit(t, key, h, col, n, low):
    """sand and ash of the road service: single grains half a unit wide, most of them in the low places, and the grey brown water they lie in"""
    D, I, E, _ = t.pebbles(key, n, .85, .3, (.6, 1), (0, .3), .5, (1.8, 2.6), .12 + .88 * low); on = np.where(I >= 0, 1 - E ** 4, 0); v = t.rng('gv', key).uniform(.6, 1.5, n)[np.maximum(I, 0)]; return h + on * .12, mix(col, C('#6A5F52') * v[..., None], .72 * on)
def trod():
    """packed to plates by wheels, walked on, thawed, frozen, a few tyres, walked on again; about a third stays free of prints"""
    t = GT.T(512, 2048, 'g2trod'); W = t.noise('w', .8, 5, 1.0); fine = t.noise('f', .6, 2.5, .5); FR = np.zeros((t.N, t.N), F); Wb = .6 * t.noise('wb', 2.5, 14, 1.4) + .25 * W; free = ss(-.05, .6, t.noise('free', 36, 95, 1)); n = 420
    d, i = t.cells('p', n, 2.6, 5, 40); d = d + .35 * W; r = t.rng('pl'); up = r.uniform(-.6, .6, n)[i]; gone = (r.random(n) < .22)[i]; pl = ss(.1, 1.3, d); h = (.9 * t.noise('d', 14, 90, 1.1) + up * pl - .6 * gone * pl - .55 * (1 - pl) + .10 * W).astype(F)
    h, c0 = crumbs(t, 'c0', h, 7000, 1.6, .05 + .9 * np.maximum((1 - pl) * .8, .6 * gone * pl), .7); walk(t, 'old', h, FR, 200, depth=(.5, 1.1), W=Wb, free=free * .8); h = mix(t.blur(h, .9), h, ss(-.6, 1, t.noise('th', 10, 60, 1)) * .6) + .05 * W; FR *= .35
    drive(t, 'ty', h, FR, 26, (30, 90), (3.6, 6), (.3, .6), W=Wb); FR *= .6; h, c1 = crumbs(t, 'c1', h, 5000, 1.5, .5 - .3 * free, .7); walk(t, 'new', h, FR, 95, depth=(.55, 1.15), W=Wb, free=free)
    rim = sat(4 * FR * (1 - FR)); h, c2 = crumbs(t, 'c2', h, 14000, 1.1, .10 + .45 * rim, .7); cr = np.maximum(np.maximum(c0 * .5, c1 * .6) * (1 - FR), c2)
    lo = t.blur(h, .5) - t.blur(h, 14); low = ss(.35, -1.7, lo / lo.std()); dn = t.noise('dn', 5, 60, .9); dirt = sat(.34 * t.blur(low, 1.2) * ss(-1.2, 1.6, dn) * 1.6 + .16 * low * ss(-1, 1, dn) + .20 * ss(-.5, 2.2, dn + .5 * t.noise('ds', 1.5, 12, .8)))
    col = mix(C('#D3D3D8'), C('#AEABA8'), dirt); col = mix(col, C('#C3C8D2'), .35 * FR * (1 - dirt)); col = mix(col, C('#E2E2E6'), .5 * cr); h, col = grit(t, 'g', h, col, 17000, sat(dirt * 1.1) ** 1.3); col = flat_tone(t, col * (1 + .03 * fine)[..., None], 11, .35)
    return dict(trod=done(t, col, h + .02 * fine, sat(.72 + .04 * fine - .20 * FR - .12 * dirt), k=1.15))


# ---------------------------------------------------------------- slush
def slush():
    """wheels of three widths went through it from all sides, a third was churned without tracks; water stands in the low places at one level, with a hard line"""
    t = GT.T(512, 2048, 'g2slush'); W = t.noise('w', .9, 7, 1.0); fine = t.noise('f', .6, 2.5, .5); FR = np.zeros((t.N, t.N), F); X = W + 1.3 * t.noise('mx', 5, 22, 1.2); base = (.8 * t.noise('d', 10, 70, 1.3) + .3 * W).astype(F); h = base.copy()
    for k, n, hw in (('wide', 12, (9, 12)), ('car', 34, (5, 7)), ('thin', 24, (2.8, 4))): drive(t, k, h, FR, n, (90, 220), hw, (.6, 1.3), W=X)
    ch = ss(.1, .7, t.noise('ch', 30, 110, 1)); FR *= 1 - ch; h = mix(h, base + .45 * t.noise('cu', 2.5, 16, 1.0), ch); h -= .55 * t.blur(h, 18); h = mix(t.blur(h, .8), h, ss(-.6, .6, t.noise('th', 12, 60, 1)) * .8) + .24 * t.noise('m1', 2, 14, 1.0); FR *= .5
    drive(t, 'last', h, FR, 12, (70, 160), (4.5, 6.5), (.5, .9), W=.5 * X); h -= .6 * t.blur(h, 22); h, c1 = crumbs(t, 'c', h, 9000, 1.8, .6 * sat(1 - FR), .8); h, c2 = crumbs(t, 'c2', h, 32000, .95, None, .7); h = t.blur(h, .14); lev = float(np.percentile(h[::4, ::4], 33))
    a, b = t.ang(t.blur(h, .5)); d = (h - lev) / (np.sqrt(a * a + b * b) + .12); wat = ss(.25, -.25, d); rim = ss(1.6, .2, d) * (1 - wat); dep = sat((lev - h) / 1.1); wet = ss(lev + .9, lev, h); hi = ss(lev + .3, lev + 2.6, h); g = t.noise('b', 3, 18, 1.0)
    col = mix(C('#7C7B7A'), C('#999C9F'), hi); col = mix(col, C('#73716D'), wet * .6); col = mix(col, C('#AEB1B4'), .15 * c1 + .15 * c2); col = mix(col, C('#504D49'), .6 * rim); col = mix(col, mix(C('#6E6963'), C('#4F4B46'), dep), wat)
    top, col = grit(t, 'g', h, col, 10000, sat(.5 + .3 * g) * (1 - .8 * wat)); col = flat_tone(t, col * (1 + .03 * fine)[..., None], 10, .15, 2); top = mix(top + .055 * fine, np.full_like(h, lev) + .012 * W, wat); top = t.blur(top, .12)
    return dict(slush=done(t, col, top, sat(mix(mix(.62 + .04 * fine, .38, np.maximum(wet, rim)), .15, ss(-.2, -1.2, d))), k=1.0) | dict(h=even_h(top - .25 * dep, .75)))


# ---------------------------------------------------------------- old ice
def ice():
    """plates of a puddle that froze more than once, clear panes between clouded ones, cracks that end in branches, bubbles in clusters under the clear panes, dust"""
    t = GT.T(512, 2048, 'g2ice'); r = t.rng('cr'); W = t.noise('w', .9, 7, 1.0); fine = t.noise('f', .6, 2.5, .5); L, M = [], []
    for i in range(30):
        p, d, n = r.uniform(0, 512, 2), r.uniform(0, 2 * math.pi), r.uniform(60, 190); q = t.crack('c%d' % i, p, p + n * np.array((math.cos(d), math.sin(d))), .13, 4); (L if i % 3 else M).append(q)
        for j in range(3): k = q[r.integers(8, len(q) - 8)]; e = d + r.choice([-1, 1]) * r.uniform(.5, 1.3); L.append(t.crack('b%d_%d' % (i, j), k, k + r.uniform(15, 55) * np.array((math.cos(e), math.sin(e))), .13, 4))
    fa, fb = t.lines(L), t.lines(M); n = 220; d, c = t.cells('fl', n, 2.2, 9, 60); v = t.rng('pt').uniform(0, 1, n) ** 1.8; area = np.bincount(c.ravel(), minlength=n) + 1
    for _ in range(3): v = v - 1.1 * (np.bincount(c.ravel(), t.blur(v[c], 26).ravel(), n) / area - v.mean())        # clear and clouded plates take turns: no large pale spot that shows the repeat
    tone = t.blur(sat(.5 + .33 * (v - v.mean()) / v.std())[c] ** 1.5, .2)
    band = ss(2.2, 0, d) * ss(-.3, .9, t.noise('bd', 4, 26, 1)) * (.6 + .4 * ss(-1, 1, W)); cl = sat(.40 * tone * (.78 + .22 * t.noise('ct', 1, 14, .8)) + .15 * ss(0, 2, t.noise('cl', 5, 40, 1.3)) + .45 * band)
    where = ss(.4, 1.3, t.noise('bw', 7, 34, 1)) * ss(.5, .1, cl); D, I, E, _ = t.pebbles('bub', 16000, 1.15, .32, (.8, 1), (0, .1), .3, (2, 2.1), where); bub = np.where(I >= 0, .30 + .70 * E ** 3, 0) * ss(1.02, .85, E)
    side = ss(-.2, .2, t.ang(t.blur(np.minimum(fa, fb), .6))[0]); seam = ss(.34, .06, d) * ss(-.4, .5, t.noise('sm', 5, 30, 1)); white = np.maximum(np.maximum(seam * .38, ss(.32, .05, fa + .05 * W) * .6), ss(.42, .10, fb + .08 * W) * .85); halo = np.maximum(np.exp(-fa / 1.3) * .18, np.exp(-fb / 2.2) * .30) * side * sat(.7 + .4 * W)
    dn = .8 * t.noise('sd', 8, 60, 1.0) + .42 * t.noise('se', 1.6, 14, 1.0) + .4 * np.exp(-fb / 4); dust = .75 * ss(.6, 2.7, dn); h = (.30 * t.noise('d', 16, 70, 1.5) + .16 * tone + .28 * dust * (1 + .3 * fine) + .03 * W * cl - .2 * ss(.6, .1, fb) - .09 * ss(.45, .1, fa)).astype(F)
    col = mix(C('#3F4B53'), C('#58666E'), sat(.5 + .35 * t.noise('dp', 6, 36, 1.2))); col = mix(col, C('#9AA6AE'), cl); col = mix(col, C('#A9B4BB'), .6 * bub * (1 - .5 * cl)); col = mix(col, C('#B4BEC5'), halo); col = mix(col, C('#CDD8E0'), .9 * white); col = mix(col, C('#C4CFDA'), .85 * dust); col = flat_tone(t, col * (1 + .02 * fine)[..., None], 13, .09)
    return dict(ice=done(t, col, h, sat(.09 + .15 * cl + .08 * white + .04 * bub + .30 * dust + .01 * fine), k=1.0))
