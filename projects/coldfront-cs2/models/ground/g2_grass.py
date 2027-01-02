"""g2_grass.py: frozen winter grass, short and trodden (`grass`), and longer, lodged tussocks (`grass_long`). 512 u in 2048 pixels, nothing stamped twice.

Every blade for itself, over a body: first tufts as cushions of very unequal size (10 to 40 u) in groups with gaps, worn soil in the gaps; then blades, which start on a tuft and lie the way the wind, the snow and the slope of the tuft push them.
Some tufts stayed grey green, others are straw. Hoar frost comes in patches and sits on what stands out: tips, upper blades, crowns. Roots and lee sides are dark. Blades have soft edges (coverage), half a unit wide at least, or they would be noise.
AI-generated for skink52. Rendered in software, not seen in CS2."""
import math
import numpy as np, numba as nb
from gtex import *
from g2_mud import soil, bl
RIME = '#d3d6da'                                         # hoar frost on a blade
STRAW, GREEN = ('#7f7355', '#6a604a', '#8f8362', '#584f3b', '#746a51'), ('#4c5339', '#424a34', '#596045', '#373f2e')


@nb.njit(fastmath=True, cache=True)
def _drape(X, Y, A, L, W, B, Z, V, TC, FR, TIP, ROOT, RI, G, N, S, H, COL, AN, FQ):
    """strips that lie on the ground G: height = ground under them + Z * an arch. X, Y pixels; A direction, B bend (radians over the length); W half width, units; V 0 blade, 1 stalk, 2 seed head; TC colour, FR frost of each.
    First the cover of each pixel by the whole strip (kept in cov), then once into colour, height, direction and frost: edges are soft, without steps"""
    cov = np.zeros((N, N), np.float32); ct = np.zeros((N, N), np.float32); ca_ = np.zeros((N, N), np.float32); ce = np.zeros((N, N), np.float32); buf = np.zeros((60000, 2), np.int32)
    for k in range(len(X)):
        n = int(L[k] * S * 1.3) + 2; x, y = X[k], Y[k]; st = L[k] * S / n; m = 0
        for i in range(n):
            t = i / (n - 1); a = A[k] + B[k] * t; ca, sa = math.cos(a), math.sin(a); x += ca * st; y -= sa * st; w = W[k] * S * ((1 - t ** 3) if V[k] == 0 else (1.0 if V[k] == 1 else max(4 * t * (1 - t), 0) ** .6)); w = max(w, .35); r = int(w + 1.5); fx, fy = math.floor(x), math.floor(y)
            for py in range(int(fy) - r + 1, int(fy) + r + 1):
                for px in range(int(fx) - r + 1, int(fx) + r + 1):
                    dx, dy = px - x, py - y; q = abs(dx * sa + dy * ca); c = min(w + .5 - q, 1.0)
                    if c <= 0 or abs(dx * ca - dy * sa) > 1: continue
                    xx, yy = px % N, py % N
                    if cov[yy, xx] == 0 and m < len(buf): buf[m, 0] = yy; buf[m, 1] = xx; m += 1
                    if c > cov[yy, xx]: cov[yy, xx] = c; ct[yy, xx] = t; ca_[yy, xx] = a; ce[yy, xx] = min(q / max(w, .6), 1.0)
        for j in range(m):
            yy, xx = buf[j, 0], buf[j, 1]; c, t, e = cov[yy, xx], ct[yy, xx], ce[yy, xx]; cov[yy, xx] = 0; h = G[yy, xx] + Z[k] * (.25 + .75 * math.sin(min(t * 2.6, 3.0)))
            if h + .12 < H[yy, xx]: continue                       # a little slack: two blades at one height would break up into dots
            h -= .35 * e * e * W[k]
            u = min(t * 2, 1.0); u = u * u * (3 - 2 * u); sh = (ROOT + (1.08 - ROOT) * u) * (1 - .22 * e * e); u = min(max((t - TIP + .25) / .6, 0.0), 1.0); f = min((u * u * (3 - 2 * u) * .88 + .12) * FR[k] * (.75 + .25 * e), .92)
            for z in range(3): v = TC[k, z] * sh; COL[yy, xx, z] += (v + (RI[z] - v) * f - COL[yy, xx, z]) * c
            H[yy, xx] += (h - H[yy, xx]) * min(3 * c, 1.0); FQ[yy, xx] += (f - FQ[yy, xx]) * c
            if c > .5: AN[yy, xx] = ca_[yy, xx]


