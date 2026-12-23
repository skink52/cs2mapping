"""Ruins whose walls the layout prescribes: every wall piece with its height, every gap, every step of rubble up to the piece of first floor that still stands.
The layout measured cover, sight and ways through on exactly these pieces, so nothing here opens or closes a line: windows at eye height are boarded up, breaks stay within a few
units of the given height. plan = dict(walls=[(p, q, height, fallen)], rubble=[(corners, height)]) in the house's own frame. AI-generated (Claude) for skink52."""
import math
import numpy as np
from mesh import Mesh
from house import Frame, Ctx, Z, key_rng, surround
from atlas import strip_h
import ruin as R_
from ruin import solid_wall, lerp, jag, open_top, flame, Heap, beam, chunks, lay_beams, by_solid, slab

TH, INSET = 20.0, 10.0          # the layout's walls: 20 u thick, their middle 10 u inside the footprint


def sort_walls(plan, L, W):
    """-> per side the runs of joined pieces [[(s0, s1, h), ...], ...], pieces inside, pieces of fallen stone"""
    C = [(-L / 2, -W / 2), (L / 2, -W / 2), (L / 2, W / 2), (-L / 2, W / 2)]; FR = [Frame(C[w], C[(w + 1) % 4]) for w in range(4)]; side = {w: [] for w in range(4)}; inner, fallen = [], []
    for p, q, h, f in plan['walls']:
        p, q = np.array(p, float), np.array(q, float)
        if f: fallen.append((p, q, h)); continue
        on = [w for w in range(4) if all(abs((np.array([*t, 0]) - FR[w].a) @ FR[w].n + INSET) < 5 for t in (p, q))]
        if not on: inner.append((p, q, h)); continue
        w = on[0]; s = sorted(float((np.array([*t, 0]) - FR[w].a) @ FR[w].s) for t in (p, q)); s = [0.0 if s[0] < INSET + 5 else s[0], FR[w].W if s[1] > FR[w].W - INSET - 5 else s[1]]; side[w].append((s[0], s[1], float(h)))
    runs = {}
    for w in range(4):
        runs[w] = []
        for t in sorted(side[w]):
            if runs[w] and t[0] - runs[w][-1][-1][1] < 6: runs[w][-1].append((runs[w][-1][-1][1], t[1], t[2]))
            else: runs[w].append([t])
    return FR, runs, inner, fallen


def rough(h):
    """how far the break may leave the given height"""
    return 1.5 if h <= 64 else 2.5 if h < 165 else 5.0


def profile(run, r, W, ends=(False, False)):
    """the broken top along one run of pieces: close to the given heights, steep where they change, torn at a free end"""
    P = []
    for i, (a, b, h) in enumerate(run):
        g = rough(h); lo = a + (7 if i or not ends[0] else 0); hi = b - (7 if i + 1 < len(run) or not ends[1] else 0)
        if hi - lo < 10: m = (a + b) / 2; lo, hi = m - (b - a) * .2, m + (b - a) * .2
        e = 0 if 64 < h < 165 else 1; P += jag(r, [(lo, h - e * g * float(r.uniform(.2, 1))), (hi, h - e * g * float(r.uniform(.2, 1)))], 34, g * .8, lambda s, h=h, e=e: h + 1 + 2 * (1 - e)); P = [(s, max(zz, h + .5)) if not e and s >= lo else (s, zz) for s, zz in P]          # chest and head high pieces keep their height: 90 must not become a step
    a, b = run[0][0], run[-1][1]; h0, h1 = P[0][1], P[-1][1]
    if not ends[0]: P = [(a, h0 * .5), (a + 2.5, h0 * .72), (a + 4.5, h0 * .8)] + P
    if not ends[1]: P = P + [(b - 4.5, h1 * .8), (b - 2.5, h1 * .72), (b, h1 * .5)]
    return P


