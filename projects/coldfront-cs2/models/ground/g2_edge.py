"""g2_edge.py: the built edges of streets and yards as one picture of 26 rows: kerbs, gutters, edge courses, border stones, slab edge, tar joint, quay coping. Layers edge and edge_worn (same stones: salted, dirty, chipped more).

The picture lies on strips of geometry: u runs along the line, 512 u a picture, v across. Only edge() needs gtex (numba, scipy, opencv); the tables below need numpy alone, so seams.py can import this file on any machine.
  ROWS[name] = (v0, v1, width in units)   v0 is the street side; v counts pictures down from the top row. 3.5 u between rows continue each row's border
  JOINTS[name] = places of the cross joints along u in units, 0 first: cut or stretch a strip there and no stone is halved (gutter_*, course2*: those of the row at the street)
  SAME[name] = rows that may follow each other along a long street: at u = 0 they all have the same height
Kerb rows across: 0..8 face from the foot up, 8..9 bevel, 9..21 top. Kerb, border and quay: pale granite, sawn and bush hammered inside a smooth margin; one stone in four is pointed by hand, one in six is of a darker quarry.
Gutters and courses are the setts of g2_setts.py and have its mean colour, the slab edge has that of g2_slab.py.
AI-generated for skink52. Rendered in software, not seen in CS2."""
import math, zlib
import numpy as np
U, GAP, BOND = 512.0, 3.5, 4.6                                # BOND: the stone of a second course that lies across u = 0 is the same in every row, 2 x 4.6 u long, so rows may change at u = 0
# name: width, kind, courses, stones in 512 u, shortest and longest stone
SPEC = {'kerb_a': (21, 'kerb', 1, 13, 36, 44), 'kerb_b': (21, 'kerb', 1, 13, 36, 44), 'kerb_c': (21, 'kerb', 1, 13, 36, 44), 'kerb_d': (21, 'kerb', 1, 13, 36, 44), 'kerb_e': (21, 'kerb', 1, 13, 36, 44), 'kerb_r': (21, 'kerb', 1, 37, 12, 16), 'kerb_r2': (21, 'kerb', 1, 36, 12, 16),
    'gutter_a': (21, 'gutter', 3, 58, 6.6, 11.5), 'gutter_b': (21, 'gutter', 3, 57, 6.6, 11.5), 'gutter_c': (21, 'gutter', 3, 59, 6.6, 11.5), 'gutter_d': (21, 'gutter', 3, 58, 6.6, 11.5),
    'course_a': (9, 'sett', 1, 45, 9, 14), 'course_b': (9, 'sett', 1, 46, 9, 14), 'course_c': (9, 'sett', 1, 44, 9, 14), 'course_d': (9, 'sett', 1, 45, 9, 14), 'course2': (17, 'sett', 2, 46, 8.5, 14), 'course2_b': (17, 'sett', 2, 45, 8.5, 14),
    'border_a': (13, 'border', 1, 15, 30, 40), 'border_b': (13, 'border', 1, 14, 32, 40), 'border_c': (13, 'border', 1, 15, 30, 40), 'border_d': (13, 'border', 1, 14, 32, 40), 'slabedge': (14, 'slab', 1, 4, 110, 146), 'slabedge_b': (14, 'slab', 1, 4, 110, 146), 'tar': (5, 'tar', 0, 0, 0, 0), 'tar_b': (5, 'tar', 0, 0, 0, 0), 'quay': (26, 'quay', 1, 9, 50, 60)}
SAME = {k: [q for q in SPEC if SPEC[q][:3] == SPEC[k][:3] and (q[:6] == 'kerb_r') == (k[:6] == 'kerb_r')] for k in SPEC}
LEAD = {k: next(q for q in SPEC if SPEC[q][:3] == SPEC[k][:3]) for k in SPEC}                  # the row whose ends at u = 0 the others of its kind copy
CRACKED = ('kerb_d', 'border_b', 'slabedge', 'quay')                                          # rows with one stone broken through
CRAMPS = (1, 3, 7)                                                                            # joints of the quay with an iron cramp


def _alike(c):
    """how well the joints of a row fit those of the same row moved along (0..1): a low number shows no repeat"""
    a = np.bincount(np.mod(np.round(c), U).astype(int), minlength=int(U)).astype(float); a = a + .5 * (np.roll(a, 1) + np.roll(a, -1)); r = np.fft.irfft(np.abs(np.fft.rfft(a - a.mean())) ** 2); return r[24:-24].max() / r[0]


