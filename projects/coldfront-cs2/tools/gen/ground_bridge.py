"""ground_bridge.py: the salt bridge (stone, one main arch for men, a blind flood arch on each side, hump, parapets with coping), the mill weir and other plank walks.

  bridge(C, b)   b = an item of `bridges`; the measures of the arch come from its fields: main arch 200 u wide, sides from z -10, crown under the deck
The deck's solid boxes and the free way under the arch are the ones tools/layout_core.py measures. AI-generated (Claude) for skink52."""
import math
import numpy as np
import shapes as S
import ctx as X
import ground_mesh as M, ground_look as LK, ground_new as NW

OPEN, SPRING, NICHE = 200.0, -10.0, 9.0                   # width of the main arch, height of its sides, depth of the blind arches


def outline(ln, w): L, R = S.offsets(ln, w / 2); return S.ccw(R + L[::-1])


def put(C, shape, layer, key, smooth=None):
    """write a band with its courses along the line instead of along the world's axes"""
    v, f, m, uv = shape; p = C.P.check((v, f, m))
    if p: C.bad.append('%s: %s' % (key, p[0])); return
    tint = [(*LK.CLS['sett'][1], 1.0) if k == 'g_sett' else (1.0,) * 4 for q, k in zip(f, m) for _ in q]; blend = [(.3 if k == 'g_sett' else 0.0, 0, 0, 0) for q, k in zip(f, m) for _ in q]
    U = [[(a / T, -c / T) for a, c in q] for q, k in zip(uv, m) for T in [40.0 * X.GREY[X.MATS[k][2]][2] if C.look == 'grey' else X.MATS[k][1]]]
    import winter; w = 'g_sett' in m and winter.deck(C, v, f, m, U)                      # the deck of a stone bridge lies in snow like the street
    if w: v, f, m, U, (blend, tint) = w
    M.write(C, v, f, m, U, (blend, tint), key, layer=layer, smooth=smooth)


def bridge(C, b): (stone if b.get('tank') else planks)(C, b)


def frame(b):
    ln = [tuple(q[:2]) for q in b['line']]; L = S.cum(ln)[-1]; prof = b['z'] if isinstance(b['z'], list) else [b['z']] * 2; g = np.linspace(0, L, len(prof))
    up = .5 if b.get('kind') == 'foot' else .02                           # boards lie a finger over the path that runs up to them
    def zt(s): return float(np.interp(s, g, prof)) + up
    return ln, L, zt


def band(ln, st, off, t, lo, hi, mat, top=None):
    """solid along the line at a sideways offset, heights lo and hi at the stations st -> (verts, faces, materials, texture places in units)"""
    pts = [S.at_s(ln, s) for s in sorted(set(st))]; A, B = S.offsets(pts, off + t / 2, -(off - t / 2)); at = dict(zip(sorted(set(st)), zip(A, B))); v, f, m = [], [], []
    for s, a, b in zip(st, lo, hi): l, r = at[s]; v += [(*r, a), (*l, a), (*l, b), (*r, b)]
    uv = []; a0, a1 = off - t / 2, off + t / 2
    for i in range(len(st) - 1):
        a, b = 4 * i, 4 * i + 4; s, z = st[i], st[i + 1]
        uv += [[(a0, s), (a1, s), (a1, z), (a0, z)], [(s, lo[i]), (s, hi[i]), (z, hi[i + 1]), (z, lo[i + 1])], [(a1, s), (a0, s), (a0, z), (a1, z)], [(-s, hi[i]), (-s, lo[i]), (-z,
                lo[i + 1]), (-z, hi[i + 1])]]
        f += [[a, a + 1, b + 1, b], [a + 1, a + 2, b + 2, b + 1], [a + 2, a + 3, b + 3, b + 2], [a + 3, a, b, b + 3]]; m += [mat, mat, top or mat, mat]
    e = 4 * len(st) - 4; f += [[0, 3, 2, 1], [e, e + 1, e + 2, e + 3]]; m += [top or mat] * 2
    uv += [[(a0, lo[0]), (a0, hi[0]), (a1, hi[0]), (a1, lo[0])], [(a0, lo[-1]), (a1, lo[-1]), (a1, hi[-1]), (a0, hi[-1])]]; return v, f, m, uv


