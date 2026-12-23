"""Ruins on the same footprints and from the same parts as house(): thick walls with broken tops, heaps of their own rubble, charred beams.
kinds: burnt (gables and walls stand, roof gone, soot over the windows), collapsed (roof and floors fallen in, a wide breach to walk through),
cut (part of the house stands open like a doll's house: floors, wallpaper, roof), lot (cleared: foundation walls and stacks of bricks).
Every wall is a closed solid of its own; the rubble is one smooth sheet you can walk on. AI-generated (Claude) for skink52."""
import math
import numpy as np
from mesh import Mesh
from house import Frame, Ctx, Z, key_rng, timber_band, surround, window, ring
from atlas import strip_h, STRIPS, suv
from roof import Roof

KINDS = ('burnt', 'collapsed', 'cut', 'lot')
T = 12.0            # wall thickness: stops bullets, wide enough to stand on without catching a foot


BURNT = ((.20, .19, .18), (.34, .32, .30), (.52, .50, .46))          # render inside after a fire, by storey; the same few colours everywhere keep the materials few
share = lambda t: tuple(round(v / .12) * .12 for v in t)               # rubble: near colours become one


def lerp(prof, s, side=0):
    """height of a broken line at s; side -1 / +1 = just left / right of a step"""
    for (a, za), (b, zb) in zip(prof[:-1], prof[1:]):
        if b - a < 1e-6: continue
        if (a < s < b) or (abs(s - a) < 1e-6 and side > 0) or (abs(s - b) < 1e-6 and side < 0): return za + (zb - za) * (s - a) / (b - a)
    return prof[0][1] if s <= prof[0][0] + 1e-6 else prof[-1][1]


COURSE = 6.4                    # two courses of the brick picture


def courses(a, b, ca, cb, want, most, seed):
    """the torn edge of the render from (a, ca) to (b, cb): level runs of 8 to 24 u with upright steps, never over the broken top of the wall"""
    X, x, i = [a], a, 0
    while True:
        x += 8 + 15 * abs(math.sin(a * 1.31 + i * 2.17 + seed)); i += 1
        if x > b - 7: break
        X.append(round(x * 8) / 8)
    if len(X) == 1: X.append(round((a + b) * 4) / 8)
    X.append(b); out = []; n = len(X) - 1; old = ca
    for k in range(n):
        l, r = X[k], X[k + 1]; z = ca if k == 0 else cb if k == n - 1 else want((l + r) / 2) + COURSE * [0, 1, 0, -1][int(l) % 4]; e = min(most(l + 1.5 if k == 0 else l), most(r - 1.5 if k == n - 1 else r)); z = round(min(z, e) * 8) / 8
        p = l if k else l + 1.5; q = r if k < n - 1 else r - 1.5
        for t in ((p, z), (q, z)):
            if k == 0 and t[0] == p and z == ca or k == n - 1 and t[0] == q and z == cb: continue
            if not out or math.dist(out[-1], t) > .05: out.append(t)
    return out


LOW, TALL = 56.0, 126.0           # broken walls are either low enough to hop on or too tall to get onto: nothing in between, so nobody climbs up by accident


def tiers(prof):
    """moves a broken wall top out of the band between LOW and TALL; where it crosses, the break is steeper than anybody can stand on"""
    P = [(s, LOW if LOW < z < (LOW + TALL) / 2 else TALL if (LOW + TALL) / 2 <= z < TALL else z) for s, z in prof]; out = [P[0]]
    for (a, za), (b, zb) in zip(P[:-1], P[1:]):
        if (za <= LOW) != (zb <= LOW):
            m = min(max((a + b) / 2, a + 7), b - 7) if b - a > 14 else (a + b) / 2; k = min(7.0, (b - a) / 2); d = zb - za
            if k > 1.5: out += [(m - k, za), (m - k * .3, za + d * .36), (m + k * .15, za + d * .60), (m + k, zb)]; out += [(b, zb)] if b - m - k > .3 else []; continue
        out.append((b, zb))
    return [p for i, p in enumerate(out) if i == 0 or p != out[i - 1]]


def solid_wall(c, fr, prof, levels, ops, out, inn, tag, u0=0.0, top='rubble', rub=(1, 1, 1), rev=None, crown=(1e9, 'boards'), brk=(1, 1, 1), th=T):
    """a wall th thick whose top follows prof [(s, z), ...], with holes ops. out(band) and inn(band, s) give (strip or cell, tint). Closed, open only on the ground.
    Along a break the render has come off in an uneven band and the bricks show; crown = (height, strip) of the part of the top that never broke"""
    g8 = lambda v: round(v * 8) / 8; W = fr.W; lz = [g8(v) for v in levels[1:]]; snap = lambda z: next((v for v in lz if abs(v - z) < 1.25), z); prof = [(0.0 if s < .3 else W if s > W - .3 else g8(s), max(snap(g8(z)), 6.0)) for s, z in prof]; prof = [(p[0], prof[i - 1][1]) if i and abs(p[0] - prof[i - 1][0]) < .02 and abs(p[1] - prof[i - 1][1]) < 1.3 else p for i, p in enumerate(prof)]; ops = [dict(o, s0=g8(o['s0']), s1=g8(o['s1']), z0=g8(o['z0']), z1=g8(o['z1'])) for o in ops]; lev0 = [levels[0]] + [g8(v) for v in levels[1:]]          # an eighth of a unit: no slivers
    zmax = max(z for _, z in prof); levels, band, vst = [], [], []; broken = top == 'rubble'
    for b, z in enumerate(lev0):                                 # a storey taller than its strip, or a strip with a dirty foot, takes several pieces
        h = (lev0[b + 1] if b + 1 < len(lev0) else zmax) - z; H = strip_h(out(b)[0]); foot = 24.0 if (out(b)[0] in ('brick', 'rough') and b) or (out(b)[0] != 'slate' and not b and h > H) else 0.0; k = max(1, int(math.ceil(h / (H - foot) - .01)))
        for i in range(k): levels.append(g8(z + h * i / k)); band.append(b); vst.append(0.0 if b == 0 and i == 0 or out(b)[0] == 'slate' else max(0.0, H - h / k))
    c.wall_u0 = u0; c.vmap = [(levels[i], levels[i + 1] if i + 1 < len(levels) else zmax, out(band[i]), levels[i], vst[i]) for i in range(len(levels))]
    S = {0.0, W} | {s for s, _ in prof} | {o[k] for o in ops for k in ('s0', 's1')} ; Hz = set(levels) | {o[k] for o in ops for k in ('z0', 'z1')}; cr = {}
    for (a, za), (b, zb) in zip(prof[:-1], prof[1:]):
        if broken and b - a < 16 and abs(zb - za) > 20: S |= {g8(a - 10), g8(b + 10)}
        for z in Hz:
            if b - a > 1e-6 and (za - z) * (zb - z) < -1e-9: x = g8(a + (b - a) * (z - za) / (zb - za)); S.add(x); cr[x] = z if a < x < b else cr.get(x)
    S = sorted(s for s in S if -1e-6 <= s <= W + 1e-6); S = [s for i, s in enumerate(S) if i == 0 or s - S[i - 1] > .02]; own = {0.0, W} | {s for s, _ in prof} | {o[k] for o in ops for k in ('s0', 's1')}; S = [s for i, s in enumerate(S) if s in own or all(abs(s - x) > 2.2 for x in own)]; cols = []; runs = {}
    near = lambda v: min([z for z in Hz if abs(z - v) < .4] + [1e9], key=lambda z: abs(z - v)) if any(abs(z - v) < .4 for z in Hz) else g8(v)
    q = lambda P, us, vs, st, tn, flip=False: c.strip(st, [fr(*p) for p in (P[::-1] if flip else P)], us[::-1] if flip else us, vs[::-1] if flip else vs, u0, 'body', tn, tag=tag)

    def edge(s, k):
        """up to where the render still sticks: the broken line moved inwards by an uneven distance"""
        if not broken: return 1e9
        b = max(17 + 8 * math.sin(s * .083 + u0) + 6 * math.sin(s * .21 + u0 * 1.7), 5.0) * k; xs = [s + b * t for t in (-1, -.8, -.5, -.2, 0, .2, .5, .8, 1)] + [p[0] for p in prof if abs(p[0] - s) < b]; m = 1e9
        for x in xs:
            if not 0 <= x <= W: continue
            z = min(lerp(prof, x, -1), lerp(prof, x, 1)); m = min(m, z - math.sqrt(max(b * b - (x - s) ** 2, 0))) if z < crown[0] - .5 else m
        return m
    seen = {}

    def torn(s, k):
        """the same edge along the brick courses, without the thin splinters of render that would not have stayed up"""
        s = round(s * 2) / 2
        if (s, k) not in seen: lows = [min(edge(min(max(s + m + x, 0.0), W), k) for x in (-9, -3, 3, 9)) for m in (-9, 0, 9)]; e = max(lows); seen[s, k] = e if e > 1e8 else math.floor(e / COURSE) * COURSE
        return seen[s, k]
    for a, b in zip(S[:-1], S[1:]):
        m = (a + b) / 2; t0, t1 = cr.get(a) or near(lerp(prof, a, 1)), cr.get(b) or near(lerp(prof, b, -1)); mine = [o for o in ops if o['s0'] - .01 <= a and o['s1'] + .01 >= b]
        zs = sorted({0.0} | {z for z in set(levels) | {o[k] for o in mine for k in ('z0', 'z1')} if 0 < z <= min(t0, t1) + 1e-6}); cells = [(z0, z1, z0, z1) for z0, z1 in zip(zs[:-1], zs[1:])]
        if max(t0, t1) - zs[-1] > .02: cells.append((zs[-1], t0, zs[-1], t1))
        full = []
        for z0, za, _, zb in cells: mid = z0 + min(1.0, (max(za, zb) - z0) / 3); full.append(not any(o['z0'] - .01 <= z0 and mid < o['z1'] for o in mine))
        E_ = {0: (torn(a, 1.0), torn(b, 1.0)), -th: (torn(a, .5), torn(b, .5))}
        for i, (z0, za, _, zb) in enumerate(cells):
            if not full[i]: continue
            bd = max([k for k, z in enumerate(levels) if z <= z0 + .01] + [0]); base = levels[bd]; b0 = band[bd]
            for face_, (st, tn), fl in ((0, out(b0), False), (-th, inn(b0, m), True)):
                bs, vb = (base, vst[bd]) if face_ == 0 else (lev0[b0], 0.0); H = strip_h(st); ca, cb = (z0 if e < z0 + 2.5 else t if e > t - 2.5 else g8(e) for e, t in zip(E_[face_], (za, zb)))
                if st == 'brick': ca, cb = za, zb
                mid = []
                if face_ == 0 and b - a > (20 if ca == cb else 6) and max(ca, cb) > z0 and min(za, zb) > z0 + 5 and (za - ca > .01 or zb - cb > .01):          # the render breaks in steps between the columns too, never aslant
                    mid = courses(a, b, max(ca, z0 + 1), max(cb, z0 + 1), lambda x: max(torn(x, 1.0), z0 + 1), lambda x: za + (zb - za) * (x - a) / (b - a) - 2.5, u0)
                pc = [([(a, z0), (b, z0), (b, cb), *mid[::-1], (a, ca)], st, tn, bs, vb)] * (max(ca, cb) > z0) + [([(a, ca), *mid, (b, cb), (b, zb), (a, za)], 'brick', brk, base, 22.0 if bd else 0.0)] * (za - ca > .01 or zb - cb > .01)
                for Q, s_, t_, bs_, vb_ in pc:
                    if len(Q) == 4 and abs(Q[3][1] - Q[2][1]) < 1e-6 and abs(Q[0][1] - Q[1][1]) < 1e-6 and len(pc) == 1 and i < len(cells) - 1: runs.setdefault((Q[0][1], round(Q[2][1], 3), face_), []).append([a, b, s_, t_, bs_, vb_]); continue
                    Q = [p for k, p in enumerate(Q) if p != Q[k - 1]]; Hq = strip_h(s_); k = min(1.0, (Hq - vb_) / max(max(p[1] for p in Q) - bs_, 1e-6)); q([(p[0], p[1], face_) for p in Q], [p[0] for p in Q], [(p[1] - bs_) * k + vb_ for p in Q], s_, t_, fl)
            top_ = i == len(cells) - 1
            if top_ or not full[i + 1]:
                cl = math.hypot(b - a, zb - za); cu = (a * 3.1 + za) % 200; P = [(a, za), (b, zb), (b, zb, -th), (a, za, -th)]
                if top_ and broken and abs(zb - za) > b - a: v = 22 + (min(za, zb) * 1.0) % 14; k = min(1.0, 120 / cl); q(P, [0, 0, th, th], [v + (cl * k if za > zb else 0), v + (cl * k if zb > za else 0), v + (cl * k if zb > za else 0), v + (cl * k if za > zb else 0)], 'brick', brk)
                else: q(P, [cu, cu + cl, cu + cl, cu], [3, 3, 3 + th, 3 + th], *(((crown[1], (1, 1, 1)) if min(za, zb) > crown[0] - .5 else (top, rub if top == 'rubble' else (1, 1, 1))) if top_ else ('stone', (1, 1, 1))))
            if i and not full[i - 1]: q([(a, z0, -th), (b, z0, -th), (b, z0), (a, z0)], [a, b, b, a], [40, 40, 40 + th, 40 + th], *(rev or (out(1) if len(lev0) > 1 and out(1)[0] != 'slate' else out(0))))
        L, R = [], []
        for i, (z0, za, _, zb) in enumerate(cells):
            if full[i]: L.append((z0, za)); R.append((z0, zb))
        cols.append((a, b, L, R))
    for (z0, z1, face_), rs in runs.items():
        m = [rs[0]]
        for x in rs[1:]:
            if abs(x[0] - m[-1][1]) < .01 and x[2:] == m[-1][2:]: m[-1] = [m[-1][0], x[1]] + x[2:]
            else: m.append(x)
        for a, b, st, tn, base, vb in m: H = strip_h(st); q([(a, z0, face_), (b, z0, face_), (b, z1, face_), (a, z1, face_)], [a, b, b, a], [min(v - base + vb, H) for v in (z0, z0, z1, z1)], st, tn, face_ < 0)

    def minus(A, B):
        out_ = []
        for lo, hi in A:
            seg = [(lo, hi)]
            seg = [s for s in seg if s[1] - s[0] > .02]
            for x, y in B: seg = [r for s in seg for r in ((s[0], min(s[1], x)), (max(s[0], y), s[1])) if r[1] - r[0] > .02]
            out_ += seg
        return out_
    for k in range(len(cols) + 1):
        s = cols[k][0] if k < len(cols) else cols[-1][1]; l = cols[k - 1][3] if k else []; r = cols[k][2] if k < len(cols) else []
        for A, B, f in ((l, r, False), (r, l, True)):
            for z0, z1 in minus(A, B):
                hole = any((abs(o['s0'] - s) < .03 or abs(o['s1'] - s) < .03) and o['z0'] - .1 <= z0 and z1 <= o['z1'] + .1 for o in ops); cut = sorted({z0, z1} | {v for v in levels if z0 < v < z1}); whole = k in (0, len(cols)) or hole      # a corner or a reveal keeps its render; a break shows the bricks
                for a, b in zip(cut[:-1], cut[1:]):
                    bd = max([i for i, v in enumerate(levels) if v <= a + .01] + [0]); st, tn = (rev if rev and hole else out(band[bd])) if whole else ('brick', brk); H = strip_h(st); v0 = min(a - levels[bd] + (24 if bd else 0), max(H - (b - a), 0))
                    q([(s, a), (s, a, -th), (s, b, -th), (s, b)], [0, th, th, 0], [v0, v0, min(v0 + b - a, H), min(v0 + b - a, H)], st, tn, f)


