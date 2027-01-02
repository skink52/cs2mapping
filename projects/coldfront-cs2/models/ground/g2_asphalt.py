"""g2_asphalt.py: country road asphalt of the sixties in deep winter, two layers, 512 u painted once.
  asphalt      closed but worn: small broken stone ground flat and pale, damp hollows, cracks poured out with tar, three mended strips, a few scabs where frost has lifted the skin off
  asphalt_old  given up: islands of net cracks, holes where whole pieces have come out down to the base, the same strips with broken edges, frost heave
Both layers have the same stones, seams and strips in the same places, so that a half blend shows one road.
Cracks grow as real ones do: each starts in the largest free piece, and when it comes near another it turns towards it and ends there at about a right angle. So none run side by side and no star or cross comes twice.
AI-generated for skink52. Rendered in software, not seen in CS2."""
import math
import numpy as np, numba as nb
from gtex import *


# ---------------------------------------------------------------- lines: cracks and seams
@nb.njit(cache=True)
def _grow(sd, U, R, far, wander, tries, step, where, straight, old, look):
    """cracks on a torus -> points (x, y, line number). R free space a new one needs, far its longest half; where [n, n] chance of a start; straight: share that keeps to the first heading; look: from how far it feels another crack"""
    np.random.seed(sd); G = 2; n = int(U * G); occ = np.zeros((n, n), np.int32); out = []; line = 0; ng = 0; wn = where.shape[0]; J = [(-1e6, -1e6)]; h = U / 2; turn = .13
    for k in range(len(old)): occ[int(old[k, 1] % U * G) % n, int(old[k, 0] % U * G) % n] = -1
    def nearest(x, y, r, me, jr):
        """nearest point of another crack within r units, away from the places where two meet already -> dx, dy, distance"""
        q = int(r * G); bx = by = 0.0; b = 1e9; ix, iy = int(math.floor(x * G)), int(math.floor(y * G))
        for j in range(-q, q + 1):
            for i in range(-q, q + 1):
                d = i * i + j * j
                if d > q * q or d >= b: continue
                o = occ[(iy + j) % n, (ix + i) % n]
                if o == 0 or o == me: continue
                X, Y = (ix + i + .5) / G, (iy + j + .5) / G; free = True
                if jr > 0:
                    for p in J:
                        if ((X - p[0] + h) % U - h) ** 2 + ((Y - p[1] + h) % U - h) ** 2 < jr * jr: free = False; break
                if free: b = d; bx, by = X - x, Y - y
        return bx, by, math.sqrt(b) / G
    for _ in range(tries):
        x0, y0 = np.random.random() * U, np.random.random() * U
        if np.random.random() > where[int(y0 / U * wn) % wn, int(x0 / U * wn) % wn] or nearest(x0, y0, R, -9, 0)[2] < R: continue
        ng += 1; base = (ng * .618034 + .13) % 1 * math.pi + np.random.normal() * .12; L = far * (.6 + .4 * np.random.random())
        for side in (0, 1):
            line += 1; x, y, a0 = x0, y0, base + side * math.pi; pts = [(x, y)]; s = 0.0; w = 0.0
            while s < L:
                w = w * .93 + np.random.normal() * wander; a0 += np.random.normal() * wander * .22 * (1 - straight)
                if look > 0:
                    dx, dy, d = nearest(x, y, look, ng, 22.0)
                    if d <= look: e = (math.atan2(dy, dx) - a0 + math.pi) % (2 * math.pi) - math.pi; a0 += min(max(e, -turn), turn); w *= .8
                a = a0 + w + np.random.normal() * wander * 1.3; x += math.cos(a) * step; y += math.sin(a) * step; s += step; pts.append((x, y)); dx, dy, d = nearest(x, y, 1.3 * step, ng, 0)
                if d <= 1.3 * step: pts.append((x + dx, y + dy)); J.append((x + dx, y + dy)); break
                if where[int(y / U * wn) % wn, int(x / U * wn) % wn] < .02: break
            for k in range(len(pts)):
                out.append((pts[k][0], pts[k][1], float(line)))
                if k:
                    for f in range(4): px, py = pts[k - 1][0] + (pts[k][0] - pts[k - 1][0]) * f / 4, pts[k - 1][1] + (pts[k][1] - pts[k - 1][1]) * f / 4; occ[int(py * G) % n, int(px * G) % n] = ng
    return np.array(out)