def stone(C, b):
    ln, L, zf = frame(b); rise = [max(C.surf(*q) for q in quad(ln, *e, 0, b['w'])) + .02 for e in ((0, 3), (L - 3, L))]
    def zt(s): return max(zf(s), rise[0] - s * .12, rise[1] - (L - s) * .12)            # the ends meet the street without a lip
    hw, thick, mid = b['w'] / 2, float(b.get('thick', 24)), L / 2; key = 'bridge/' + b['id']; m0, m1 = mid - OPEN / 2, mid + OPEN / 2; crown = zt(mid) - thick
    def arch(s, c=mid, w=OPEN, lo=SPRING, hi=crown): u = min(1.0, abs(s - c) / (w / 2)); return lo + (hi - lo) * math.sqrt(max(0.0, 1 - u * u))
    foot = min(C.surf(*S.at_s(ln, s)) for s in np.linspace(8, L - 8, 25)) - 24; seg = [0, L * .25, L * .5, L * .75, L]
    def stn(a, z, step=40.0): return sorted({a, z} | {s for s in seg if a < s < z} | {a + (z - a) * i / max(1, math.ceil((z - a) / step)) for i in range(1, math.ceil((z - a) / step))})
    # main arch: the vault between the two piers
    st = sorted({mid + OPEN / 2 * math.sin(math.pi / 2 * k / 9) for k in range(-9, 10)})
    put(C, band(ln, st, 0, b['w'], [arch(s) for s in st], [zt(s) for s in st], 'g_mason', top='g_sett'), 'world', key + '/deck', smooth=50)
    niche = []
    for k, (a, z) in enumerate(((0.0, m0), (m1, L))):
        st = stn(a, z); core = b['w'] - 2 * NICHE; end = 0 if k == 0 else 1
        put(C, band(ln, st, 0, core, [foot] * len(st), [zt(s) for s in st], 'g_mason', top='g_sett'), 'world', key + '/pier%d' % k)
        c = (m0 - 34 - 58) if k == 0 else (m1 + 34 + 58); w = 116.0; niche.append((c, w)); top = zt(c) - thick - 12
        for sd in (-1, 1):                                                                             # face with the blind arch in it
            sb = sorted({a, z} | {s for s in st if abs(s - c) > w / 2} | {c + w / 2 * math.sin(math.pi / 2 * i / 7) for i in range(-7, 8)})
            parts = [[s for s in sb if s <= c - w / 2 + 1e-6], [s for s in sb if c - w / 2 - 1e-6 <= s <= c + w / 2 + 1e-6], [s for s in sb if s >= c + w / 2 - 1e-6]]
            for i, q in enumerate(parts):
                if len(q) > 1: put(C, band(ln, q, sd * (hw - NICHE / 2), NICHE, [arch(s, c, w, -46.0, top) if i == 1 else foot for s in q], [zt(s) for s in q], 'g_mason', top='g_sett'),
                        'world', key + '/face%d%d%d' % (k, sd, i))
    # voussoirs, string course, parapet with coping, end posts
    for sd in (-1, 1):
        s = []
        for c, w, lo, hi in [(mid, OPEN, SPRING, crown)] + [(c, w, -46.0, zt(c) - thick - 12) for c, w in niche]:
            n = 15 if w > 150 else 9; big = 13.0 if w > 150 else 10.0; A = [math.pi * i / n for i in range(n + 1)]
            pi = [(c - (w / 2 - 1) * math.cos(t), lo + (hi - lo - 1) * math.sin(t)) for t in A]; po = [(c - (w / 2 + big) * math.cos(t), lo + (hi - lo + big * .8) * math.sin(t)) for t in A]
            s += [stone_wedge(ln, sd * (hw - 1.0), 7.0 if i % 2 else 5.6, (pi[i], pi[i + 1], po[i + 1], po[i])) for i in range(n)]
        C.mesh(C.P.merge(*s), 'detail', key + '/ring%d' % sd); st = stn(0, L)
        put(C, band(ln, st, sd * (hw + 1.0), 6.0, [zt(q) - 9 for q in st], [zt(q) - 1 for q in st], 'g_kerb'), 'detail', key + '/course%d' % sd)
        put(C, band(ln, st, sd * (hw - 6), 12.0, [zt(q) - 4 for q in st], [zt(q) + b['parapet'] - 7 for q in st], 'g_mason'), 'world', key + '/parapet%d' % sd)
        cs = stn(4, L - 4); put(C, band(ln, cs, sd * (hw - 6), 17.0, [zt(q) + b['parapet'] - 7 for q in cs], [zt(q) + b['parapet'] for q in cs], 'g_kerb'), 'detail', key + '/coping%d' % sd)
        for i in range(len(st) - 1): p = S.ccw(quad(ln, st[i], st[i + 1], sd * (hw - 6), 12)); C.solid(p, min(zt(st[i]), zt(st[i + 1])) - 4, min(zt(st[i]), zt(st[i + 1])) + b['parapet'],
                b['id'] + ' parapet')
        put(C, band(ln, st, sd * (hw - 21), 18.0, [zt(q) - 3 for q in st], [zt(q) + 6 for q in st], 'g_kerb'), 'detail', key + '/walk%d' % sd)
        for q in (9.0, L - 9.0): p = S.ccw(quad(ln, q - 11, q + 11, sd * (hw - 6), 22)); C.mesh(S.prism(p, zt(q) - 20, zt(q) + b['parapet'] + 12, 'g_mason', top='g_kerb'), 'detail',
                key + '/post%d_%d' % (sd, q > 20)); C.solid(p, zt(q) - 4, zt(q) + b['parapet'] + 12, b['id'] + ' post')
    st = S.stations(ln, 0, L, 64); parts = S.ribbon_parts([S.at_s(ln, s) for s in st], b['w'])
    for i, p in enumerate(parts): C.solid(p, min(zt(st[i]), zt(st[i + 1])) - thick, min(zt(st[i]), zt(st[i + 1])) - 2, b['id'] + ' deck')
    for a, z in ((8, m0), (m1, L - 8)):
        st = S.stations(ln, a, z, 64)
        for i, p in enumerate(S.ribbon_parts([S.at_s(ln, s) for s in st], b['w'])): C.solid(p, foot, min(zt(st[i]), zt(st[i + 1])) - thick, b['id'] + ' pier')
    C.floor(outline(ln, b['w']), lambda x, y: zt(S.arc(ln, (x, y))[0]), b['id'])


