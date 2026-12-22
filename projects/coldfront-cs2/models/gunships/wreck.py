"""Crash site: wreck_tail, wreck_wing, wreck_engine. Built from the flying aircraft's own sections, torn, crushed and burnt, then enlarged by
WRECK_K: at the flying scale an engine would reach a 72-u player's knees. Origin on the ground in the middle of the piece, +x = the way it slid."""
from gs_air import *

WRECK_K = 1.5
GROUND = 5.0            # how deep the pieces sit in the earth (flying units)


def jag(n, seed, lo, hi):
    """ragged edge: long bays between frames, short teeth on top"""
    r = np.random.RandomState(seed); m = max(4, n // 5); a = np.interp(np.linspace(0, m, n), np.arange(m + 1), np.r_[(q := r.uniform(0, 1, m)), q[:1]]); b = r.uniform(-.5, .5, n) * (r.rand(n) < .45); b = np.where(r.rand(n) < .5, np.roll(b, 1), b); a = np.clip(.75 * a + .30 * b + .14, 0, 1.1); return lo + (hi - lo) * a


def shell(k, P, part, th=.7, mat='skin', inn='burnt', out=None, front=None, seed=0, curl=5.0, dens=1.0, mask=None):
    """skin with an inside; front: the i = 0 edge is torn: vertex rows are pulled to a ragged line and curled"""
    P = np.asarray(P, float).copy(); r = np.random.RandomState(seed); c = P.mean((0, 1)); n = P.shape[1]
    if front is not None:
        J = jag(n, seed, 0, front); closed = np.linalg.norm(P[0, 0] - P[0, -1]) < 1e-6
        if closed: J[-1] = J[0]
        d = P[0] - P[1]; d /= np.linalg.norm(d, axis=1, keepdims=True); ax = P[0].mean(0); rad = P[0] - ax; rad -= d * (rad * d).sum(1)[:, None]; rad /= np.linalg.norm(rad, axis=1, keepdims=True) + 1e-9; w = r.uniform(-.5, 1, n)
        if closed: w[-1] = w[0]
        P = np.concatenate([(P[0] + d * J[:, None] + rad * (w * curl * J / front)[:, None])[None], P])
        if mask is not None: mask = np.vstack([mask[:1], mask])
    sg = k.sg(); a = k.grid(P, mat, part, out=out, sg=sg, dens=dens, crease=42, mask=mask, mask_low=mask); du, dv = np.gradient(P, axis=0), np.gradient(P, axis=1); N = np.cross(du, dv); N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-9; N = -N if a['flip'] else N
    k.grid(P - N * th, inn, part, flip=not a['flip'], dens=dens * .5, crease=50, mask=mask, mask_low=mask); return P


def bits(k, part, at, spread, n, seed, mat='torn', size=(6, 16)):
    """loose torn sheets lying about, both sides drawn"""
    r = np.random.RandomState(seed)
    for _ in range(n):
        L, W = r.uniform(*size), r.uniform(*size) * .6; q = np.array([[(-L / 2, -W / 2, 0), (-L / 2, W / 2, 0)], [(-L * .1, -W * r.uniform(.2, .6), r.uniform(.5, 2.5)), (0, W * .5, r.uniform(.5, 2.5))], [(L / 2, -W * .3, r.uniform(-1, 1)), (L * r.uniform(.2, .5), W * r.uniform(.1, .5), 0)]])
        R = geo.rot('z', r.uniform(0, 360)) @ geo.rot('y', r.uniform(-14, 14)) @ geo.rot('x', r.uniform(-14, 14)); t = np.asarray(at, float) + r.uniform(-1, 1, 3) * spread; mk = k.mark(); k.sheet(q @ R.T + t, mat if r.rand() < .6 else 'skin', part, th=.35, out=R @ (0, 0, 1.), lod=1); k._loose = getattr(k, '_loose', 0) + 1
        for it in k.items[mk:]: it['loose'] = k._loose


def place(k, R, deep=GROUND):
    """turn, sink into the ground, centre; -> the transform (R, t)"""
    k.xform(0, R); Q = np.concatenate([(i['P'] if 'P' in i else i['V']).reshape(-1, 3) for i in k.items if not i.get('loose')]); lo, hi = Q.min(0), Q.max(0); t = v3(-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -np.percentile(Q[:, 2], 2) - deep); k.xform(0, None, t); L = {}
    for i in k.items:
        if i.get('loose'): L.setdefault(i['loose'], []).append(i)
    for n, G in L.items():                                                                                  # loose pieces lie on the ground
        z = np.concatenate([(i['P'] if 'P' in i else i['V'])[..., 2].ravel() for i in G]); f = .4 if n > 0 else 1.0
        for i in G: q = i['P'] if 'P' in i else i['V']; q[..., 2] = (q[..., 2] - z.min()) * f - (.5 if n > 0 else 1.2)
    return R, t


def tail(A, side):
    k = Kit(); p, pf, pt, pi = k.part(kind='fus'), k.part(kind='fin'), k.part(kind='tail'), k.part(kind='in'); L = Loft(A.FUS); OF = 56.0 if side == 'w' else 0.0; X0 = -176.0 + OF; X = [x for x in A.FX if x < X0 - 6]; X = [X0] + X; ph = np.linspace(90, -270, 53); P = L.grid(X, ph); P[:, -1] = P[:, 0]
    def crush(q):                                             # the belly took the impact
        z = q[:, 2]; w = np.clip((-6 - z) / 30, 0, 1); f = np.clip((q[:, 0] + 330) / 150, 0, 1); q = q.copy(); q[:, 2] += w * f * 11; q[:, 1] *= 1 + .10 * w * f; return q
    P = crush(P.reshape(-1, 3)).reshape(P.shape); r = np.random.RandomState(5); P[:4] += (r.normal(size=P[:4].shape) * [1, .9, .9]) * np.array([1, .8, .5, .25])[:, None, None]; P[:, -1] = P[:, 0]
    m = np.ones((len(X) - 1, 52), bool); m[1:3, 8:11] = False; m[1, 11] = False; m[2:4, 41:44] = False                     # holes burnt through high up; the crushed belly stays closed
    shell(k, P, p, out=('a', (0, 0, 10), (1, 0, 10)), front=44, seed=2, curl=5, mask=m)
    for i, x in enumerate(OF + q for q in (-186, -208, -231, -254, -278)):                                              # frames
        q = L.grid([x], ph, grow=-1.2)[0]; q = crush(q); q[-1] = q[0]; c = v3(x, 0, L.row(x)[1]); u = c - q; k.strap(q, 2.0, 3.4, 'burnt', pi, up=u, close=True, sides='tlr', lod=2 if i < 3 else 1, dens=.7, hard_i=range(0, 60, 2))
    for a in np.arange(80, -280, -24.0): k.tube(crush(np.array([L.at(x, a) * [1, .965, .965] + [0, 0, .4] for x in np.arange(-168 + 9 * np.sin(a), -290, -24) + OF])), .8, 'burnt', pi, sides=4, lod=1, caps=True, dens=.7)
    F = np.array([[(x + OF, y, L.at(x + OF, -90)[2] + (17 if side == 'w' else 12)) for y in (-30, -10, 10, 30)] for x in (-166, -190, -214, -240)], float); F[:, :, 1] *= np.array([1, .95, .8, .6])[:, None]; F[0] += r.normal(size=(4, 3)) * 3; k.sheet(F, 'deckburnt', pi, th=1.2, out=(0, 0, 1), dens=.8)
    k.tag = ''; surf(k, A.FIN[2:-1] + [A.FIN[-1]], pf, n=(0, 1, 0), camber=0, dens=(.9, .8), m=6)
    full = lambda s: [((le[0], s * le[1], le[2]), c, t) for le, c, t in A.TAIL]; sec = lambda s: [lerp_sec(full(s), 24.0)] + [q for q in full(s) if abs(q[0][1]) > 25]
    for s in (1, -1): rib(k, sec(s)[0], pt, -s, 'burnt', m=6, camber=0)
    surf(k, sec(1), pt, camber=0, dens=(.8, .7), m=6); tipcap(k, sec(1)[-1], pt, 1, m=6, camber=0); tipcap(k, A.FIN[-1], pf, 1, m=6, camber=0, n=(0, 1, 0))
    S = sec(-1); y0 = 96.0; S = [q for q in S if abs(q[0][1]) < y0 - 5] + [lerp_sec(S, y0)]; surf(k, S, pt, camber=0, dens=(.8, .7), m=6); tornend(k, S[-1], pt, -1, 9)
    if side == 'e':
        E = [((-306, 0, 3), 24, .06), ((-296, 0, 10), 47, .09), ((-291, 0, 35), 57, .10), ((-298, 0, 66), 44, .09), ((-304, 0, 76), 32, .06)]; m = k.mark(); surf(k, E, k.part(kind='plate'), n=(0, 1, 0), camber=0, dens=(.9, .8), m=5); k.xform(m, None, (0, 155, 0)); k.lathe([(7.4, 0), (7.4, 5), (5, 7.5), (0, 7.5)], 'trim', p, p0=(-389, 0, 27), axis=(-1, 0, 0), sides=12, out=('a', (0, 0, 27), (1, 0, 27)))
        for s in (1, -1): k.tube([(-393, s * 2.6, 27), (-408, s * 2.6, 27), (-416, s * 3.6, 23)], [1.0, .9, .8], 'steel', p, sides=6, lod=1)
    bits(k, pi, (-140 + OF, 0, -24), (22, 46, 5), 9, 3); T = place(k, geo.euler(0, -7, 9)); H = k.items[0]['P'][1:, :-1]; r = np.random.RandomState(8); R_ = []
    for q in H:                                              # crushed skin over the earth: the belly is dug in, so without it grass would show inside the hull
        g = 1.6; c, b = q.mean(0), q[np.abs(q[:, 2] - g).argsort()[:8]]; lo, hi = b[:, 1].min(), b[:, 1].max()
        if q[:, 2].min() > g: break
        R_.append([(np.interp(u, [0, 1], [lo - .5, hi + .5])) for u in np.linspace(0, 1, 9)] + [b[:, 0].mean()])
    A_ = np.array(R_); F = np.stack([np.repeat(A_[:, 9:], 9, 1), A_[:, :9], 1.6 + np.abs(r.normal(size=(len(A_), 9))) * 1.1], -1); F[:, [0, -1], 2] = 1.2; F[0] = F[1] + (F[0] - F[1]) * r.uniform(.7, 1.25, 9)[:, None]
    k.sheet(F, 'torn', pi, th=.5, out=(0, 0, 1), dens=.8, lod=2); return k, T


def tornend(k, s, part, side, seed, out=20, m=6):
    """ragged end of a wing-like surface with spars and ribs in it"""
    r = np.random.RandomState(seed); le, c, t = s; le = np.asarray(le, float)
    for h, (q, n) in enumerate(zip(foil(m, t, 0), (1, -1))):
        t_ = np.linspace(0, len(q) - 1, 3 * len(q)); q = np.stack([np.interp(t_, np.arange(len(q)), q[:, i]) for i in (0, 1)], 1)
        P = np.array([le + v3(-c * x, 0, c * z) for x, z in q]); J = jag(len(P), seed + h, 2, out); Q = P + np.stack([r.uniform(-2, 2, len(P)), side * J, n * J * r.uniform(-.25, .45, len(P))], 1); M = P + (Q - P) * .5 + [0, 0, n * .6]; k.sheet(np.stack([P, M, Q], 1), 'skin' if h == 0 else 'torn', part, th=.5, out=(0, 0, n))
    for x in (.2, .62):
        p = le + v3(-c * x, 0, 0); hh = c * t * (.45 if x < .5 else .33); L = r.uniform(.7, 1.2) * out; k.box(p + [-.7, min(0, side * L), -hh], p + [.7, max(0, side * L), hh], 'burnt', part, dens=.7)
        for z in (hh, -hh): k.box(p + [-2.4, min(0, side * L), z - .5], p + [2.4, max(0, side * L), z + .5], 'burnt', part, lod=1, dens=.7)
    for x in np.linspace(.1, .85, 8):
        p = le + v3(-c * x, 0, c * t * .36 * r.choice((-1, 1))); L = side * r.uniform(.6, 1.5) * out; k.tube([p, p + [r.uniform(-1, 1), L * .5, 0], p + [r.uniform(-4, 4), L, r.uniform(-5, 4)]], .75, 'burnt', part, sides=4, lod=1, dens=.7)


def wing_(A, side):
    k = Kit(); p = k.part(kind='wing'); pi = k.part(kind='in'); y0 = 276.0; S = [lerp_sec(A.WING, y) for y in (y0, 292, 320, 350, 380, 410, 440)] + [q for q in A.WING if q[0][1] > 445]; m = 8; sg = k.sg(); r = np.random.RandomState(21)
    for h, n in ((0, 1), (1, -1)):
        P = np.array([[np.asarray(le, float) + v3(-c * q[0], 0, c * q[1]) for q in foil(m, t, .02)[h]] for le, c, t in S]); mk = np.ones((len(S) - 1, m), bool)
        if h == 0: mk[1:2, 2:4] = False; mk[3:4, 5:6] = False                                              # burnt through: ribs show
        else: mk[2:3, 3:5] = False
        a = k.grid(P, 'skin', p, out=(0, 0, n), sg=sg, mask=mk, mask_low=mk, crease=45); Q = P - [0, 0, n * .7]; Q[:, [0, -1]] = P[:, [0, -1]]; k.grid(Q, 'burnt', p, out=(0, 0, -n), mask=mk, mask_low=mk, dens=.5)
    tornend(k, lerp_sec(A.WING, y0), p, -1, 17, out=30, m=8); tipcap(k, S[-1], p, 1)
    for y in (300, 330, 362, 395, 428): s = lerp_sec(A.WING, y); le, c, t = s; rib(k, ((le[0] - 1, le[1], le[2]), c * .97, t * .9), pi, 1, mat='burnt'); rib(k, ((le[0] - 1, le[1] - .8, le[2]), c * .97, t * .9), pi, -1, mat='burnt')
    for f in (.2, .6):
        W = []                                                                                              # webs between the skins, as high as the section is there
        for y in (y0, 300, 330, 362, 395, 428, 440):
            le, c, t = lerp_sec(A.WING, y); u, l = foil(24, t); W.append([np.asarray(le, float) + v3(-c * f, 0, c * float(np.interp(f, q[::-1, 0], q[::-1, 1])) - e) for q, e in ((l, -1.0), (u, 1.0))])
        k.sheet(np.array(W), 'burnt', pi, th=1.2, out=(1, 0, 0), dens=.5)
    if side == 'e': body_of_rev(k, [(40, 0), (38, 3), (31, 6.2), (20, 7.9), (-24, 7.9), (-36, 5.6), (-42, 2.6), (-43, 0)], (32, 469.6, 32), p, 'radome', sides=14)
    def bend(q):                                                                                            # tip kinked up, leading edge dented, sagging skin
        q = q.copy(); d = np.clip((q[:, 1] - 392) / 85, 0, 1); q[:, 2] += 17 * d ** 1.5; q[:, 1] -= 4 * d ** 2; dent = np.exp(-((q[:, 1] - 345) / 13) ** 2) * np.clip((q[:, 0] - 62) / 25, 0, 1); q[:, 0] -= 15 * dent; q[:, 2] -= 3 * dent; return q
    k.deform(bend); m0 = k.mark(); a, b = lerp_sec(A.WING, 330), lerp_sec(A.WING, 432)                        # the aileron, torn off
    al = [((q[0][0] - q[1] * .74, q[0][1], q[0][2]), q[1] * .26, .16) for q in (a, b)]; surf(k, al, p, m=4, camber=0, dens=(.8, .6)); rib(k, al[0], p, -1, 'torn', m=4, camber=0); rib(k, al[1], p, 1, 'torn', m=4, camber=0); k.inst(m0, [(None, (0, 0, 0))])
    for it in k.items[m0:]:
        K_ = 'P' if 'P' in it else 'V'; c = v3(20, 380, 48); it[K_] = (it[K_] - c) @ geo.euler(17, 3, -4).T + c + [-40, 6, -9]; it['loose'] = -1
    bits(k, pi, (45, 262, 42), (46, 16, 2), 9, 8); return k, place(k, geo.euler(-90, 0, 0) @ geo.euler(0, 4, 3), 11 if side == 'w' else 4)


def engine(A, side):
    k = Kit(); p = k.part(kind='nac', c=(0, 0, 0), burn=1); pi = k.part(kind='in'); N = A.NAC; x1 = N.k[0][0]; X = [x1, x1 - 5, x1 - 14, x1 - 26, x1 - 40, x1 - 54, x1 - 68, x1 - 82, x1 - 94]; m = 40; P = N.grid(X, np.linspace(90, -270, m + 1)); P[:, -1] = P[:, 0]; r = np.random.RandomState(31)
    P[2:-1, :-1] += r.normal(size=(len(X) - 3, m, 3)) * [.2, .55, .55]; P[:, -1] = P[:, 0]; mk = np.ones((len(X) - 1, m), bool); mk[3:5, 4:10] = False; mk[4:6, 28:32] = False                       # cowl doors gone: the engine shows
    ax = ('a', (0, 0, 40), (1, 0, 40)); shell(k, P[::-1], p, out=ax, front=16, seed=4, curl=7, mask=mk[::-1]); ring_disc(k, N, x1, p, 'intake' if side == 'e' else 'skin', inset=[(.9, -.6), (.82, -6)], m=20)
    if side == 'w':
        SC = Loft([(153, 7.2, 25.5, 4.6, 4.8, 2.6), (150, 8.4, 25, 6, 6, 2.6), (136, 9.4, 23, 7, 5.6, 2.6), (112, 9, 21.5, 6, 4.6, 2.5), (84, 4, 22, 3, 2, 2.2)]); tubeloft(k, SC, [153, 150, 136, 112, 84], p, m=14); ring_disc(k, SC, 153, p, 'intake', inset=[(.82, .3), (.74, -7)], m=14)
    c = v3(0, 0, 40.5); core = [(x1 - 10, 0), (x1 - 10, 6.5), (x1 - 28, 7), (x1 - 30, 8.8), (x1 - 34, 8.8), (x1 - 36, 6.6), (x1 - 54, 6.2), (x1 - 55, 8.6), (x1 - 59, 8.6), (x1 - 61, 7.4), (x1 - 74, 8.6), (x1 - 77, 9.6), (x1 - 80, 9.6), (x1 - 83, 7.2), (x1 - 108, 6.4), (x1 - 112, 7.2), (x1 - 113, 5.4), (x1 - 100, 4.8), (x1 - 100, 0)]
    k.lathe([(r_, x) for x, r_ in core[::-1]], 'steelburnt', pi, p0=c, axis=(1, 0, 0), sides=16, crease=40)
    for i in range(10):                                                                                       # fuel cans, pipes and harness on the engine
        a = np.radians(36 * i + 8); d = v3(0, np.cos(a), np.sin(a)); k.tube([c + d * 7.6 + [x1 - 37, 0, 0], c + d * 9.4 + [x1 - 41, 0, 0], c + d * 9.4 + [x1 - 50, 0, 0], c + d * 8 + [x1 - 56, 0, 0]], .55, 'steelburnt', pi, sides=5, lod=0, caps=False)
    for a0, xx in ((40, 66), (150, 20), (260, 64)): a = np.radians(a0); d = v3(0, np.cos(a), np.sin(a)); k.box(c + d * 8.5 + [x1 - xx - 5, -2.6, -2.4], c + d * 8.5 + [x1 - xx + 5, 2.6, 2.4], 'steelburnt', pi, bev=.5, lod=1)
    # piece of wing above the engine
    s = [((x1 - 58 + 6, -28, 47), 62, .14), ((x1 - 58 + 4, 0, 47), 66, .15), ((x1 - 58, 26, 47), 60, .14)]; surf(k, s, k.part(kind='chunk'), m=6, dens=(.7, .7)); tornend(k, s[0], pi, -1, 12, out=12); tornend(k, s[2], pi, 1, 13, out=14)
    # propeller: three blades bent back, one broken off short
    Q = A.the_prop(); R0 = geo.rot('x', 33); mp = k.mark(); pb = k.part(blade=1); hub = v3(A.PROP_X - (0 if side == 'w' else 1.5), 0, A.PROP_Z); a0 = len(k.charts)
    k.charts += [dict(c_) for c_ in Q.charts]
    for it in Q.items:
        if it['tag'] == 'disc': continue
        it = dict(it, chart=it['chart'] + a0, part=pb, tag='', sg=it['sg'] + 5000); key = 'P' if 'P' in it else 'V'; V = it[key].reshape(-1, 3).copy()
        if it['tag'] == '' and np.hypot(V[:, 1], V[:, 2]).max() > 20:
            e = V[np.hypot(V[:, 1], V[:, 2]).argmax()]; b = int(round(np.degrees(np.arctan2(e[2], e[1])) / 90)) % 4; rad = np.hypot(V[:, 1], V[:, 2]); bend = (22, 9, 30, 13)[b]; f = np.clip(rad / A.PROP_R - .3, 0, 1)
            if b == 0: sc = np.where(rad > .62 * A.PROP_R, .62 * A.PROP_R / rad, 1); V[:, 1:] *= sc[:, None]; V[:, 0] += r.normal(size=len(V)) * .8 * (sc < 1)
            V[:, 0] -= bend * 2.4 * f ** 1.6; V[:, 1:] *= (1 - .22 * f ** 1.5 * (bend > 15))[:, None]
        it[key] = (V @ R0.T + hub).reshape(it[key].shape); k.items.append(it)
    k._sg += 9000; bits(k, pi, (x1 - 100, 0, 22), (24, 32, 3), 8, 6); return k, place(k, geo.euler(0, 11, 14))


MAKE = dict(wreck_tail=tail, wreck_wing=wing_, wreck_engine=engine)