def grow(t, key, R, far=2e3, wander=.10, step=1.0, where=None, tries=20000, straight=.5, old=(), look=0.0, shortest=6.0):
    """-> list of smooth lines (m, 2) in units, ends kept; they run over the picture's border and go on at the other side. Halves shorter than `shortest` are dropped"""
    o = np.concatenate([p + (q - p) * f for a in old for p, q in ((a[:-1], a[1:]),) for f in (0, .34, .67)]) if len(old) else np.zeros((0, 2))
    P = _grow(seed(t.name, key) % 2 ** 31, t.U, R, far, wander, tries, step, np.ones((4, 4)) if where is None else np.asarray(where, float), straight, o, look); L = [P[P[:, 2] == k][:, :2] for k in np.unique(P[:, 2])]; out = []
    for q in L:
        if len(q) * step < shortest: continue
        k = ndi.gaussian_filter1d(q, 1.6, axis=0, mode='nearest'); w = np.minimum(np.arange(len(q)), np.arange(len(q))[::-1])[:, None] / 3.; out.append(q + (k - q) * np.minimum(w, 1))
    return out


def dist(t, L, far=12.0):
    """distance to lines that may run far out of the picture"""
    o = []
    for q in L:
        for i in range(0, len(q) - 1, 60): p = q[i:i + 61]; o.append(p - np.floor(p[0] / t.U) * t.U)
    return t.lines(o, far) if o else np.full((t.N, t.N), far, F)


def net(t, key, size, wob=.55):
    """net cracks: pieces of about `size` units -> (distance to the nearest crack, piece number, count)"""
    from scipy.spatial import cKDTree
    r = t.rng('net', key); n = int(round(t.U / size)); i, j = np.meshgrid(np.arange(n), np.arange(n)); P = (np.stack([(i + .5 * (j % 2)).ravel(), j.ravel()], 1) + r.normal(0, .30, (n * n, 2))) * t.U / n % t.U; x, y = t.x + wob * t.noise(key + 'x', 3.5, 18, 1.6), t.y + wob * t.noise(key + 'y', 3.5, 18, 1.6)
    Q = np.stack([x % t.U, y % t.U], -1).reshape(-1, 2); d, k = cKDTree(P, boxsize=t.U).query(np.minimum(Q, t.U * (1 - 1e-7)), k=2, workers=2); a, b = P[k[:, 0]], P[k[:, 1]]; h = t.U / 2; e = np.hypot(*((a - b + h) % t.U - h).T)
    return ((d[:, 1] ** 2 - d[:, 0] ** 2) / (2 * np.maximum(e, 1))).reshape(t.N, t.N).astype(F), k[:, 0].reshape(t.N, t.N), n * n


# ---------------------------------------------------------------- mended strips
STRIPS = (  # middle x, y, length, width, degrees, strength of the tar border. Only the last one was dug in two goes. Apart on the torus, none square to the axes
    (96, 404, 138, 27, 13, .95), (338, 268, 72, 44, 104, .45), (206, 92, 94, 21, -17, .70), (226, 78, 40, 20, -19, .70))
NO = (0, 1, 2, 2)
THROUGH = (((74, 372), (84, 430)), ((128, 386), (118, 436)), ((306, 250), (372, 282)), ((196, 66), (186, 122)))     # cracks of the old layer that have come up through the strips