def sides(C):
    """the two sides of every filled-up bridge end: (end, side +1 left / -1 right, how far the old ground lay under the road there)"""
    for q in getattr(C, 'approach', ()):
        for sd in (-1, 1):
            p = [(q['at'][0] + q['u'][0] * s + q['n'][0] * sd * (q['hw'] + 10), q['at'][1] + q['u'][1] * s + q['n'][1] * sd * (q['hw'] + 10)) for s in (0, 24)]; yield q, sd, max(0.0, max(q['z'] - float(C._bil(C.R.sheet0, *c)) for c in p))


def cones(C, sh):
    """the falling sides of the approaches are pitched with field stones, as at every old bridge: a place of its own in the sheet, grass and snow in the joints"""
    import approach as AP
    for q, sd, drop in sides(C):
        if drop < 12 or q['foot']: continue
        at = lambda a, t: (q['at'][0] + q['u'][0] * a + q['n'][0] * sd * t, q['at'][1] + q['u'][1] * a + q['n'][1] * sd * t); w = drop / AP.SLOPE; e = min(q['e'], 150.0) + 10; r = C.rng('cone/%s%d%d' % (q['id'], q['end'], sd)); t0 = q['hw'] + AP.SHOULDER + 5; n = 6
        top = [at(-26 + (e + 26) * i / n, t0 + r.uniform(-3, 4)) for i in range(n + 1)]; low = [at(-26 + (e + 26 + .55 * w) * i / n, t0 + (w + 10) * (1 - .75 * (i / n) ** 2) + r.uniform(-7, 7)) for i in range(n + 1)]
        for i in range(n): sh.area(S.ccw([top[i], low[i], low[i + 1], top[i + 1]]), 'yard', 0)


