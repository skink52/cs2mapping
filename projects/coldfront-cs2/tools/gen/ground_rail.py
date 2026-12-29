"""ground_rail.py: the railway of mg_coldfront: a rounded line on the bank, stock track (de_train, 88 u over the sleepers, rail head 8 u over the ballast), three level crossings,
buffer and points at the shed, and the turntable pit with its bridge, steps and stall tracks.

  rails(C)      -> {id: rounded line} for every embankment
  strip(line)   the ballast bed as columns for ground_mesh.Sheet.road
  build(C, L)   props and crossings;  pit(C, p) the turntable
Track pieces run from their origin along their own -y, so yaw = direction + 90. Sizes from the compiled models (create/s2/bounds_batch.mjs). AI-generated (Claude) for skink52."""
import math
import numpy as np
import shapes as S

T = 'models/props/de_train/hr_train_s2/train_tracks/'
PIECES = (512, 256, 128, 64, 32); RADIUS, HEAD, GAUGE, BED = 900.0, 8.0, 28.0, 82.0            # rounding, rail head over the ballast, middle to rail, half width of the ballast


def rounded(line, R=RADIUS):
    """polyline with its corners laid out as arcs: [(x, y)] with corners never more than 64 u apart in an arc"""
    p = [tuple(map(float, q[:2])) for q in line]; out = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        d0, d1 = math.dist(a, b), math.dist(b, c); u, v = ((b[0] - a[0]) / d0, (b[1] - a[1]) / d0), ((c[0] - b[0]) / d1, (c[1] - b[1]) / d1)
        th = math.acos(max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1])))
        if th < .01: out.append(b); continue
        t = min(R * math.tan(th / 2), .48 * d0, .48 * d1); r = t / math.tan(th / 2); sg = 1 if u[0] * v[1] - u[1] * v[0] > 0 else -1; s = (b[0] - u[0] * t, b[1] - u[1] * t)
        o = (s[0] - u[1] * r * sg, s[1] + u[0] * r * sg); n = max(2, math.ceil(r * th / 64)); a0 = math.atan2(s[1] - o[1], s[0] - o[0])
        out += [(o[0] + r * math.cos(a0 + sg * th * k / n), o[1] + r * math.sin(a0 + sg * th * k / n)) for k in range(n + 1)]
    out.append(p[-1]); return [q for i, q in enumerate(out) if not i or math.dist(q, out[i - 1]) > 1]


def rails(C):
    x0, y0, _, x1, y1, _ = C.shell; out = {}
    for e in C.d['embankments']:
        ln = [q[:2] for q in e['line']]
        def on(a, b):                                                       # carry the line on to the wall of the sky box
            u = (b[0] - a[0], b[1] - a[1]); t = min([(w - b[k]) / u[k] for k, w in ((0, x1 if u[0] > 0 else x0), (1, y1 if u[1] > 0 else y0)) if abs(u[k]) > 1])
            return (b[0] + u[0] * t, b[1] + u[1] * t)
        out[e['id']] = rounded([on(ln[1], ln[0])] + ln[1:-1] + [on(ln[-2], ln[-1])])
    return out


COLS = (-BED, -58.0, 0.0, 58.0, BED)


def lay(C, line, key, gaps, first=0.0, last=None):
    """track along a line from arc length first to last; inside a gap (s0, s1) only the rails, for the crossing deck"""
    q = S.cum(line); L = q[-1] if last is None else last; s = first; cuts = sorted({first, L} | {v for g in gaps for v in g if first < v < L}); n = 0
    for a, b in zip(cuts, cuts[1:]):
        kind = '04' if any(g[0] <= (a + b) / 2 <= g[1] for g in gaps) else '01'; s = a
        while b - s > 15:
            for k in PIECES:                                                # the longest piece that keeps to the line within 1.5 u
                if s + k > b + 16: continue
                p0, p1 = S.at_s(line, s, q), S.at_s(line, s + k, q); m = S.at_s(line, s + k / 2, q)
                d = abs((p1[0] - p0[0]) * (m[1] - p0[1]) - (p1[1] - p0[1]) * (m[0] - p0[0])) / max(1, math.dist(p0, p1))
                if d < 1.5 or k == 32: break
            z0, z1 = C.surf(*clampin(C, p0)), C.surf(*clampin(C, p1)); yaw = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0])) + 90; roll = math.degrees(math.atan2(z1 - z0, k))
            e = C.prop(T + 'train_track_straight_%d_%s.vmdl' % (k, kind), (p0[0], p0[1], z0), yaw, 1.0, '%s/%d' % (key, n), solid='0'); n += 1
            if abs(roll) > .15: e.attr('angles')[2] = (0.0, round(yaw, 3), round(-roll, 3))
            s += k
    return n


def clampin(C, p): return min(max(p[0], C.shell[0] + 1), C.shell[3] - 1), min(max(p[1], C.shell[1] + 1), C.shell[4] - 1)


