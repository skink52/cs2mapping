"""g2_cobble.py: small cobbles of the market and the alleys (cobble, cobble_worn: the same stones) and the farm yard's field stones (yard). 512 u, painted once, nothing stamped.

Kleinpflaster: cubes of 4 to 5 u (10 to 11 cm) in scales (Schuppenpflaster), 85 u wide, every row half a scale aside; the courses start on the backs of the two scales in front. The joints along the courses are a little wider than those across, as laid: they make the bow read from afar.
No two scales are alike: the whole drawing is pulled about by 1 to 3 u, and each scale has its own number, spacing and bow of courses. A foot begins with one wedge stone; what is narrower belongs to the scales beside it.
Yard: field stones of 6 to 14 u as they came, circles pushed apart and the cells between them, small stones driven into the gaps; soft places where the mud has come up over them, hollows with flat ice, trodden straw.
AI-generated for skink52. Rendered in software, not seen in CS2."""
import math
import numpy as np
import gtex as GT
from gtex import C, F, T, desat, mix, sat, ss
# colour, share, grain, roughness of the clean head
SMALL = [('#5b5955', .34, .7, .62), ('#524f4c', .24, .45, .58), ('#66625a', .20, .9, .66), ('#5f564b', .12, .7, .68), ('#6e6b66', .06, 1.1, .68), ('#5b5148', .04, .6, .70)]
FIELD = [('#5a5650', .30, .7, .66), ('#4f4c49', .22, .35, .62), ('#5e5951', .20, 1.2, .70), ('#655a4d', .14, .8, .72), ('#60554b', .06, .5, .74), ('#66625a', .08, 1.5, .72)]


def inset(p, g):
    """moves the sides of a convex stone in, one number a side"""
    e = np.roll(p, -1, 0) - p; e = e / (np.linalg.norm(e, axis=1, keepdims=True) + 1e-9); m = np.stack([-e[:, 1], e[:, 0]], 1); c = (m * p).sum(1) + g; out = []
    for i in range(len(p)):
        a, b = m[i - 1], m[i]; det = a[0] * b[1] - a[1] * b[0]
        out.append(p[i] + (a + b) * g[i] * .5 if abs(det) < .15 else ((c[i - 1] * b[1] - c[i] * a[1]) / det, (a[0] * c[i] - b[0] * c[i - 1]) / det))
    return np.array(out)


def pull(t, key, lo, hi, amp):
    """a soft pull over the whole picture: (n, 2) points -> the same points moved by about `amp` units"""
    from scipy import ndimage as ndi
    st = max(int(lo * t.S / 12), 1); D = [amp * t.noise(key + a, lo, hi, 1.3)[::st, ::st] for a in 'xy']; k = t.S / st
    def w(p): p = np.asarray(p, float); at = [(t.U - p[:, 1]) * k - .5 / st, p[:, 0] * k - .5 / st]; return p + np.stack([ndi.map_coordinates(d, at, order=1, mode='grid-wrap') for d in D], 1)
    return w


def course(r, A, B, n, jit, g_row, g_cross, fix=()):
    """stones between two curves: A(q), B(q) with q 0..1 -> points; n stones, counter-clockwise, joints taken off. fix: places q where a cross joint has to be"""
    w = np.exp(r.normal(0, .11, n)); q = np.r_[0, np.cumsum(w) / w.sum()]; sk = np.r_[0, r.normal(0, .06, n - 1), 0] / n; dy = r.normal(0, jit * .4, n)
    for f in fix:
        i = 1 + np.argmin(np.abs(q[1:-1] - f)); a, b = (0, i) if f < .5 else (i, n); m = np.arange(n + 1); lo = (m <= i); d = f - q[i]; sk[i] = 0
        q = q + d * np.where(lo, np.clip(m / max(i, 1), 0, 1), np.clip((n - m) / max(n - i, 1), 0, 1)) ** 3
    a0, a1, b0, b1 = A(q - sk), A(q - sk), B(q + sk), B(q + sk); out = []
    for i in range(n):
        p = np.array([a0[i], a1[i + 1], b1[i + 1], b0[i]]) + r.normal(0, jit * .4, (4, 2)); u = p[2] + p[3] - p[0] - p[1]; p = p + u / (np.linalg.norm(u) + 1e-9) * dy[i]
        out.append(inset(p, np.array([g_row, g_cross, g_row, g_cross]) * r.uniform(.78, 1.3, 4)))
    return out