def wings(C):
    """walls that hold the road where it comes to a stone bridge: from the end post outwards, turned away from the road, falling to a third of their height. Only on sides where the ground falls"""
    n = 0
    for q, sd, drop in sides(C):
        if drop < 10 or not q['tank']: continue
        b = next(o for o in C.d['bridges'] if o['id'] == q['id']); h = float(b['parapet']); u, v = q['u'], q['n']; c = (q['at'][0] + v[0] * sd * (q['hw'] - 4), q['at'][1] + v[1] * sd * (q['hw'] - 4)); l = min(116.0, max(64.0, q['e'] * .8)); a = math.radians(17.0) * sd; w = (u[0] * math.cos(a) - u[1] * math.sin(a), u[0] * math.sin(a) + u[1] * math.cos(a))
        ln = [(c[0] - u[0] * 2, c[1] - u[1] * 2), (c[0] + w[0] * l * .5, c[1] + w[1] * l * .5), (c[0] + w[0] * l, c[1] + w[1] * l)]; L = S.cum(ln)[-1]; st = [L * i / 5 for i in range(6)]; key = 'bridge/%s/wing%d%d' % (q['id'], q['end'], sd + 1)
        top = [q['z'] + (h - 6) - (h - 22) * LK.ss(0, 1, s / L) for s in st]; low = [min(C.surf(*k) for k in quad(ln, max(0, s - 6), min(L, s + 6), 0, 26)) - 18 for s in st]
        put(C, band(ln, st, 0, 15.0, low, top, 'g_mason'), 'world', key); put(C, band(ln, st, 0, 20.0, [z - .5 for z in top], [z + 6.5 for z in top], 'g_kerb'), 'detail', key + '/coping')
        for i in range(5): C.solid(S.ccw(quad(ln, st[i], st[i + 1], 0, 16)), min(low[i], low[i + 1]), min(top[i], top[i + 1]) + 6, q['id'] + ' wing')
        p = S.ccw(quad(ln, L - 9, L + .01, 0, 24)); e = S.at_s(ln, L); p = S.ccw([(e[0] + w[0] * i * 10 - w[1] * j * 11, e[1] + w[1] * i * 10 + w[0] * j * 11) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]); C.mesh(S.prism(p, low[-1], top[-1] + 14, 'g_mason', top='g_kerb'), 'detail', key + '/post'); C.solid(p, low[-1], top[-1] + 14, q['id'] + ' wing'); n += 1
    C.note('bridges: %d wing walls' % n)


def quad(ln, a, b, off, t):
    p, q = S.at_s(ln, max(0, a)), S.at_s(ln, b); L = math.dist(p, q); u = ((q[0] - p[0]) / L, (q[1] - p[1]) / L); n = (-u[1], u[0])
    return [(c[0] + n[0] * (off + k), c[1] + n[1] * (off + k)) for c, k in ((p, -t / 2), (q, -t / 2), (q, t / 2), (p, t / 2))]


def stone_wedge(ln, off, t, p):
    """one arch stone: a quad in the side view (s, z), t thick across the line"""
    v = []
    for k in (-t / 2, t / 2):
        for s, z in p: a, b = S.at_s(ln, s), S.at_s(ln, min(s + 5, S.cum(ln)[-1])); a = S.at_s(ln, max(0, s - 5)) if math.dist(a, b) < 1 else a; L = math.dist(a, b); n = (-(b[1] - a[1]) / L,
                (b[0] - a[0]) / L); c = S.at_s(ln, s); v.append((c[0] + n[0] * (off + k), c[1] + n[1] * (off + k), z))
    f = [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]; c = np.mean(v, 0); a = np.array(v)[f[0]]
    if np.dot(np.cross(a[1] - a[0], a[2] - a[0]), a.mean(0) - c) < 0: f = [q[::-1] for q in f]
    return v, f, ['g_kerb'] * 6


