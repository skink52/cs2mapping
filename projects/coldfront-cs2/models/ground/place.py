"""place.py: where the overlays lie on the map, from the layout alone. AI-generated (Claude) for skink52.

  place(layout)   -> [{part, pos, yaw, scale, solid, size, lift}]   single overlays: a flat picture of size (along x, across y), centred on pos, turned by yaw. solid is always False
  strips(layout)  -> [{part, line, width, side, deck, lift, repeat, u0}]   overlays that run along a line (tracks, road edges, gutter dirt, border line). The generator lays them as ribbons on the terrain, as mv_overlay.py does
  slab_cell, slab_uv, slab_tint                                                          how a field of slabs is turned so that no slab looks like its neighbour
  paint, slab_broken, wet_at, rut_tint                             the vertex paint of roads: where tanks drive, which slabs are broken, where puddles stand
  columns, slab_stations                                           where the strips of roads must be cut for it

The dense edge of an overlay is the bottom row of its picture: v = 1 as the engine counts it, 0 in Blender. It lies on the line; `side` says to which side of the line the strip reaches ('middle': half to each).
u0: start of the picture along the line in units, so that no two strips begin alike.
deck: None, or the id of the bridge the strip lies on: there the height is that bridge's deck_z along its line, not C.surf, which knows the terrain only.
pos z is 0 = "on the ground": use C.surf(x, y) + lift. Overlays may run under props and cover; that is not seen. lift: 0.75 patches, oil, damp; 1.35 tracks; 1.95 or 3.15 road edges and gutters, 3.75 the dirt at house feet; 1.95 puddles; 2.55 leaves; 4.35 the border line; steps of 0.6, because two overlays less than 0.5 u apart flicker."""
import math, zlib

SLAB = 300.0
GAUGE = 56.0                    # middle of a track from the middle of the tank (146 u wide, tracks 24 u). ground_look.py has 56 for the ruts in earth, but 74 for the wear on sett and asphalt: use this one for both
SIZE = {'cf_d_puddle_a': (128, 128), 'cf_d_puddle_b': (128, 64), 'cf_d_oil_a': (64, 64), 'cf_d_oil_b': (128, 128), 'cf_d_leaves': (128, 128), 'cf_d_patch_a': (128, 128), 'cf_d_patch_b': (256, 64)}


def _h(*k): return zlib.crc32('/'.join(map(str, k)).encode())
def _get(d, k): return d.get(k) or []
def _r(*k): return (_h(*k) * 2654435761 % 2 ** 32) / 2 ** 32


def slab_turn(i, j):
    """which way slab (i, j) is turned: 0..7 = four quarter turns, each plain or mirrored"""
    return int(_r('slab', i, j) * 8)


def slab_cell(s, t):
    """number (i, j) of the slab under the point s along, t left of a road's middle. The joints run at s = 300 k and t = +-150: a road is one slab wide, what is wider belongs to the next row and to the verge.
    For yards and squares take the area's own axes from its corner and add 150 to the second one before. Ask with the MIDDLE of a mesh piece, never with a corner"""
    return math.floor(s / SLAB), math.floor((t + SLAB / 2) / SLAB)


def slab_uv(s, t, i, j):
    """texture place of the corner s, t of a piece that lies on slab i, j (slab_cell of its middle), as the engine counts it: v grows downwards, 1 = one picture. Every slab is turned or mirrored by its number, and moved on by whole pictures so that the macro picture goes on"""
    a, b = s - i * SLAB, t + SLAB / 2 - j * SLAB; k = slab_turn(i, j)
    if k & 4: a = SLAB - a
    for _ in range(k & 3): a, b = SLAB - b, a
    return i + a / SLAB, -(j + b / SLAB)


def slab_broken(i, j, tanks=False):
    """paint x of slab (i, j): 1 = the cracked picture, 0 = the whole one. One value for all corners of a slab, never a noise: cracks must run from joint to joint. tanks: a road tanks use"""
    return 1.0 if _r('broken', i, j) < (.33 if tanks else .22) else 0.0