def crossings(C, e, line):
    """[(s0, s1)] of the rounded line that a road covers, wide enough for its verge"""
    out = []; q = S.cum(line); L = q[-1]
    for g in e.get('crossings', []):
        ln = np.array(g['line'], float)[:, :2]; s = np.arange(0, L, 4.0); P = np.array([S.at_s(line, v, q) for v in s]); d = C.core.line_dist(P[:, 0], P[:, 1], ln)[0]; on = s[d < 178]
        if len(on): out.append((math.floor(on.min() / 32) * 32.0, math.ceil(on.max() / 32) * 32.0))
    return sorted(out)


def deck(C, line, g, key):
    """road surface between and beside the rails of a level crossing: timber between the rails, concrete ramps outside, all level with the rail head"""
    s0, s1 = g[0] + 2, g[1] - 2; st = S.stations(line, s0, s1, 24); pts = [S.at_s(line, s) for s in st]
    def strip(a, b, za, zb, mat, name):
        """from offset a to b (right to left), tops za and zb over the bed"""
        A = [S.offsets(pts, 1.0)[0][i] for i in range(len(pts))]; n = [(A[i][0] - pts[i][0], A[i][1] - pts[i][1]) for i in range(len(pts))]; v, f = [], []
        for i, p in enumerate(pts):
            l, r = (p[0] + n[i][0] * a, p[1] + n[i][1] * a), (p[0] + n[i][0] * b, p[1] + n[i][1] * b); z, w = C.surf(*l), C.surf(*r); v += [(*l, z - 10), (*r, w - 10), (*r, w + zb), (*l, z + za)]
        for i in range(len(pts) - 1): a_, b_ = 4 * i, 4 * i + 4; f += [[a_, a_ + 1, b_ + 1, b_], [a_ + 1, a_ + 2, b_ + 2, b_ + 1], [a_ + 2, a_ + 3, b_ + 3, b_ + 2], [a_ + 3, a_, b_, b_ + 3]]
        e = 4 * len(pts) - 4; f += [[0, 3, 2, 1], [e, e + 1, e + 2, e + 3]]; sh = (v, [q[::-1] for q in f], [mat] * len(f)); sh = sh if not C.P.check(sh) else (v, f, [mat] * len(f))
        C.mesh(sh, 'detail', '%s/%s' % (key, name))
    strip(-24, 24, HEAD - .8, HEAD - .8, 'g_plank', 'mid'); strip(-96, -33, .3, HEAD - .8, 'g_kerb', 'right'); strip(33, 96, HEAD - .8, .3, 'g_kerb', 'left')
    strip(-105, -96, 1.3, 1.3, 'g_plank', 'edge_r'); strip(96, 105, 1.3, 1.3, 'g_plank', 'edge_l')                 # oak beams that hold the slabs: the road's paint ends at them


def build(C, lines):
    n = 0
    for e in C.d['embankments']:
        ln = lines[e['id']]; gs = crossings(C, e, ln); n += lay(C, ln, 'rail/' + e['id'], gs)
        for k, g in enumerate(gs): deck(C, ln, g, 'rail/%s/crossing%d' % (e['id'], k))
    near = lambda p: min(float(C.core.line_dist(np.array([p[0]]), np.array([p[1]]), np.array(ln))[0][0]) for ln in lines.values())
    for c in C.d['railcars']:                                                # a piece of siding under each car that stands beside the line
        if near(c['at']) < 60 or any(math.dist(c['at'], p['at']) < p['r'] for p in C.R.sharp): continue
        u = (math.cos(math.radians(c['yaw'])), math.sin(math.radians(c['yaw']))); ends = []
        for k in (-1, 1):
            s = c['size'][0] / 2.0
            while s < c['size'][0] / 2 + 230:
                p = (c['at'][0] + u[0] * k * (s + 40), c['at'][1] + u[1] * k * (s + 40))
                if near(p) < 175 or C.R.road[int((p[1] - C.R.y0) / 8), int((p[0] - C.R.x0) / 8)] > 0 or not S.inside(*p, C.d['boundary']) or any(S.dist(*p,
                        C.core.poly_of(h)) < 60 for h in C.d['buildings']): break
                s += 32
            ends.append((c['at'][0] + u[0] * k * s, c['at'][1] + u[1] * k * s))
        n += lay(C, ends, 'rail/siding_' + c['id'], [])
    C.note('rails: %d pieces, %d crossings' % (n, sum(len(e.get('crossings', [])) for e in C.d['embankments'])))