@nb.njit(fastmath=True, cache=True)
def _heads(X, Y, RA, RB, AN, HI, WX, WY, N, S, H, I):
    """cushions: oval heads, ragged by WX, WY (units); the highest wins"""
    for k in range(len(X)):
        R = int(max(RA[k], RB[k]) * 1.35 * S); c, s = math.cos(AN[k]), math.sin(AN[k])
        for y in range(int(Y[k]) - R, int(Y[k]) + R + 1):
            for x in range(int(X[k]) - R, int(X[k]) + R + 1):
                xx, yy = x % N, y % N; g = .09 * (RA[k] + RB[k]); dx, dy = (x - X[k]) / S + WX[yy, xx] * g, -(y - Y[k]) / S + WY[yy, xx] * g; q = ((dx * c + dy * s) / RA[k]) ** 2 + ((-dx * s + dy * c) / RB[k]) ** 2
                if q < 1:
                    h = HI[k] * (1 - q) ** .75
                    if h > H[yy, xx]: H[yy, xx] = h; I[yy, xx] = k


class Sward:
    """blades collected layer by layer over a ground g, with colour and frost"""
    def __init__(s, t, g, c, ro): s.t, s.g, s.H, s.c, s.ro = t, g.astype(F), g.astype(F).copy(), c.astype(F).copy(), ro; s.an = np.full(g.shape, np.nan, F); s.f = np.zeros_like(s.H)

    def lay(s, key, P, a, length, width, z, green=0.0, bend=.5, spread=.3, tone=0.0, kind=0, root=.55, frost=.6, tip=.45, light=.15, cols=STRAW, share=(3, 3, 2, 2, 2)):
        """P roots [n, 2] in units, a their directions; tone: lightness of each blade's tuft (log); green: chance of a green blade; frost: how white it gets; root: darkness at the root"""
        t, r, n = s.t, s.t.rng('lay', key), len(P); p = np.array(share[:len(cols)], float); c = np.stack([C(k) for k in cols])[r.choice(len(cols), n, p=p / p.sum())]; c = np.where((r.random(n) < green)[:, None], np.stack([C(k) for k in GREEN])[r.integers(0, len(GREEN), n)], c) * np.exp(r.normal(0, light, n) + tone)[:, None]; fr = frost * 1.75 * r.beta(1.3, 1.3, n); Z = z * r.uniform(.25, 1, n); X, Y = P[:, 0] * t.S, (t.U - P[:, 1]) * t.S; o = np.argsort(s.g[Y.astype(int) % t.N, X.astype(int) % t.N] + Z)          # low ones first: soft edges then lie over what is under them
        q = [np.broadcast_to(v, n)[o].astype(np.float64) for v in (X, Y, a, length * np.exp(r.normal(0, spread, n)), width * r.uniform(.8, 1.25, n) / 2, r.normal(0, bend, n), Z)]; _drape(*q, np.full(n, kind), c[o], fr[o], tip, root, C(RIME).astype(np.float64), s.g, t.N, t.S, s.H, s.c, s.an, s.f); return s


def spots(t, key, gap):
    """places about `gap` apart: a shaken, staggered grid, so that there are neither heaps nor bald places"""
    r = t.rng('spots', key); n = int(round(t.U / gap)); i, j = np.meshgrid(np.arange(n), np.arange(n)); p = np.stack([i + .5 * (j % 2), j], -1).reshape(-1, 2) + r.uniform(-.42, .42, (n * n, 2)); return p * (t.U / n) % t.U


def at(t, a, P): return a[((t.U - P[:, 1]) * t.S).astype(int) % t.N, (P[:, 0] * t.S).astype(int) % t.N]


def swirl(t, key, mean, sway, lo=30, hi=200): return mean + sway * t.noise(key, lo, hi, 1.5)


def tufts(t, key, sizes, near, room=None, tries=6000):
    """tufts of unequal size in no grid: big ones first, each where it keeps `near` times the two radii from the others; room 0..1: where they like to stand -> places, radii"""
    r = t.rng('tufts', key); R = np.sort(np.clip(np.exp(r.normal(math.log(sizes[1]), .42, tries)), sizes[0], sizes[2]))[::-1] / 2; P, Q = np.zeros((tries, 2)), np.zeros(tries); n = 0
    for a in R[r.permutation(tries).argsort()] if room is None else R:
        p = r.uniform(0, t.U, 2)
        if room is not None and r.random() > room[int((t.U - p[1]) * t.S) % t.N, int(p[0] * t.S) % t.N]: continue
        d = np.abs(P[:n] - p); d = np.minimum(d, t.U - d)
        if n and (np.hypot(d[:, 0], d[:, 1]) < near * (Q[:n] + a)).any(): continue
        P[n], Q[n] = p, a; n += 1
    return P[:n], Q[:n]


