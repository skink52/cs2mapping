"""One plan for both maps of what runs on past the edge of play (24 Dec 2026): the telegraph line and the two dirt strips. patch_dress.py and patch_edge.py use it in the main map, patch_extend_sky.py in the 3D skybox,
so posts, wires, strip and texture meet at the terrain edge (y -6144 and +6144, x +-7168). World units everywhere; the skybox divides by 16. AI-generated (Claude) for skink52."""
import math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.append(HERE)
import layout as LY                 # noqa: E402
from ext2 import drift, EDGE        # noqa: E402
from look_lib import h01            # noqa: E402
TW = lambda n: 'models/tw/%s/%s.vmdl' % (n, n)

# ---------------------------------------------------------------- the telegraph line
SPAN, TOP = 256.0, 146.0            # wires between two posts; the insulators over the ground
Z_SKY = {(1, False): 5.8, (1, True): 7.2, (-1, False): 12.0, (-1, True): 5.8}      # (side, north): the ring's ground at the skybox's first posts (measured), for the wires that cross the edge
Y_SKY_N, Y_SKY_S = 10368.0, -13952.0
STATIONS = [-6272.0 + SPAN * j for j in range(-30, 66)]      # one series for both maps; the spans -6016..-6272 and 6016..6272 cross the terrain edge, their wires belong to the main map
SHIFTS = [0, 16, -16, 32, -32, 48, -48, 64, -64, 80, -80, 96, -96]


def line_x(y, s):
    """where the line runs (x on the British side) before posts step aside"""
    if y < -1100: return LY.XS + 234.0 + drift(y, s)
    if y > 1000: return LY.XS + 234.0 + 90.0 * math.sin((y - 1000) / 1900.0 + .8 * s) * min(1, (y - 1000) / 1200.0)
    return LY.support_x_at(max(-896., min(896., y))) + LY.HW + 150.0


def state(y, s):
    """what became of the post at y: 'up', 'lean' or 'down'; and whether the wires to the next post south of it still hang"""
    a = h01('post', round(y), s); b = h01('wire', round(y), s); far = abs(y) > 9000
    low = a < .10 and all(h01('post', round(y + d), s) >= .10 for d in (256, 512, 768)); post = 'up' if far else 'down' if low else 'lean' if a < .40 else 'up'; return post, b > .13


def route(s, ys, free, cross):
    """the cheapest line of posts: free(x, y) -> 0 good, 1 poor, None impossible; cross(x0, y0, x1, y1) = what the wires would run into. Posts step aside only as far as they must; None where none can stand"""
    X = [[s * (line_x(y, s) + d) for d in SHIFTS] for y in ys]; C = [[free(x, y) for x in r] for r, y in zip(X, ys)]; best = []; back = []
    for i, y in enumerate(ys):
        own = [1e6 if c is None else 60. * c + .02 * abs(d) ** 1.5 for c, d in zip(C[i], SHIFTS)]
        if i == 0: best.append(own); back.append([0] * len(own)); continue
        row, bk = [], []
        for j, o in enumerate(own):
            v = [best[-1][k] + .012 * (X[i][j] - X[i - 1][k] - s * (line_x(y, s) - line_x(ys[i - 1], s))) ** 2 + (cross(X[i - 1][k], ys[i - 1], X[i][j], y) if o < 1e5 and best[-1][k] < 1e6 * (i + 1) else 0) for k in range(len(own))]; k = int(np.argmin(v)); row.append(v[k] + o); bk.append(k)
        best.append(row); back.append(bk)
    j = int(np.argmin(best[-1])); out = []
    for i in range(len(ys) - 1, -1, -1): out.append(None if C[i][j] is None else X[i][j]); j = back[i][j]
    return out[::-1]


def rot(p, y, r):
    p, y, r = (math.radians(v) for v in (p, y, r)); cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array([[cp * cy, sp * sr * cy - cr * sy, sp * cr * cy + sr * sy], [cp * sy, sp * sr * sy + cr * cy, sp * cr * sy - sr * cy], [-sp, cp * sr, cp * cr]])