def strips(t):
    """-> signed distance to the nearest border (inside is positive), number of the strip, strength of its border, outlines as lines"""
    D = np.full((t.N, t.N), -1e3, F); I = np.zeros((t.N, t.N), np.int32); K = np.zeros((t.N, t.N), F); O = []; wx, wy = (.45 * t.noise(k, 3, 50, 1.3) for k in ('rw', 'rv'))
    for no, (cx, cy, a, b, an, s) in zip(NO, STRIPS):
        an = math.radians(an); c, n = math.cos(an), math.sin(an); dx, dy = (t.x - cx + t.U / 2) % t.U - t.U / 2 + wx, (t.y - cy + t.U / 2) % t.U - t.U / 2 + wy; qx, qy = np.abs(dx * c + dy * n) - a / 2 + 1.5, np.abs(dy * c - dx * n) - b / 2 + 1.5
        d = 1.5 - (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0)); m = d > D; D[m] = d[m]; I[m] = no; K[m] = s
        e = np.array([(-a, -b), (a, -b), (a, b), (-a, b), (-a, -b)]) / 2; e = np.concatenate([p + (q - p) * np.linspace(0, 1, int(np.hypot(*(q - p))) + 1)[:-1, None] for p, q in zip(e, e[1:])]); O.append(np.stack([cx + e[:, 0] * c - e[:, 1] * n, cy + e[:, 0] * n + e[:, 1] * c], 1))
    return D, I, K, O


# ---------------------------------------------------------------- stone
PAL = ('#504f4c', '#575653', '#5e5d59', '#65635f', '#6d6a65', '#5a554e', '#54565a')


def aggregate(t, key, sizes, high=.55, broken=False):
    """stone in a binder: sizes = (size, cover) -> (height over the binder, colour, 1 = stone). broken: crushed stone with edges, ground down to one level; else river gravel"""
    H = np.zeros((t.N, t.N), F); col = np.zeros((t.N, t.N, 3), F); on = np.zeros((t.N, t.N), bool); pal = np.stack([C(k) for k in PAL])
    for i, (sz, cov) in enumerate(sizes):
        n = int(cov * t.U ** 2 / sz ** 2); r = t.rng(key, 'c', i)
        if broken: D, I = t.chips('%s%d' % (key, i), n, sz, spread=.20, z=(-.45, .10), tilt=.12); top = high * sz * .55; D = np.where(I >= 0, top * (1 - np.exp(-np.maximum(D, 0) / top)), -1).astype(F)
        else: D, I, _, _ = t.pebbles('%s%d' % (key, i), n, sz, spread=.22, aspect=(.62, 1), z=(-.5, .12), high=high, sq=(1.8, 3.4))
        pick = pal[r.choice(len(pal), n, p=(.16, .24, .25, .16, .05, .09, .05))] * np.exp(r.normal(0, .055, (n, 1))).astype(F); m = (I >= 0) & (D > H); H[m] = D[m]; col[m] = pick[I[m]]; on |= m
    return H, col.astype(F), on


def holes(t, ic, nn, zone, n=7):
    """pieces of the net that have come out, in groups of 10 to 30 u -> distance to the lip in units, inside positive"""
    r = t.rng('holes'); B = []; w = t.noise('hw', 6, 40, 1.2)
    for k in range(4000):
        x, y = r.uniform(0, t.U, 2)
        if zone[int((1 - y / t.U) * t.N) % t.N, int(x / t.U * t.N) % t.N] > .25 and all(np.hypot((x - p[0] + 256) % 512 - 256, (y - p[1] + 256) % 512 - 256) > 105 for p in B): B.append((x, y, (17, 9, 13, 8, 15, 10, 12)[len(B)]))
        if len(B) == n: break
    f = np.full((t.N, t.N), -99, F)
    for x, y, a in B: f = np.maximum(f, a - np.hypot((t.x - x + 256) % 512 - 256, (t.y - y + 256) % 512 - 256) + 1.5 * w)
    c = np.maximum(np.bincount(ic.ravel(), minlength=nn), 1); m = (np.bincount(ic.ravel(), f.ravel(), nn) / c > 0)[ic]; p = 80; d = lambda a: cv2.distanceTransform(np.pad(a, p, mode='wrap').astype(np.uint8), cv2.DIST_L2, 5)[p:-p, p:-p] / t.S; return (d(m) - d(~m)).astype(F)