def heads(t, key, P, R, high):
    """the bodies of the tufts -> height, number of the tuft (-1 none)"""
    r = t.rng('heads', key); n = len(P); H, I = np.zeros((t.N, t.N), F), np.full((t.N, t.N), -1, np.int32); f = r.uniform(.78, 1.25, n); _heads(P[:, 0] * t.S, (t.U - P[:, 1]) * t.S, R * f, R / f, r.uniform(0, math.pi, n), high * (R / R.mean()) ** .6 * r.uniform(.6, 1.25, n), t.noise(key + 'x', 2.5, 22, 1.2), t.noise(key + 'y', 2.5, 22, 1.2), t.N, t.S, H, I); return H, I


def calm(t, c, wide, keep):
    """takes most of the chance light and dark spots wider than about 2 `wide` units out, as the eye sees lightness (cube root); colour patches stay"""
    l = cv2.resize(c @ np.array([.2126, .7152, .0722], F), None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA); l = np.cbrt(np.maximum(l, 1e-4)).repeat(4, 0).repeat(4, 1); g = bl(t, l, wide) / l.mean(); return c * (g ** (3 * (keep - 1)))[..., None]


def finish(t, s, k=.5, wide=10, keep=.4, large=np.zeros((1, 1), F), crown=.4):
    """normals: the body of the tufts in full, single blades at k (full ones would glitter); crowns get the last of the frost"""
    low = t.blur(s.H, 1.3); hn = low + k * (s.H - low); hi = s.H - bl(t, s.H, 9); hi /= hi.std(); ao = t.ao(s.H, (.6, 2, 6), .95) * (.72 + .28 * ss(-1.6, .6, hi)); c = s.c * np.exp(.20 * np.clip(hi, -2, 1.5))[..., None]; o = np.isfinite(s.an)
    c = mix(c, C(RIME), crown * ss(.0, 1.7, hi) * ss(-.7, .9, t.noise('rime', 9, 60, 1.1)) * o); c = np.clip(calm(t, c, wide, keep) * np.exp(large)[..., None], .004, 1).astype(F); return dict(unit=t.U, col=c, h=s.H, rough=np.clip(mix(s.ro, .80 + .1 * s.f, o.astype(F)), .3, .98).astype(F), nrm=t.normal(hn), ao=ao.astype(F))


def short():
    t = T(512, 2048, 'g2grass'); r = t.rng('g'); wear = t.noise('wear', 14, 70, 1.2) + .25 * t.noise('wearf', 3, 12, 1); q = np.quantile(wear[::4, ::4], [.12, .24]); sward = ss(q[0], q[1], wear)                 # 0 = worn to the soil
    h, c, a, b, g = soil(t, tone='#463c2f', lump=.6, dens=(.03, .09, .25, .4), skin=.6 * (1 - sward)); dirn = swirl(t, 'd', .5, .9); group = t.noise('group', 20, 90, 1.1); P, R = tufts(t, 'a', (9, 14, 42), .62, room=sat(.10 + .9 * ss(-1.2, .5, group)) * (.06 + .94 * sward)); K, I = heads(t, 'k', P, R, 2.3)
    n = len(P); lean, tn = r.normal(0, .6, n), r.normal(0, .11, n); tg = sat(.40 + .28 * at(t, t.noise('green', 34, 130, 1.1), P) + r.normal(0, .18, n)); frz = ss(-1.1, 1.1, t.noise('frz', 16, 90, 1.1)); gx, gy = t.ang(t.blur(K, 1.6)); gm = np.hypot(gx, gy).mean() * 1.4; s = Sward(t, h * .8 + t.blur(K, .6), mix(c, C('#4f4936') * np.exp(.10 * b)[..., None], ss(.3, 1.5, K)), np.full_like(h, .9)); gp = sat(.38 + .25 * t.noise('gg', 20, 90, 1.1))
    X = r.uniform(0, t.U, (90000, 2)); w = at(t, sward, X); X = X[r.random(len(X)) < .05 + .95 * w]; s.lay('felt', X, at(t, dirn, X) + r.normal(0, .9, len(X)), 5.5, .64, .5, green=at(t, gp, X), bend=.8, frost=.15 + .55 * at(t, frz, X), share=(3, 3, 2, 2, 2), root=.75)
    for k, (m, ln, z, f, lo, wd, rt) in enumerate(((120000, 5.6, .6, .18, .0, .66, .50), (105000, 7.2, 1.2, .55, .10, .68, .50), (46000, 7.8, 2.1, 1.05, .38, .64, .55))):
        X = r.uniform(0, t.U, (m, 2)); i = at(t, I, X); top = at(t, K, X) / 2.3; ok = (i >= 0) & (r.random(m) < ss(lo - .05, lo + .35, top)); X, i, top = X[ok], i[ok], top[ok]; wv = at(t, dirn, X) + lean[i]; vx, vy = at(t, gx, X) / gm + .95 * np.cos(wv), at(t, gy, X) / gm + .95 * np.sin(wv); d = np.arctan2(vy, vx) + r.normal(0, .45, len(X)); X = (X - np.stack([np.cos(d), np.sin(d)], 1) * (ln * r.uniform(.1, .5, len(X)))[:, None]) % t.U
        s.lay('b%d' % k, X, d, ln * np.clip(R[i] / 8, .8, 1.35), wd, z, green=tg[i], tone=tn[i], frost=f * (.12 + 1.0 * at(t, frz, X)), tip=.40, root=rt)
    return finish(t, s, .55, 6.5, .30, .040 * np.clip(t.noise('big', 42, 130, 1), -2, 2), .16)