def scales(t, across=6, depth=4.75, foot=1.15):
    """scales: the outline of a scale is a half circle, its foot lies between the two scales in front of it. A course is a flat bow that starts and ends on their backs; the last one is the outline itself.
    The foot is a cusp: below a width of 2 x `foot` the last courses of the two scales in front reach to the middle and close it"""
    r = t.rng('scales'); out = []; R = t.U / across / 2; rows = round(t.U / R); go = pull(t, 'pull', 50, 190, 1.9); f0 = math.acos(1 - foot / R); f = np.linspace(f0, math.pi / 2, 400); e = R * (1 - np.cos(f)); ye = -R + R * np.sin(f)
    for m in range(rows):
        for k in range(across):
            c = np.array([(k + .5 * (m % 2)) * 2 * R, m * R]); b0 = r.uniform(.34, .50); kk = b0 + (1 - b0) * (f / (math.pi / 2)) ** r.uniform(1.3, 1.75); top = ye + e * kk; n = round((top[-1] - top[0]) / (depth * r.uniform(.96, 1.04))); w = np.exp(np.interp(np.arange(n), np.linspace(0, n - 1, 5), r.normal(0, .07, 5))); h = top[0] + np.r_[0, np.cumsum(w) / w.sum()] * (top[-1] - top[0])
            h[1:-1] += r.normal(0, .16, n - 1); ph = np.interp(h, top, f); bow = np.r_[0, np.convolve(r.normal(0, .5, n + 1), (.25, .5, .25), 'valid'), 0]; skew = np.r_[0, np.convolve(r.normal(0, .4, n + 1), (.25, .5, .25), 'valid'), 0]            # the string was not always tight
            def arc(j, last=False):
                x, y, kj = np.interp(ph[j], f, e), np.interp(ph[j], f, ye), np.interp(ph[j], f, kk); s = x * kj; rad = (x * x + s * s) / 2 / s; th = math.asin(min(x / rad, 1))
                def g(q):
                    a = th * (2 * np.asarray(q) - 1); px, py = rad * np.sin(a), y + s - rad + rad * np.cos(a) + (bow[j] * np.cos(math.pi * (q - .5)) + skew[j] * np.sin(2 * math.pi * q)) * min(x / 20, 1)
                    if last: px = np.where(np.abs(a) > math.pi / 2 - f0 - 1e-3, np.sign(a) * R, px)
                    return go(np.stack([px, py], 1) + c)
                return g
            for j in range(n):
                A, B = arc(j), arc(j + 1, j == n - 1); q = np.linspace(0, 1, 12); L = sum(np.linalg.norm(np.diff(Z(q), axis=0), axis=1).sum() for Z in (A, B)) / 2
                out += course(r, A, B, max(1, round(L / 4.7 + r.normal(0, .25))), .16, .27, .20, (f0 / math.pi, 1 - f0 / math.pi) if j == n - 1 else ())
    return out