def slab_stations(line, half, stations):
    """places along a road where its strip is cut: `stations` (from ground_mesh) plus the cross joints at s = 300 k, without the bends that lie so near to a joint that the strip would fold there"""
    p = [tuple(q[:2]) for q in line]; s = _cum(p); joints = [SLAB * k for k in range(1, int(s[-1] // SLAB) + 1)]; drop = []
    for i in range(1, len(p) - 1):
        a = math.atan2(p[i][1] - p[i - 1][1], p[i][0] - p[i - 1][0]); b = math.atan2(p[i + 1][1] - p[i][1], p[i + 1][0] - p[i][0]); turn = abs((b - a + math.pi) % (2 * math.pi) - math.pi); near = half * math.tan(turn / 2) + 4
        if any(0 < abs(s[i] - q) < near for q in joints): drop.append(s[i])
    keep = [q for q in stations if not any(abs(q - x) < .5 for x in drop) and not any(0 < abs(q - x) < 4 for x in joints)]; return sorted(set(keep) | set(joints)), drop


def columns(kind, half, outer, dash=0.0):
    """places across a road where its strip is cut, left side: the generator's outer cut, and 28, 56, 84 u so that the wear of the tracks can be painted at all. kind sett, asphalt, lane, slab; outer = half * max(CUTS[kind])"""
    c = {dash, 28.0, 56.0, 84.0} | ({150.0} if kind == 'slab' else {outer}); return sorted(q for q in c if q < half - 12 or q == dash) + [half]


def slab_tint(i, j):
    """vertex tint of a slab: pours differ by up to 7 %, one in nine was renewed and is paler"""
    v = .93 + .07 * _r('tint', i, j); return (v, v * .995, v * .98) if _h('tint', i, j) % 9 else (1.0, 1.0, .985)


def slab_sheet(x0, y0, x1, y1, cut=4):
    """a rectangle of whole slabs as (verts, faces, uvs as slab_uv, broken) for pictures and tests: s along y, t to the left (-x)"""
    V, F, U, B = [], [], [], []
    for i in range(math.floor(y0 / SLAB), math.ceil(y1 / SLAB)):
        for j in range(math.floor((150 - x1) / SLAB), math.ceil((150 - x0) / SLAB)):
            for a in range(cut):
                for b in range(cut):
                    q = [(i * SLAB + (a + p) * SLAB / cut, (j - .5) * SLAB + (b + r) * SLAB / cut) for p, r in ((0, 0), (1, 0), (1, 1), (0, 1))]; assert slab_cell(*[sum(c) / 4 for c in zip(*q)]) == (i, j); F.append(tuple(range(len(V), len(V) + 4))); V += [(-t, s, 0.0) for s, t in q]; U.append([slab_uv(s, t, i, j) for s, t in q]); B.append(slab_broken(i, j, True))
    return V, F, U, B


def mats():
    """material key of ground_look.py -> (vmat, units one picture covers, grey stand-in): X.MATS.update(place.mats()) after LK.register(C)"""
    p = 'materials/coldfront/ground/cf_g_%s.vmat'; return {k: (p % n, u, g) for k, n, u, g in (('g_field', 'field', 256, 'floor'), ('g_dirt', 'dirt', 256, 'floor'), ('g_mud', 'mud', 128, 'road'), ('g_yard', 'yard', 256, 'road'), ('g_fan', 'fan', 256, 'road'), ('g_sett', 'sett', 256, 'road'),
        ('g_asph', 'asphalt', 256, 'road'), ('g_slab', 'slab', 300, 'road'), ('g_slab_e', 'slab_e', 300, 'road'), ('g_base', 'base', 300, 'road'), ('g_ballast', 'ballast', 128, 'low'), ('g_plough', 'plough', 128, 'floor'), ('g_salt', 'salt', 128, 'low'), ('g_kerb', 'stone', 128, 'part'), ('g_kerb_row', 'kerb', 128, 'part'),
        ('g_gutter', 'gutter', 128, 'part'), ('g_alley', 'alley', 128, 'road'), ('g_sett_patch', 'sett_patch', 256, 'road'), ('g_gravel', 'gravel', 128, 'road'), ('g_bed', 'bed', 128, 'low'))}


def wheel(t, w=24.0): return math.exp(-((abs(t) - GAUGE) / w) ** 2)
def _sat(v): return max(0.0, min(1.0, v))


def paint(kind, t, half, n=0.0, n2=0.0, wet=1.0, broken=0.0):
    """vertex paint (x, y, z) of a road corner, t units from its middle. n, n2: two noises of about -1..1 (400 u and 150 u). wet 0..1: the weather, 1 = this rainy morning. broken: slab_broken of the slab the corner's piece lies on.
    Silt stays at .45 or less on paving: then it fills the joints and leaves the heads clean"""
    w = wheel(t); e = _sat(1 - (half - abs(t)) / 60.0)
    if kind == 'sett': return _sat(.10 + .80 * w + .2 * n), min(_sat(.02 + .12 * n2 + .38 * w + .45 * e), .45), _sat(wet * (.5 + .45 * n + .2 * w + .3 * e))
    if kind == 'market': return _sat(.15 + .25 * n), min(_sat(.08 + .20 * n2 + .37 * e), .45), _sat(wet * (.62 + .34 * n2 + .3 * e))
    if kind == 'asphalt': return _sat(.34 + .42 * n + .25 * w), min(_sat(.02 + .12 * n2 + .35 * w + .45 * e), .45), _sat(wet * (.6 + .45 * n2 + .3 * w))
    if kind == 'slab': return broken, _sat(.05 + .20 * n2 + .45 * w + .4 * e), _sat(wet * (.85 + .30 * n))
    if kind == 'lane': return _sat(1.15 - abs(t) / 130.0 + .3 * n2 - .75 * math.exp(-(t / 22.0) ** 2)), _sat(.9 * w + .2 * n2), _sat(max(.55 * w, wet * (.4 + .6 * w)))
    raise KeyError(kind)


def rut_tint(t):
    """vertex tint for the kind 'lane': ruts are darker"""
    return 1 - .20 * wheel(t, 20.0)


def wet_at(x, y, singles, spacing=64.0):
    """paint z a corner needs because of the puddles among `singles` (= place(layout)): take the larger of this and the road's own z. The overlay itself is only a hint of silt; the mirror is the wet ground under it"""
    z = 0.0
    for o in singles:
        if 'puddle' not in o['part']: continue
        a = math.radians(-o['yaw']); dx, dy = x - o['pos'][0], y - o['pos'][1]; u, v = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a); d = math.hypot(max(abs(u) - o['size'][0] * o['scale'] * .30, 0), max(abs(v) - o['size'][1] * o['scale'] * .30, 0)); z = max(z, 1 - d / (spacing * .75))
    return _sat(z)


# ---------------------------------------------------------------- lines
def _cum(p): s = [0.0]; [s.append(s[-1] + math.dist(a[:2], b[:2])) for a, b in zip(p, p[1:])]; return s
def _at(p, s, d):
    d = max(0.0, min(d, s[-1])); i = max(k for k in range(len(s) - 1) if s[k] <= d) if d < s[-1] else len(s) - 2; L = s[i + 1] - s[i] or 1.0; f = (d - s[i]) / L; a, b = p[i], p[i + 1]; return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f), math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
def _res(p, step=48.0): s = _cum(p); n = max(2, round(s[-1] / step) + 1); return [_at(p, s, s[-1] * i / (n - 1))[0] for i in range(n)]
def _off(p, d):
    out = []
    for i in range(len(p)): a, b = p[max(i - 1, 0)], p[min(i + 1, len(p) - 1)]; L = math.dist(a, b) or 1.0; out.append((p[i][0] - (b[1] - a[1]) / L * d, p[i][1] + (b[0] - a[0]) / L * d))
    return out
def _rect(at, size, yaw):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); return [(at[0] + x * c - y * s, at[1] + x * s + y * c) for x, y in ((-size[0] / 2, -size[1] / 2), (size[0] / 2, -size[1] / 2), (size[0] / 2, size[1] / 2), (-size[0] / 2, size[1] / 2))]
def _foot(b):
    if b.get('poly'): return [tuple(q[:2]) for q in b['poly']]
    if b.get('box'): x0, y0, x1, y1 = b['box']; return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return _rect(b['at'], b['size'], b.get('yaw', 0))