def open_top(o, prof):
    """a window whose lintel would be thinner than 14 u has none left"""
    s = [o['s0'] + (o['s1'] - o['s0']) * t for t in np.linspace(.02, .98, 9)] + [x for x, _ in prof if o['s0'] < x < o['s1']]
    return dict(o, z1=1999.0) if min(min(lerp(prof, x, 1), lerp(prof, x, -1)) for x in s) < o['z1'] + 14 else o


def to_jambs(prof, ops):
    """a break runs along the side of a window rather than leave a splinter of wall beside it"""
    J = [o[k] for o in ops for k in ('s0', 's1')]; P = [list(p) for p in prof]
    for i in range(1, len(P) - 1):
        n = min(J, key=lambda x: abs(x - P[i][0]), default=None)
        if n is not None and abs(n - P[i][0]) < 12 and P[i - 1][0] <= n <= P[i + 1][0]: P[i][0] = n
    return [tuple(p) for p in P]


def flame(c, fr, prof, q, r, wind):
    """soot over a window: a sheet just off the wall, only where the wall behind it still stands. Smooth render takes the painted flame; on brick, roughcast and
    slate the wall's own surface is drawn again, darker, in two uneven bands"""
    low = lambda a, b: min(lerp(prof, a + (b - a) * t, 1 if t < 1 else -1) - 20 for t in np.linspace(0, 1, 9)); z1 = min(q['z1'], low(q['s0'], q['s1']))
    if z1 - q['z0'] < 24: return
    vm = [v for v in c.vmap if v[1] > q['z0'] + .1]
    if vm[0][2][0] == 'plaster':
        a, b = (0, 1) if wind > 0 else (1, 0); f = 1.0 if z1 == q['z1'] else min(1.0, (z1 - q['z0']) / (q['z1'] - q['z0'])); c.m.add([fr(q['s0'], q['z0'], .6), fr(q['s1'], q['z0'], .6), fr(q['s1'], z1, .6), fr(q['s0'], z1, .6)], [cuv_('soot', a, 0), cuv_('soot', b, 0), cuv_('soot', b, f), cuv_('soot', a, f)], 'b', 'extra', vm[0][2][1], 0, 'soot'); return
    h = z1 - q['z0']; o0, o1 = q['o']; zz = [q['z0'], q['z0'] + h * .45, z1]; w = [(o0, o1), (o0 + 2, o1 - 3), (o0 + (o1 - o0) * (.45 if wind > 0 else .2), o0 + (o1 - o0) * (.85 if wind > 0 else .55))]
    for i, k in enumerate((.34, .6)):
        cut = sorted({zz[i], zz[i + 1]} | {v[0] for v in vm if zz[i] + .5 < v[0] < zz[i + 1] - .5})
        for a, b in zip(cut[:-1], cut[1:]):
            z0_, z1_, (st, tn), bs, vb = [v for v in vm if v[0] <= a + .6][-1] if any(v[0] <= a + .6 for v in vm) else vm[0]; f = lambda z: (z - zz[i]) / (zz[i + 1] - zz[i]); L_ = lambda z, e: w[i][e] + (w[i + 1][e] - w[i][e]) * f(z); P = [(L_(a, 0), a), (L_(a, 1), a), (L_(b, 1), b), (L_(b, 0), b)]; H = strip_h(st)
            c.strip(st, [fr(s, z, .6) for s, z in P], [s for s, _ in P], [min(z - bs + vb, H) for _, z in P], c.wall_u0, 'extra', tuple(k * v for v in tn), tag='soot')


def jag(r, pts, step=30.0, amp=9.0, cap=None):
    """a broken edge along the coarse line pts: short slopes and brick steps"""
    out = [pts[0]]
    for (a, za), (b, zb) in zip(pts[:-1], pts[1:]):
        n = max(1, int(round((b - a) / step)))
        for i in range(1, n + 1):
            f = i / n; s = a + (b - a) * f; z = za + (zb - za) * f + (float(r.uniform(-amp, amp)) if i < n else 0); z = min(z, cap(s)) if cap else z
            if r.rand() < .45 and i < n: out.append((s, out[-1][1]))             # a clean step where a course broke off
            out.append((s, z))
    return out


class Heap:
    """rubble as a height field over the footprint and a skirt outside it; slopes stay walkable"""
    def __init__(self, x0, y0, x1, y1, r, base=10.0, amp=9.0, skirts=((15, 30),) * 4, cell=26.0):
        o = skirts; self.box = (x0, y0, x1, y1); ax = lambda a, b, lo, hi: np.unique(np.concatenate([[a - q for q in lo], np.linspace(a, b, max(2, int(round((b - a) / cell))) + 1), [b + q for q in hi]]))
        self.X, self.Y = ax(x0, x1, o[3], o[1]), ax(y0, y1, o[0], o[2]); gx, gy = np.meshgrid(self.X, self.Y, indexing='ij'); self.gx, self.gy = gx, gy; ph = r.uniform(0, 6.28, 8); w = r.uniform(.6, 1.5, 8) / 60
        n = sum(np.sin(gx * w[i] * math.cos(ph[i]) + gy * w[i] * math.sin(ph[i]) + ph[(i + 3) % 8]) for i in range(8)) / 3.0; d = np.maximum(np.maximum(x0 - gx, gx - x1), np.maximum(y0 - gy, gy - y1)); self.d = d; self.H = np.maximum(base + amp * n, base * .4)

    def hill(self, x, y, h, rad): k = np.clip(1 - np.hypot(self.gx - x, self.gy - y) / rad, 0, 1); self.H = np.where(k > 0, np.maximum(self.H, h * k ** .8), self.H)

    def flat(self, x, y, rad, h, k=.5):
        """keep a doorway low, and the ground under a window"""
        q = np.hypot(self.gx - x, self.gy - y); self.H = np.minimum(self.H, h + np.maximum(q - rad, 0) * k)

    def settle(self, rim=None, edge=20.0, slope=.60):
        """slopes a player can walk; rim(x, y) -> (distance outside the wall's middle, width of the rubble there)"""
        inn = self.d <= .01; self.H = np.where(self.d > -.01, np.minimum(self.H, edge), self.H); i0, i1 = np.flatnonzero(inn.any(1))[[0, -1]]; j0, j1 = np.flatnonzero(inn.any(0))[[0, -1]]; H = self.H[i0:i1 + 1, j0:j1 + 1]; dx, dy = np.diff(self.X[i0:i1 + 1])[:, None], np.diff(self.Y[j0:j1 + 1])[None]
        for _ in range(60): H[1:] = np.minimum(H[1:], H[:-1] + slope * dx); H[:-1] = np.minimum(H[:-1], H[1:] + slope * dx); H[:, 1:] = np.minimum(H[:, 1:], H[:, :-1] + slope * dy); H[:, :-1] = np.minimum(H[:, :-1], H[:, 1:] + slope * dy)
        for i, j in np.argwhere(~inn):
            o, wd = rim(self.X[i], self.Y[j]); h0 = self.H[min(max(i, i0), i1), min(max(j, j0), j1)]; self.H[i, j] = max(h0, 3.0) * (1 - o / wd)
        return self

    def z(self, x, y):
        i = int(np.clip(np.searchsorted(self.X, x) - 1, 0, len(self.X) - 2)); j = int(np.clip(np.searchsorted(self.Y, y) - 1, 0, len(self.Y) - 2)); u = np.clip((x - self.X[i]) / (self.X[i + 1] - self.X[i]), 0, 1); v = np.clip((y - self.Y[j]) / (self.Y[j + 1] - self.Y[j]), 0, 1); H = self.H; a, b, c, d = H[i, j], H[i + 1, j], H[i + 1, j + 1], H[i, j + 1]; g = self.gnd(x, y) if getattr(self, 'gnd', None) else 0.0
        return g + float(a + (b - a) * u + (c - b) * v if u >= v else a + (c - d) * u + (d - a) * v)

    def draw(self, c, u0, tint=(1, 1, 1)):
        Hs = strip_h('rubble'); Y = self.Y; vs, v, up = [], 0.0, True          # the strip runs up and down again, so rows meet without a seam
        for d in np.diff(Y):
            if (v + d > Hs) if up else (v - d < 0): up = not up
            w = v + d if up else v - d; vs.append((v, w)); v = w
        G = np.array([[self.gnd(x, y) for y in Y] for x in self.X]) if getattr(self, 'gnd', None) else self.H * 0
        for i in range(len(self.X) - 1):
            for j in range(len(Y) - 1):
                x, X, y, Y1 = self.X[i], self.X[i + 1], Y[j], Y[j + 1]; h = [self.H[i, j], self.H[i + 1, j], self.H[i + 1, j + 1], self.H[i, j + 1]]
                v0, v1 = vs[j]; P = [(x, y, h[0] + G[i, j]), (X, y, h[1] + G[i + 1, j]), (X, Y1, h[2] + G[i + 1, j + 1]), (x, Y1, h[3] + G[i, j + 1])]; uv = [(x, v0), (X, v0), (X, v1), (x, v1)]
                for t in ((0, 1, 2), (0, 2, 3)):
                    if max(h[k] for k in t) > -.5: c.strip('rubble', [P[k] for k in t], [uv[k][0] for k in t], [uv[k][1] for k in t], u0, 'extra', tint, 90, 'heap')