def line_props(s, posts, owns, sink=2.0):
    """posts [(x or None, y, z)] from south to north, owns(y) = this map draws the post at y -> [(model, origin, angles, scale, why)]. Wires go from each post to the next one SOUTH of it and belong to the northern post,
    in the north to the post nearer the middle; a map draws the span whose 'owner' it owns (owner = the end nearer the middle)"""
    out = []; tops = {}
    for i, (x, y, z) in enumerate(posts):
        if x is None: continue
        near = [q for q in posts[max(0, i - 1):i + 2] if q[0] is not None]; dx, dy = near[-1][0] - near[0][0], near[-1][1] - near[0][1]; yaw = math.degrees(math.atan2(dy, dx)) if len(near) > 1 else 90.0; st, _ = state(y, s); k = h01('lean', round(y), s); k2 = h01('lean2', round(y), s)
        if st == 'down': tops[i] = None; P = ('te_pole_down', (x, y, z - .5), (0., yaw + (180. if k2 < .5 else 0.) + 50 * (k - .5), 0.), (1, 1, 1), 'telegraph pole shot down')
        else:
            a = (1.2, 6.5)[st == 'lean']; ang = (a * (2 * k - 1), yaw, a * (2 * k2 - 1)); R = rot(*ang); o = np.array([x, y, z - sink]); tops[i] = o + R @ np.array([0, 0, TOP]); P = ('tl_telepole_end', tuple(o), ang, (1, 1, 1), 'telegraph pole')
        if owns(y): out.append(P)
    for i in range(len(posts) - 1):
        a, b = posts[i], posts[i + 1]; n = a if abs(a[1]) < abs(b[1]) else b
        if not owns(n[1]) or a[0] is None and b[0] is None: continue
        ta, tb = tops.get(i), tops.get(i + 1); whole = state(max(a[1], b[1]), s)[1] and ta is not None and tb is not None and b[1] - a[1] < SPAN * 1.2
        if whole:
            d = tb - ta; L = float(np.linalg.norm(d)); out.append(('te_wires', tuple(ta), (-math.degrees(math.asin(d[2] / L)), math.degrees(math.atan2(d[1], d[0])), 0.), (L / SPAN, 1, 1), 'telegraph wires, %.0f u' % L)); continue
        for t, q, o in ((ta, b, a), (tb, a, b)):
            if t is None: continue
            yaw = math.degrees(math.atan2(q[1] - o[1], (q[0] if q[0] is not None else o[0]) - o[0])); k = h01('cut', round(o[1]), round(q[1]), s); out.append(('te_wires_end', tuple(t), (0., yaw + 8 * (k - .5), 0.), (.85 + .3 * k, 1 if k < .5 else -1, 1.0), 'telegraph wires, shot through'))
    return out


# ---------------------------------------------------------------- the dirt strips
MAT = 'materials/tw/runway/tw_runway_%s.vmat'; TILE = 2048.0; ENDLEN = 512.0
STRIP = {1: dict(side='gb', x=4840., w=560., y1=380., y0=-8704.), -1: dict(side='de', x=4790., w=500., y1=400., y0=-8448.)}      # x = the middle (times the side), w = with the ragged edges
CLEAR = 330.0                       # from the middle: nothing taller than a marker stands here


def strip_x(y, s):
    """the strip's middle: British straight, German with a slow bend round the far end"""
    q = STRIP[s]; return q['x'] + (0. if s > 0 else 26. * math.sin((y + 900.) / 2300.))


def in_strip(x, y, pad=0.):
    s = 1 if x > 0 else -1; q = STRIP[s]; return q['y0'] - 500 - pad < y < q['y1'] + pad and abs(abs(x) - strip_x(y, s)) < CLEAR + pad


def grade(y, s):
    """height of the strip past the terrain edge (the ring's hills are pressed down to it)"""
    t = max(0., -6144. - y); return -6. + (.028 if s > 0 else .022) * t * min(1., t / 900.)


def pressed(x, y, z):
    """the ring's height with the strip's valley pressed into it: level across the strip, then no steeper than 1 in 4 or 5"""
    s = 1 if x > 0 else -1; q = STRIP[s]
    if y > -6144.5: return z
    return min(z, grade(max(y, q['y0']), s) + .24 * max(0., abs(abs(x) - q['x']) - 340.) + .20 * max(0., q['y0'] - y))


def clip(poly, a, b, c):
    """part of a polygon (rows x y z ...) where a x + b y + c >= 0"""
    d = a * poly[:, 0] + b * poly[:, 1] + c
    if (d >= -1e-6).all(): return poly
    if (d <= 1e-6).all(): return None
    out = []
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        if d[i] >= 0: out.append(poly[i])
        if d[i] * d[j] < 0: out.append(poly[i] + (poly[j] - poly[i]) * (d[i] / (d[i] - d[j])))
    return np.array(out) if len(out) > 2 else None