def _cuts(name):
    """places of the joints for each course of a row, first one 0; joints of neighbouring courses stay apart"""
    w, kind, m, n, lo, hi = SPEC[name]; r = np.random.default_rng(zlib.crc32(('cut3/' + name).encode())); out = []
    for j in range(m):
        best = None
        for _ in range(400 if j else 90):
            q = r.uniform(lo, hi, n); q *= U / q.sum()
            if q.min() < lo * .97 or q.max() > hi * 1.03: continue
            c = np.r_[0, np.cumsum(q)[:-1]]
            if j % 2: c = np.r_[-BOND, BOND, BOND + np.cumsum(q[1:-1]) * (U - 2 * BOND) / q[1:].sum()]
            far = -_alike(c) if not j else np.abs((out[-1][:, None] - c[None] + U / 2) % U - U / 2).min()
            if best is None or far > best[0]: best = (far, c)
        out.append(best[1])
    return out


ROWS, CUTS, _v = {}, {}, GAP / 2
for _k, _s in SPEC.items(): ROWS[_k] = (_v / U, (_v + _s[0]) / U, float(_s[0])); CUTS[_k] = _cuts(_k); _v += _s[0] + GAP
JOINTS = {k: [round(float(q), 2) for q in c[0]] if c else [0.0] for k, c in CUTS.items()}
assert _v <= U + GAP / 2, _v

# stone kinds: colour, share, strength of the crystals, roughness
DRESSED = [('#8b8880', .32, 1.0, .74), ('#938f86', .24, 1.1, .75), ('#83807a', .24, .9, .73), ('#8d877c', .12, 1.0, .75), ('#7b7974', .08, .8, .72)]
SETT = [('#4e4e4c', .30, .8, .56), ('#555450', .27, .9, .61), ('#595751', .21, 1.1, .64), ('#5e5b56', .10, 1.2, .66), ('#525250', .08, .7, .60), ('#54524c', .04, .9, .66)]
GRANITE = {0: '7B7871', 1: '7A7872'}                          # mean colour of the dressed stones with their joints: edge, edge_worn


def _scoops(t, h, m, pid, L, wx, wy, f):
    """breaks shells off the stones' edges: a hard upper lip, then a hollow face that falls towards the edge. L = (u, v from the top, half length, half width across, turn, depth, fresh 0..1, stone). h goes down, m gets the freshness of the break (-1 where none)"""
    N, S = t.N, t.S
    for x, v, a, b, an, dep, fr, k in L:
        R = max(a, b) * 1.3 + .5; i = np.arange(int((v - R) * S), int((v + R) * S) + 2); j = np.arange(int((x - R) * S), int((x + R) * S) + 2); ix = np.ix_(i % N, j % N); X = (j[None] + .5) / S - x + wx[ix] * .30 * min(a, 1.3); Y = (i[:, None] + .5) / S - v + wy[ix] * .26 * min(b, 1.2); c, s = math.cos(an), math.sin(an)
        p, q = np.abs(X * c + Y * s) / a, np.abs(-X * s + Y * c) / b; r = np.maximum(q + .30 * p * p, p); cut = dep * (.20 + .80 * np.clip(1 - r, 0, 1) ** .8) * np.clip((1 - r) * min(a, b) * S / 1.6, 0, 1) * (1 + .14 * f[ix]); on = (r < 1) & (pid[ix] == k); h[ix] -= np.where(on, cut, 0); m[ix] = np.where(on & (cut > .05), fr, m[ix])