def beam(c, p, q, w=8.0, h=9.0, seg=70.0, tag='', cell='char', tip=.85, slant=3.0):
    """a timber from p to q, charred unless told otherwise; its far end is burnt thinner and broken off slanting"""
    if c.lod == 2 and np.linalg.norm(np.subtract(q, p)) < 60: return
    p, q = np.asarray(p, float), np.asarray(q, float); d = q - p; L = np.linalg.norm(d); d /= L; s = np.cross(d, Z); s = s / np.linalg.norm(s) if np.linalg.norm(s) > .05 else np.array([1.0, 0, 0]); u = np.cross(s, d); n = 1 if c.lod else max(1, int(round(L / seg))); R = lambda o, k, e=0: [o + s * (w / 2 * k) * a + u * (h / 2 * k) * b + d * (e * b + e * .5 * a) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = sorted({i / n for i in range(n + 1)} | ({max(0, 1 - min(14, L * .3) / L)} if tip < .7 and n == 1 and c.lod == 0 else set())); A = [R(p + d * L * t, 1.0 if t < 1 or c.lod else tip, slant if t == 1 else 0) for t in f]; st = cell in STRIPS
    for i in range(len(f) - 1):
        for k in range(4):
            j = (k + 1) % 4; P = [A[i][k], A[i + 1][k], A[i + 1][j], A[i][j]]; a, b = f[i] * L, f[i + 1] * L; uv = [suv(cell, *t, k * 131.0) for t in ((a, 1), (b, 1), (b, 9), (a, 9))] if st else [cuv_(cell, *t) for t in ((0, k * .25), (1, k * .25), (1, k * .25 + .25), (0, k * .25 + .25))]; m = (A[i][k] + A[i][j]) / 2 - (p + d * L * f[i])
            if np.dot(np.cross(P[1] - P[0], P[2] - P[0]), m) < 0: P, uv = P[::-1], uv[::-1]
            c.m.add(P, uv, 'b', 'trim', c.own(cell), 0, tag)
    if c.lod == 0:
        for A_, sg in ((A[0], -1), (A[-1], 1)):
            P = A_ if np.dot(np.cross(A_[1] - A_[0], A_[2] - A_[0]), d) * sg > 0 else A_[::-1]; c.cell('beam_end' if st else cell, P, fr=(0, 0, 1, 1) if st else (0, 0, .3, 1), tag=tag)


def near2(a, b, p, q, gap=11.0, n=1):
    """do two beams on the ground cross or touch (n = 4: run on top of each other)?"""
    t = np.linspace(0, 1, 15)[:, None]; A, B = a + (b - a) * t, p + (q - p) * t; return int((np.linalg.norm(A[:, None] - B[None], axis=2) < gap).any(1).sum()) >= n


def lay_beams(c, hp, q, I, nb, ctr, laid, char, sootf, skip=None, longest=135):
    """fallen timbers, most of them in loose bundles round the centres ctr; they rest on the rubble and on each other"""
    laid3 = []
    for i in range(nb):
        if q.rand() < .62: x, y, an = ctr[i % len(ctr)]; x, y, an = x + float(q.normal()) * 26, y + float(q.normal()) * 26, an + float(q.normal()) * .12
        else: x, y, an = float(q.uniform(I[0], I[2])), float(q.uniform(I[1], I[3])), float(q.uniform(0, 3.14))
        l = float(q.uniform(60, longest)); e = np.array([math.cos(an), math.sin(an)]) * l / 2; a, b = np.array([x, y]) - e, np.array([x, y]) + e; a, b = np.clip(a, I[:2], I[2:]), np.clip(b, I[:2], I[2:])
        if skip and any(skip(a + (b - a) * t) for t in (0, .33, .67, 1)) or math.dist(a, b) < 46: continue
        za, zb = hp.z(*a), hp.z(*b); up = max(hp.z(*(a + (b - a) * t)) - (za + (zb - za) * t) for t in np.linspace(0, 1, 9)) + 4.25 - 2.0; k = sum(near2(a, b, p, q_) for p, q_ in laid) + 9 * any(near2(a, b, p, q_, 9, 4) for p, q_ in laid); za, zb = za + up, zb + up
        for _ in range(8):                                      # beams lie on each other, never in each other's top
            dz = [abs(za + (zb - za) * t - (p[2] + (q_[2] - p[2]) * u)) for p, q_ in laid3 for t in np.linspace(0, 1, 9) for u in np.linspace(0, 1, 9) if math.dist(a + (b - a) * t, p[:2] + (q_[:2] - p[:2]) * u) < 16]
            if not dz or min(dz) > 2.2: break
            za, zb = za + 1.5, zb + 1.5
        if k < 2: laid.append((a, b)); laid3.append((np.array([*a, za]), np.array([*b, zb]))); beam(c, (*a, za), (*b, zb), 7.5, 8.5, cell=char if q.rand() < .8 or sootf else 'timber2', tip=.5 if q.rand() < .25 else .88)


def chunks(c, hp, r, n, spots, box, roof):
    """single bricks, stones, lumps and tiles on the heap, most of them at the foot of what fell: too low to stop a foot"""
    if c.lod: return
    x0, y0, x1, y1 = box; tile = 'slate' if roof == 'slate' else 'ridge'
    for i in range(n):
        if spots and r.rand() < .72: x, y = spots[r.randint(len(spots))]; x, y = x + float(r.normal()) * 17, y + float(r.normal()) * 17
        else: x, y = float(r.uniform(x0, x1)), float(r.uniform(y0, y1))
        if not hp.X[0] + 8 < x < hp.X[-1] - 8 or not hp.Y[0] + 8 < y < hp.Y[-1] - 8 or hp.z(x, y) < 1: continue
        k = r.rand(); a, b, h, st = (float(r.uniform(13, 24)), float(r.uniform(9, 14)), float(r.uniform(7, 11)), ['brick_c', 'stone', 'white2'][r.randint(3)]) if k < .27 else (12.0, 8.0, 1.6, tile) if k < .55 else (10.0, 4.8, 3.2, 'brick_c')
        an = float(r.uniform(0, 3.14)); z = hp.z(x, y); e = np.array([math.cos(an), math.sin(an), float(r.uniform(-.3, .3))]); g = np.array([-math.sin(an), math.cos(an), float(r.uniform(-.3, .3))])
        e /= np.linalg.norm(e); g -= e * (g @ e); g /= np.linalg.norm(g); q = np.cross(e, g); o = np.array([x, y, z - h * .4 + (.8 if h < 2 else 0)]) - e * a / 2 - g * b / 2; c.box(o, e * a, g * b, q * h, st, 'xXyYZ', u0=i * 23.0, tag='chunk')


def slab(c, hp, r, x, y, face, back, edge, tag, thick=9.0, size=(44, 74, 28, 48)):
    """a piece of wall or roof lying tilted in the rubble: closed, its low side buried, its high side no taller than a step"""
    a, b, an = float(r.uniform(*size[:2])), float(r.uniform(*size[2:])), float(r.uniform(0, 6.28)); e, g = np.array([math.cos(an), math.sin(an)]), np.array([-math.sin(an), math.cos(an)]); C = [(-.5, -.5), (.5, -.42), (.5, .22), (.22, .5), (-.44, .5)]; P = [np.array([x, y]) + e * a * u + g * b * v for u, v in C]
    q = np.array([[*p, 1] for p in P]); hz = np.array([hp.z(*p) for p in P]); k = np.linalg.lstsq(q, hz, rcond=None)[0]; k[:2] += g * float(r.uniform(.10, .24)); base = q @ k; base += (hz - base).min() + float(r.uniform(4, 7)); lo = [np.array([*p, z]) for p, z in zip(P, base)]; n = np.array([-k[0], -k[1], 1.0]); n /= np.linalg.norm(n); dn = -n * thick; hi = lo; bot = [p + dn for p in hi]
    f = lambda Q, us, vs, st, tn: c.strip(st, Q, us, vs, 57.0 * (x % 7), 'body', tn, tag=tag); us, vs = [a * u + a / 2 for u, _ in C], [30 + b * v + b / 2 for _, v in C]; H = strip_h(face[0]); vs = vs if H > 90 else [v - 29 for v in vs]; f(hi, us, vs, *face); f(bot[::-1], us[::-1], [1 + (v - min(vs)) * min(1.0, (strip_h(back[0]) - 2) / b) for v in vs[::-1]], *back)
    for i in range(5): j = (i + 1) % 5; l = math.dist(P[i], P[j]); f([bot[i], bot[j], hi[j], hi[i]], [0, l, l, 0], [2, 2, 2 + thick, 2 + thick], *edge)


def stack(c, x, y, h, tag, z, tint=(.86, .84, .84)):
    """the chimney, which outlives the house: breast with a hearth on the ground floor, a shaft above it, broken off slanting"""
    H = strip_h('brick'); K = dict(layer='body', tag=tag); s1 = z[1] - 44; R = lambda w, d, zz: [np.array([x + a * w / 2, y + b * d / 2, zz]) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; top = R(27, 23, h); top = [p + Z * (.30 * (p[0] - x) + .2 * (p[1] - y)) for p in top]; lv = [R(52, 30, 0), R(52, 30, s1), R(27, 23, s1 + 30)]; zz = s1 + 30
    while h - 8 - zz > H - 22: zz += H - 22; lv.append(R(27, 23, zz))
    lv.append(top)
    for i, (A, B) in enumerate(zip(lv[:-1], lv[1:])):
        for k in range(4):
            j = (k + 1) % 4; l0, l1 = math.dist(A[k], A[j]), math.dist(B[k][:2], B[j][:2]); m = max(l0, l1); v0 = 22.0 if i else 0.0; c.strip('brick', [A[k], A[j], B[j], B[k]], [(m - l0) / 2, (m + l0) / 2, (m + l1) / 2, (m - l1) / 2], [v0, v0, min(v0 + B[j][2] - A[j][2], H), min(v0 + B[k][2] - A[k][2], H)], k * 60 + 11, tint=tint, **K)
    c.strip('brick', top, [0, 27, 27, 0], [30, 30, 53, 53], tint=tint, **K)
    if c.lod < 2:
        for sg, zz in ((-1, 14.0), (1, z[1] + 34)):
            w, d = (13, 15.4) if zz < 20 else (9, 11.9); hh = 30 if zz < 20 else 20
            if zz + hh < h - 20: q = [(x + a * w * -sg, y + sg * d, zz + b * hh) for a, b in ((-1, 0), (1, 0), (1, 1), (-1, 1))]; c.cell('dark', q, tag='hearth')


def skeleton(c, FR, z, prof, party, r):
    """what is left of the timber storeys: two or three bays that still hold together on the stone walls, elsewhere stumps"""
    zt = z[2] if len(z) > 2 else z[1] + 100; runs = []
    for w in range(4):
        if party[w]: continue
        fr = FR[0][w]; a = None
        for s in np.arange(10, fr.W - 6, 6.0):
            ok = all(z[1] - 8 < lerp(prof[w], s + e) < z[1] + 40 for e in (-5, 0, 5))
            if ok: a = s if a is None else a; b = s
            if (not ok or s + 6 >= fr.W - 6) and a is not None: runs.append((b - a, w, a, b)); a = None
    runs.sort(key=lambda t: -t[0])
    for i, (ln, w, a, b) in enumerate(runs):
        fr = FR[0][w]; top = lambda s: lerp(prof[w], s); used = (1e9, -1e9)
        if i < 2 and ln > 96 and (i == 0 or r.rand() < .6):
            nb = min(3, int((ln - 8) // 42)); bay = float(r.uniform(38, min(48, (ln - 8) / nb))); s0 = a + 4 + float(r.uniform(0, 1)) * (ln - 8 - nb * bay); used = (s0 - 30, s0 + nb * bay + 30); zb = min(top(s0 + bay * k) for k in range(nb + 1)) + 3; at = lambda s, zz, d=0.0: fr(s, zz, -T / 2 + d); lean = float(r.uniform(-5, 5)); hs = [(zt - zb - 8) * (1.0 if k < nb else float(r.uniform(.45, .8))) for k in range(nb + 1)]; hs = hs if r.rand() < .5 else hs[::-1]
            beam(c, at(s0 - 7, zb), at(s0 + nb * bay + float(r.uniform(6, 14)), zb), 10, 9, tip=1)
            for k in range(nb + 1): s = s0 + bay * k; beam(c, at(s, zb + 3), at(s + lean, zb + hs[k]), 8, 8, tip=.8 if hs[k] < zt - zb - 9 else 1.0, slant=4 if hs[k] < zt - zb - 9 else 0)
            for k in range(nb):
                g = min(hs[k], hs[k + 1]); m = g * .48; beam(c, at(s0 + bay * k + 3, zb + m, .3), at(s0 + bay * (k + 1) - 3, zb + m, .3), 6, 7, tip=1, slant=0)
            tall = [k for k in range(nb + 1) if hs[k] > zt - zb - 9]; k = 0 if hs[0] > hs[-1] else nb - 1
            if len(tall) > 1: beam(c, at(s0 + bay * tall[0] - 5 + lean, zb + hs[tall[0]] + 3), at(s0 + bay * tall[-1] + 9 + lean, zb + hs[tall[0]] + 3), 9.8, 8, tip=1)
            beam(c, at(s0 + bay * k + 5, zb + 5, -.9), at(s0 + bay * (k + 1) - 5, zb + min(hs[k], hs[k + 1]) * .46, -.9), 5.5, 6, tip=1, slant=0)
        s = a + float(r.uniform(4, 30))
        while s < b - 6:
            if not used[0] < s < used[1] and r.rand() < .45: beam(c, fr(s, top(s) - 3, -T / 2), fr(s + float(r.uniform(-3, 3)), top(s) + float(r.uniform(8, 32)), -T / 2), 8, 8, tip=.7, slant=4)
            s += float(r.uniform(38, 60))


def floor_marks(c, f2, P, z, O, n):
    """where the burnt floors sat in the wall: a row of empty joist pockets on the inside"""
    if c.lod > 1: return
    fi = Frame(f2(f2.W, 0, -T)[:2], f2(0, 0, -T)[:2]); W = f2.W
    for k in range(1, n):
        for s in np.arange(22, W - 18, 31.0):
            if min(lerp(P, s - 6), lerp(P, s + 6)) < z[k] + 6 or any(o['s0'] - 7 < s < o['s1'] + 7 and o['z0'] < z[k] and o['z1'] > z[k] - 16 for o in O): continue
            c.cell('dark', [fi(W - s - 4, z[k] - 12, .5), fi(W - s + 4, z[k] - 12, .5), fi(W - s + 4, z[k] - 2, .5), fi(W - s - 4, z[k] - 2, .5)], tag='pocket')


def pick_breach(kind, seed, FR, ops, prof, party, free, front, blocked):
    """an opening to walk through, on a side with open ground in front, clear of every door. -> (wall, middle, width) or None"""
    q = key_rng(seed, 'breach'); out = []
    for w in range(4):
        F = FR[0][w].W
        if party[w] or F <= 150: continue
        bw = min(110.0 if kind == 'collapsed' else 84.0, F * .5)
        for x in np.linspace(bw / 2 + 26, F - bw / 2 - 26, 9):
            if any(abs(x - (o['s0'] + o['s1']) / 2) < bw / 2 + (o['s1'] - o['s0']) / 2 + 28 for o in ops[0, w] if o['kind'] == 'door'): continue
            if any(a < x + bw / 2 and b > x - bw / 2 for a, b in (blocked or {}).get(w, ())): continue
            out.append(((free[w] < 72) * 3 + (w == front) * (kind == 'burnt') + .6 * q.rand(), w, float(x), bw))
    out = [t for t in out if free[t[1]] >= 48] or out; return min(out)[1:] if out else None


def ruin(L, W, eave, ridge, axis, roof, H, seed, front, doors, free, party, z, kind=None, lods=(0, 1, 2), facade='timber', blocked=None, climb=False):
    from assemble import plan_openings, weld_t, C4_
    r = key_rng(seed, 'ruin'); big = min(L, W) >= 150; kind = kind or KINDS[int(r.choice(4, p=[.36, .34, .22, .08]))] if big else kind or ('burnt' if r.rand() < .5 else 'collapsed')
    if kind == 'cut' and (len(z) < 3 or max(L, W) < 190 or z[1] < 112): kind = 'collapsed'
    n = len(z) - 1; C = C4_((-L / 2, -W / 2, L / 2, W / 2)); FR = [[Frame(C[w], C[(w + 1) % 4]) for w in range(4)] for _ in range(n)]; gables = {'x': (1, 3), 'y': (0, 2)}[axis] if roof == 'gable' else (); R = Roof((-L / 2, -W / 2, L / 2, W / 2), eave, ridge, axis, 'gable', [0.01] * 4) if roof != 'flat' else None
    H = dict(H, mix=True, rooms=0); ops = plan_openings(FR, z, n, party, front, doors, H, gables, R, False, False, None, True, facade, blocked=blocked); wood = facade == 'timber' and n > 1
    for w in range(4):                                          # no sash and no glass left: every hole on the ground is one a crouched player fits through
        for o in ops[0, w]:
            if o['kind'] != 'door': o['z1'] = min(o['z0'] + 62, z[1] - 14); o['z0'] = min(o['z0'], o['z1'] - 62)
    span = L if axis == 'x' else W; keep = None; cutw = None
    if kind == 'cut':                                          # which end of the house still stands: away from the front if it can, against a neighbour if there is one
        ends = [3, 1] if axis == 'x' else [0, 2]; ends.sort(key=lambda w: (not party[w], w == front, key_rng(seed, 'end', w).rand())); keep = ends[0]; f = float(r.uniform(.42, .6)); cutw = max(f * span, 100.0)
    # the coarse height of each wall, along s
    prof = {}
    for w in range(4):
        F = FR[0][w].W; q = key_rng(seed, 'wall', w); gab = w in gables; gz = (lambda s: R.under(s - F / 2)) if gab else (lambda s: eave)
        if kind == 'lot': b = float(q.uniform(9, 12)); gone = q.rand() < .5; pts = [(0, b), (F * .3, b + 3), (F * .36, 6.0 if gone else b), (F * .62, 6.0 if gone else max(b - 4, 8)), (F, b)]; prof[w] = jag(q, pts, 60, 2); continue
        if kind == 'burnt':
            if wood and not party[w]: t = max(z[1] + 6, TALL + 6); pts = [(0, t), (F * float(q.uniform(.2, .4)), t), (F * float(q.uniform(.45, .7)), 50 if q.rand() < .5 else t), (F, t)]
            elif gab: pts = [(0, eave * float(q.uniform(.86, 1)))] + [(F * k, min(gz(F * k), eave + ridge * float(q.uniform(.72, 1)))) for k in (.25, .5, .75)] + [(F, eave * float(q.uniform(.86, 1)))]; pts = [(0, eave - 4), (F / 2 - R.yb, gz(F / 2 - R.yb) - 2), (F / 2 - 9, gz(F / 2 - 9) - 2), (F / 2 + 9, gz(F / 2 + 9) - 2), (F / 2 + R.yb, gz(F / 2 + R.yb) - 2), (F, eave - 4)] if q.rand() < .62 or party[w] else pts
            else: m = float(q.uniform(.35, .7)); pts = [(0, eave - 3), (F * (m - .2), eave - 6), (F * m, max(eave * float(q.uniform(.5, .72)), 90)), (F * min(m + .2, .92), eave - 10), (F, eave - 3)]
        else:
            if party[w]: k = float(q.uniform(.7, .95)); pts = [(0, eave * k), (F * .5, eave * min(k + .1, 1) - 4), (F, eave * (k - .15))]
            else: a, b, m = (float(x) for x in q.uniform((.28, .22, .16), (.72, .66, .42))); pts = [(0, max(eave * a, 54)), (F * .33, max(eave * m, 40)), (F * .66, max(eave * b, 50)), (F, max(eave * a * .9, 54))]
            if wood and not party[w]: pts = [(s, min(zz, max(z[1], TALL) + 4)) for s, zz in pts]
        if kind == 'cut': continue
        prof[w] = tiers(to_jambs(jag(q, pts, max(34, F / 7, eave / 9), 7 if kind == 'burnt' else 11, (lambda s, gz=gz: gz(s) - 1) if gab else (lambda s: eave)), [o for k in range(n + 1) for o in ops.get((k, w), [])]))
    breach = pick_breach(kind, seed, FR, ops, prof, party, free, front, blocked) if kind in ('collapsed', 'burnt') else None
    if breach:                                                  # its sides are steeper than a foot can hold, up to where the wall is out of reach
        w, x, bw = breach; pr = prof[w]; F = FR[0][w].W; g = bw / 2; l_, r_ = [p for p in pr if p[0] < x - g - 16], [p for p in pr if p[0] > x + g + 16]; hl, hr = lerp(pr, max(x - g - 16, 1), -1), lerp(pr, min(x + g + 16, F - 1), 1); lo = 7.0; prof[w] = l_ + [(x - g - 16, hl), (x - g - 9, hl * .66), (x - g - 6, hl * .5), (x - g, lo), (x + g, lo), (x + g + 5, hr * .36), (x + g + 10, hr * .58), (x + g + 16, hr)] + r_
    brown = lambda t, k: tuple(k * v for v in t)
    parts, trims, body, extra, hulls = None, [], None, None, []
    for lod in lods:
        c = Ctx(lod, 4); c.paint = H['paint']; H['c_hulls'] = []; wallc = [(.80, .84, .74), (.86, .76, .62), (.74, .80, .84), (.88, .84, .70), (.84, .70, .66)]; rr = key_rng(seed, 'look'); pal = [wallc[i] for i in rr.permutation(5)]; tint = H['tint']; sootf = kind == 'burnt'; cutdoors = []
        rub = {'burnt': share(brown(tint, .5)), 'lot': (.62, .64, .52)}.get(kind, share(tint)); brk = (.62, .58, .56) if sootf else (1, 1, 1); slated = facade == 'slate'; blk = BURNT[0]
        def out(b, w=None): return (H['strip'], tint) if b == 0 else ('brick', brk) if slated and sootf else ('slate', (1, 1, 1)) if slated and not (w is not None and party[w]) else (H['strip_up'], tint)
        def inn(b, s): return 'plaster', pal[b % 5] if not sootf else BURNT[min(b, 2)]
        pid = 0                                                 # (slates burst in a fire: a burnt slate house shows its bricks)
        if kind != 'cut':
            for w in range(4):
                fr = FR[0][w]; F = fr.W; a, b = (0.0, F) if w % 2 == 0 else (T, F - T); f2 = Frame(fr(a, 0)[:2], fr(b, 0)[:2]); P = [(s - a, zz) for s, zz in prof[w] if a < s < b]; P = [(0.0, lerp(prof[w], a, 1))] + P + [(b - a, lerp(prof[w], b, -1))]; O = [] if kind == 'lot' else [dict(o, s0=max(o['s0'] - a, 8.0), s1=min(o['s1'] - a, b - a - 8.0)) for k in range(n + 1) for o in ops.get((k, w), []) if not party[w]]
                O = [dict(o, z0=0.0 if o['kind'] == 'door' else o['z0']) for o in O if o['s1'] - o['s0'] > 18 and (o['kind'] == 'door' or not (breach and breach[0] == w and o['s1'] > breach[1] - a - breach[2] / 2 - 18 and o['s0'] < breach[1] - a + breach[2] / 2 + 18))]; O = [o for o in O if min(lerp(P, o['s0'], 1), lerp(P, o['s1'], -1), lerp(P, (o['s0'] + o['s1']) / 2)) > o['z0'] + 14 or o['kind'] == 'door']
                O = [open_top(o, P) for o in O]; cutdoors += [(w, o['s0'] + a, o['s1'] + a) for o in O if o['kind'] == 'door']; lev = [x for x in z[:-1]] + ([eave] if w in gables else [])
                if w in gables and ridge > 130: lev.append(eave + 120)
                lev = [x for x in lev if x == 0 or x < max(p[1] for p in P) - 3]; so = []
                if sootf:
                    wr = key_rng(seed, 'wind', w); wind = 1 if wr.rand() < .5 else -1
                    for o in O:
                        fz = key_rng(seed, 's', w, round(o['s0']), round(o['z0']))
                        if o['kind'] == 'win' and o['z1'] < 1900 and fz.rand() < .82: wd, hh = float(fz.uniform(o['s1'] - o['s0'] + 6, 78)), float(fz.uniform(38, 104)); m = (o['s0'] + o['s1']) / 2 + wind * float(fz.uniform(0, 8)); q = dict(s0=m - wd / 2, s1=m + wd / 2, z0=o['z1'], z1=o['z1'] + hh, o=(o['s0'], o['s1'])); nx = [p for p in O if p is not o and p['s0'] < q['s1'] and p['s1'] > q['s0'] and p['z0'] > o['z0'] and p['z0'] < q['z1'] + 1]; q['z1'] = min([q['z1']] + [p['z0'] for p in nx]); so += [q] if q['s0'] > 1 and q['s1'] < b - a - 1 and q['z1'] - q['z0'] > 24 and not any(s_['s1'] > q['s0'] and s_['s0'] < q['s1'] and s_['z1'] > q['z0'] and s_['z0'] < q['z1'] for s_ in so) else []
                u0 = float(rr.uniform(0, 300)); solid_wall(c, f2, P, lev, O, lambda b_, w=w: out(b_, w), inn, 'solid%d' % pid, u0, rub=rub, rev=('plaster', blk) if sootf else None, brk=brk); pid += 1; c.wall_u0 = u0; [flame(c, f2, P, q, None, wind) for q in so]
                if sootf and not wood and b - a > .9 * max(L, W) - 2 * T - 1: floor_marks(c, f2, P, z, O, n)
                H['wall'], H['storey'] = w, 0
                for o in O:
                    if o['kind'] == 'door' and lerp(P, o['s0'], 1) > o['z1'] + 16 and lerp(P, o['s1'], -1) > o['z1'] + 16 and facade != 'timber' or (o['kind'] == 'win' and o['z0'] < z[1] and min(lerp(P, o['s0'] - 7, 1), lerp(P, o['s1'] + 7, -1), lerp(P, (o['s0'] + o['s1']) / 2)) > o['z1'] + 9 and H['surround_strip'] == 'stone' and not (so and any(q['z0'] == o['z1'] and q['s0'] < o['s1'] and q['s1'] > o['s0'] for q in so)) and lod < 2): surround(c, f2, o['s0'], o['s1'], o['z0'], o['z1'], 5.0, 1.3, 'stone', o['s0'])
        # the rubble: a thin layer everywhere, heaps where the walls lost most, low at doors and under windows
        lost = lambda w, s: 0.0 if kind == 'lot' else eave - lerp(prof[w], min(max(s, 1), FR[0][w].W - 1)) if w in prof else (eave if not inside_keep(axis, keep, cutw, L, W, FR[0][w](s, 0)[:2]) else 0.0)
        fan = min(max(free[breach[0]] - 40, 30), 60) if breach and kind == 'collapsed' else 30; sk = [() if party[w] or kind == 'lot' else tuple(q for q in ((fan / 3, fan * .66, fan) if breach and w == breach[0] and fan > 36 else (15, min(30, free[w] - 3)))) for w in range(4)]; hb = {'burnt': 11, 'collapsed': 17, 'cut': 13, 'lot': 1}[kind]; hp = Heap(-L / 2 + T / 2, -W / 2 + T / 2, L / 2 - T / 2, W / 2 - T / 2, key_rng(seed, 'heap'), hb, {'burnt': 6, 'collapsed': 9, 'cut': 7, 'lot': 5}[kind], skirts=sk); q = key_rng(seed, 'hills'); spots = []; h = 0
        if kind == 'lot': hp.H = hp.H - 4.0; hp.hill(float(q.choice([-1, 1])) * (L / 2 - 74), float(q.choice([-1, 1])) * (W / 2 - 74), 44, 84) if min(L, W) > 190 else None
        else:
            for _ in range(2): hp.hill(float(q.uniform(-.34, .34)) * L, float(q.uniform(-.34, .34)) * W, float(q.uniform(26, 44)) if kind == 'collapsed' else float(q.uniform(18, 30)), float(q.uniform(80, 120)))
            for w in range(4):
                for s in np.arange(26, FR[0][w].W - 20, 40.0):
                    ms = lost(w, s) * (.62 if sootf and wood else 1)
                    if ms < 40 or party[w] and ms < 80: continue
                    h = min(.2 * ms * float(q.uniform(.7, 1.2)), 46); m = FR[0][w](s, 0, -float(q.uniform(34, 60))); hp.hill(m[0], m[1], h, 1.8 * h + 24); spots += [tuple(m[:2])] + ([tuple(FR[0][w](s + float(q.uniform(-14, 14)), 0, 10)[:2])] if sk[w] else [])
            if kind == 'collapsed': g = max(range(4), key=lambda w: (max(p[1] for p in prof[w]), w)); m = FR[0][g](FR[0][g].W * float(q.uniform(.35, .65)), 0, -min(80, .4 * (W if g % 2 == 0 else L))); hp.hill(m[0], m[1], 62, 150); hp.hill(m[0] * .3, m[1] * .3, 50, 110)
            if kind == 'cut': a = (cutw + span) / 2 - span / 2; m = {3: (a, 0), 1: (-a, 0), 0: (0, a), 2: (0, -a)}[keep]; hp.hill(*m, min(50, z[1] - 74), 130)
        near_ = np.minimum(L / 2 - np.abs(hp.gx), W / 2 - np.abs(hp.gy)); hp.H = np.where(near_ < 40, np.minimum(hp.H, 46), hp.H)
        for w in range(4):
            for o in ops[0, w]:
                m = FR[0][w]((o['s0'] + o['s1']) / 2, 0, -T / 2 if o['kind'] == 'door' else -30); hp.flat(m[0], m[1], 34, 3.5) if o['kind'] == 'door' or kind != 'lot' and lost(w, (o['s0'] + o['s1']) / 2) < eave - o['z0'] - 20 else None
        if breach: m = FR[0][breach[0]](breach[1], 0, -T / 2); k = np.hypot(hp.gx - m[0], hp.gy - m[1]); hp.H = np.where(k < breach[2] * .5, np.clip(hp.H, 9.0, 13.0), np.minimum(hp.H, 13 + np.maximum(k - breach[2] * .5, 0) * .5))
        if kind == 'cut':
            keepm = np.array([[inside_keep(axis, keep, cutw, L, W, (x, y), 12) for y in hp.Y] for x in hp.X]); hp.H = np.where(keepm, np.minimum(hp.H, max(6.0, min(z[1] - 88, 15))), hp.H); pid = cut_part(c, H, R, L, W, z, n, axis, keep, cutw, ops, party, lambda b_: out(b_), out, inn, pal, hp, seed, facade, roof, eave, ridge, tint, rub, climb, cutdoors)

        def rim(x, y, qr=key_rng(seed, 'rim')):
            best = max(range(4), key=lambda w: (np.array([x, y, 0]) - FR[0][w].a) @ FR[0][w].n); fr = FR[0][best]; o = float((np.array([x, y, 0]) - fr.a) @ fr.n) + T / 2; s = float((np.array([x, y, 0]) - fr.a) @ fr.s); wd = T / 2 + (float(qr.uniform(14, 29)) if lost(best, s) > 40 else float(qr.uniform(2.5, 8)))
            return o, max(wd, fan) if breach and best == breach[0] and abs(s - breach[1]) < breach[2] / 2 + 8 else min(wd, max(free[best] - 1, 8))
        hp.settle(rim, 5.0 if kind == 'lot' else 20.0); hp.draw(c, float(rr.uniform(0, 400)), rub)
        # what fell: beams, pieces of wall and roof, stones, the chimney
        q = key_rng(seed, 'fallen'); I = (-L / 2 + 24, -W / 2 + 24, L / 2 - 24, W / 2 - 24); wide = min(L, W) > 170
        dd = [FR[0][w]((o['s0'] + o['s1']) / 2, 0)[:2] for w in range(4) for o in ops[0, w] if o['kind'] == 'door'] + ([FR[0][breach[0]](breach[1], 0)[:2]] if breach else [])
        if kind == 'lot':
            done = []
            for i in range(2):                                  # bricks put aside for later: honest cover for a crouched player, a standing one looks over it
                for _ in range(20):
                    x, y = float(q.uniform(-L / 2 + 78, L / 2 - 78)), float(q.uniform(-W / 2 + 66, W / 2 - 66))
                    if L > 170 and W > 146 and all(abs(x - a) > 92 or abs(y - b) > 66 for a, b in done) and all(math.dist((x, y), d) > 86 for d in dd): break
                else: continue
                done.append((x, y)); zt = hp.z(x, y) + 56; P = [(x - 26, y - 13), (x + 26, y - 13), (x + 26, y + 13), (x - 26, y + 13)]; K = dict(layer='body', tag='solid%d' % pid); pid += 1
                for k in range(4): a, b = P[k], P[(k + 1) % 4]; l = math.dist(a, b); c.strip('brick', [(*a, 0), (*b, 0), (*b, zt), (*a, zt)], [0, l, l, 0], [30, 30, 30 + zt, 30 + zt], 40.0 * k + 9 * i, **K)
                c.strip('brick', [(*p, zt) for p in P], [0, 52, 52, 0], [30, 30, 56, 56], 13.0, **K)
                if lod == 0:
                    for j in range(7): a = float(q.uniform(0, 6.28)); x_, y_ = x + 34 * math.cos(a) * 1.2, y + 24 * math.sin(a); c.box((x_, y_, max(hp.z(x_, y_), 0) - .4), (9 * math.cos(a + 1), 9 * math.sin(a + 1), 0), (-4.5 * math.sin(a + 1), 4.5 * math.cos(a + 1), 0), (0, 0, 3.2), 'brick_c', 'xXyYZ', u0=j * 31.0, tag='chunk')
        else:
            char = 'char' if kind != 'cut' else 'timber2'; laid = []; along = (0.0 if axis == 'y' else math.pi / 2); nb = {'burnt': 12, 'collapsed': 14, 'cut': 7}[kind]; ctr = [(float(q.uniform(I[0] + 20, I[2] - 20)), float(q.uniform(I[1] + 20, I[3] - 20)), along + float(q.normal()) * .25) for _ in range(3)]
            lay_beams(c, hp, q, I, nb, ctr, laid, char, sootf, (lambda p: inside_keep(axis, keep, cutw, L, W, p, 24)) if kind == 'cut' else None)
            if kind == 'burnt' and not wood:                    # rafters still leaning on the walls
                for i in range(4):
                    w = [w for w in range(4) if w not in gables] or [0, 2]; w = w[i % len(w)]; fr = FR[0][w]; s = float(q.uniform(.15, .85)) * fr.W; zt = lerp(prof[w], s) ; ft = fr(s + float(q.uniform(-24, 24)), 0, -float(q.uniform(52, 84))); ft = np.clip(ft[:2], I[:2], I[2:]); hd = fr(s, zt + 2, -T * .5)
                    if zt > 60 and not any(near2(np.array(ft), hd[:2], p, q_, 13) for p, q_ in laid) and all(math.dist(ft, d) > 70 for d in dd): laid.append((np.array(ft), hd[:2])); beam(c, (*ft, hp.z(*ft) - 2), hd + (hd - np.array([*ft, hp.z(*ft)])) * .06, 7, 8, tip=.8)
            if kind != 'cut' and wide and (wood or q.rand() < .6):          # near the ridge line, clear of walls and doors
                for _ in range(20):
                    u, v = float(q.uniform(-.24, .24)) * span, float(q.uniform(-18, 18)); x, y = (u, v) if axis == 'x' else (v, u)
                    if abs(x) + 26 + 36 < L / 2 - T and abs(y) + 15 + 36 < W / 2 - T and all(math.dist((x, y), d) > 92 for d in dd): stack(c, x, y, max(eave * float(q.uniform(.75, 1.05) if wood else q.uniform(.45, .8)), z[1] + 70), 'solid%d' % pid, z); pid += 1; dd = dd + [np.array([x, y])] * 1; break
            if wood and kind != 'cut': skeleton(c, FR, z, prof, party, key_rng(seed, 'posts'))
            q = key_rng(seed, 'slabs'); brick = ('brick', brk); wallp = ((H['strip_up'], rub if sootf else tint), ('plaster', BURNT[1] if sootf else pal[1]), brick) if not slated or sootf else (('slate', (1, 1, 1)), ('plaster', pal[1]), brick); roofp = ((H['roof_strip'], brown(H['roof_tint'], .55) if sootf else H['roof_tint']), ('boards', (1, 1, 1)), ('boards', (1, 1, 1))); got = []
            for i in range({'burnt': 2, 'collapsed': 5, 'cut': 4}[kind]):
                for _ in range(12):
                    x, y = spots[q.randint(len(spots))] if spots and i % 2 == 0 else (float(q.uniform(I[0] + 24, I[2] - 24)), float(q.uniform(I[1] + 24, I[3] - 24)))
                    if not (I[0] + 22 < x < I[2] - 22 and I[1] + 22 < y < I[3] - 22) or any(math.dist((x, y), d) < 92 for d in dd) or any(math.dist((x, y), g) < 84 for g in got) or kind == 'cut' and inside_keep(axis, keep, cutw, L, W, (x, y), 50): continue
                    got.append((x, y)); slab(c, hp, q, x, y, *(roofp if i % 2 else wallp), 'solid%d' % pid, thick=3.5 if i % 2 else 9.0); pid += 1; break
            chunks(c, hp, key_rng(seed, 'stones'), {'collapsed': 60, 'burnt': 32, 'cut': 30}[kind], [p for p in spots if kind != 'cut' or not inside_keep(axis, keep, cutw, L, W, p, 10)], I if kind != 'cut' else keep_out(axis, keep, cutw, L, W, I), H['roof_strip'])
        m = c.m
        if body is None: body = by_solid(m.select('body'), weld_t); extra = m.select('extra'); parts = c.parts; exits = cutdoors; sills = [] if kind == 'lot' else [(w, o['s0'], o['z0'] - max(hp.z(*FR[0][w]((o['s0'] + o['s1']) / 2 + e, 0, -28)[:2]) for e in (-10, 0, 10))) for w in range(4) for o in ops[0, w] if o['kind'] != 'door' and not party[w] and lost(w, (o['s0'] + o['s1']) / 2) < eave - o['z1'] - 14]
        trims.append(m.select('trim'))
    parts = parts + [dict(kind='exit', wall=w, s=[a, b]) for w, a, b in exits] + ([dict(kind='breach', wall=breach[0], s=[breach[1] - breach[2] / 2, breach[1] + breach[2] / 2])] if breach else [])
    return dict(body=body, extra=extra, trim=trims, glass=Mesh(), parts=parts, hulls=hulls, heap=hp, info=dict(storeys=[float(q) for q in z], facade=facade, side=H['side'], seed=seed, party=party, axis=axis, roof=roof, eave=eave, ridge=ridge, eco=0, rooms=0, wall=T, state='ruin', ruin=kind, climb=bool(climb), doors=sum(o['kind'] == 'door' for w in range(4) for o in ops[0, w]) if kind != 'lot' else 0, sills=sills, jetty=[0, 0, 0, 0]))


def by_solid(m, weld):
    out = Mesh()
    for t in sorted(set(m.tag)): out.merge(weld(m.select(tag=t)))
    return out


def inside_keep(axis, keep, cw, L, W, p, pad=0.0):
    k = {3: p[0] < -L / 2 + cw + pad, 1: p[0] > L / 2 - cw - pad, 0: p[1] < -W / 2 + cw + pad, 2: p[1] > W / 2 - cw - pad}; return bool(k[keep])


def keep_out(axis, keep, cw, L, W, I):
    x0, y0, x1, y1 = I; return {3: (-L / 2 + cw + 20, y0, x1, y1), 1: (x0, y0, L / 2 - cw - 20, y1), 0: (x0, -W / 2 + cw + 20, x1, y1), 2: (x0, y0, x1, W / 2 - cw - 20)}[keep]


def papered(c, fr, s0, s1, z0, z1, ops, tint, torn, r):
    """wallpaper with its wainscot on a wall seen from fr, in repeats of 64 u, split at the openings; torn = +1 / -1: that end stops short in uneven steps"""
    if c.lod: return
    xs = sorted({s0, s1} | {s0 + 64 * k for k in range(1, int((s1 - s0) / 64) + 1)} | {o[k] for o in ops for k in ('s0', 's1') if s0 < o[k] < s1}); xs = [x for i, x in enumerate(xs) if i == 0 or x - xs[i - 1] > .5]; h = z1 - z0
    for a, b in zip(xs[:-1], xs[1:]):
        m = (a + b) / 2; o = [q for q in ops if q['s0'] - .1 <= a and q['s1'] + .1 >= b and q['z1'] > z0 + 1 and q['z0'] < z1 - 1]; k = math.floor((m - s0) / 64); u = lambda s: min(max((s - s0) / 64 - k, 0), 1)
        for lo, hi in ([(z0, o[0]['z0']), (min(o[0]['z1'], z1), z1)] if o else [(z0, z1)]):
            last = torn and (b == s1 if torn > 0 else a == s0); n = 3 if last and hi - lo > 60 else 1
            for i in range(n):
                p, q = lo + (hi - lo) * i / n, lo + (hi - lo) * (i + 1) / n; A, B = a, b
                if last: g = min(float(r.uniform(3, 26)), (b - a) * .8); A, B = (a, b - g) if torn > 0 else (a + g, b)
                if q - p > 2: c.m.add([fr(A, p, .5), fr(B, p, .5), fr(B, q, .5), fr(A, q, .5)], [cuv_('paper', u(A), (p - z0) / h), cuv_('paper', u(B), (p - z0) / h), cuv_('paper', u(B), (q - z0) / h), cuv_('paper', u(A), (q - z0) / h)], 'b', 'extra', tint, 0, 'paper')


def sash(c, fr, o, H):
    """an empty window frame that the blast left in the wall"""
    if c.lod > 1: return
    a, b, lo, hi = o['s0'], o['s1'], o['z0'], o['z1']; ring(c, fr, a, b, lo, hi, 2.5, -7.5, -5.0, H['wood'], inner=c.lod == 0); m = (a + b) / 2; ring(c, Frame(fr(b, 0)[:2], fr(a, 0)[:2]), 0, b - a, lo, hi, 2.5, 5.2, 7.6, H['wood'], inner=False); c.box(fr(m - 1.3, lo + 2.5, -7.4), fr.s * 2.6, fr.n * 2.3, Z * (hi - lo - 5), H['wood'], 'xXyY')


def cut_part(c, H, R, L, W, z, n, axis, keep, cw, ops, party, out0, outw, inn, pal, hp, seed, facade, roof, eave, ridge, tint, rub, climb, cutdoors):
    """the end of the house that still stands: three walls, floors, one cross wall, its piece of roof. Work frame: a runs from the end wall towards the cut, b across"""
    r = key_rng(seed, 'cut'); full = L if keep in (1, 3) else W; B = W if keep in (1, 3) else L
    to = {3: lambda a, b, zz: (-L / 2 + a, b, zz), 1: lambda a, b, zz: (L / 2 - a, -b, zz), 0: lambda a, b, zz: (-b, -W / 2 + a, zz), 2: lambda a, b, zz: (b, W / 2 - a, zz)}[keep]; xy = lambda a, b: to(a, b, 0)[:2]; g = roof == 'gable'; pid = 0
    # walls: end wall (full width), the two long walls as far as the cut and then a low broken rest
    E = Frame(xy(0, B / 2), xy(0, -B / 2)); sideA = Frame(xy(T, -B / 2), xy(full, -B / 2)); sideB = Frame(xy(full, B / 2), xy(T, B / 2)); wi = {3: (3, 0, 2), 1: (1, 2, 0), 0: (0, 1, 3), 2: (2, 3, 1)}[keep]
    lev = list(z[:-1]) + ([eave] if g else [])
    if g and ridge > 130: lev.append(eave + 120)
    topE = [(0, eave), (B / 2 - R.yb, R.under(R.yb)), (B / 2, R.under(0)), (B / 2 + R.yb, R.under(R.yb)), (B, eave)] if g else [(0, eave), (B, eave)]; coat = [('plaster', (.86, .84, .78))] + [('plaster', pal[k % 5]) for k in range(1, 6)]; paper = lambda b, s: coat[min(b, 5)]; ptint = [(1, 1, 1), (.76, .92, 1.0), (1, .84, .78), (.84, 1, .86), (1, .95, .70)]; k0 = r.randint(5); pt = lambda k: ptint[(k0 + k) % 5]; pr = key_rng(seed, 'torn'); wood = facade == 'timber'
    OE = [] if party[wi[0]] else [dict(o, s0=max(o['s0'], T + 6), s1=min(o['s1'], B - T - 6)) for k in range(n + 1) for o in ops.get((k, wi[0]), [])]; OE = [dict(o, z0=0.0 if o['kind'] == 'door' else o['z0']) for o in OE if o['s1'] - o['s0'] > 18]; solid_wall(c, E, topE, lev, OE, lambda b: outw(b, wi[0]), paper, 'solid0', 40.0, top='boards' if g else 'stone', rub=rub); pid = 1; frame_on(c, H, E, B, z, n, OE, R if g else None, facade, party[wi[0]]); cutdoors += [(wi[0], o['s0'], o['s1']) for o in OE if o['kind'] == 'door']
    inE = Frame(E(B, 0, -T)[:2], E(0, 0, -T)[:2]); room = lambda k: (z[k] + (.3 if k else 0), z[k + 1] - (10.3 if k + 1 < n or g else 14.3)); flip = lambda O, F: [dict(o, s0=F - o['s1'], s1=F - o['s0']) for o in O]
    for k in range(1, n): papered(c, inE, T + .5, B - T - .5, *room(k), flip(OE, B), pt(k), 0, pr)
    H['wall'] = wi[0]; [sash(c, E, o, H) for o in OE if o['kind'] == 'win' and o['z0'] > z[1] and pr.rand() < .42]
    def past(j):                                                # doors of a long wall that lie in its broken part
        F = full - T; return sum(o['kind'] == 'door' and (s1 if j == 0 else F - s0) > cw - T - 2 for o in ops[0, wi[j + 1]] for s0, s1 in [FR_s(o, wi[j + 1], wi, j, L, W, keep, full)])
    stair = (0 if past(0) <= past(1) else 1) if climb else None
    for j, (fr, w) in enumerate(((sideA, wi[1]), (sideB, wi[2]))):
        F = fr.W; e = cw - T; q = key_rng(seed, 'side', j); lowz = min(float(q.uniform(32, 52)), z[1] - 72); hi = max(.54 * eave, TALL); mid = F * .5 + e * .5
        if j == stair: rest = [(e + 14, z[1] * .67), (e + 50, z[1] * .67), (e + 51, z[1] * .34), (F, z[1] * .34)]          # a broken stair up to the first floor
        else: rest = [(e + 14, hi + 2), (e + 18, hi - 2), (e + 26, lowz + 8), (min(e + 64, F - 12), lowz + 3), (max(mid + 20, e + 70), lowz), (F, lowz * .8)]
        line = ([(0, eave), (e - 6, eave), (e - 2, max(z[1] + 3, TALL)), (e + 8, max(z[1], TALL))] if wood and not party[w] else [(0, eave), (e - 6, eave), (e + 1, eave * .86), (e + 6, eave * .8), (e + 10, hi + (eave * .8 - hi) * .3)]) + rest
        line = [p for i, p in enumerate(line) if i == 0 or p[0] >= line[i - 1][0]]; P = [p for p in line if p[0] <= F]; P = P if P[-1][0] >= F else P + [(F, P[-1][1])]; O = []
        if not party[w]:
            for k in range(n):
                for o in ops[k, w]:
                    s0, s1 = FR_s(o, w, wi, j, L, W, keep, full)          # both side frames count s from their left end; the layout's walls start at the corner
                    if s1 - s0 > 18 and s0 > 6 and s1 < F - 6: O.append(dict(o, s0=s0, s1=s1, z0=0.0 if o['kind'] == 'door' else o['z0']))
        if j == 1: P = [(F - s, zz) for s, zz in P][::-1]
        O = [o for o in O if o['kind'] == 'door' or min(lerp(P, o['s0'], 1), lerp(P, o['s1'], -1), lerp(P, (o['s0'] + o['s1']) / 2)) > o['z0'] + 12]
        O = [o for o in O if not (j == stair and o['kind'] != 'door' and (o['s1'] if j == 0 else F - o['s0']) > e - 2)]          # no hole in the stair
        O = [open_top(o, P) for o in O]; solid_wall(c, fr, P, lev[:n], O, lambda b, w=w: outw(b, w), paper, 'solid%d' % pid, 90.0 * (j + 1), rub=rub, crown=(eave, 'boards' if g else 'stone')); pid += 1; cutdoors += [(w, o['s0'] + (T if j == 0 else 0), o['s1'] + (T if j == 0 else 0)) for o in O if o['kind'] == 'door']
        inS = Frame(fr(F, 0, -T)[:2], fr(0, 0, -T)[:2]); a, b = (F - e + 8, F - .5) if j == 0 else (.5, e - 8); up = [o for o in O if o['kind'] == 'win' and z[1] < o['z0'] and o['z1'] < 1900]
        for k in range(1, n): papered(c, inS, a, b, *room(k), flip(O, F), pt(k), -1 if j == 0 else 1, pr)
        H['wall'] = w; [sash(c, fr, o, H) for o in up if pr.rand() < .42]
        if wood and not party[w]:                             # the timber frame of the standing part, which ends on a post
            a, b = (0.0, e - 6) if j == 0 else (F - e + 6, F); f3 = Frame(fr(a - (T if j == 0 else 0), 0)[:2], fr(b + (T if j == 1 else 0), 0)[:2]); da = a - (T if j == 0 else 0); frame_on(c, H, f3, f3.W, z, n, [dict(o, s0=o['s0'] - da, s1=o['s1'] - da) for o in O if o['s0'] - da > 4 and o['s1'] - da < f3.W - 4], None, facade, False)
            s = e - 3.5 if j == 0 else F - e + 3.5; beam(c, fr(s, z[1] + 1, -T / 2 + 1), fr(s, eave - 1, -T / 2 + 1), 9, T + 4, cell=H['timber'], tip=1, slant=0)
        if not g and c.lod < 2: a, b = (-T, e - 6) if j == 0 else (F - e + 6, F + T); c.strip('zinc', [fr(a, eave - 5, 2.6), fr(b, eave - 5, 2.6), fr(b, eave + 1.2, 2.6), fr(a, eave + 1.2, 2.6)], [a, b, b, a], [0, 0, 6, 6]); c.strip('zinc', [fr(a, eave + 1.2, 2.6), fr(b, eave + 1.2, 2.6), fr(b, eave + 1.6, -8), fr(a, eave + 1.6, -8)], [a, b, b, a], [0, 0, 7, 7])
    # far end: a stub you can step over beside the breach
    if not party[{3: 1, 1: 3, 0: 2, 2: 0}[keep]]:
        fe = Frame(xy(full, -B / 2 + T), xy(full, B / 2 - T)); F = fe.W; h = 30.0; wf = {3: 1, 1: 3, 0: 2, 2: 0}[keep]; D = [(o['s0'] - T, o['s1'] - T) for o in ops[0, wf] if o['kind'] == 'door']; far = lambda s, h_: min([h_] + [7.0 for a, b in D if a - 14 < s < b + 14]); pts = jag(r, [(0, h), (F * .28, h + 14), (F * .36, 8), (F * .74, 7), (F * .82, 26), (F, h)], 40, 3)
        for a, b in D: pts += [(max(a - 8, 1), far(a, 7)), (min(b + 8, F - 1), 7.0)]
        solid_wall(c, fe, [(s, far(s, h_)) for s, h_ in sorted(pts, key=lambda t: t[0])], lev[:1], [], out0, paper, 'solid%d' % pid, 200.0, rub=rub); pid += 1; cutdoors += [(wf, a + T, b + T) for a, b in D]
    # floors: slabs that end in broken boards, the joists reaching out of them; a cross wall under them
    IB = B / 2 - T; m = float(r.uniform(-.2, .2)) * B
    fc = Frame(xy(T, m), xy(cw - 30, m)); mc = float((fc(1, 0, -T / 2) - np.array(to(0, 0, 0))) @ (np.array(to(0, 1, 0)) - np.array(to(0, 0, 0))))
    for k in range(1, n + 1):
        zt = z[k]; n_ = max(5, int(2 * IB / 24)); ys = np.linspace(-IB, IB, n_ + 1); ed = [cw - 6 - float(r.uniform(0, 34)) - (12 if k == n else 0) for _ in range(n_)]; deck = k == n and not g
        for a in range(n_):
            if a and abs(ed[a] - ed[a - 1]) < 4: ed[a] = ed[a - 1]
        slab_floor(c, to, T, ys, ed, zt - 10 - (4 if deck else 0), zt - (4 if deck else 0), 'solid%d' % pid, deck); pid += 1
        if c.lod < 2:
            for e in range(n_):                                 # a joist in the middle of most bands
                y, a, b = (ys[e] + ys[e + 1]) / 2, ed[e], ed[e]
                if abs(y - mc) < 11 or n_ > 7 and e % 3 == 1: continue
                beam(c, to(a - 3, y, zt - 5.2 - (4 if deck else 0)), to(b + float(r.uniform(5, 34)), y, zt - 5.2 - (4 if deck else 0) - float(r.uniform(0, 3))), 6.5, 7.0, cell='timber2', tip=.9)
    for k in range(n):                                          # one cross wall per storey, along a
        z0, z1 = z[k], z[k + 1] - (10 if k + 1 < n or g else 14); fr = Frame(xy(T, m), xy(cw - 30, m)); F = fr.W; dw = min(48.0, F - 40); d = [dict(kind='door', s0=F * .5 - dw / 2, s1=F * .5 + dw / 2, z0=0.0, z1=min(100.0 if k == 0 else 84.0, z1 - z0 - 12))] if F > 90 else []
        c2 = Ctx(c.lod, 4); solid_wall(c2, fr, [(0, z1 - z0), (F, z1 - z0)], [0.0], d, lambda b, k=k: coat[min(k, 5)], lambda b, s, k=k: coat[min(k, 5)], 'solid%d' % pid, 60.0, top='boards'); c2.m.map(lambda V: V + np.array([0, 0, z0 + (.02 if k else 0)])); c.m.merge(c2.m); pid += 1
        if d and k == 0: hp.flat(*xy(T + F * .5, m), 40, 3.5); c.parts.append(dict(kind='cross_door', at=[float(v) for v in to(T + F * .5, m, 0)], s=[float(d[0]['s0']), float(d[0]['s1'])], top=float(d[0]['z1'])))
        if k:
            back = Frame(fr(F, 0, -T)[:2], fr(0, 0, -T)[:2]); D_ = [dict(o, z0=z0, z1=z0 + o['z1']) for o in d]; papered(c, fr, .5, F - 4, *room(k), D_, pt(k), 1, pr); papered(c, back, 4, F - .5, *room(k), flip(D_, F), pt(k), -1, pr)
            if c.lod == 0 and F > 60:                         # signs of life: a tiled stove, a picture that still hangs, crooked
                w_, h_ = 26.0, 66.0; s = 4.0; q = lambda P: c.cell('stove', P, fr=(0, 0, 1, 1), tag='stove'); zz = z0 + .4; f = lambda a, b, zq: fr(a, zq, b)
                if m + IB > 70 or True:
                    for zq in (0, 33): q([f(s, 24, zz + zq), f(s + w_, 24, zz + zq), f(s + w_, 24, zz + zq + 33), f(s, 24, zz + zq + 33)]); q([f(s + w_, 24, zz + zq), f(s + w_, .6, zz + zq), f(s + w_, .6, zz + zq + 33), f(s + w_, 24, zz + zq + 33)]); q([f(s, .6, zz + zq), f(s, 24, zz + zq), f(s, 24, zz + zq + 33), f(s, .6, zz + zq + 33)])
                    q([f(s, 24, zz + h_), f(s + w_, 24, zz + h_), f(s + w_, .6, zz + h_), f(s, .6, zz + h_)])
                t = float(pr.uniform(.05, .16)); a, zq = 24.0, z0 + 58; R_ = lambda u, v: back(a + u * math.cos(t) - v * math.sin(t), zq + u * math.sin(t) + v * math.cos(t), 1.0); c.cell('picture', [R_(-8, -9), R_(8, -9), R_(8, 9), R_(-8, 9)], tag='picture') if F * .5 - dw / 2 > 40 else None
    if g:                                                       # its piece of the roof, with the underside showing
        ra = cw - 34; far_ = {3: 1, 1: 3, 0: 2, 2: 0}[keep]; x = {3: (-L / 2, -W / 2, -L / 2 + ra, W / 2), 1: (L / 2 - ra, -W / 2, L / 2, W / 2), 0: (-L / 2, -W / 2, L / 2, -W / 2 + ra), 2: (-L / 2, W / 2 - ra, L / 2, W / 2)}[keep]; ov = [1.5 if party[w] else 10.0 for w in range(4)]; ov[far_] = .5; R2 = Roof(x, eave, ridge, axis, 'gable', ov); R2.sag = 0; R2.damage = 0; c3 = Ctx(c.lod, 4); R2.body(c3, H['roof_strip'], H['roof_tint'], 80.0)
        for sd in (-1, 1):
            for y0, y1 in ((0.0, R2.yb), (R2.yb, R2.half)):
                q = [R2.P(R2.u0, sd * y0, R2.under(y0)), R2.P(R2.u0, sd * y1, R2.under(y1)), R2.P(R2.u1, sd * y1, R2.under(y1)), R2.P(R2.u1, sd * y0, R2.under(y0))]; q = q if sd > 0 else q[::-1]; l = R2.L; c3.strip('boards', q, [0, 0, l, l] if sd > 0 else [l, l, 0, 0], [0, 14, 14, 0], 30.0, 'body', tag='roof')
        for i in range(len(c3.m.tag)): c3.m.tag[i] = 'solid%d' % pid
        c.m.merge(c3.m); pid += 1
        for t in tongues(c, R2, 1 if keep in (3, 0) else -1, H['roof_strip'], H['roof_tint'], key_rng(seed, 'tongue'), pid): pid = t
        c4 = Ctx(max(c.lod, 1), 4); c4.paint = c.paint; pa = [party[w] for w in range(4)]; pa[far_] = True; R2.trims(c4, H, H['roof_strip'], H['roof_tint'], pa, None); c.m.merge(c4.m.select('trim'))
        if c.lod < 2:                                           # rafters, the last pairs bare, with a few laths across them
            for i, a in enumerate((ra - 58, ra - 29, ra + 14, ra + 40)):
                for sd in (-1, 1):
                    if i == 3 and r.rand() < .5: continue
                    y1 = R.half - 8 if i < 3 or r.rand() < .5 else R.half * .55; p, q = np.array(to(a, 0, R.under(0) - 4.5)), np.array(to(a, sd * y1, R.under(y1) - 4.5)); beam(c, q, p, 6, 7, cell='timber2', tip=1, slant=0)
            for sd in (-1, 1):
                for f in (.3, .52, .74, .9): y = R.half * f; beam(c, to(ra + 2, sd * y, R.under(y) + 1.4), to(ra + float(r.uniform(18, 52)), sd * y, R.under(y) + 1.2), 3, 2, cell='timber2', tip=1, slant=0)
    return pid


def tongues(c, R, sg, strip, tint, r, pid):
    """where the tiles end: bands of the slope that reach on by different lengths, each a closed piece in the roof's own plane and texture"""
    H = strip_h(strip); Ue = R.u1 + R.ov['+u'] if sg > 0 else R.u0 - R.ov['-u']
    for sd in (-1, 1):
        ye = R.half + R.ov[sd]; s2 = math.hypot(ye - R.yb, R.top(R.yb) - R.top(ye)); s1 = math.hypot(R.yb, R.zr - R.top(R.yb)); tot = s1 + s2; n = max(1, int(math.ceil(tot / H - .12))); vs = min(1.0, n * H / tot); step = tot / n if vs < 1 else H; cuts = sorted({s2, tot} | {step * k for k in range(1, n) if s2 + 4 < step * k < tot - 6}); u0 = 80.0 + (0 if sd < 0 else 311); y_of = lambda d: R.yb * (1 - (d - s2) / s1)
        a, b = max(zip(cuts[:-1], cuts[1:]), key=lambda t: t[1] - t[0]); k = int((a + b) / 2 / step) if n > 1 else 0; m = [a + 1, a + (b - a) * float(r.uniform(.28, .4)), a + (b - a) * float(r.uniform(.6, .75)), b - 1]; ext = [[12, 31, 22], [30, 14, 26], [20, 34, 10]][r.randint(3)]
        for (d0, d1), x in zip(zip(m[:-1], m[1:]), ext):
            U0, U1 = (Ue, Ue + x) if sg > 0 else (Ue - x, Ue); f = lambda u, d, dz: R.P(u, sd * y_of(d), R.top(y_of(d)) + dz); tag = 'solid%d' % pid; pid += 1; K = dict(layer='body', tag=tag); T_ = -5.4; v0, v1 = (d0 - k * step) * vs, (d1 - k * step) * vs; fl = sd > 0; ss_ = -1 if fl else 1
            def q(P, us, vs_, st, tn=(1, 1, 1), uo=0.0, rev=fl): c.strip(st, P[::-1] if rev else P, us[::-1] if rev else us, vs_[::-1] if rev else vs_, uo, tint=tn, **K)
            q([f(U0, d0, 0), f(U1, d0, 0), f(U1, d1, 0), f(U0, d1, 0)], [U0 * ss_, U1 * ss_, U1 * ss_, U0 * ss_], [v0, v0, v1, v1], strip, tint, u0 + k * 173)
            q([f(U0, d1, T_), f(U1, d1, T_), f(U1, d0, T_), f(U0, d0, T_)], [d1, d1, d0, d0], [0, 13, 13, 0], 'boards')
            for d, w in ((d0, 0), (d1, 1)): P = [f(U0, d, T_), f(U1, d, T_), f(U1, d, 0), f(U0, d, 0)]; q(P if w == 0 else P[::-1], [U0, U1, U1, U0] if w == 0 else [U0, U1, U1, U0][::-1], [2, 2, 7.4, 7.4] if w == 0 else [7.4, 7.4, 2, 2], 'timber2')
            for u, w in ((U1, 0), (U0, 1)): P = [f(u, d0, T_), f(u, d1, T_), f(u, d1, 0), f(u, d0, 0)]; q(P if w == 0 else P[::-1], [d0, d1, d1, d0] if w == 0 else [d0, d1, d1, d0][::-1], [2, 2, 7.4, 7.4] if w == 0 else [7.4, 7.4, 2, 2], 'timber2')
    yield pid


def frame_on(c, H, fr, W, z, n, ops, R, facade, blind):
    """timber frame on a wall that still stands: flat members, cheap"""
    if facade != 'timber' or blind or n < 2: return
    l, c.lod = c.lod, max(c.lod, 1); H['wall'] = 7
    for k in range(1, n): H['storey'] = k; timber_band(c, fr, W, z[k], z[k + 1], [o for o in ops if z[k] <= o['z0'] < z[k + 1]], H)
    if R is not None: H['storey'] = n; e = z[n]; timber_band(c, fr, W, e, e + min(84, R.ridge - 30), [o for o in ops if e <= o['z0'] < e + 60], dict(H, sill=28.0, head=66.0), gable=R.lim(W))
    c.lod = l


def cuv_(n, a, b):
    from atlas import cuv
    return cuv(n, a, b)


def FR_s(o, w, wi, j, L, W, keep, full):
    """an opening's place along the kept side walls, whose frames leave out the end wall's thickness"""
    return (o['s0'] - T, o['s1'] - T) if j == 0 else (o['s0'], o['s1'])


def slab_floor(c, to, a0, ys, ed, z0, z1, tag, deck=False):
    """a floor from the end wall to a ragged edge; closed"""
    q = lambda P, us, vs, st, tn=(1, 1, 1): c.strip(st, P, us, vs, 20.0, 'body', tn, tag=tag); fl = np.dot(np.cross(np.subtract(to(1, 0, 0), to(0, 0, 0)), np.subtract(to(0, 1, 0), to(0, 0, 0))), Z) > 0
    F = lambda P, us, vs, st, tn=(1, 1, 1): q(P if fl else P[::-1], us if fl else us[::-1], vs if fl else vs[::-1], st, tn)
    for i in range(len(ed)):
        y0, y1, e = ys[i], ys[i + 1], ed[i]; k = max(1, int(math.ceil((y1 - y0) / 28.0)))
        for t in range(k): u, v = y0 + (y1 - y0) * t / k, y0 + (y1 - y0) * (t + 1) / k; F([to(a0, u, z1), to(e, u, z1), to(e, v, z1), to(a0, v, z1)], [a0, e, e, a0], [0, 0, 14, 14], *(('rough', (.27, .27, .28)) if deck else ('boards',)))
        F([to(a0, y1, z0), to(e, y1, z0), to(e, y0, z0), to(a0, y0, z0)], [a0, e, e, a0], [0, 0, min(y1 - y0, 140), min(y1 - y0, 140)], 'plaster', (.93, .88, .78))
        F([to(e, y0, z0), to(e, y1, z0), to(e, y1, z1), to(e, y0, z1)], [y0, y1, y1, y0], [0, 0, 9, 9], 'timber2'); F([to(a0, y1, z0), to(a0, y0, z0), to(a0, y0, z1), to(a0, y1, z1)], [y0, y1, y1, y0], [0, 0, 9, 9], 'timber2')
        p = ed[i - 1] if i else a0; nx = ed[i + 1] if i + 1 < len(ed) else a0
        if e > p + .01: F([to(p, y0, z0), to(e, y0, z0), to(e, y0, z1), to(p, y0, z1)], [p, e, e, p], [0, 0, 9, 9], 'timber2')
        if e > nx + .01: F([to(e, y1, z0), to(nx, y1, z0), to(nx, y1, z1), to(e, y1, z1)], [e, nx, nx, e], [0, 0, 9, 9], 'timber2')
