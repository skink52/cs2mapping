"""Mud for the bogged tank wrecks of tools/patch_lanes.py (23 Dec 2026): the earth a sinking tank pushes up along its frames, and the two ruts its tracks cut on the way into the shell
hole. Same technique as look_mud.py (opaque ground mesh in the ground's own material, uv and vertex paint; no physics, no shadow; every edge dips under the ground). Nothing is solid.
  bank(G, w)          a loop round the frames: earth where a frame is in the ground or up to 18 u above it, nothing under the free nose or tail, never over z 22 (men aim over it)
  fill(G, w)          slumped earth from the wreck model's own mud skirt down to the ground, where the skirt would hang in the air over the hole
  way(G, w, ...)      the line the tank came by: 480 u back from its tail, or on to one of the ruts patch_terrain cut (their start), the candidate that crosses the least
  ruts(G, w, line)    two treads on that line; they end under the ground at solid things and at both ends
G: look_lib.ground(map). w: dict(o, a, s) of a wreck_tank. AI-generated (Claude) for skink52."""
import math
import numpy as np
from look_lib import h01, rot, hulls, poly_gap
from look_mud import vert, noise, orient
X0, X1, Y, TOP = -146.0, 156.0, 104.0, 99.0            # the frames of p_wreck.tank2: front +x, tracks at y +-75, 44 u wide
TREAD, HALF, EYE = 75.0, 22.0, 22.0
def low(x):
    """underside of the frames over their length"""
    return float(np.interp(x, (-152, -142, -112, 92, 132, 160), (42, 10, 0, 0, 12, 44)))
def faces(V, E, m, closed=False):
    """quads between columns of m points; a pair of columns that both lie under the ground is left out"""
    n = len(V) // m; F = [(i * m + j, i * m + j + 1, (i + 1) % n * m + j + 1, (i + 1) % n * m + j) for i in range(n if closed else n - 1) if E[i] > 0 or E[(i + 1) % n] > 0 for j in range(m - 1)]
    use = sorted({i for f in F for i in f}); k = {v: i for i, v in enumerate(use)}; V = [V[i] for i in use]; return V, orient(V, [tuple(k[i] for i in f) for f in F]) if F else []