def railing(C, b, ln, L, zt, key):
    """both sides of a foot bridge or a blown stub, `parapet` high: iron one sees and shoots through (men are held by a clip), or boards where the layout says rail: false"""
    h, o = float(b.get('parapet', 0)), b['w'] / 2 - 6
    if h < 24: return
    n = max(1, round((L - 12) / 72)); at = [6 + (L - 12) * i / n for i in range(n + 1)]; wood = b.get('rail') is False; m = 'g_plank' if wood else 'iron'; r = C.rng(key + '/rail')
    for sd in (-1, 1):
        t = 4.0 if wood else 2.6; out = [S.prism(S.ccw(quad(ln, q - t / 2, q + t / 2, sd * o, t)), zt(q) - 6, zt(q) + h - (0 if wood else 2), m) for q in at]
        bars = [(k * h / 5 + 1, (k + 1) * h / 5 - .8) for k in range(5)] if wood else [(h - 3, h), (h * .5 - 1, h * .5 + 1)]
        for a, e in bars:
            if wood:                                                          # boards nailed on from outside, each its own length and a little out of true
                for i in range(n): d = r.uniform(-.7, .7); s = [at[i] - 1, at[i + 1] + 1]; out.append(band(ln, s, sd * (o + 2.7), 1.4, [zt(q) + a + d for q in s], [zt(q) + e + d for q in s], m)[:3])
            else: out.append(band(ln, at, sd * o, 2.2, [zt(q) + a for q in at], [zt(q) + e for q in at], m)[:3])
        if NW.drawn(b): C.mesh(C.P.merge(*out), 'detail', '%s/rail%d' % (key, sd))
        for i in range(n):
            p = S.ccw(quad(ln, at[i], at[i + 1], sd * o, 6)); lo, hi = min(zt(at[i]), zt(at[i + 1])), max(zt(at[i]), zt(at[i + 1]))
            if wood: C.solid(p, lo - 4, hi + h, b['id'] + ' parapet', 'detail')
            C.block(p, lo - 4, hi + h, 'clip', 'clip', '%s/railclip%d_%d' % (key, sd, i), tag=b['id'] + ' rail')


def crust(C, b, ln, L, zt, w, key):
    """asphalt of a blown deck with snow in patches, painted like the streets; the edges of the torn end are bare. False without our winter materials"""
    import winter, winter_mats as WM
    if not winter.on(C) or not getattr(C, 'gl', None) or not C.gl.snow: return False
    T = X.MATS['g_asph'][1]; N_ = LK.N.fbm; stub = b['id'].endswith(('_w', '_e')); torn = L if b['id'].endswith('_w') else 0.0; knots = [L * k / max(1, len(b['z']) - 1) for k in range(len(b['z']))] if isinstance(b['z'], list) else []
    st = sorted({round(q, 2) for q in S.stations(ln, 0, L, 22) + knots}); st = [q for i, q in enumerate(st) if not i or q - st[i - 1] > 3 or q in knots]; n = max(4, round(w / 22)); O = [-w / 2 + w * i / n for i in range(n + 1)]; pts = [S.at_s(ln, q) for q in st]; A = S.offsets(pts, 1.0)[0]
    V = [(p[0] + (a[0] - p[0]) * o, p[1] + (a[1] - p[1]) * o, zt(q)) for p, a, q in zip(pts, A, st) for o in O]; P = np.array(V); g = lambda s, k, e=3: N_(P[:, 0] / s, P[:, 1] / s, np.full(len(P), .37), e, seed=k); S_ = np.repeat(st, n + 1); o = np.tile(np.abs(O), len(st))
    sh = .56 + 1.1 * g(95, 41) + .5 * g(34, 42, 2) + .30 * LK.ss(w / 2 - 40, w / 2 - 6, o); sh = sh - .9 * (1 - LK.ss(8, 70, np.abs(S_ - torn))) if stub else sh - .25 - .6 * (1 - LK.ss(10, 46, P[:, 2] + 34)); sh = np.clip(sh, 0, 1)
    M_ = n + 1; F = [[i * M_ + j, (i + 1) * M_ + j, (i + 1) * M_ + j + 1, i * M_ + j + 1] for i in range(len(st) - 1) for j in range(n)]; a, c, d = (P[F[0][k]] for k in (0, 1, 2))
    if np.cross(c - a, d - a)[2] < 0: F = [q[::-1] for q in F]
    idx = [i for q in F for i in q]; y = WM.paint_for('g_asph', sh); t = np.array(LK.CLS['asphalt'][1]) * .92; tint = [(*(t * (1 - .8 * sh[i]) + np.array(winter.WHITE) * .8 * sh[i]), 1.0) for i in idx]; B = [(.55, float(y[i]), .35 * float(1 - sh[i]), 0) for i in idx]
    M.write(C, V, F, ['g_asph'] * len(F), [[(float(S_[i]) / T, -float(O[i % M_]) / T) for i in q] for q in F], (B, tint), key + '/crust', layer='detail', smooth=40.0); return True