def field(t):
    """round stones of 6 to 14 u laid tight: circles pushed apart, then the cells between them (power diagram), pulled to ovals"""
    from scipy.spatial import ConvexHull, cKDTree
    r = t.rng('field'); U = t.U; W = []; A = 0
    while A < .93 * U * U: w = float(np.clip(4.55 * math.exp(r.normal(0, .27)), 2.9, 7.2)); W.append(w); A += math.pi * w * w
    W = np.array(W); P = r.uniform(0, U, (len(W), 2))
    for i in range(160):
        pr = cKDTree(P, boxsize=U).query_pairs(14.6, output_type='ndarray'); d = P[pr[:, 1]] - P[pr[:, 0]]; d -= U * np.round(d / U); L = np.linalg.norm(d, axis=1) + 1e-6; o = np.maximum(W[pr].sum(1) - L, 0) * .3; s = d / L[:, None] * o[:, None]; M = np.zeros_like(P); np.add.at(M, pr[:, 0], -s); np.add.at(M, pr[:, 1], s); P = (P + M) % U
    n = len(P); sh = [(a * U, b * U) for a in (0, -1, 1) for b in (0, -1, 1)]; Q = np.concatenate([P + s for s in sh]); w = np.tile(W, 9); keep = np.all((Q > -45) & (Q < U + 45), 1); keep[:n] = True; id_ = np.nonzero(keep)[0]; Q, w = Q[keep], w[keep]
    c = Q.mean(0); X = Q - c; H = ConvexHull(np.c_[X, (X ** 2).sum(1) - w ** 2]); lo = H.equations[:, 2] < -1e-9; eq = H.equations[lo]; V = -eq[:, :2] / eq[:, 2:3] / 2 + c; cell = [[] for _ in range(n)]
    for k, sx in enumerate(H.simplices[lo]):
        for a in sx:
            if a < n: cell[a].append(k)
    out = []
    for i in range(n):
        q = V[cell[i]]; q = q[np.argsort(np.arctan2(*(q - q.mean(0)).T[::-1]))] if len(q) > 2 else q; q = q[np.linalg.norm(q - np.roll(q, 1, 0), axis=1) > .25] if len(q) > 2 else q
        if len(q) > 2: out.append(q)
    go = pull(t, 'pull', 16, 60, 1.25); return [go(q) for q in out]


def lay(t, polys, kinds, corner, wob, warp=(.7, 5)):
    """stones as rasters and one row of dice for each stone"""
    n = len(polys); r = t.rng('lay'); s = t.stones(polys, corner * r.uniform(.75, 1.5, n), wob * r.uniform(.5, 1.6, n), np.stack([t.noise('wx', *warp, 1.3), t.noise('wy', *warp, 1.3)], -1)); I = s['id']; I[I < 0] = 0; p = np.array([k[1] for k in kinds]); kind = r.choice(len(kinds), n, p=p / p.sum())
    big = np.zeros(n, F); np.maximum.at(big, I.ravel(), s['d'].ravel()); return dict(s, r=r, n=n, on=lambda a: np.asarray(a, F)[I], kind=kind, kinds=kinds, big=np.maximum(big, .8), mid=np.array([q.mean(0) for q in polys]))


def tone(t, s, spread=.10, grain=1.0):
    """colour of the bare stones: kinds, small steps from stone to stone, mineral grain that a texel can hold"""
    r, on, n = s['r'], s['on'], s['n']; pal = desat(np.stack([C(k[0]) for k in s['kinds']]), .85)[s['kind']] * np.exp(np.clip(r.normal(0, spread, n), -2 * spread, 2 * spread))[:, None] * (1 + r.normal(0, .016, (n, 1)) * np.array([[1, .1, -1.1]])); con = on(np.array([k[2] for k in s['kinds']])[s['kind']])
    g = t.grain('g', .28); f = t.noise('gf', 1, 4, .9); m = 1 + grain * con * (.050 * np.clip(g, -2.2, 2.2) + .035 * f); return pal.astype(F)[s['id']] * np.clip(m, .5, 1.6)[..., None]


def bed(t, st, fz, w=.13):
    """share of the bed at each texel. The step between stone and bed is never sharper than a texel and a half, or the edges turn to saw teeth"""
    a, b = t.ang(fz - st); w = w + np.clip(.20 * np.hypot(a, b), 0, .5); return ss(-w, w, fz - st)


def side(s, head): return np.where(s['d'] > -2, head + 2.2 * np.minimum(s['d'], 0), head - 4.4)


def pack(t, col, h, ro, k=1.15, ao=.95): h = t.blur(h, .16); return dict(unit=t.U, col=np.maximum(col, .004), nrm=t.normal(h, k), rough=np.clip(ro, .12, .98), h=h, ao=t.ao(h, (.4, 1.0, 2.6), ao))