def loose(c, fr, P, th, r, tint):
    """bricks of the last courses that still sit on a broken wall: single ones, pairs, a piece of a whole course. Drawn only, nobody stands higher for them"""
    if c.lod: return
    s = float(r.uniform(5, 14))
    while s < fr.W - 12:
        l = float(r.choice([5.0, 10.0, 10.0, 21.0])); z = [lerp(P, s + l * t) for t in (0, .5, 1)]
        if max(z) - min(z) < 2.2 and s + l < fr.W - 3:
            wide = r.rand() < .3; q = 0.6 if wide or r.rand() < .5 else th - 5.6; d = th - 1.2 if wide else 5.0
            c.box(fr(s, min(z) - 1.0, -q), fr.s * l, -fr.n * d, (0, 0, 1.0 + 3.2 * int(r.choice([1, 1, 2]))), 'brick_c', 'xXyYZ', u0=s * 7.0, tint=tint, tag='chunk')
        s += l + float(r.uniform(3, 26))


def groups(rubble):
    """touching pieces of rubble belong together -> [(pieces, is it a way up?)]"""
    box = [(min(p[0] for p in c), min(p[1] for p in c), max(p[0] for p in c), max(p[1] for p in c), float(h)) for c, h in rubble]; left = list(range(len(box))); out = []
    while left:
        G = [left.pop(0)]
        for g in G:
            for k in list(left):
                a, b = box[g], box[k]
                if a[0] < b[2] + 3 and b[0] < a[2] + 3 and a[1] < b[3] + 3 and b[1] < a[3] + 3 and abs(a[4] - b[4]) <= 17: G.append(k); left.remove(k)
        out.append([box[g] for g in G])
    return [(g, max(t[4] for t in g) > 40) for g in out]


def snap_boxes(g):
    """the layout rounds to whole units after turning: edges that belong together get one value"""
    for ax in (0, 1):
        E = sorted({v for t in g for v in (t[ax], t[ax + 2])}); m = {}; k = []
        for v in E:
            if k and v - k[0] < 4.5: k.append(v)
            else: k = [v]
            for x in k: m[x] = k
        g = [tuple(float(np.mean(m[v])) if i in (ax, ax + 2) else v for i, v in enumerate(t)) for t in g]
    return g