def slabs(C, b, ln, L, zt, key, w, t, r, draw=True):
    """the road bridge blown up: a concrete deck with asphalt on it, a cross beam on piers, and where it broke off a ragged edge with bent reinforcing bars. The pieces that fell lie as they fell"""
    if not draw:                                                                                  # models/bridge: its pieces stand there; here only what the other passes must know of
        for q in (24.0, L / 2, L - 30.0) if b['id'].endswith(('_w', '_e')) else ():
            for o in (-w / 2 + 42, 0, w / 2 - 42): c = quad(ln, q - 11, q + 11, o, 30); g = min(C.surf(*k) for k in c); g < zt(q) - t - 18 and C.solid(S.ccw(c), g - 16, zt(q) - t, b['id'] + ' pier')
        return
    knots = [L * k / max(1, len(b['z']) - 1) for k in range(len(b['z']))] if isinstance(b['z'], list) else []; st = sorted({round(q, 2) for q in S.stations(ln, 0, L, 64) + knots})
    v, f, m, uv = band(ln, st, 0, w, [zt(q) - t for q in st], [zt(q) for q in st], 'concrete', top='asphalt'); top = crust(C, b, ln, L, zt, w, key)
    if top: k = [i for i, a in enumerate(m[:-2]) if a != 'asphalt'] + [len(m) - 2, len(m) - 1]; C.mesh((v, [f[i] for i in k], ['concrete'] * len(k)), 'detail', key + '/deck', closed=False)
    else: put(C, (v, f, m[:-2] + ['concrete'] * 2, uv), 'detail', key + '/deck')
    out, bars = [], []
    stub = b['id'].endswith(('_w', '_e')); ends = [(L, 1) if b['id'].endswith('_w') else (0.0, -1)] if stub else [(0.0, -1), (L, 1)]
    for e, sd in ends:
        a, o = (S.at_s(ln, L - 1), S.at_s(ln, L)) if sd > 0 else (S.at_s(ln, 1), S.at_s(ln, 0)); d = math.dist(a, o); u = ((o[0] - a[0]) / d, (o[1] - a[1]) / d); n = (-u[1], u[0]); z = zt(e); x = -w / 2
        while x < w / 2 - 2:                                                                         # broken lumps of the deck, no two alike, asphalt gone at the edge
            q = min(r.uniform(12, 30), w / 2 - x); P = lambda f, l, u=u, n=n: (o[0] + u[0] * f + n[0] * l, o[1] + u[1] * f + n[1] * l); f1, f2 = r.uniform(3, 15), r.uniform(3, 15)
            out.append(S.prism(S.ccw([P(-1, x), P(-1, x + q), P(f2, x + q - .4), P(f1, x + .4)]), z - t + r.uniform(0, 5), z - r.uniform(1.5, 7), 'concrete')); x += q
        for x in np.arange(-w / 2 + 9, w / 2 - 6, 19.0):
            for h in (z - 5, z - t + 5):
                if r.random() < .3: continue
                c = P(2, x + r.uniform(-3, 3)); g = P(r.uniform(18, 34), x + r.uniform(-9, 9)); bars.append(rod((*c, h), (*g, h - r.uniform(2, 14)), 1.1))
    if stub:
        for q in (24.0, L / 2, L - 30.0):
            put(C, band(ln, [q - 13, q + 13], 0, w - 20, [zt(q) - t - 16] * 2, [zt(q) - t + 1] * 2, 'concrete'), 'detail', '%s/beam%d' % (key, q))
            for o in (-w / 2 + 42, 0, w / 2 - 42):
                c = quad(ln, q - 11, q + 11, o, 30); g = min(C.surf(*k) for k in c)
                if g < zt(q) - t - 18: out.append(S.prism(S.ccw(c), g - 16, zt(q) - t - 15, 'concrete')); C.solid(S.ccw(c), g - 16, zt(q) - t, b['id'] + ' pier')
    C.mesh(C.P.merge(*out), 'detail', key + '/broken')
    if bars: C.mesh(C.P.merge(*bars), 'deco', key + '/bars')