def spread_out(r, P, U, n):
    """n of the points P, evenly spread: no group that the eye finds again"""
    got = []; k = r.permutation(len(P)); lim = .72 * U / math.sqrt(n)
    for i in k:
        d = P[got] - P[i] if got else np.full((1, 2), 1e3); d = d - U * np.round(d / U) if got else d
        if np.min((d ** 2).sum(1)) > lim * lim: got.append(i)
        if len(got) == n: break
    return np.array(got)


def cobble():
    """A: swept stones, frozen grit in the joints, damp places. B: the same stones, joints full of salt, grit and ice, heads polished by boots and tyres, a few stones out"""
    t = T(512, 2048, 'cobbleb'); polys = scales(t); s = lay(t, polys, SMALL, .27, .09, (2, 8)); r, on, n, d = s['r'], s['on'], s['n'], s['d']; ro0 = on(np.array([k[3] for k in SMALL])[s['kind']])
    f1, f2, gr, mid, sink = t.noise('f1', 1.6, 5, 1.1), t.noise('f2', 1, 2.6, .9), .6 * t.noise('gr', .8, 2.4, .8) + .5 * t.grain('gg', .22), t.noise('mid', 2.5, 16, 1.1), t.noise('sink', 14, 60, 1.2)
    bev = on(r.uniform(.60, .95, n)); q = sat(d / bev); edge = 1 - np.sqrt(np.maximum(1 - (1 - q) ** 2, 0)); R2 = (s['lx'] ** 2 + s['ly'] ** 2) / 5.0; chip = on(r.random(n) < .12) * ss(.7, 1.5, f1) * (1 - ss(.35, 1.1, d))
    H0 = np.clip(r.normal(0, .15, n), -.34, .30); tx, ty = r.normal(0, .070, (2, n)); lev = on(H0) + .10 * sink; head = lev + s['lx'] * on(tx) + s['ly'] * on(ty) + on(r.uniform(.16, .38, n)) * (.45 - R2) + .030 * f1 + .010 * f2 - .30 * chip; st = side(s, head - .95 * edge)
    base = t.even(tone(t, s, .11), 5, .5); rim = 1 - ss(.1, .85, d); crown = ss(-.15, .42, st - .6 * lev); base = base * (1 + .22 * chip)[..., None]; wet = ss(-.6, 1.3, t.noise('wet', 18, 60, 1.0) + .25 * mid)
    # A
    fz = -.70 + .09 * mid + .05 * gr + .10 * sink; j = bed(t, st, fz); h = np.maximum(st, fz); film = sat(.14 + .08 * mid + .28 * rim); jc = C('#332e27') * np.exp(.16 * gr + .14 * mid)[..., None]
    col = mix(base * (.92 + .16 * crown)[..., None], jc * 1.35, film * (1 - .5 * crown)); col = mix(col, jc, j); frost = ss(.5, 1.8, t.noise('fr', .6, 1.6, .5) + .8 * t.noise('fr2', 20, 70, 1)) * j * ss(-.15, .35, fz - np.maximum(st, -1.4)) * (1 - wet); col = mix(col, C('#8f8e8a'), frost * .13); col = col * (1.13 - .28 * wet)[..., None]
    ro = mix(ro0 + .02 * f2 + .08 * rim - .05 * crown - .20 * wet * (1 - .5 * rim), .90 - .18 * wet, sat(j + film * .5)); a = pack(t, t.level(col), h, ro, 1.2)
    # B
    u = np.array([p[2] + p[3] - p[0] - p[1] for p in polys]); dep = np.linalg.norm(u, axis=1) / 2; u /= 2 * dep[:, None]; wid = np.array([np.linalg.norm(p[1] + p[2] - p[0] - p[3]) / 2 for p in polys]); row = ss(-.25, .25, np.abs(s['lx'] * on(u[:, 0]) + s['ly'] * on(u[:, 1])) / on(dep / 2) - np.abs(s['lx'] * on(u[:, 1]) - s['ly'] * on(u[:, 0])) / on(wid / 2))      # 1 in the joints along the courses (wider: salt stays there), 0 in those across
    out = np.zeros(n, bool); big = np.nonzero(s['big'] > 1.6)[0]; out[big[spread_out(r, s['mid'][big], t.U, 30)]] = True; pit = t.blur(on(out) * (d > -.1), .22); gone = pit > .5; trod = ss(-.5, .9, t.noise('trod', 20, 60, 1.0))
    pol = on(np.where(r.random(n) < .55, r.uniform(.6, 1, n), r.uniform(0, .25, n))) * ss(.25, .8, d) * (.35 + .65 * trod); st2 = np.where(on(out) > .5, -9, np.minimum(st, lev + .15 + .02 * f1) + .03 * pol)
    sp = ss(-1.4, 1.6, t.noise('sp', 20, 75, 1.0) + .25 * mid); salt = (.34 + .66 * sp) * ss(-3.0, .5, t.noise('salt', 1, 7, .9) + .2 * gr) * (.66 + .34 * row); fz2 = -.66 + .07 * mid + .04 * gr + .10 * sink + .08 * salt; gp, _, ge, _ = t.pebbles('loose', 30000, 1.1, .35, high=.8); low = -1.68 + .12 * mid + .05 * gr; low = np.where(gp > -1e8, np.maximum(low, -1.66 + .7 * np.maximum(gp, -.1)), low); iz = -1.66; pice = pit * ss(-.04, .06, iz - low); low = np.maximum(low, iz)
    fz2 = fz2 + (low - fz2) * ss(.1, .9, pit); j2 = bed(t, st2, fz2); h2 = np.maximum(st2, fz2); ice = ss(.9, 1.35, t.noise('ice', 3, 22, 1.1)) * j2 * (1 - pit); h2 = mix(h2, np.maximum(h2, -.56 + .10 * sink), ice * .8)
    jc2 = mix(C('#4f483e') * np.exp(.20 * gr + .12 * mid)[..., None], C('#9c9a93') * np.exp(.07 * gr)[..., None], salt * .88); jc2 = mix(jc2, C('#6b6e70') * np.exp(.04 * mid)[..., None], ice * .75)
    veil = sat((.05 + .22 * rim) * salt * (1 - .5 * pol) + .18 * sp * ss(.7, 2.0, t.noise('cr', .8, 3, .6) + .5 * mid) * (1 - .4 * pol) + .03 * sp); b2 = desat(base, .9) * (.90 + .08 * crown + .24 * pol)[..., None]; col = mix(b2, C('#8f8d87') * np.exp(.08 * gr)[..., None], veil * .7)
    hole = mix(C('#5a5347') * np.exp(.24 * gr - .25 * ge * (gp > 0) + .22 * (gp > .1))[..., None], C('#676d70'), pice * .6); col = mix(mix(col, jc2, j2), hole, ss(.3, .8, pit)); col = col * (1 - .50 * pit * (1 - ss(.1, .75, d)))[..., None]
    ro = mix(ro0 + .04 + .02 * f2 - .28 * pol + .06 * rim, .90, sat(j2 + veil * .6)); ro = mix(ro, .24 + .03 * gr, sat(ice + pice) * .9); return dict(cobble=a, cobble_worn=pack(t, t.level(col), h2, ro, 1.2))