def sheet(tris, normals, s, y0, y1, lift):
    """the ground's own triangles cut out along the strip between y0 and y1: {'main': (P, faces, uv, corner normals), 'end': ...}; every corner raised at right angles by lift. The texture runs by world y, so both maps carry on in step"""
    q = STRIP[s]; out = {}; h = q['w'] / 2; ymid = lambda a: float(np.clip(a, y0, y1)); cuts = [('end', q['y1'] - ENDLEN, q['y1']), ('main', q['y0'] + ENDLEN, q['y1'] - ENDLEN), ('end', q['y0'], q['y0'] + ENDLEN)]
    for part, a, b in cuts:
        a, b = max(a, y0), min(b, y1)
        if a >= b: continue
        P, F, U, N, idx = out.setdefault(part, ([], [], [], [], {}))
        ys = np.arange(math.floor(a / 512) * 512, b + 1, 512.)        # the German strip bends: cut in straight pieces
        for ya, yb in zip(np.maximum(ys, a), np.minimum(ys + 512, b)):
            if yb - ya < 1: continue
            xa, xb = strip_x(ya, s), strip_x(yb, s); k = (xb - xa) / (yb - ya); xl = s * tris[:, :, 0]; near = (xl.max(1) > min(xa, xb) - h) & (xl.min(1) < max(xa, xb) + h) & (tris[:, :, 1].max(1) > ya) & (tris[:, :, 1].min(1) < yb)
            for t, n in zip(tris[near], normals[near]):
                p = np.hstack([t, n]); c0 = xa - k * ya          # middle: X = k y + c0 with X = s x
                for abc in ((0, 1, -ya), (0, -1, yb), (s, -k, -c0 + h), (-s, k, c0 + h)):
                    p = clip(p, *abc)
                    if p is None: break
                if p is None: continue
                l = []
                fn = np.cross(p[1, :3] - p[0, :3], p[2, :3] - p[0, :3]); nz = abs(fn[2]) / max(np.linalg.norm(fn), 1e-9)
                for v in p:
                    X = s * v[0]; key = (round(v[0], 1), round(v[1], 1)); i = idx.get(key)
                    if i is None:
                        i = idx[key] = len(P); P.append([v[0], v[1], v[2] + lift / max(nz, .5)]); e = (v[1] - (q['y1'] - ENDLEN)) / ENDLEN if part == 'end' and b > q['y1'] - ENDLEN else None
                        u = (X - (k * v[1] + c0)) / q['w'] + .5; U.append([u, v[1] / TILE if part == 'main' else (e if e is not None else (q['y0'] + ENDLEN - v[1]) / ENDLEN)])
                    if i not in l: l.append(i)
                if len(l) > 2 and abs(sum(P[l[i]][0] * P[l[(i + 1) % len(l)]][1] - P[l[(i + 1) % len(l)]][0] * P[l[i]][1] for i in range(len(l)))) > .5: F.append(l); N.append([m / np.linalg.norm(m) for m in [p[int(np.argmin(np.hypot(*(p[:, :2] - P[i][:2]).T))), 3:6] for i in l]])
    return {k: (np.array(v[0]), v[1], np.array(v[2]), v[3]) for k, v in out.items() if v[1]}


# ---------------------------------------------------------------- the edge models' footprints
# x0, y0, x1, y1, top. The origin is on the ground (what lies below it is meant to be buried), so the underside is 0 for seating.
_B = {'te_wires': (0, -21, 257, 22, 1), 'te_wires_end': (0, -27, 151, 35, 1), 'te_pole_down': (-3, -20, 157, 49, 37), 'te_belt': (-124, -25, 129, 27, 46),
      'te_belt_b': (-121, -23, 117, 40, 47), 'te_litter_a': (-58, -39, 58, 45, 37), 'te_litter_b': (-57, -48, 61, 51, 26), 'te_litter_c': (-65, -83, 60, 51, 23),
      'te_limber': (-73, -72, 129, 33, 76), 'te_sock_gb': (-67, -79, 70, 42, 191), 'te_sock_de': (-67, -79, 70, 42, 191), 'te_mark_gb': (-20, -9, 21, 10, 12),
      'te_mark_de': (-1, -1, 26, 2, 45), 'te_flare': (-5, -4, 6, 5, 15), 'te_roller': (-18, -31, 97, 32, 28)}
BOX = {'models/tw/%s/%s.vmdl' % (n, n): [[float(b[0]), float(b[1]), 0.], [float(b[2]), float(b[3]), float(b[4])]] for n, b in _B.items()}