def over(G, q, up=.3, passes=4):
    """ground that comes through the middle of a quad (a crest between two columns): the quad's corners go up by what is missing; corners under the ground stay"""
    V, F = q; V = [list(v) for v in V]; g = [G['z'](v[0], v[1]) for v in V]; top = [v[2] > z for v, z in zip(V, g)]
    for _ in range(passes):
        add = {}
        for f in F:
            c = [i for i in f if top[i]]
            if len(c) < 2: continue
            for a, b in ((.5, .5), (0, .5), (1, .5), (.5, 0), (.5, 1), (.25, .5), (.75, .5)):
                k = ((1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b)
                if sum(t for t, i in zip(k, f) if not top[i]) > .3: continue
                x, y, z = (sum(t * V[i][j] for t, i in zip(k, f)) for j in range(3)); d = G['z'](x, y) + up - z
                if d > 0:
                    for i in c: add[i] = max(add.get(i, 0), min(d, 5.0))
        if not add: break
        for i, d in add.items(): V[i][2] += d
    return [tuple(v) for v in V], F


def bank(G, w, seed=3):
    R = rot(w['a']); o = np.array(w['o'], float); C = []; r = 16.0
    def side(p, q, n):
        L = math.dist(p, q); k = max(2, round(L / 15)); return [((p[0] + (q[0] - p[0]) * i / k, p[1] + (q[1] - p[1]) * i / k), n) for i in range(k)]
    C += side((X0 + r, -Y), (X1 - r, -Y), (0, -1)) + [((X1 - 5, -Y + 5), (.7, -.7))] + side((X1, -Y + r), (X1, Y - r), (1, 0)) + [((X1 - 5, Y - 5), (.7, .7))] + side((X1 - r, Y), (X0 + r, Y), (0, 1)) + [((X0 + 5, Y - 5), (-.7, .7))] + side((X0, Y - r), (X0, -Y + r), (-1, 0)) + [((X0 + 5, -Y + 5), (-.7, -.7))]
    H = []; P = []
    for i, ((x, y), n) in enumerate(C):
        z = low(x); end = abs(n[0]) > .9
        for _ in range(4): q = R @ np.array([x, y, z]) + o; g = G['z'](q[0], q[1]); z = max(low(x), min(TOP, z + g - q[2]))      # the frame at the ground's height
        gap = (R @ np.array([x, y, low(x)]) + o)[2] - g; h = 5.0 + 11.0 * noise(i * 15.0, seed, 55) * (.55 if end else 1)
        if gap > 0: h = gap + 5.0 if gap < 18 else 0.0
        if end and abs(y) < 48: h = 0.0 if gap > -6 else h * .6                    # between the frames: only where the belly is down
        if (R @ np.array([x, y, TOP]) + o)[2] < g + 6 or q[2] > EYE - 3: h = 0.0
        H.append(min(h, max(0.0, EYE - g))); d = R[:2, :2] @ np.array(n); P.append((q[:2], d / np.linalg.norm(d)))
    n = len(H); H = [min(H[i], H[i - 1] + 7, H[(i + 1) % n] + 7) for i in range(n)]; H = [h if h > 2 else 0.0 for h in H]; V = []; ROW = ((-.30, 1.0, .58, .9), (.10, .80, .64, .85), (.36, .42, .76, .7), (.68, .14, .9, .5), (1.0, None, 1.0, .35))
    for i, (h, (c, d)) in enumerate(zip(H, P)):
        D = (12 + 1.7 * h) * (.75 + .5 * h01(seed, i))
        for t, k, dk, wt in ROW:
            x, y = c + d * D * t; g = G['z'](x, y); z = g - 1.6 if k is None or h <= 0 else min(g + .4 + h * k + .9 * (noise(x + y, seed + 5, 9) - .5) * (t > 0), max(g + .4, EYE)); V.append(vert(G, x, y, z, dk, wt, d[0], d[1], .8 * h * (k or 0)))
    return over(G, faces(V, H, 5, True))


def fill(G, w, seed=7, n=72):
    """slumped earth where the wreck model's own mud skirt (p_wreck.mud_bank) hangs over the hole: from the top of the skirt out and down to the ground. Nothing where the skirt lies in the ground"""
    R = rot(w['a']); o = np.array(w['o'], float); se = lambda v: math.copysign(abs(v) ** .4, v); V, H = [], []
    for i in range(n):
        t = 2 * math.pi * i / n; q = [R @ np.array([min(168.0, max(-154.0, 8 + a * se(math.cos(t)))), min(108.0, max(-108.0, b * se(math.sin(t)))), z]) + o for a, b, z in ((152, 80, 8.0), (156, 90, 5.0), (160, 104, -1.8))]
        d = R[:2, :2] @ np.array([math.cos(t) * .8, math.sin(t)]); d = d / np.linalg.norm(d); e = q[2]; gap = e[2] - G['z'](e[0], e[1]); D = max(10.0, min(78.0, 1.25 * gap)) * (.85 + .4 * noise(i * 16.0, seed, 60)); H.append(gap if gap > 1 else 0.0)
        for k in range(8):
            if k < 3: x, y, z = q[k]
            else: s = (k - 2) / 5; x, y = e[:2] + d * D * s; g = G['z'](x, y); end = G['z'](*(e[:2] + d * D)) - 1.6; z = e[2] + (min(end, e[2]) - e[2]) * (s ** 1.15) + (1 - s) * 3.0 * (noise(x + y, seed + 1, 14) - .5); z = min(z, g - 1.6) if k == 7 else z
            if gap <= 1: z = min(z, G['z'](x, y) - 1.6)
            V.append(vert(G, x, y, z, .62 + .05 * min(k, 6), .9 - .08 * k, d[0], d[1], max(0.0, min(20.0, z - G['z'](x, y)))))
    return faces(V, H, 8, True)


def bend(p, h, L, k0, k1, st=14.0):
    out = [tuple(p)]; n = int(L // st)
    for i in range(n): h += (k0 + (k1 - k0) * i / n) * st; p = (p[0] + math.cos(h) * st, p[1] + math.sin(h) * st); out.append(p)
    return out
def link(p, h, q, hq, st=14.0):
    d = math.dist(p, q) * 1.15; a, b = np.array(p), np.array(q); u = d * np.array([math.cos(h), math.sin(h)]); v = d * np.array([math.cos(hq), math.sin(hq)]); t = np.linspace(0, 1, max(4, int(d // st)))[:, None]
    return [tuple(c) for c in (2 * t**3 - 3 * t**2 + 1) * a + (t**3 - 2 * t**2 + t) * u + (-2 * t**3 + 3 * t**2) * b + (t**3 - t**2) * v]
def treads(line):
    L = np.array(line); d = np.gradient(L, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9; n = np.stack([-d[:, 1], d[:, 0]], 1); return L, d, n
def blockers(props):
    out = []
    for p in props:
        if p['solid'] in ('0', '') or 'wreck_tank' in p['model'] and p.get('skip'): continue
        for a, z0, z1 in hulls(p): out.append((a, z0, z1))
    return out
def hit(G, B, x, y, r=8.0):
    q = np.array([[x - r, y - r], [x + r, y - r], [x + r, y + r], [x - r, y + r]]); g = G['z'](x, y)
    return any(z1 > g + 1 and z0 < g + 60 and abs(a[:, 0].mean() - x) < 260 and abs(a[:, 1].mean() - y) < 260 and poly_gap(q, a) <= 0 for a, z0, z1 in B)
def way(G, w, B, old=(), wet=lambda x, y: False):
    """old: [((x, y), heading away from the tank that stood there)]. -> (cost, line, what)"""
    h = math.radians(w['a'][1] + 180); p = (w['o'][0] + 105 * math.cos(h), w['o'][1] + 105 * math.sin(h)); best = None; C = [(bend(p, h, 480, k0, k1), 'its own way in', 0.0) for k0 in (-.0022, -.001, 0, .001, .0022) for k1 in (-.0022, -.001, 0, .001, .0022)]
    for q, hq in old:
        l = link(p, h, q, hq); L, d, _ = treads(l); s = np.linalg.norm(np.diff(L, axis=0), axis=1); tn = np.abs((np.diff(np.unwrap(np.arctan2(d[:, 1], d[:, 0]))) / (s + 1e-9))[1:-1])
        if s.sum() < 1000 and tn.max() < 1 / 170: C.append((l, 'joins the ruts at %d %d' % tuple(q), -260.0))
    for l, what, c in C:
        L, d, n = treads(l); bad = sum(hit(G, B, *(L[i] + n[i] * s)) for i in range(4, len(L), 2) for s in (-TREAD, TREAD)); z = np.array([[G['z'](*(L[i] + n[i] * s)) for i in range(4, len(L))] for s in (-TREAD, TREAD)]); st = np.abs(np.diff(z, axis=1)); pool = sum(wet(*(L[i] + n[i] * s)) for i in range(4, len(L), 3) for s in (-TREAD, TREAD))
        c += 40 * bad + 2.0 * st.sum() / 10 + 6 * pool + 20 * float((st > 14).sum())
        if best is None or c < best[0]: best = (c, l, what)
    return best
def ruts(G, w, line, B, wet=lambda x, y: False, seed=9):
    L, d, n = treads(line); m = 6; out = []; N = len(L); ROW = ((-1.35, None, 1.0, .35), (-.80, 1.0, .82, .5), (-.42, .10, .60, .95), (.42, .10, .60, .95), (.80, 1.0, .82, .5), (1.35, None, 1.0, .35))
    for s in (-1, 1):
        c = L + n * s * TREAD; stop = [hit(G, B, *q, 14.0) or wet(*q) for q in c]; e = []
        for i in range(N):
            k = min((abs(i - j) for j in range(N) if stop[j]), default=99); v = min(1.0, i / 3 + .34, (N - 1 - i) / 9, k / 3); e.append(max(0.0, v))
        V = []
        for i in range(N):
            for t, k, dk, wt in ROW:
                x, y = c[i] + n[i] * HALF * t; g = G['z'](x, y); a = e[i] * (.6 + .8 * noise(i * 14.0 + 300 * s, seed, 60)); z = g - 1.6 if k is None or e[i] <= 0 else g + .35 + .5 * min(1, 3 * e[i]) + 3.0 * a * k * (.6 + .8 * h01(seed, s, i, t > 0)); V.append(vert(G, x, y, z, dk + (1 - dk) * (1 - e[i]) * .7, wt * e[i]))
        q = faces(V, e, m); out += [over(G, q)] if q[1] else []
    return out