# ---------------------------------------------------------------- the two layers
def finish(t, c, h, ro, tar, large, dark, k=1.15):
    """large: slow changes of light in natural logarithm, put on after the chance clusters are taken out; tar lies still: its normal is the calm one of the ground below"""
    c = t.level(t.even(c.astype(F), 9, .55), .3, .4) * np.exp(large)[..., None].astype(F); ao = t.ao(h, (.5, 1.5, 4), .75) * (1 - .5 * dark) * (1 - .42 * tar); q = .85 * np.maximum(tar, t.blur(tar, .3))[..., None]; n = t.normal(h, k) * (1 - q) + t.normal(t.blur(h, 1.6), .8) * q
    return dict(unit=t.U, col=c, nrm=(n / np.linalg.norm(n, axis=-1, keepdims=True)).astype(F), rough=sat(ro).astype(F), h=h.astype(F), ao=sat(ao).astype(F))


def pour(t, c, h, ro, tar, g, m1, m2, old=0.0):
    """a band of tar, almost flush: black, one calm sheen, a thin dull skin with grit in places"""
    dull = sat(.10 + .12 * m2 + .08 * m1 + old); k = tar[..., None]; tc = mix(C('#121110') * np.exp(.06 * g)[..., None], C('#2c2b29') * np.ones_like(c), dull * .6); s = t.blur(h, 1.2); return c * (1 - k) + tc * k, h * (1 - tar) + tar * (s + .07 + .012 * m1), ro * (1 - tar) + tar * (.33 + .09 * dull)