def wedges(t, polys, least=1.25, most=2.1):
    """small stones driven into the gaps that the round ones leave"""
    from scipy import ndimage as ndi
    s = t.stones(polys, 1.1, .12); k = s['d'] < .15; p = 64; e = ndi.distance_transform_edt(np.pad(k, p, mode='wrap'))[p:-p, p:-p] / t.S; y, x = np.nonzero((e > least) & (e == ndi.maximum_filter(e, int(4 * t.S), mode='wrap'))); r = t.rng('wedge'); out = []
    for i, j in zip(y, x): m = r.integers(5, 7); a = np.sort(r.uniform(0, 6.28) + (np.arange(m) + r.uniform(-.25, .25, m)) * 6.28 / m); q = min(e[i, j] + .25, most) * r.uniform(1.0, 1.2, m); out.append(np.stack([j / t.S + q * np.cos(a), t.U - i / t.S + q * np.sin(a)], 1))
    return out


def yard():
    """round field stones sunk in frozen mud: soft places where the mud has come up, worn hollows with flat ice, straw trodden in"""
    t = T(512, 2048, 'yarda'); P = [inset(p, np.full(len(p), .04)) for p in field(t)]; s = lay(t, P + wedges(t, P), FIELD, .9, .22, (6, 18)); r, on, n, d = s['r'], s['on'], s['n'], s['d']; ro0 = on(np.array([k[3] for k in FIELD])[s['kind']])
    f1, f2, gr, mid, hol, soft = t.noise('f1', 2, 8, 1.3), t.noise('f2', 1, 3, .9), .6 * t.noise('gr', .8, 3, .8) + .5 * t.grain('gg', .22), t.noise('mid', 3, 18, 1.1), t.noise('hol', 26, 72, 1.0), t.noise('soft', 24, 120, 1.2); q = sat(d / on(s['big'])); dome = np.sqrt(np.maximum(1 - (1 - q) ** 2.6, 0)); wear = on(np.clip(r.normal(.45, .3, n), 0, 1))
    hl = .48 * hol - .12 * ss(.9, 2.0, -hol); H0 = np.clip(r.normal(0, .24, n), -.55, .45) - .35 * (s['big'] < 2.2); tx, ty = r.normal(0, .055, (2, n)); lev = on(H0) + hl; hi = on(np.clip(.52 * s['big'], .9, 2.7)); top = lev + hi * (mix(dome, np.minimum(dome, .86 + .10 * dome), wear) - 1) + s['lx'] * on(tx) + s['ly'] * on(ty) + .045 * f1 + .010 * f2; st = side(s, top)
    up = ss(.70, 1.9, soft + .25 * mid - .35 * hol); fz = -1.08 + .16 * mid + .06 * gr + .75 * hl + 1.25 * up; j = bed(t, st, fz); h = np.maximum(st, fz); base = t.even(tone(t, s, .10, 1.2), 9, .5); ov = st - fz; rim = 1 - ss(0, .50, ov); crown = ss(.25, .95, ov)
    mud = C('#40372c') * np.exp(.15 * gr + .14 * mid)[..., None]; mud = mix(mud, C('#8c8a84'), .12 * ss(.5, 1.9, t.noise('fr', 1.5, 16, 1.0) + .4 * gr)); film = sat(.20 + .10 * mid + .50 * rim - .22 * crown + .45 * up + .18 * ss(-.2, 1.1, soft)); col = mix(base * (.90 + .18 * crown)[..., None], mud * 1.15, film * .62); col = mix(col, mud, j); ro = mix(ro0 + .02 * f2 - .14 * crown * wear, .92, sat(j + .6 * film))
    iz = -1.34 + .012 * mid; ice = ss(-.01, .07, iz - h) * ss(.55, .75, -hol); h = mix(h, np.maximum(h, iz), ice); shore = ss(-.22, 0, iz - h) * (1 - ice) * ss(.55, .75, -hol); col = col * (1 - .30 * shore)[..., None]
    mats = ss(.55, 1.7, t.noise('mats', 7, 34, .9) + .5 * up - .3 * crown); H, S, E = np.zeros_like(h), np.zeros_like(h), np.zeros_like(h)
    for i, (m, ln, where) in enumerate(((9000, 1.8, mats), (6000, 3.2, mats), (1500, 5.0, mats), (500, 3.4, None))):
        B = GT.blades(t, 'straw%d' % i, m, ln, .5, .5, (0, .30), 1, spread=.3, where=where); k = B['id'] >= 0; S = np.where(k, r.uniform(.72, 1.15, B['n'] + 1).astype(F)[B['id']], S); E = np.where(k, B['e'], E); H = np.maximum(H, k * .12)
    k = (H > 0) * (1 - .35 * ss(.6, 1, E)) * (1 - .8 * ice) * (.50 + .22 * np.clip(gr, -1, 1)); col = mix(col, C('#675d48') * np.maximum(S, .3)[..., None], k); col = mix(col, C('#3b3d3f') * np.exp(.05 * mid)[..., None], ice * .72); h = h + H * (1 - ice) * (1 - E ** 2); ro = mix(ro, .28, ice)
    return dict(yard=pack(t, t.level(col), h, ro, 1.15))