def bunches(t, key, P, per, rad, lean, fan, out=0.0):
    """roots in bunches: places P [n, 2], `per` blades each within `rad`; direction = lean of the bunch, opened like a fan, `out` = how far it turns away from the middle -> roots, directions, bunch number"""
    r = t.rng('bunch', key); n = len(P); i = np.repeat(np.arange(n), r.poisson(np.broadcast_to(per, n))); q = r.normal(0, 1, (len(i), 2)) * np.broadcast_to(rad, n)[i][:, None] * .6; a = lean[i] + r.normal(0, fan, len(i)); o = np.arctan2(q[:, 1], q[:, 0]); return (P[i] + q) % t.U, np.arctan2((1 - out) * np.sin(a) + out * np.sin(o), (1 - out) * np.cos(a) + out * np.cos(o)), i


def tall():
    t = T(512, 2048, 'g2long'); h, c, a, b, g = soil(t, tone='#3a3227', lump=1.0, dens=(.05, .1, .2, .3)); dirn = swirl(t, 'd', .3, .8, 50, 260); r = t.rng('g'); P, R = tufts(t, 'a', (15, 24, 46), .80); n = len(P); big = (R / 12.5) ** 2; K, I = heads(t, 'k', P, R, 2.6); s = Sward(t, h * .8 + .8 * t.blur(K, 1), c, np.full_like(h, .9)); frz = ss(-1.0, 1.1, t.noise('frz', 18, 100, 1.1)); gn = t.noise('green', 34, 130, 1.1)
    X = spots(t, 'felt', 1.9); s.lay('felt', X, at(t, dirn, X) + r.normal(0, .7, len(X)), 10, .62, .8, green=sat(.35 + .25 * at(t, gn, X)), bend=.7, frost=.10 + .2 * at(t, frz, X), share=(2, 4, 1, 3, 2))
    le = at(t, dirn, P) + r.normal(0, .55, n); tn = r.normal(0, .12, n); tg = sat(.36 + .28 * at(t, gn, P) + r.normal(0, .2, n)); f0 = at(t, frz, P)
    for q, (per, rad, L, z, f) in enumerate(((150, 7.5, 17, 3.0, .22), (110, 5.5, 20, 4.6, .60), (38, 4.5, 21, 6.0, 1.05))): X, d, i = bunches(t, 'tus%d' % q, P, per * big ** .85, rad * big ** .45, le, .42, .25); s.lay('tus%d' % q, X, d, L * np.clip(R[i] / 12.5, .8, 1.3) ** .6, .72, z, green=tg[i], tone=tn[i] + .06 * q, frost=f * (.15 + .95 * f0[i]), root=.40)
    # broken flower stalks with their seed heads, lying on top, a few together
    Q = tufts(t, 'st', (36, 62, 100), .5)[0]; X, d, i = bunches(t, 'stalk', Q, 2.4, 7, at(t, dirn, Q) + r.normal(0, .6, len(Q)), .30); s.g = bl(t, s.H, 2.0).astype(F); straw = ('#a3946c', '#8f8059', '#b0a27c'); s.lay('stalk', X, d, 25, .85, 2.4, bend=.28, spread=0, kind=1, root=.9, frost=.35, cols=straw, tip=.6); e = X + 24 * np.stack([np.cos(d), np.sin(d)], 1)
    for k in range(7): u = (k - 3) / 3; s.lay('head%d' % k, (e + (2.0 * (k // 2)) * np.stack([np.cos(d), np.sin(d)], 1)) % t.U, d + (.34 if k % 2 else -.42) * (k > 0), 3.6, .85, 2.9, bend=.15, spread=.15, kind=2, root=.9, frost=.6, tip=.35, cols=('#8d7b56', '#7a6947'))
    return finish(t, s, .5, 6.5, .30, .012 * np.clip(t.noise('big', 42, 130, 1), -2, 2))


def grass(): return dict(grass=short(), grass_long=tall())