def way_up(c, g, wall_h, pal, rub, brk, tags, u0, r, dark, ground=None):
    """a heap that climbs in the layout's own steps, drawn as one smooth slope, up to what is left of a room; open sides are held by a broken inner wall"""
    g = snap_boxes(g); top = max(t[4] for t in g); core = [t for t in g if t[4] == top]; ramp = [t for t in g if t[4] < top]; X = sorted({v for t in g for v in (t[0], t[2])}); Y = sorted({v for t in g for v in (t[1], t[3])})
    at = lambda x, y, S=g: max([t[4] for t in S if t[0] - .01 <= x <= t[2] + .01 and t[1] - .01 <= y <= t[3] + .01] + [0.0])
    H = {}
    for i, x in enumerate(X):
        for j, y in enumerate(Y): q = [h for a in (-2, 2) for b in (-2, 2) for h in [at(x + a, y + b)] if h > 0]; H[i, j] = float(np.mean(q)) if q else 0.0
    v = lambda x, y: (x + 1000, 3 + abs((y + 1000) % 176 - 88)); hv = strip_h('rubble')
    def tri(P): uv = [v(p[0], p[1]) for p in P]; c.strip('rubble', P, [t[0] for t in uv], [min(t[1], hv) for t in uv], u0, 'extra', rub, 91, 'heap')
    for i in range(len(X) - 1):
        for j in range(len(Y) - 1):
            h = at((X[i] + X[i + 1]) / 2, (Y[j] + Y[j + 1]) / 2)
            if not 0 < h < top or ground: continue
            P = [(X[i], Y[j], H[i, j]), (X[i + 1], Y[j], H[i + 1, j]), (X[i + 1], Y[j + 1], H[i + 1, j + 1]), (X[i], Y[j + 1], H[i, j + 1])]; P = [(x, y, z) if not any(abs(x - e) < .01 and t[1] - .01 <= y <= t[3] + .01 or abs(y - f) < .01 and t[0] - .01 <= x <= t[2] + .01 for t in core for e in (t[0], t[2]) for f in (t[1], t[3])) else (x, y, top - 6) for x, y, z in P]
            for k in ((0, 1, 2), (0, 2, 3)): tri([P[t] for t in k])
    # the foot, and the sides that lie open
    held = []
    for t in ramp + core:
        x0, y0, x1, y1, h = t
        for a, b, n in (((x0, y0), (x1, y0), (0, -1)), ((x1, y0), (x1, y1), (1, 0)), ((x1, y1), (x0, y1), (0, 1)), ((x0, y1), (x0, y0), (-1, 0))):
            m = ((a[0] + b[0]) / 2 + n[0] * 7, (a[1] + b[1]) / 2 + n[1] * 7); o = at(*m)
            if o or wall_h((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, n) >= min(h, 120) - 30: continue
            if h <= 16.5 and ground: continue
            if h <= 16.5: A, B = np.array(a), np.array(b); k = np.array(n) * 15.0; z = lambda p: H[min(range(len(X)), key=lambda i: abs(X[i] - p[0])), min(range(len(Y)), key=lambda j: abs(Y[j] - p[1]))]; P = [(*A, z(a)), (*(A + k), -3.0), (*(B + k), -3.0), (*B, z(b))]; tri([P[0], P[1], P[2]]); tri([P[0], P[2], P[3]])
            elif h < top: held.append((a, b, n, h))
    line = {}
    for a, b, n, h in held: ax = 0 if n[0] else 1; line.setdefault((n, round(a[ax] / 6)), []).append((a, b, h))
    for (n, _), q in line.items():                              # one broken inner wall along each open side of the slope, inside its width
        ax = 0 if n[0] else 1; o = float(np.mean([a[ax] for a, b, h in q])); s = sorted((min(a[1 - ax], b[1 - ax]), max(a[1 - ax], b[1 - ax]), h) for a, b, h in q); parts_ = [[s[0]]]
        for t in s[1:]: (parts_[-1].append(t) if t[0] - parts_[-1][-1][1] < 6 else parts_.append([t]))
        for q in parts_:
            lo, hi = q[0][0], q[-1][1]; pt = (lambda v: (o, v)) if ax == 0 else (lambda v: (v, o)); A, B = np.array(pt(lo)) + np.array(n) * 6.0, np.array(pt(hi)) + np.array(n) * 6.0; fr = Frame(A, B)
            if fr.n[:2] @ np.array(n) < 0: fr = Frame(B, A)
            f = lambda v: float((np.array([*pt(v), 0]) - fr.a) @ fr.s); hh = lambda v: float(np.interp(v, [(t[0] + t[1]) / 2 for t in q], [t[2] for t in q])) if len(q) > 1 else q[0][2]
            P = sorted((min(max(f(v), 0), fr.W), max(hh(v) + (2 if ground else 9) + float(r.uniform(-3, 5)), 12)) for v in np.linspace(lo, hi, max(3, int((hi - lo) / 17)))); mat = lambda b_, s_=0: ('plaster', R_.BURNT[1]); solid_wall(c, fr, P, [0.0], [], mat, mat, 'solid%d' % tags[0], u0, rub=rub, brk=brk, th=11.0); tags[0] += 1
    # the piece of a room that still stands: walls, a boarded door, floor boards, joists reaching out
    for x0, y0, x1, y1, h in core:
        h = h + 1.3 if ground else h
        P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]; K = dict(layer='body', tag='solid%d' % tags[0]); tags[0] += 1; tn = R_.BURNT[1]; Hp = strip_h('plaster')
        for k in range(4): a, b = P[k], P[(k + 1) % 4]; l = math.dist(a, b); c.strip('plaster', [(*a, 0), (*b, 0), (*b, h - 9), (*a, h - 9)], [0, l, l, 0], [0, 0, min(h - 9, Hp), min(h - 9, Hp)], 60.0 * k, tint=tn, **K); c.strip('timber2', [(*a, h - 9), (*b, h - 9), (*b, h), (*a, h)], [0, l, l, 0], [0, 0, 9, 9], 31.0 * k, **K)
        n = max(1, int(math.ceil((y1 - y0) / 14.0)))
        for i in range(n): a, b = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n; c.strip('boards', [(x0, a, h), (x1, a, h), (x1, b, h), (x0, b, h)], [x0, x1, x1, x0], [.5, .5, 14, 14], 37.0 * i, tint=(1, 1, 1), **K)
        if c.lod < 2:
            for k, nn in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
                a, b = np.array(P[k]), np.array(P[(k + 1) % 4]); m = (a + b) / 2; mo = m + np.array(nn) * 9
                if at(*mo) or wall_h(*m, nn) > 60: continue
                fr = Frame(a, b); w = fr.W
                for s in np.arange(14, w - 8, 24.0): beam(c, fr(s, h - 5, -4), fr(s + float(r.uniform(-3, 3)), h - 5.4, float(r.uniform(6, 17))), 6.5, 7.0, cell='timber2' if dark > .8 else 'char', tip=.85)
                if w > 56: s0 = w / 2 - 22; surround(c, fr, s0, s0 + 44, 0.0, 96.0, 5.0, 1.3, 'stone', 7.0); c.cell('winboard', [fr(s0, 0, .4), fr(s0 + 44, 0, .4), fr(s0 + 44, 96, .4), fr(s0, 96, .4)], tag='blind')
    return top