def asphalt():
    t = T(512, 2048, 'asphalt_15'); g, g2 = t.grain('g', .10), t.grain('g2', .3); m1, m2, m3, big = t.noise('m1', 1, 6, 1), t.noise('m2', 4, 28, 1.1), t.noise('m3', 14, 70, 1.2), t.noise('big', 60, 200, .8); soft = lambda a: np.tanh(.9 * a); out = {}
    H, SC, _ = aggregate(t, 'agg', ((1.45, .16), (1.05, .6), (.75, 1.1)), high=.45, broken=True); bind = C('#3b3937') * np.exp(.09 * g + .07 * g2 + .05 * m1)[..., None]; fill = C('#696762') * np.exp(.08 * g + .06 * m1)[..., None]                                       # fill: salt and stone meal, dried pale
    HB, SB, _ = aggregate(t, 'base', ((2.9, .7), (1.7, 1.0)), high=.75, broken=True); cb = mix(C('#3d3932') * np.exp(.12 * g + .1 * m1)[..., None], SB * np.array([1.06, 1.0, .92], F), ss(.05, .3, HB))                                                                # the coarse layer below
    heave = .30 * big + .20 * m3 + .09 * m2; low = ss(.1, 1.5, -.75 * big - .45 * m3 + .25 * m2); film = ss(.5, 1.5, t.noise('film', 22, 130, 1) + .35 * m2 + .16 * m1); ring = np.exp(-((low - .30) / .10) ** 2) * sat(.5 + .35 * m2 + .25 * m1)          # hollows; salt film; the rim a dried puddle leaves
    large = .055 * soft(big) + .055 * soft(t.noise('pale', 60, 170, .6)) - .075 * low + .070 * film + .035 * ring; RD, RI, RK, edges = strips(t); mend = ss(-.15, .15, RD); rt = np.array([.6, -.9, .1], F)[RI]
    # ---- seams: one net for both layers, most of it poured out with tar; short dry cracks between
    L = grow(t, 'main', 54, wander=.13, step=1.5, straight=.85, old=edges, look=20, shortest=14, tries=4000); fine = grow(t, 'fine', 29, far=26, wander=.12, step=1.2, old=L + edges, look=9); go = t.rng('pour').random(len(L)) < .85; dt = dist(t, [q for q, k in zip(L, go) if k]); dd = dist(t, [q for q, k in zip(L, go) if not k] + fine); ends = dist(t, [q[-1] + np.array([(0, 0), (.1, 0)]) for q in fine], 14)
    # ---- asphalt
    wear = sat(.62 + .12 * m3 + .10 * m2 - .15 * low + .14 * m1); top = ss(.0, .09, H - (.10 - .11 * wear)); h = heave + H + .015 * m1 + .010 * g; c = mix(bind, SC * (1 + .04 * g)[..., None], top); ro = .80 - .05 * top + .02 * m1 - .05 * low + .05 * film
    meal = ss(-.9, 1.6, .5 * m2 + .55 * m1 + .5 * g2 + .25 * m3) * (1 - top) * (1 - .5 * low) + .30 * film; c = mix(c, fill, sat(meal) * .42)
    nl = t.noise('lost', 9, 46, 1.5) + 1.1 * np.exp(-dd / 3.5) + .10 * m2; lost = ss(2.62, 2.72, nl + .10 * m1) * (1 - mend); rimmed = ss(2.0, 2.6, nl) * (1 - lost) * (1 - mend); h = mix(h + .10 * rimmed, heave - .75 + .8 * HB, lost); c = mix(c, cb, lost); ro = mix(ro, .9, lost)            # scabs: frost has lifted the skin off, first along dry cracks
    Hn, Sn, _ = aggregate(t, 'new', ((.95, .6), (.7, 1.1)), high=.42, broken=True); tn = ss(.02, .12, Hn - .05) * sat(.90 + .05 * m2); cn = mix(mix(bind * .92, Sn * .97, tn), fill, sat(.10 + .05 * m2 + .03 * m3) * (1 - tn)); hn = heave * .9 + .03 + .09 * rt + Hn + .03 * m2; c = mix(c, cn * np.exp(.045 * rt)[..., None], mend); h = mix(h, hn, mend); ro = mix(ro, .78 + .02 * m1, mend)                # strips: closer, younger asphalt, a little too high or sunk
    w = (.24 + .08 * m2 + .05 * m1) * (1 - .75 * np.exp(-ends / 5)); ck = (1 - ss(np.maximum(w - .2, .0), np.maximum(w + .2, .22), dd)) * (1 - mend) * (1 - lost); chip = np.exp(-np.maximum(dd - .3, 0) / 1.0) * (1 - mend) * (1 - lost) * sat(.4 + .4 * m1); h -= .55 * ck + .14 * chip; c = mix(c, C('#1f1d1a') * np.ones_like(c), ck * .85); c = mix(c, fill, chip * (1 - ck) * .25); ro = mix(ro, .93, ck)
    band = .64 + .13 * m2 + .06 * m1 + .5 * ss(1.4, 2.4, m2); tar = (1 - ss(-.18, .18, dt - band)) * (1 - ss(-.9, -.5, RD)); rim = (1 - ss(-.18, .18, np.abs(RD + .1) - (.56 + .10 * m2 + .06 * m1))) * ss(-.2, .2, t.noise('rim', 5, 40, 1) + 3.4 * RK - 1.7); smear = np.exp(-np.maximum(np.minimum(dt, np.abs(RD) + 6 * (1 - RK)) - .7, 0) / 1.3) * sat(.55 + .4 * m2)
    c *= (1 - .17 * smear)[..., None]; tar = np.maximum(tar, rim); c, h, ro = pour(t, c, h, ro, tar, g, m1, m2); out['asphalt'] = finish(t, c, h, ro, tar, large, ck * (1 - tar))
    # ---- asphalt_old: islands of net cracks on two fifths of it, plain worn asphalt between
    zone = t.noise('zone', 50, 170, .7) + .13 * m2; zone -= np.quantile(zone[::4, ::4], .60); za = ss(0, .16, zone); dn, ic, nn = net(t, 'net', 9.5); wh = cv2.resize(ss(-.15, .1, zone), (256, 256), interpolation=cv2.INTER_AREA)[::-1]; more = grow(t, 'more', 29, far=70, wander=.12, step=1.2, old=L + fine + edges, look=12); dm = dist(t, more); through = [t.crack('th%d' % i, *q, rough=.07) for i, q in enumerate(THROUGH)]; dh = dist(t, through); keep = 1 - .85 * mend
    HD = holes(t, ic, nn, zone) + .18 * m1; rav = ss(-.12, .12, HD) * (1 - mend); fall = ss(0, .9, HD); tl = t.rng('tl').normal(0, 1, nn)[ic].astype(F); tilt = t.blur(tl, .8) * za * ss(.1, 1.2, dn) * keep
    wear = sat(.74 + .10 * m3 + .08 * m2 + .14 * m1); top = ss(.0, .11, H - (.11 - .12 * wear)); h = heave * 1.25 + H * 1.15 + .12 * tilt + .015 * m1 + .010 * g; c = mix(bind * 1.10, SC * 1.05 * (1 + .04 * g)[..., None], top); ro = .84 - .04 * top; c = mix(c, fill, sat(ss(-1.1, 1.5, .5 * m2 + .55 * m1 + .5 * g2 + .25 * m3) * (1 - top) * .6 + .14 * film)); c *= np.exp(.045 * tilt)[..., None]
    bite = RD + .7 * m2 + .35 * m1; pt = ss(-.15, .15, bite); c = mix(c, mix(bind * .98, Sn * 1.06, tn) * np.exp(.11 + .04 * rt + .5 * large)[..., None] * np.array([1.0, 1.005, .975], F), pt); h = mix(h, hn + .10, pt); ro = mix(ro, .80, pt); lip = np.exp(-(bite / .45) ** 2) * ss(-.9, .5, m2 + .5 * m1) * (1 - .4 * pt); c *= (1 - .55 * lip)[..., None]; h -= .35 * lip
    k1 = (1 - ss(.10, .46, dn + .05 * m1 - .05 * m2)) * ss(.05, .5, za) * keep; w2 = .40 + .12 * m2 + .08 * m1; k2 = 1 - ss(w2 - .28, w2 + .24, np.minimum(dd, dm)); k3 = 1 - ss(w2 - .2, w2 + .34, dt); k2 = np.maximum(np.maximum(k2 * (1 - .9 * mend), k3), 1 - ss(w2 - .3, w2 + .2, dh))                                                  # k1 inner cracks, fine and pale; k2 the outer ones and the seams, dark; the seams run on through the strips' edges
    ck = np.maximum(k1 * .7, k2) * (1 - rav); sink = (np.exp(-dn / 1.1) * za * .7 * keep + np.exp(-np.minimum(np.minimum(dt, dd), dm) / 1.8) * .8) * (1 - rav); h -= .55 * ck + .14 * sink; c = mix(c, fill * .95, sink * (1 - ck) * .25); c = mix(c, C('#2f2c27') * np.ones_like(c), k1 * .85 * (1 - rav)); c = mix(c, C('#211e1b') * np.ones_like(c), k2 * .92 * (1 - rav)); ro = mix(ro, .94, ck)
    mud = sat(k2 * ss(.3, 1.3, m2 + .4 * m1)) * (1 - rav); c = mix(c, C('#4c453b') * np.exp(.1 * g)[..., None], mud * .6); h += .3 * mud
    Hg, Sg, gr = aggregate(t, 'grit', ((1.5, .10), (1.0, .2)), high=.8, broken=True); gr = (Hg > .12) * ss(-7, -.5, HD + 2.2 * m2) * (1 - .5 * rav); hb = heave * 1.25 - 1.0 * (.35 + .65 * fall) + HB * 1.1 * fall + .07 * m2; h = mix(h, hb, rav); c = mix(c, mix(cb * .80, cb * 1.02, fall), rav); ro = mix(ro, .92, rav); c = mix(c, Sg * 1.12, gr * .9); h += Hg * .8 * gr          # holes: a broken lip, the base's stones, grit inside and about
    tar = (1 - ss(-.18, .18, dt - (.66 + .13 * m2 + .06 * m1))) ; tar = np.maximum(tar, (1 - ss(-.18, .18, np.abs(bite + .2) - .5)) * ss(.2, .6, RK)) * ss(.15, .55, t.noise('left', 6, 50, 1)) * (1 - rav); c, h, ro = pour(t, c, h, ro, tar, g, m1, m2, .35); out['asphalt_old'] = finish(t, c, h, ro, tar, large * .85 - .02 * za, np.maximum(k2, .5 * k1) * (1 - tar) * (1 - rav)); return out