def _in(p, q): 
    c = False
    for (x0, y0), (x1, y1) in zip(q, q[1:] + q[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1 - x0) * (p[1] - y0) / (y1 - y0) + x0: c = not c
    return c
def _meet(P, Q):
    """do two convex shapes overlap"""
    for A in (P, Q):
        for a, b in zip(A, A[1:] + A[:1]):
            n = (b[1] - a[1], a[0] - b[0]); u, v = [[n[0] * x + n[1] * y for x, y in W] for W in (P, Q)]
            if max(u) <= min(v) or max(v) <= min(u): return False
    return True
def _dist(p, a, b): dx, dy = b[0] - a[0], b[1] - a[1]; L = dx * dx + dy * dy or 1; t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L)); return math.dist(p, (a[0] + dx * t, a[1] + dy * t))
def _near(p, line): return min(_dist(p, a, b) for a, b in zip(line, line[1:]))


class _Map:
    def __init__(s, d):
        s.d = d; s.solid = [_foot(b) for b in _get(d, 'buildings')]; s.box = [(min(x for x, _ in q), min(y for _, y in q), max(x for x, _ in q), max(y for _, y in q)) for q in s.solid]
        s.cover = [(c['at'], max(c['size']) / 2) for c in d.get('cover', []) if 'at' in c and 'size' in c]; s.water = [([tuple(q[:2]) for q in w['line']], w.get('surface_w', w['w']) / 2) for w in _get(d, 'water')]; s.bridges = [([tuple(q[:2]) for q in b['line']], b['w'] / 2) for b in _get(d, 'bridges')]
        s.play = [tuple(q[:2]) for q in _get(d, 'boundary')] or [(-1e5, -1e5), (1e5, -1e5), (1e5, 1e5), (-1e5, 1e5)]; s.holes = [[tuple(q[:2]) for q in b['poly']] for b in _get(d, 'blocked') if b.get('poly')] + [[(p['at'][0] + (p['r'] + 20) * math.cos(a * math.pi / 12), p['at'][1] + (p['r'] + 20) * math.sin(a * math.pi / 12)) for a in range(24)] for p in _get(_get(d, 'terrain') or {}, 'plateaus') if p.get('blend', 256) < 16 and p.get('r')]
    def wall(s, p, r=0.0):
        """is the point inside a building, or nearer than r to one"""
        for q, b in zip(s.solid, s.box):
            if b[0] - r <= p[0] <= b[2] + r and b[1] - r <= p[1] <= b[3] + r and (_in(p, q) or (r and _near(p, q + q[:1]) < r)): return True
        return any(_in(p, q) for q in s.holes)
    def wet(s, p): return any(_near(p, l) < w for l, w in s.water) and not any(_near(p, l) < w for l, w in s.bridges)
    def on(s, p):
        """id of the bridge under p"""
        for b, (l, w) in zip(_get(s.d, 'bridges'), s.bridges):
            front = (p[0] - l[0][0]) * (l[1][0] - l[0][0]) + (p[1] - l[0][1]) * (l[1][1] - l[0][1]) >= 0; back = (p[0] - l[-1][0]) * (l[-2][0] - l[-1][0]) + (p[1] - l[-1][1]) * (l[-2][1] - l[-1][1]) >= 0
            if front and back and _near(p, l) < w: return b.get('id', 'bridge')
        return None
    def deck(s, p, r=0.0): return any(_near(p, l) < w + r for l, w in s.bridges)
    def free(s, p, r=0.0): return _in(p, s.play) and not s.wall(p, r) and not s.wet(p)