def edge():
    from gtex import T, F, C, ss, sat, mix, desat
    from setts import quad_inset
    import g2_table as TB
    t = T(U, 2048, 'edge3'); N, S = t.N, t.S; r = t.rng('edge'); names = list(SPEC); place = {k: i for i, k in enumerate(names)}
    # ---- which row a texel belongs to; `near`: the texel of the row that it repeats (the 3.5 u between rows); `src`: the same place in the leading row
    row, near, src = np.zeros(N, int), np.zeros(N, int), np.arange(N); g = round(GAP * S / 2); top_ = {k: round(ROWS[k][0] * N) for k in names}
    for i, k in enumerate(names): a, b = top_[k], round(ROWS[k][1] * N); q = np.arange(max(a - g, 0), N if i == len(names) - 1 else b + g); row[q] = i; near[q] = np.clip(q, a, b - 1); src[q] = np.clip(q - a + top_[LEAD[k]], 0, N - 1)
    row = np.broadcast_to(row[:, None], (N, N)); w = U - t.y - np.array([ROWS[k][0] * U for k in names], F)[row]; W = np.array([SPEC[k][0] for k in names], F)[row]; du = np.abs((np.arange(N) + .5) / S - U * (np.arange(N) >= N / 2)); kind = np.array([SPEC[k][1] for k in names])
    kerb, gut, sett, bord, slab, tar, quay = (np.isin(kind, [k])[row] for k in ('kerb', 'gutter', 'sett', 'border', 'slab', 'tar', 'quay')); dres = kerb | bord | quay; small = gut | sett
    def tie(f, a=.8, b=3.2): j = np.nonzero(du < b)[0]; k = ss(a, b, du[j]).astype(F); f = f.copy(); f[:, j] = f[src][:, j] * (1 - k) + f[:, j] * k; return f        # all rows of a kind are equal at u = 0
    memo = {}
    def nz(*a, **k):
        if a[0] not in memo: memo[a[0]] = tie(t.noise(*a, **k))
        return memo[a[0]]
    gn = lambda *a: tie(t.grain(*a))
    f0, f1, f2, f3, mid, big = nz('f0', 3, 9, 1.4), nz('f1', 1.2, 5, 1.2), nz('f2', .5, 1.7, .8), gn('f3', .14), nz('mid', 2, 14, 1.1), nz('big', 14, 70, 1.0); gr = .7 * nz('grit', .5, 1.8, .7) + .5 * f3
    # ---- the stones: outlines in units, y up
    P, info, lead = [], [], []
    for i, k in enumerate(names):
        wd, kd, m, n, lo, hi = SPEC[k]; v0 = ROWS[k][0] * U; dr = kd in ('kerb', 'border', 'quay'); z_, s_, (j0, j1) = (.16, .22, (.24, .46)) if dr else (.18, .30, (.22, .42)) if kd != 'slab' else (0, 0, (.35, .35))
        for c, q in enumerate(CUTS[k]):
            e = np.r_[q, q[0] + U]; a, b = c * wd / m, (c + 1) * wd / m; rt = t.rng('tie', LEAD[k], c); rf = t.rng('free', k, c); sk = rf.normal(0, s_, len(q)); ends = rt.normal(0, s_, 2); sk[0] = ends[0]
            if c % 2: sk[1] = ends[1]
            sk = np.r_[sk, sk[0]]; first = len(P); tied = {0: rt.random(12), len(q) - 1: rt.random(12)}
            for j in range(len(q)):
                x = tied.get(j, rf.random(12)); jt = j0 + (j1 - j0) * x[:4]; z = z_ * 2 * (x[4:8] - .5) * 1.5; top, bot = a, b
                if kd == 'kerb': top = -1.7
                elif kd == 'slab': top, bot = 1.3, wd + 1.7
                elif c == 0: top = a - .30 + .9 * (x[8] - .5)                              # the outer edge of a row cuts some heads and leaves some joint: no ruled line for the snow
                if kd != 'slab' and c == m - 1 and kd != 'gutter': bot = b + .30 + .9 * (x[9] - .5)
                p = np.array([(e[j] - sk[j], v0 + top + z[0]), (e[j + 1] - sk[j + 1], v0 + top + z[1]), (e[j + 1] + sk[j + 1], v0 + bot + z[2]), (e[j] + sk[j], v0 + bot + z[3])]); p[:, 1] = U - p[:, 1]; lead.append((LEAD[k], c, 0 if j == 0 else -1) if j in tied else None); P.append(quad_inset(p, jt)); info.append((i, dr, kd, e[j], e[j + 1], top, bot, v0, c, j, len(q)))
    n = len(P); dr = np.array([q[1] for q in info]); kd = np.array([q[2] for q in info]); sl = kd == 'slab'; L = np.array([q[4] - q[3] for q in info]); at_ = {(names[q[0]], q[8], z): k for k, q in enumerate(info) for z in ((0,) if q[9] == 0 else ()) + ((-1,) if q[9] == q[10] - 1 else ())}; boss = np.array([at_[q] if q else k for k, q in enumerate(lead)])
    own = lambda a: np.asarray(a, float)[boss]                                             # the stones beside u = 0 have the shape of those of the leading row
    def few(every, key):
        """one stone in `every`, spread evenly along each row"""
        q = t.rng(key); o = np.zeros(n, bool); st = np.array([k for k in range(n) if dr[k]]); pos = np.array([info[k][9] for k in st]); rw = np.array([info[k][0] for k in st])
        for i in np.unique(rw):
            m = st[rw == i]; x = q.uniform(0, every)
            while x < len(m) - .5: o[m[int(x)]] = True; x += every * q.uniform(.72, 1.28)
        return o
    wn = np.stack([nz('wx', .5, 5, 1.2), nz('wy', .5, 5, 1.2)], -1); I = t.stones(P, own(np.where(dr, .30, np.where(sl, .15, .26)) * r.uniform(.6, 1.5, n)), own(np.where(dr, .085, np.where(sl, .06, .09)) * r.uniform(.6, 1.5, n)), wn); d, lx, ly, I = np.maximum(I['d'], -2.0), I['lx'], I['ly'], I['id']; on = lambda a: np.asarray(a, F)[I]
    # ---- height: 0 = a stone's face. Dressed: smooth margin of about an inch, inside it bush hammered or pointed in furrows
    arris = np.where(kerb, np.abs(w - 8.5) - .5, np.where(quay, np.abs(w - 25), 9.)).astype(F); dm = np.minimum(d, arris); pointed, dark = few(4, 'pt'), few(6, 'dk'); way = on(r.random(n) < .5) > 0
    furrow = .5 - 1.5 * ss(.1, 1.5, np.where(way, nz('pk1', .7, 2.6, .2, ax=3.2, ang=58), nz('pk2', .7, 2.6, .2, ax=3.2, ang=-52))); bush = np.clip(nz('bush', .5, 1.25, .1), -2.2, 1.6); marg = ss(1.0, 1.35, dm + .10 * f1) * on(own(r.choice([.5, .8, 1, 1.15], n))); pt = on(pointed); hammer = np.where(pt > 0, furrow, bush) * marg
    smooth = np.where(pt > 0, .060 * furrow, .045 * bush - .035) * marg + .012 * f2 + .030 * mid * ss(0, 3, dm)
    # setts: split heads of a few flat facets on a low dome, as in g2_setts.py
    face = np.full(d.shape, 9, F); flat = r.random(n) < .3
    for k in range(4): a = k * math.pi / 2 + r.uniform(-.6, .6, n) + .5; m = r.uniform(.03, .17, n) * np.where(flat, .35, 1); face = np.minimum(face, on(own(r.uniform(.12, .40, n))) - lx * on(own(m * np.cos(a))) - ly * on(own(m * np.sin(a))))
    dome = .28 - on(own(np.where(kd == 'gutter', .015, .010))) * (lx ** 2 * .7 + 1.2 * ly ** 2); head = np.minimum(face, dome + .06) * .75 + dome * .25 + on(own(r.uniform(.6, 1.4, n))) * (.024 * f0 + .024 * f1 + .028 * f2) + .012 * f3
    broom = nz('broom', .7, 30, .5, ax=22, ang=90) * (.65 + .3 * ss(-1, 1, big)); skin = .026 * broom + .02 * f1 + .05 * mid
    sunk = own(np.where(dr, np.clip(r.normal(0, .14, n), -.25, .25), np.where(sl, 0, np.minimum(r.normal(0, .10, n) - (r.random(n) < .05) * .3, .2)))); h = on(sunk) + lx * on(own(r.normal(0, 1, n) * np.where(dr, .006, .024) * ~sl)) + ly * on(own(np.clip(r.normal(0, 1, n), -1.5, 1.5) * np.where(dr, .008, .026) * ~sl))
    q = sat(d / on(own(np.where(dr, .8, np.where(sl, .35, .42)) * r.uniform(.6, 1.35, n)))); h = h + np.where(dres, smooth, np.where(slab, skin, head)) - np.where(dres, .8, .9) * (1 - np.sqrt(np.maximum(1 - (1 - q) ** 2, 0)))
    h = h + np.where(kerb, np.where(w < 8, -.40 * (1 - w / 8) ** 2, -.34 * ss(12, 21, w)), 0) + .10 * dres * np.clip(big, -2, 1) + np.where(quay, .25 * (w / 26) - .1, 0); h = (h - .10 * ss(3.2, 0, np.abs(w - 8.6)) * kerb * ss(-.6, 1.4, nz('wear', 3, 22, 1.2))).astype(F)
    # ---- breaks: along the arris, at the ends of the stones, at their backs. Nearly all are old and grey
    def breaks(key, many, big_):
        q = t.rng('br', key); out = []
        for k, (i, dk, kk, u0, u1, a, b, v0, c, j, _) in enumerate(info):
            l = u1 - u0
            for _ in range(q.poisson(many * (l / 9 if dk else l / 7 if kk == 'slab' else .55))):
                sz = min(.55 * math.exp(abs(q.normal(0, .60))) * big_, 1.7 if l > 20 else 1.3); e = q.random(); lo, hi = max(a, 1), b - .3
                if kk == 'slab': x, y, an = (q.choice([u0 + .4, u1 - .4]) if e < .2 else q.uniform(u0, u1)), v0 + a + q.uniform(0, .3), 0; sz *= 1.25
                elif kk == 'kerb' and e < .40: x, y, an = q.uniform(u0, u1), v0 + q.normal(8.5, .7), 0
                elif e < .78: x, y, an = (u0 + .4 if q.random() < .5 else u1 - .4), v0 + (q.uniform(lo, hi) if q.random() < .5 else 8.6 if kk == 'kerb' else q.choice([a + .3, b - .3]) if kk != 'quay' else 25), math.pi / 2
                elif kk == 'kerb': continue
                else: x, y, an = q.uniform(u0, u1), v0 + q.choice([a + .3, b - .3]), 0
                if min(x, U - x) < 4.5 and not (kk == 'slab' and e < .2): continue
                out.append((x, y, sz * q.uniform(1.2, 2.3), sz * q.uniform(.6, 1.0), an + q.normal(0, .18), min(sz * q.uniform(.5, .8), q.uniform(.6, .9)), q.random() * .35, k))
        for i in range(len(names)):                                                        # at most one fresh one in a row
            m = [z for z, b in enumerate(out) if info[b[7]][0] == i and dr[b[7]] and b[2] > 1.2]
            if m and q.random() < .5: z = q.choice(m); out[z] = out[z][:6] + (1.0, out[z][7])
        return out
    wx, wy = t.noise('cx', 2, 7, 1.6), t.noise('cy', 2, 7, 1.6); chip = np.full((N, N), -1, F); _scoops(t, h, chip, I, breaks('a', .50, 1.5), wx, wy, f1); h2, chip2 = h.copy(), chip.copy(); _scoops(t, h2, chip2, I, breaks('b', .50, 1.9), wx, wy, f1)
    # one stone in some rows is broken through: straight pieces with corners, the halves no longer level
    q = t.rng('crack'); cr, step = [], np.zeros_like(h)
    for k in names:
        if k not in CRACKED: continue
        m = [z for z, s in enumerate(info) if s[0] == place[k] and s[9] not in (0, s[10] - 1)]; z = m[q.integers(len(m))]; i, _, kk, u0, u1, a, b, v0 = info[z][:8]; x = q.uniform(u0 + .3 * (u1 - u0), u0 + .7 * (u1 - u0)); lean = q.choice([-1, 1]) * q.uniform(1.2, 2.6); vs = np.array([a, a + .28 * (b - a), a + .62 * (b - a), b]); xs = x + lean * np.array([-1, .1, .2, 1]) + q.normal(0, .5, 4); cr.append([(X, U - v0 - V) for X, V in zip(xs, vs)]); step += np.where(I == z, np.where(t.x > np.interp(w[:, 0], vs, xs)[:, None], .05, -.05), 0)
    cw = .30 + .30 * ss(.2, 1.4, f1 + .5 * f2); ck = ss(cw + .18, cw - .12, t.lines(cr, 4) + .05 * f2); h += step - .40 * ck; h2 += step * 1.4 - .50 * ck
    # slab: where the skin is gone and the gravel of the concrete stands free
    gD, gI, _, ga = t.pebbles('agg', 110000, 1.35, .35, aspect=(.62, 1), z=(-.5, .12), high=.55, sq=(1.8, 3.4), where=slab[:, :].astype(F)); gH = np.maximum(gD, 0); q = t.rng('ag'); gc = (np.stack([C(c) for c in ('#77736a', '#8a857a', '#69655d', '#96917f', '#7f776a')])[q.integers(0, 5, len(ga))] * np.exp(q.normal(0, .08, (len(ga), 1)))).astype(F)[np.maximum(gI, 0)]
    # tyre scrapes: a few groups of short, sloping strokes, each on one stone; rubber with pale scratches in it
    def strokes(key, stones, pale):
        q = t.rng(key); o = []
        for k in stones:
            i, _, _, u0, u1, a, b, v0 = info[k][:8]; l = min(q.uniform(15, 40), u1 - u0 - 3); x0 = q.uniform(u0 + 1.5, u1 - 1.5 - l); y0 = q.uniform(5.4, 8.2); sl_ = math.tan(math.radians(q.uniform(2, 6))) * q.choice([-1, 1])
            for z in range(q.integers(2, 5)): a_ = x0 + q.uniform(0, .45) * l; b_ = a_ + q.uniform(.35, .55) * l; y = y0 + q.normal(0, .75); y = np.clip(y, 4.2, 9.4); o.append([(X, U - v0 - y - sl_ * (X - x0 - l / 2) + q.normal(0, .05)) for X in np.linspace(a_, b_, 5)])
        return o
    hit = few(3.1, 'hit') & (kd == 'kerb') & np.array([q[9] not in (0, q[10] - 1) for q in info]); hs = np.nonzero(hit)[0]; fade = nz('fd', 1.5, 9, 1, ax=3); rd = t.lines(strokes('rub', hs, 0), 4); rub = ss(.62, .10, rd + .10 * f2 - .12 * fade) * ss(-1.0, .5, fade + .4 * gr) * kerb; smear = ss(3.2, .3, rd) * .20 * ss(-.8, 1, fade) * kerb; scr = ss(.42, .12, t.lines(strokes('scr', hs, 1), 4) + .06 * f2) * ss(-.2, .7, nz('fs', 1, 6, .8, ax=3)) * kerb
    # ---- colour of the stones
    pick = lambda K: r.choice(len(K), n, p=np.array([k[1] for k in K]) / sum(k[1] for k in K)); nd = len(DRESSED); one = np.array([q[8] % 2 == 1 and q[9] == 0 for q in info]); tone = np.where(dr, np.clip(r.normal(0, .075, n), -.13, .13) - dark * r.uniform(.20, .28, n), np.where(sl, r.normal(0, .02, n), np.clip(r.normal(0, .085, n), -.16, .16))); tone[one] = 0; idx = np.where(dr, pick(DRESSED), nd + pick(SETT)); idx[one] = nd
    pal = np.stack([C(k[0]) for k in DRESSED + SETT]); val = np.exp(tone) * pal[idx].mean(1)
    for i, k in enumerate(names):                                                          # of many orders of a row's long stones the one that is least like itself moved along
        m = np.array([z for z, s in enumerate(info) if s[0] == i and dr[z]]); best = None
        if not len(m): continue
        bin_ = np.searchsorted([info[z][3] for z in m], np.arange(0, U, 2) + .5, 'right') - 1
        for _ in range(60): o = r.permutation(len(m)); a = np.fft.rfft((lambda x: x - x.mean())(val[m[o]][bin_])); a = np.fft.irfft(np.abs(a) ** 2); best = min(best or (9, 0), (a[10:-10].max() / a[0], list(o)))
        o = m[best[1]]; idx[m], tone[m], dark[m] = idx[o], tone[o], dark[o]
    con, glo = (on(np.array([k[z] for k in DRESSED + SETT])[idx]) for z in (2, 3)); cs = desat(pal, .6)[idx] * np.exp(tone)[:, None] * (1 + np.stack([r.normal(0, .005, n) - .008 * dark, np.zeros(n), r.normal(0, .007, n) + .014 * dark], 1))
    feld, mica, spar = nz('feld', .5, 1.5, .2), nz('mica', .5, 1.2, .1), nz('spar', .55, 1.5, .2); cd = on(cs)[..., :] * np.clip(1 + con * (.075 * np.clip(feld, -2, 2) - .20 * ss(1.35, 2.2, mica)) + .035 * f1 + .05 * mid + np.where(pt > 0, .085, .055) * hammer, .45, 1.6)[..., None]
    ct = on(cs)[..., :] * np.clip(1 + con * (.10 * np.clip(f3, -2, 2.2) + .26 * ss(.9, 1.7, spar) - .28 * ss(.9, 1.7, mica)) + .025 * f1, .5, 1.6)[..., None]; cc = C('#98958d') * np.exp(.022 * broom + .03 * f3 + .035 * f1 + .045 * mid + .5 * on(tone))[..., None]
    g = {k: v for k, v in locals().items() if k != 'g'}; out = {}
    for worn, k in enumerate(('edge', 'edge_worn')): out[k] = _finish(g, h2 if worn else h, chip2 if worn else chip, worn, {'small': [TB.COLOUR['sett'], TB.COLOUR['sett_worn']], 'slab': [TB.COLOUR['slab'], TB.COLOUR['slab_worn']]})
    return out