# ---------------------------------------------------------------- turntable
def pit(C, p):
    """round pit with a level floor, a coping, steps where the posts leave a way in, the turning bridge under the locomotive and a rail from its rim to each stall"""
    n, z, at, r = 24, float(p['z']), p['at'], p['r']; a, o = S.ngon(at, r, n), S.ngon(at, r + 14, n); key = 'pit/%d,%d' % tuple(at)
    for i in range(n): q = S.ccw([a[i - 1], a[i], o[i], o[i - 1]]); C.solid(q, z, min(C.ground(*c) for c in q) + 1, 'pit wall')
    def rim(q0, q1, lo, up, mat, name, layer='world'):
        """closed ring between two circles; its top follows the ground outside"""
        v = [p for i in range(n) for g in [C.ground(*o[i])] for p in ((*q0[i], lo), (*q1[i], lo), (*q1[i], g + up), (*q0[i], g + up))]; f = []
        for i in range(n): j = (i + 1) % n * 4; k = i * 4; f += [[k, j, j + 1, k + 1], [k + 1, j + 1, j + 2, k + 2], [k + 2, j + 2, j + 3, k + 3], [k + 3, j + 3, j, k]]
        s = (v, f, [mat] * len(f)); C.mesh(s if not C.P.check(s) else (v, [q[::-1] for q in f], s[2]), layer, key + '/' + name)
    rim(a, o, z - 12, -4.0, 'g_mason', 'wall'); rim(S.ngon(at, r - 2, n), S.ngon(at, r + 18, n), -30.0, 2.5, 'g_kerb', 'coping', 'detail')
    C.mesh(S.prism(a, z - 12, z, 'g_ballast'), 'world', key + '/floor'); C.floor(a, z, 'pit')
    ring = S.ngon(at, r - 26, 32); ring2 = S.ngon(at, r - 34, 32)
    C.mesh(C.P.merge(*[S.prism(S.ccw([ring[i - 1], ring[i], ring2[i], ring2[i - 1]]), z - 4, z + 5, 'corrugated') for i in range(32)]), 'detail', key + '/ringrail')
    car = next((c for c in C.d['railcars'] if math.dist(c['at'], at) < 60), None); yaw = car['yaw'] if car else 0.0; u = (math.cos(math.radians(yaw)), math.sin(math.radians(yaw)))
    v = (-u[1], u[0]); b = []
    for k in (-1, 1): b.append(S.prism(S.rect((at[0] + v[0] * 30 * k, at[1] + v[1] * 30 * k), (2 * r - 8, 9), yaw), z + 14, -3, 'corrugated'))
    b.append(S.prism(S.rect(at, (2 * r - 8, 84), yaw), -3, 0, 'g_plank')); b.append(S.prism(S.ngon(at, 26, 12), z - 2, z + 14, 'corrugated'))
    for t in range(-3, 4): b.append(S.prism(S.rect((at[0] + u[0] * t * 44, at[1] + u[1] * t * 44), (7, 51), yaw), z + 18, -9, 'corrugated'))
    for k in (-1, 1): b.append(S.prism(S.rect((at[0] + u[0] * k * (r - 30), at[1] + u[1] * k * (r - 30)), (30, 16), yaw), z + 5, z + 14, 'corrugated'))
    C.mesh(C.P.merge(*b), 'detail', key + '/bridge'); C.solid(S.rect(at, (2 * r - 8, 70), yaw), z + 14, 0, 'turntable bridge', 'detail')
    for k in (-1, 1):
        q = (at[0] + v[0] * GAUGE * k, at[1] + v[1] * GAUGE * k); C.mesh(S.prism(S.rect(q, (2 * r - 10, 4), yaw), 0, 7, 'corrugated'), 'detail', key + '/rail%d' % k)
    post = next((o_ for o_ in C.d['bollards'] if min(math.dist(c, at) for c in o_['line']) < r + 60), None)
    if post:                                                                 # steps: from the rim down along the wall's middle
        m = S.centre(post['line']); L = math.dist(m, at); d = ((at[0] - m[0]) / L, (at[1] - m[1]) / L); hi = (at[0] - d[0] * (r - 2), at[1] - d[1] * (r - 2)); k = 4
        lo = (hi[0] + d[0] * k * 14, hi[1] + d[1] * k * 14)
        C.mesh(S.stair(lo, hi, 56, z, z + 52 * k / (k + 1), 'stone', steps=k), 'world', key + '/steps')
        for i in range(k): q = S.strip((hi[0] + d[0] * 14 * i, hi[1] + d[1] * 14 * i), lo, 56); C.floor(S.ccw(q), z + 52 * (k - i) / (k + 1), 'pit steps')
    house = min((h for h in C.d['buildings'] if h.get('enter')), key=lambda h: math.dist(C.core.centroid(C.core.poly_of(h)), at) if len(C.core.poly_of(h)) > 4 else 1e9); i = 0
    for q in house['doors']:
        L = math.dist(q[:2], at)
        if q[2] < 96 or L > r + 260: continue
        d = ((q[0] - at[0]) / L, (q[1] - at[1]) / L); ln = [(at[0] + d[0] * (r + 16), at[1] + d[1] * (r + 16)), (q[0] - d[0] * 2, q[1] - d[1] * 2)]
        lay(C, ln, key + '/stall%d' % i, [(0, 1e4)]); i += 1