def quads(o):
    """the flat pieces of one strip"""
    a, b = dict(middle=(-o['width'] / 2, o['width'] / 2), left=(0, o['width']), right=(0, -o['width']))[o['side']]; A, B = _off(o['line'], a), _off(o['line'], b); return [[A[i], A[i + 1], B[i + 1], B[i]] for i in range(len(A) - 1)]


def place(d):
    M = _Map(d); out = []; used = []; lanes = {}
    for o in strips(d):
        for q in quads(o): lanes.setdefault((int(q[0][0] // 256), int(q[0][1] // 256)), []).append((q, o['lift']))
    def put(part, p, yaw, sc=1.0, lift=.75, gap=1.0):
        r = max(SIZE[part]) * sc / 2; q = _rect(p, [v * sc for v in SIZE[part]], yaw)
        if any(math.dist(p, o) < gap * (r + b) * .8 for o, b, _, _ in used) or not all(M.free(c, 2) for f in (0, .45, .84) for w in [_rect(p, [v * sc * f for v in SIZE[part]], yaw)] for c in w + [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(w, w[1:] + w[:1])]) or M.deck(p, r): return
        for h in (lift,) if 'patch' in part else (lift, lift + .6, lift + 1.2):                                                             # what lies on another one lies higher
            if not any(abs(h - z) < .5 and _meet(q, o) for _, _, o, z in used) and not any(abs(h - z) < .5 and _meet(q, o) for gx in (-1, 0, 1) for gy in (-1, 0, 1) for o, z in lanes.get((int(p[0] // 256) + gx, int(p[1] // 256) + gy), ())): break
        else: return
        used.append((p, r, q, h)); out.append(dict(part=part, pos=[round(p[0], 1), round(p[1], 1), 0.0], yaw=round(yaw, 1), scale=round(sc, 3), solid=False, size=list(SIZE[part]), lift=round(h, 2)))
    for r in _get(d, 'roads'):                                                                                    # puddles in the wheel tracks and at the edge, patches on the asphalt
        p = [tuple(q[:2]) for q in r['line']]; s = _cum(p); k = 0; x = 90.0
        while x < s[-1] - 60:
            q, yaw = _at(p, s, x); u = _r(r['id'], k); side = 1 if _r(r['id'], k, 's') < .5 else -1; n = lambda o: (q[0] - math.sin(math.radians(yaw)) * o, q[1] + math.cos(math.radians(yaw)) * o)
            if r['surface'] in ('asphalt', 'dirt', 'gravel', 'cobble'):
                if u < .34: put('cf_d_puddle_b', n(side * GAUGE), yaw + (180 if u < .17 else 0), .75 + .6 * _r(r['id'], k, 'z'), lift=1.95)
                elif u < .48: put('cf_d_puddle_a', n(side * (r['w'] / 2 - 60)), 360 * _r(r['id'], k, 'y'), .55 + .35 * _r(r['id'], k, 'z'), lift=2.55)
                elif u < .72 and r['surface'] == 'asphalt': b = u < .58; put('cf_d_patch_b' if b else 'cf_d_patch_a', n(side * (30 + 60 * _r(r['id'], k, 'o'))), yaw + (90 if b and u < .53 else 0), 1.0)
            x += 150 + 170 * _r(r['id'], k, 'd'); k += 1
    def around(at, part, n, rad, key, sc=(.7, 1.1), lift=.75, gap=.7): [put(part, (at[0] + rad * math.sqrt(_r(key, i, 'r')) * math.cos(6.283 * _r(key, i, 'a')), at[1] + rad * math.sqrt(_r(key, i, 'r')) * math.sin(6.283 * _r(key, i, 'a'))), 360 * _r(key, i, 'y'), sc[0] + (sc[1] - sc[0]) * _r(key, i, 'z'), lift, gap) for i in range(n)]
    for o in _get(d, 'tank_parks') + _get(d, 'repair'): around(o['at'], 'cf_d_oil_b', 3, 90, o['id']); around(o['at'], 'cf_d_oil_a', 5, 150, o['id'] + 'a', (.7, 1.2))
    for o in _get(d, 'railcars'): around(o['at'], 'cf_d_oil_a', 3, o['size'][0] / 2, o['id'], (.6, 1.1))
    for g in _get(d, 'grounds'):
        if g['id'] != 'rail_yard' or not g.get('poly'): continue
        xs, ys = zip(*[q[:2] for q in g['poly']])
        for i in range(26): put('cf_d_oil_b' if i % 3 == 0 else 'cf_d_oil_a', (min(xs) + (max(xs) - min(xs)) * _r('ry', i), min(ys) + (max(ys) - min(ys)) * _r('ry', i, 'y')), 360 * _r('ry', i, 'a'), .7 + .6 * _r('ry', i, 'z')) if _in((min(xs) + (max(xs) - min(xs)) * _r('ry', i), min(ys) + (max(ys) - min(ys)) * _r('ry', i, 'y')), [tuple(q[:2]) for q in g['poly']]) else None
    for t in _get(d, 'trees'):
        if 'plane' in t['id'] or 'linden' in t['id'] or 'chestnut' in t['id'] or 'oak' in t['id'] or t['r'] >= 90: around(t['at'], 'cf_d_leaves', 7, t['r'] * 1.05, t['id'], (.8, 1.25), 2.55, .5)
    return out


def strips(d):
    M = _Map(d); out = []
    def runs(line, ok, least=100.0):
        """cuts a line where `ok` fails"""
        run = []
        for p in line + [None]:
            if p is not None and ok(p): run.append(p); continue
            if len(run) > 1 and _cum(run)[-1] >= least: yield run
            run = []
    def add(part, line, width, lift, repeat, side):
        o = dict(part=part, line=[], width=width, side=side, deck=None, lift=lift, repeat=repeat, u0=round(_r(part, line[0]) * repeat, 1), solid=False); group = []
        for q, a, b in zip(quads(dict(o, line=line)), line, line[1:]):                                      # no piece reaches into a wall, a stair well or the pit, and none lies half on a bridge
            da, db = M.on(a), M.on(b); bad = da != db or any(_in(c, h) for c in q for h in M.holes) or any(M.wall((c[0] * .9 + (a[0] + b[0]) * .05, c[1] * .9 + (a[1] + b[1]) * .05)) for c in q)
            if bad: group.append(None)
            elif group and group[-1] and group[-1]['deck'] == da: group[-1]['line'].append(b)
            else: group.append(dict(o, line=[a, b], deck=da))
        out.extend(dict(g, line=[[round(x, 1), round(y, 1)] for x, y in g['line']]) for g in group if g and _cum(g['line'])[-1] >= 40)
    ways = [(t['id'], [tuple(q[:2]) for q in t['line']], t.get('loop'), .45) for t in _get(d, 'tank_routes')] + [(r['id'], [tuple(q[:2]) for q in r['line']], False, .25) for r in _get(d, 'roads') if r.get('tank') and r['id'] != 'ring']; done = []
    hard = [([tuple(q[:2]) for q in r['line']], r['w'] / 2) for r in _get(d, 'roads') if r['surface'] in ('cobble', 'asphalt', 'slab')]; paved = lambda p: any(_near(p, l) < w for l, w in hard)
    for wid, p, loop, fresh in ways:                                                                        # two tracks for each way tanks drive, broken off now and then. A later way stops where an earlier one lies: no two tracks on top of each other
        if loop and math.dist(p[0], p[-1]) > 1: p.append(p[0])
        for side in (-1, 1):
            q = _off(_res(p), side * GAUGE)
            for i, run in enumerate(runs(q, lambda a: M.free(a, 12) and not any(_near(a, o) < GAUGE + 36 for o in done))):
                s = _cum(run); x = 200 * _r(wid, side, i)
                while x < s[-1] - 120: L = 260 + 520 * _r(wid, side, i, round(x)); part = 'cf_d_track_old' if _r(wid, round(x)) >= fresh else 'cf_d_track_hard' if paved(_at(run, s, x + 60)[0]) else 'cf_d_track'; add(part, [_at(run, s, x + k * 48.0)[0] for k in range(int(min(L, s[-1] - x) // 48) + 1)], 32, 1.35, 256, side='middle'); x += L + 90 + 330 * _r(wid, side, 'gap', round(x))
        done.append(p)
    for ri, r in enumerate(_get(d, 'roads')):                                                                     # soft edges of the open roads, gutter dirt on the town ones
        p = [tuple(q[:2]) for q in r['line']]; others = [([tuple(q[:2]) for q in o['line']], o['w'] / 2) for o in _get(d, 'roads') if o is not r]
        if r['id'] == 'ring' and math.dist(p[0], p[-1]) > 1: p.append(p[0])
        for side in (-1, 1):
            q = _off(_res(p, 64), side * r['w'] / 2); ok = lambda a: M.free(a, 4) and not M.deck(a, 10) and not any(_near(a, l) < w - 6 for l, w in others); part, wd, rep = ('cf_d_gutter', 32, 256) if r['surface'] == 'cobble' else ('cf_d_mudedge', 64, 256)
            if r['surface'] in ('dirt', 'gravel'): continue
            for run in runs(q, ok): add(part, run, wd, 1.95 if ri % 2 else 3.15, rep, side='right' if side > 0 else 'left')
    feet = {16: [], 32: []}
    for b, q in zip(_get(d, 'buildings'), M.solid):                                                               # damp at the foot of the houses, leaves and dirt in every second corner
        c = [sum(x for x, _ in q) / len(q), sum(y for _, y in q) / len(q)]; doors = [o[:2] for o in b.get('doors') or []]
        for i, (a, e) in enumerate(zip(q, q[1:] + q[:1])):
            L = math.dist(a, e)
            if L < 60: continue
            n = ((e[1] - a[1]) / L, -(e[0] - a[0]) / L); m = ((a[0] + e[0]) / 2, (a[1] + e[1]) / 2)
            if (m[0] + n[0] - c[0]) * n[0] + (m[1] + n[1] - c[1]) * n[1] < 0: n = (-n[0], -n[1])
            ln = _res([(a[0] + n[0] * 1.0, a[1] + n[1] * 1.0), (e[0] + n[0] * 1.0, e[1] + n[1] * 1.0)], 32); test = lambda p: M.free((p[0] + n[0] * 9, p[1] + n[1] * 9)) and not any(math.dist(p, o) < 40 for o in doors); out_left = -(e[1] - a[1]) * n[0] + (e[0] - a[0]) * n[1] > 0
            side = 'left' if out_left else 'right'
            for wd, part, z in ((16, 'cf_d_kerbstain', .75), (32, 'cf_d_gutter', 3.75)):                    # not where another wall or the inner corner of this one is nearer than the strip is wide
                if wd == 32 and _r(b['id'], i) >= .45: continue
                for run in runs(ln, lambda p: test(p) and not M.wall((p[0] + n[0] * wd, p[1] + n[1] * wd), wd - 1.0) and not any(math.dist(p, o) < wd for o in feet[wd]), 60): add(part, run, wd, z, 256, side=side); feet[wd] += [(p[0] + n[0] * wd / 2, p[1] + n[1] * wd / 2) for p in run]
    if not (d.get('border') or {}).get('line'): return out
    b = _res([tuple(q[:2]) for q in d['border']['line']], 48); hard = [([tuple(q[:2]) for q in r['line']], r['w'] / 2) for r in _get(d, 'roads')]; plots = [[tuple(q[:2]) for q in g['poly']] for g in _get(d, 'grounds') if g.get('poly')]
    for run in runs(b, lambda a: M.free(a) and (any(_near(a, l) < w for l, w in hard) or any(_in(a, q) for q in plots)), 60): add('cf_d_line', run, 16, 4.35, 256, side='middle')
    return out


if __name__ == '__main__':
    import collections, json, os, sys
    d = json.load(open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'layout_blockout.json'))); a, b = place(d), strips(d); print(len(a), 'single overlays', dict(collections.Counter(q['part'] for q in a))); print(len(b), 'strips', {k: '%d, %d u' % (n, sum(_cum(q['line'])[-1] for q in b if q['part'] == k)) for k, n in collections.Counter(q['part'] for q in b).items()})