def laid_ruin(L, W, H, seed, z, plan, party, free, front, facade, eave, lods=(0, 1, 2), chimney=None, scorch=(), ground=None):
    """ground: (x, y) -> height of the map's own ground over the floor (its rubble included): the heap then is a thin cover on it"""
    from assemble import plan_openings, weld_t
    FR, runs, inner, fallen = sort_walls(plan, L, W); G = groups(plan['rubble']); n = len(z) - 1; H = dict(H, mix=True, rooms=0, passage=None); F_ = [FR for _ in range(n)]; ops = plan_openings(F_, z, n, party, front, [], H, (), None, False, False, None, True, facade); H['c_hulls'] = []
    r = key_rng(seed, 'laid'); prof = {}; cuts = {}; gaps = []
    for w in range(4):
        W_ = FR[w].W; x = 0.0
        for k, run in enumerate(runs[w]): prof[w, k] = profile(run, key_rng(seed, 'top', w, k), W_, (run[0][0] < 1, run[-1][1] > W_ - 1)); gaps += [(w, x, run[0][0])] if run[0][0] - x > 24 else []; x = run[-1][1]
        gaps += [(w, x, W_)] if W_ - x > 24 else []
    def wall_h(x, y, nn):
        """height of the outer wall this edge leans on, 0 if none"""
        for w in range(4):
            if FR[w].n[:2] @ np.array(nn) < .9: continue
            p = np.array([x, y, 0]) - FR[w].a; d, s = float(p @ FR[w].n), float(p @ FR[w].s)
            if d < -INSET * 3: continue
            return max([h for run in runs[w] for a, b, h in run if a - 2 <= s <= b + 2] + [0.0])
        return 0.0
    stacks = []                                                 # chimneys that stand in the tallest walls and add nothing to the ground plan
    for (w, k), P in sorted(prof.items()):
        for a, b, h in runs[w][k]:
            if h >= 186 and b - a > 84: stacks.append((h, w, k, (a + b) / 2 + float(key_rng(seed, 'st', w, k).uniform(-.2, .2)) * (b - a - 60)))
    stacks = sorted(stacks, key=lambda t: -t[0])[:1] if (chimney if chimney is not None else r.rand() < .7) else []
    parts, trims, body, extra = [], [], None, None; brown = lambda t, k: tuple(k * v for v in t); lone = max((t for g, up in G for t in g), key=lambda t: t[4], default=None)
    for lod in lods:
        c = Ctx(lod, 4); c.paint = H['paint']; wallc = [(.80, .84, .74), (.86, .76, .62), (.74, .80, .84), (.88, .84, .70), (.84, .70, .66)]; pal = [wallc[i] for i in key_rng(seed, 'look').permutation(5)]; tint = H['tint']; rub = R_.share(brown(tint, .55)); brk = (.62, .58, .56); slated = facade == 'slate'; blk = R_.BURNT[0]; tags = [0]; rr = key_rng(seed, 'draw')
        out = lambda b: (H['strip'], tint) if b == 0 else ('brick', brk) if slated else (H['strip_up'], tint); inn = lambda b, s: ('plaster', R_.BURNT[min(b, 2)])
        def boarded(fr, o):
            """a ground window that was nailed up: it looks like one and opens no line of sight"""
            a, b = o['s0'], o['s1']; lo, hi = o['z0'], o['z1']
            if lod < 2: surround(c, fr, a, b, lo, hi, 5.0, 1.3, 'stone', a); c.box(fr(a - 6, lo - 4, -.2), fr.s * (b - a + 12), fr.n * 4, Z * 4, 'stone', 'xXYzZ' if lod == 0 else 'YZ')
            c.cell('winboard', [fr(a, lo, .4), fr(b, lo, .4), fr(b, hi, .4), fr(a, hi, .4)], tag='blind'); fi = Frame(fr(b, 0, -TH)[:2], fr(a, 0, -TH)[:2]); c.cell('winboard', [fi(0, lo, .4), fi(b - a, lo, .4), fi(b - a, hi, .4), fi(0, hi, .4)], tag='blind')
        for (w, k), P in sorted(prof.items()):
            fr = FR[w]; a, b = P[0][0], P[-1][0]; lo_, hi_ = (0.0, fr.W) if w % 2 == 0 else (TH, fr.W - TH); a1, b1 = max(a, lo_), min(b, hi_); f2 = Frame(fr(a1, 0)[:2], fr(b1, 0)[:2]); Q = [(a1, lerp(P, a1, 1))] + [p for p in P if a1 < p[0] < b1] + [(b1, lerp(P, b1, -1))]; Q = [(s - a1, zz) for s, zz in Q]; top = max(p[1] for p in Q); O, blind = [], []
            for j in range(n):
                for o in ops[j, w]:
                    s0, s1 = o['s0'] - a1, o['s1'] - a1
                    if s0 < 10 or s1 > b1 - a1 - 10: continue
                    m = min(lerp(Q, s0 - 7, 1), lerp(Q, s1 + 7, -1), lerp(Q, (s0 + s1) / 2))
                    if j == 0 and m > o['z1'] + 11 and not any(abs(st[3] - (o['s0'] + o['s1']) / 2) < 46 and st[1] == w for st in stacks): blind.append(dict(o, s0=s0, s1=s1))
                    elif j and m > o['z0'] + 14 and not any(abs(st[3] - (o['s0'] + o['s1']) / 2) < 46 and st[1] == w for st in stacks): O.append(open_top(dict(o, s0=s0, s1=s1), Q))
            u0 = float(rr.uniform(0, 300)); lev = [x for x in z[:-1] if x < top - 3]; solid_wall(c, f2, Q, lev, O, out, inn, 'solid%d' % tags[0], u0, rub=rub, rev=('plaster', blk), brk=brk, th=TH); tags[0] += 1; loose(c, f2, Q, TH, key_rng(seed, 'loose', w, k), brk); wind = 1 if key_rng(seed, 'wind', w).rand() < .5 else -1
            for o in blind + O:
                fz = key_rng(seed, 's', w, round(o['s0']), round(o['z0']))
                if o['z1'] < 1900 and fz.rand() < (1.0 if w in scorch else .6): m = (o['s0'] + o['s1']) / 2 + wind * float(fz.uniform(0, 8)); wd = float(fz.uniform(o['s1'] - o['s0'] + 6, 78)); flame(c, f2, Q, dict(s0=max(m - wd / 2, 2), s1=min(m + wd / 2, f2.W - 2), z0=o['z1'], z1=min([o['z1'] + float(fz.uniform(38, 100))] + [x['z0'] for x in O if x['z0'] > o['z1'] and x['s0'] < m + wd / 2 and x['s1'] > m - wd / 2]), o=(o['s0'], o['s1'])), None, wind)
            [boarded(f2, o) for o in blind]
        for p, q, h in inner:                                   # an inner wall: 20 u thick on its line, stopping at the outer wall's face
            d = (q - p) / np.linalg.norm(q - p); A, B = p.copy(), q.copy(); clipb = lambda v, lim: float(np.clip(v, -lim + TH, lim - TH)); A = np.array([clipb(A[0], L / 2), clipb(A[1], W / 2)]); B = np.array([clipb(B[0], L / 2), clipb(B[1], W / 2)]); nn = np.array([d[1], -d[0]]); fr = Frame(A + nn * TH / 2, B + nn * TH / 2); at_w = [abs(abs(t[0]) - L / 2) < TH + 1 or abs(abs(t[1]) - W / 2) < TH + 1 for t in (A, B)]
            P = profile([(0.0, fr.W, float(h))], key_rng(seed, 'inner', round(p[0])), fr.W, at_w); mat = lambda b_, s_=0: ('plaster', R_.BURNT[min(b_, 2)]); solid_wall(c, fr, P, [x for x in z[:-1] if x < h - 12], [], mat, mat, 'solid%d' % tags[0], 77.0, rub=rub, brk=brk, th=TH); tags[0] += 1
        for p, q, h in fallen:                                  # a slab of masonry that came down in one piece and closes a slit
            l = np.linalg.norm(q - p); d = (q - p) / l; nn = np.array([d[1], -d[0]]); fr = Frame(p + nn * TH / 2 - d * 1.0, q + nn * TH / 2 + d * 4.0); P = [(0, h + 1), (fr.W * .4, h + 3), (fr.W * .75, h + 1), (fr.W - 4, h + .5), (fr.W, h * .7)]; ms = lambda b_, s_=0: ('brick', brk); solid_wall(c, fr, P, [0.0], [], ms, ms, 'solid%d' % tags[0], 11.0 * tags[0], rub=rub, brk=brk, th=TH); tags[0] += 1
        for h, w, k, s in stacks:                               # flush with both faces of its wall, so the ground plan stays the same
            fr = FR[w]; ht = min(h + float(key_rng(seed, 'sth').uniform(60, 130)), eave + 60); hb = min(lerp(prof[w, k], s + e, sd) for e in (-18, -9, 0, 9, 18) for sd in (-1, 1)) - 6; K = dict(layer='body', tag='solid%d' % tags[0]); tags[0] += 1; P = [fr(s - 17, 0, .6)[:2], fr(s + 17, 0, .6)[:2], fr(s + 17, 0, -TH - .6)[:2], fr(s - 17, 0, -TH - .6)[:2]]; lift = lambda i: (0, 5, 11, 4)[i]; Hb = strip_h('brick'); zz = [hb]
            while ht - zz[-1] > Hb - 24: zz.append(zz[-1] + Hb - 24)
            for i, z0 in enumerate(zz):
                for e in range(4): a_, b_ = P[e], P[(e + 1) % 4]; l = math.dist(a_, b_); last = i + 1 == len(zz); t0, t1 = (ht + lift(e), ht + lift((e + 1) % 4)) if last else (zz[i + 1],) * 2; c.strip('brick', [(*a_, z0), (*b_, z0), (*b_, t1), (*a_, t0)], [0, l, l, 0], [22, 22, 22 + t1 - z0, 22 + t0 - z0], 60.0 * e, tint=(.62, .58, .56), **K)
            T4 = [np.array([*P[e], ht + lift(e)]) for e in range(4)]; [c.strip('brick', [T4[e] for e in t], [(0, 34, 34, 0)[e] for e in t], [(30, 30, 51, 51)[e] for e in t], tint=(.62, .58, .56), **K) for t in ((0, 1, 2), (0, 2, 3))]; c.strip('brick', [(*P[e], hb) for e in (3, 2, 1, 0)], [0, 34, 34, 0], [30, 30, 51, 51], tint=(.62, .58, .56), **K)
        # rubble: a thin layer, the layout's low mounds, its ways up
        ways = [g for g, up in G if up]; mounds = [g for g, up in G if not up]; sk = [() if free[w] < 18 else (min(16, free[w] - 2),) for w in range(4)]; hp = Heap(-L / 2 + TH / 2, -W / 2 + TH / 2, L / 2 - TH / 2, W / 2 - TH / 2, key_rng(seed, 'heap'), 2.6, .7 if ground else 1.5, skirts=sk, cell=(16.0 if ways else 22.0) if ground else 24.0); hp.gnd = ground
        for g in mounds if not ground else ():
            x0, y0, x1, y1 = min(t[0] for t in g), min(t[1] for t in g), max(t[2] for t in g), max(t[3] for t in g); hm = max(t[4] for t in g) - 1.0; d = np.maximum(np.abs(hp.gx - (x0 + x1) / 2) / ((x1 - x0) / 2 + 7), np.abs(hp.gy - (y0 + y1) / 2) / ((y1 - y0) / 2 + 7)); hp.H = np.where(d < 1, np.maximum(hp.H, np.minimum(hm * 1.9 * (1 - d) + 3, hm)), hp.H)
        for w, a, b in gaps if not ground else (): m = FR[w]((a + b) / 2, 0, -INSET); hp.flat(m[0], m[1], max((b - a) / 2, 30), 5.0)
        def rim(x, y): best = max(range(4), key=lambda w: (np.array([x, y, 0]) - FR[w].a) @ FR[w].n); fr = FR[best]; o = float((np.array([x, y, 0]) - fr.a) @ fr.n) + INSET; s = float((np.array([x, y, 0]) - fr.a) @ fr.s); return o, INSET + (3.5 if any(p[0][0] < s < p[-1][0] for (w, k), p in prof.items() if w == best) else 9.0) + 3 * math.sin(s * .13 + best)
        hp.settle(rim, 9.0)
        for g in ways if ground else ():                        # the floor boards of the room that still stands stay free
            for t in g:
                if t[4] == max(k[4] for k in g): hp.H = np.where((hp.gx > t[0] + 3) & (hp.gx < t[2] - 3) & (hp.gy > t[1] + 3) & (hp.gy < t[3] - 3), -6.0, hp.H)
        hp.draw(c, float(rr.uniform(0, 400)), rub)
        for g in ways: way_up(c, g, wall_h, pal, rub, brk, tags, 50.0, key_rng(seed, 'way', round(g[0][0])), .55, ground)
        # what fell. Nothing on the ways through and up
        busy = lambda p, m=16: any(t[0] - m < p[0] < t[2] + m and t[1] - m < p[1] < t[3] + m for g in ways for t in g); I = (-L / 2 + 30, -W / 2 + 30, L / 2 - 30, W / 2 - 30); q = key_rng(seed, 'fallen'); mid = [((min(t[0] for t in g) + max(t[2] for t in g)) / 2, (min(t[1] for t in g) + max(t[3] for t in g)) / 2) for g in mounds] or [(0.0, 0.0)]; al = 0.0 if W > L else math.pi / 2
        lay_beams(c, hp, q, I, 8, [(*mid[i % len(mid)], al + float(q.normal()) * .3) for i in range(2)], [], 'char', True, busy, 120)
        sp = [tuple(FR[w](s, 0, e)[:2]) for (w, k), P in prof.items() for s in np.arange(P[0][0] + 12, P[-1][0] - 8, 34.0) if lerp(P, s) < 160 for e in ((-34, 6) if sk[w] else (-34,))]; chunks(c, hp, key_rng(seed, 'stones'), 40, sp, I, H['roof_strip'])
        if lod == 0:                                            # bricks and stones on the slope
            for i in range(12 * len(ways)):
                g = snap_boxes(ways[i % len(ways)]); t = g[int(q.randint(len(g)))]
                if t[4] >= 143 or t[4] == max(k[4] for k in g): continue
                x, y = float(q.uniform(t[0] + 6, t[2] - 6)), float(q.uniform(t[1] + 6, t[3] - 6)); an = float(q.uniform(0, 3)); e = np.array([math.cos(an), math.sin(an), 0]); gx = np.array([-e[1], e[0], 0]); c.box(np.array([x, y, hp.z(x, y) - 1.0 if ground else t[4] - 1.0]), e * 10, gx * 5, (0, 0, 4.2), 'brick_c', 'xXyYZ', u0=i * 31.0, tag='chunk')
        m = c.m
        if body is None: body = by_solid(m.select('body'), weld_t); extra = m.select('extra')
        trims.append(m.select('trim'))
    parts = [dict(kind='gap', wall=w, s=[a, b]) for w, a, b in gaps]
    return dict(body=body, extra=extra, trim=trims, glass=Mesh(), parts=parts, hulls=[], heap=hp, info=dict(storeys=[float(q) for q in z], facade=facade, side=H['side'], seed=seed, party=[False] * 4, axis='x', roof='none', eave=eave, ridge=0.0, eco=0, rooms=0, wall=TH, state='ruin', ruin='laid', climb=any(max(t[4] for t in g) > 100 for g, up in G), top=max([h for v in plan['walls'] for h in [v[2]]]), doors=0, sills=[], ways=[[max(g, key=lambda t: t[4])[:5]] for g, up in G if up], stacks=[[float(v) for v in FR[w](s, 0, -INSET)[:2]] for h, w, k, s in stacks], jetty=[0, 0, 0, 0]))