def _finish(g, h, chip, worn, like):
    """one layer from the laid stones: what lies between them, dirt, tar, iron, salt"""
    from gtex import F, C, ss, sat, mix, desat
    t, nz, tie, near, w, W, d, f0, f1, f2, f3, mid, big, gr, kerb, gut, sett, slab, tar, quay, dres, small, ck, rub, scr, smear, con, glo, hammer, broom = [g[k] for k in 't nz tie near w W d f0 f1 f2 f3 mid big gr kerb gut sett slab tar quay dres small ck rub scr smear con glo hammer broom'.split()]; U_ = t.U
    wob = nz('heap', 3, 12, 1.0); run = nz('run', 1, 24, 1.3, ax=3, ang=90); low = np.where(slab, .5 + .25 * big, ss(-.5, 1.2, mid + .5 * big)); rim = 1 - ss(.05, .9, d); soil = mix(C('#322f28'), C('#413c33'), sat(.5 + .3 * big)) * np.exp(.16 * mid + .13 * gr)[..., None]
    # ---- slab: skin, bare gravel, pits
    bare = np.maximum(ss(.55, 1.35, .22 * big + .6 * mid + .40 * f1 + .10 * broom + .30 * worn), ss(-.5, 0, chip)) * slab; pore = ss(2.0, 2.9, nz('pore', .9, 2.2, .3) + .25 * f1) * slab; up = ss(-.02, .10, g['gH'] - .05 + .05 * f1) * bare; h = h + np.where(slab, (g['gH'] * .55 - .07 - .026 * broom) * bare - .12 * pore * (1 - bare), 0)
    # ---- between the stones: dirt and grit; it heaps up over the rows' outer borders in places
    edge_ = np.where(kerb, W - w, np.where(gut, w, np.minimum(w, W - w))); heap = np.exp(-np.maximum(edge_, 0) / 1.1) * ss(-.3, 1.5, wob) * ~(tar | slab); fill = np.where(dres, -.60, np.where(slab, -.46, -.70)) + .07 * mid + .04 * big + .06 * gr + .50 * heap; fill = fill - 1.6 * ss(.3, .9, d - .9 * heap) * ~small; fill = np.where(gut, fill + .12 * low * (1 - np.abs(w / 10.5 - 1)), fill); dish = np.where(gut, -.85 * (1 - np.abs(w / 10.5 - 1) ** 2.2), 0).astype(F)
    soft = np.where(tar, 1, ss(-.05, .05, fill - h)); H = np.maximum(h, fill)
    # ---- setts: as g2_setts.py, so that gutter and street are one
    crown = ss(-.12, .30, h); relief = (1.3 * np.clip(H - t.blur(H, .6), -.12, .10) - .7 * np.clip(t.blur(H, 1.8) - H, 0, .3))[..., None]; cs = g['ct'] * (1 - .22 * rim + .10 * crown)[..., None]; br = ss(-.02, .05, chip) * (chip >= 0); cs = mix(cs, desat(cs, .7) * 1.20, .7 * br) * (1 + relief); silt = np.where(gut, ss(.75, .15, np.abs(w / 10.5 - 1) + .2 * mid), 0); cs = mix(cs, soil, sat((.06 + .05 * mid + .04 * big) * (1.3 - crown) + .25 * rim + .16 * silt * (1.2 - crown)))
    rs = glo + .05 * f2 - .06 * crown + .08 * rim + .06 * br
    # ---- dressed stones: dirt rises from the foot, the arris is rubbed, tyres leave rubber
    foot = np.where(kerb, ss(5.5, -.6, w + .5 * mid + .3 * f1 + .6 * run), 0); back = np.where(kerb, ss(18.6, 21.8, w + .5 * mid + .3 * f1 + .3 * wob), 0); pol = kerb * np.exp(-((w - 8.7) / .8) ** 2) * sat(.45 + .5 * mid) * (1 - br); cd = g['cd'] * (1 - .24 * rim + .20 * pol)[..., None]; rd = glo + .03 * f2 + .03 * hammer - .12 * pol
    lip = np.clip((t.blur(H, .5) - H) / .16, -1, 1.4) * br; cd = np.where(chip[..., None] >= 0, cd * (1.0 + .22 * np.maximum(chip, 0) + .07 * f2 - .07 * lip)[..., None], cd); rd = np.where(chip >= 0, .86, rd); cd = mix(cd, C('#282624') * np.exp(.12 * f2)[..., None], sat(rub * .52 + smear) * (1 - .6 * br)); cd = mix(cd, desat(g['cd'], .6) * 1.30, scr * .65); rd = rd - .10 * rub
    cd = cd * (1 + .8 * relief * (1 - .75 * br[..., None])); cd = mix(cd, soil * 1.15, sat((.08 + .14 * low + .28 * rim) * (1 + .4 * worn) + .74 * foot + .50 * back + .9 * ck)); rd = mix(rd, .93, .7 * foot + .4 * rim); lich = ss(1.7, 2.6, nz('lich', 2, 9, 1) + .25 * gr) * (1 - kerb * (w < 9.5)); cd = mix(cd, C('#8f9286') * np.exp(.1 * gr)[..., None], lich * .28 * (1 - rub))
    # ---- concrete
    cc = g['cc'] * (1 - .35 * pore * (1 - bare))[..., None]; sand = C('#8b877d') * np.exp(.07 * f3 + .05 * f1)[..., None]; cc = mix(cc, mix(sand, g['gc'] * 1.25, up), bare) * (1 + relief); cc = mix(cc, cc * np.array([.62, .59, .53], F), sat(.5 * np.exp(-np.maximum(np.minimum(d, w - 1.4), 0) / (2.2 + 1.5 * sat(mid + .5))) + .16 * ss(.2, 1.8, .6 * mid + .5 * big))); cc = mix(cc, soil, .85 * ck)
    col = np.where(small[..., None], cs, np.where(dres[..., None], cd, cc)); ro = np.where(small, rs, np.where(dres, rd, .80 + .04 * bare + .02 * f1)); moss = ss(.8, 1.6, nz('moss', 4, 26, 1.1) + .3 * gr); grit = mix(soil, C('#5f5d57') * np.exp(.14 * f3)[..., None], .42 * ss(.9, 1.5, nz('gt', .6, 1.6, .2))); grit = mix(grit, C('#3b3c25') * np.exp(.3 * gr)[..., None], moss * (.45 - .35 * worn)); col = mix(col, grit, soft)
    col = col * (1 - .28 * np.exp(-((fill - h) / .09) ** 2) * (d < .7) * ~tar)[..., None]; ro = mix(ro, .92 + .03 * gr, soft)
    # ---- tar: a poured, wobbling bead between asphalt and stone, or on the street side of the slab
    cen = np.where(slab, .55, 2.5) + .34 * nz('tc', 5, 60, 1.2) + .10 * f1; half = np.where(slab, .95, 1.25) * (1 + .20 * nz('th', 2, 24, 1)); k = np.abs(w - cen) / half; bead = ss(1.06, .92, k + .04 * f2) * (slab | tar) * (1 - ss(1.5, 2.2, nz('gap', 3, 24, 1.1)) * (.6 + .4 * worn)); agg = nz('agg', .6, 2.2, .3)
    side = np.where((w < cen)[..., None], C('#4d4d4d') * np.exp(.05 * agg + .05 * gr)[..., None], soil * 1.25); col = np.where(tar[..., None], side, col); H = np.where(tar, -.25 + .10 * agg * (w < cen) + .05 * gr, H); H = mix(H, -.12 + .22 * np.sqrt(np.maximum(1 - k * k, 0)) + .03 * f1, bead); col = mix(col, C('#232222') * np.exp(.08 * f1)[..., None], bead); col = mix(col, soil * 1.2, bead * ss(.9, 1.8, mid + .5 * gr) * .7); ro = mix(ro, .46 + .06 * f2, bead)
    # ---- dog cramps of the quay: a pocket cut in both stones, lead poured round a sunk iron bar whose ends are turned down; rust runs to the water side
    for i in CRAMPS:
        dx = (t.x - CUTS['quay'][0][i] + U_ / 2) % U_ - U_ / 2; dv = w - 12.2 - .3 * (i % 3) - .03 * i * dx; ax = np.abs(dx); box = np.maximum(ax - 3.1, 0); pk = np.where(ax > 2, np.hypot(np.maximum(ax - 2.55, 0), dv) - .85, np.abs(dv) - .60) + .05 * f1; bar = np.maximum(ax - 2.9, np.abs(dv) - np.where(ax > 2.1, .46, .30)) + .03 * f1; pocket, iron = ss(.10, -.10, pk) * quay, ss(.10, -.10, bar) * quay
        H = mix(H, -.34 + .03 * f2, pocket); H = mix(H, -.22 - .12 * ss(2.1, 2.9, ax) + .03 * f2, iron); col = mix(col, C('#55565a' if i != 7 else '#6b675e') * np.exp(.07 * f2 + .06 * f1)[..., None], pocket); col = mix(col, C('#3a2e27') * np.exp(.16 * f2 + .12 * f1)[..., None], iron); ro = mix(ro, .80, pocket); col = mix(col, col * np.array([.96, .76, .58], F), .55 * quay * np.exp(-(ax / 2.6) ** 2) * ss(-.2, .8, dv) * ss(13, 2, dv + 1.5 * run) * sat(.55 + .35 * run) * (1 - .6 * iron))
    if worn:                                                                             # salt dries in a broken line along half of the joints and as a thin veil at the kerb's foot; the other joints stay wet and dark
        sn = nz('salt', 3, 34, 1.2); line = ss(.62, .30, np.abs(d + .05) + .12 * f1) * ss(.05, .9, sn + .35 * gr) * small; col = mix(col, C('#a3a29c') * np.exp(.10 * gr)[..., None], .46 * line); ro = np.maximum(ro, .92 * line); col = mix(col, C('#8c8b86') * np.ones_like(col), .05 * small * (1 - soft) * ss(-1, 1.5, sn))
        rimd = ss(.02, .25, d) * ss(1.5, .4, d + .25 * f1); veil = (.34 * rimd * ss(-.3, .9, sn + .2 * gr) + .42 * kerb * np.exp(-((w - 3.3 - .8 * mid) / 1.0) ** 2) * ss(-.6, 1, sn) + .18 * ss(.2, 1.9, .7 * sn + .5 * gr) + .22 * kerb * ss(-.6, 1.6, .6 * run + sn) * ss(9, 5, w) * ss(.4, 2.6, w)) * (dres | slab) * (1 - soft) * (1 - .7 * rub) * (1 - ck); col = mix(col, C('#b4b3ad') * np.exp(.09 * gr)[..., None], sat(veil) * .8); ro = np.maximum(ro, .92 * sat(veil * 1.5))
    H = tie((H + dish).astype(F), .3, 1.4)[near]; col = col[near]; ro = ro[near]; stone = slab & (w > 5)
    for m, c in ((small, C('#' + like['small'][0]) * (1 - .35 * worn) + C('#' + like['small'][1]) * .35 * worn), (slab, C('#' + like['slab'][worn]) * .97), (dres, C('#' + GRANITE[worn]))): m, q = m[near], (stone if m is slab else m)[near]; col = np.where(m[..., None], col * (c / col[q].mean(0)), col)
    ao = t.ao(H, k=1.0); ao = mix(ao, np.ones_like(ao), .55 * br * dres); nr = np.where(small[..., None], t.normal(H, 1.4), t.normal(H, 1.2))[near]; return dict(unit=512, col=np.clip(col, .004, .8).astype(F), nrm=nr, rough=np.clip(ro, .32, .97).astype(F), h=H, ao=ao[near])


if __name__ == '__main__':
    for k in ROWS: print('%-10s v %.5f %.5f  %4.0f u  joints %s' % (k, *ROWS[k], ' '.join('%g' % q for q in JOINTS[k][:8])))