def rod(a, b, t):
    """a thin square bar between two points in space"""
    d = np.subtract(b, a); d = d / np.linalg.norm(d); k = np.cross(d, (0, 0, 1.0)); k = k / np.linalg.norm(k) * t; m = np.cross(k, d); m = m / np.linalg.norm(m) * t
    v = [tuple(np.add(p, i * k + j * m)) for p in (a, b) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; c = np.mean(v, 0); f = []
    for q in ([0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]):
        n = np.cross(np.subtract(v[q[1]], v[q[0]]), np.subtract(v[q[2]], v[q[0]])); f.append(q if np.dot(n, np.mean([v[i] for i in q], 0) - c) > 0 else q[::-1])
    return v, f, ['iron'] * 6


def planks(C, b):
    """foot bridge: loose boards across two beams, on posts; a sheet pile weir under it where it crosses water"""
    ln, L, zt = frame(b); w, t = b['w'], float(b.get('thick', 14)); key = 'bridge/' + b['id']; r = C.rng(key); s, out, i = 2.0, [], 0; st = S.stations(ln, 0, L, 64)
    if b.get('kind') == 'blown': slabs(C, b, ln, L, zt, key, w, t, r, NW.drawn(b))
    while s < L - 6 and b.get('kind') != 'blown':
        d = r.choice((9.0, 10.0, 11.0)); a = r.uniform(-3, 3); z = zt(s + d / 2) - r.uniform(0, 1.0); out.append(S.prism(S.ccw(quad(ln, s, min(L, s + d), a, w)), z - 4, z, 'g_plank')); s += d + 1.2
    for k in range(0, len(out), 24): C.mesh(C.P.merge(*out[k:k + 24]), 'detail', '%s/deck%s' % (key, '' if not k else k // 24))
    if out: C.mesh(C.P.merge(*[band(ln, st, o, 9.0, [zt(q) - t for q in st], [zt(q) - 4.6 for q in st], 'g_plank')[:3] for o in (-w / 2 + 14, w / 2 - 14)]), 'detail', key + '/beams')
    posts = []
    for q in np.arange(24, L - 10, 96.0) if out else ():
        for o in (-w / 2 + 14, w / 2 - 14):
            c = S.centre(quad(ln, q - 5, q + 5, o, 10)); g = C.surf(*c)
            if g < zt(q) - t - 6: posts.append(S.prism(S.ngon(c, 6, 8), g - 16, zt(q) - t + 2, 'g_plank'))
    if posts: C.mesh(C.P.merge(*posts), 'detail', key + '/posts')
    railing(C, b, ln, L, zt, key)
    parts = S.ribbon_parts([S.at_s(ln, q) for q in st], w)
    for i, p in enumerate(parts): C.solid(p, min(zt(st[i]), zt(st[i + 1])) - t, min(zt(st[i]), zt(st[i + 1])) - 2, b['id'] + ' deck')
    C.floor(outline(ln, w), lambda x, y: zt(S.arc(ln, (x, y))[0]), b['id'])
    W = [q for q in np.arange(8, L - 8, 8.0) if C.core.np.max([-1e9] + [h['z'] for h in C.d['water']]) > C.surf(*S.at_s(ln, q)) + 6]
    if W:                                                                                                # the weir: a sill of timber and stone just under the water, held by the posts
        z = max(h['z'] for h in C.d['water']); a, e = W[0], W[-1]; q = S.stations(ln, a, e, 64); lo = [C.surf(*S.at_s(ln, c)) - 20 for c in q]
        put(C, band(ln, q, 0, 26.0, lo, [z - 3] * len(q), 'g_mason', top='g_plank'), 'detail', key + '/sill')
        for i, p in enumerate(S.ribbon_parts([S.at_s(ln, c) for c in q], 26)): C.solid(p, min(lo[i], lo[i + 1]), z - 3, b['id'] + ' sill', 'detail')
