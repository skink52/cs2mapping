"""litter.py: rubbish and marks of mg_coldfront: small scenes (tools/make_litter.py) where people, wind and war leave them, and paint, soot, dirt and prints on ground and walls.

  build(C)    called last by extras.build. Without the litter addon nothing is placed and it is said
Every scene follows a rule that says why it lies there (WHY). Nothing here has a body; none lies on a reserved place, a way of the tanks, in a door, on a mine's, pickup's or flag's place, in another thing or in deep snow.
Heights come from the ground's mesh and the snow that lies on it. Wall marks lie on one even piece of wall that ground wears round windows, doors, signs and pipes. AI-generated (Claude) for skink52."""
import json, math, os, re, sys
from collections import Counter
import numpy as np
import ctx as X
import shapes as S

DIR = os.environ.get('COLDFRONT_LITTER', 'F:/CS2Offload/coldfront_extras_20261229/litter'); MD = 'models/coldfront/litter/cf_lit_%s.vmdl'; MT = 'materials/coldfront/litter/cf_lit_%s.vmat'
WHY = {'news': 'the west wind lays papers against walls that look west', 'ash': 'the stove is emptied by the back door', 'coal': 'spilt at the coal flap', 'drink': 'the last evening at the inn, and wherever men wait', 'shop': 'boxes put out for a dustcart that did not come',
    'roof': 'tiles and bricks below burnt and hit houses', 'glass': 'under boarded and splintered windows', 'bench': 'where people sit and smoke', 'farm': 'straw where it is fed and loaded', 'salt': 'spilt at the salt works', 'saw': 'where wood is cut', 'flight': 'dropped on the way to the meeting place',
    'gun': 'what a position leaves behind', 'base': 'what an army leaves in its own yard', 'market': 'stalls knocked over', 'street': 'papers in the open', 'yard': 'boards and boxes behind the houses'}
MAX_PROPS, MAX_MESH = 440, 116


def ents():
    """what stands in the map so far: (class, name, model, place)"""
    import vmaplib
    out = []
    for e in vmaplib.new_children:
        if e.type != 'CMapEntity': continue
        try: q = X.G.props_of(e); out.append((q.get('classname') or '', q.get('targetname') or '', q.get('model') or '', tuple(e.get('origin'))))
        except Exception: pass
    return out


def meshes(pat):
    """(key, corners, faces, materials of the faces) of every mesh written so far whose key matches"""
    import vmaplib
    for key, e in list(vmaplib.keys_used.items()):
        k = str(key).split('/', 1)[-1]
        if e.type != 'CMapMesh' or not re.match(pat, k): continue
        md = e.get('meshData'); st = lambda part, n: next((q.get('data') for q in md.get(part).get('streams') if q.get('semanticName') == n), None); p = np.array(st('vertexData', 'position'), float) + np.array(e.get('origin') or (0, 0, 0), float); vi, nx = list(md.get('edgeVertexIndices')), list(md.get('edgeNextIndices')); F = []
        for e0 in md.get('faceEdgeIndices'):
            q, g = [vi[e0]], nx[e0]
            while g != e0: q.append(vi[g]); g = nx[g]
            F.append(q)
        M = list(md.get('materials') or []); yield k, p, F, [M[int(v)] for v in np.ravel(st('faceData', 'materialindex'))]


def snow_tris():
    """triangles of the snow that has thickness and of kerbs: what lies on the terrain"""
    return np.array([p[[q[0], q[i], q[i + 1]]] for k, p, F, _ in meshes(SNOW_KEY) for q in F for i in range(1, len(q) - 1)]).reshape(-1, 3, 3)


SNOW_KEY = r'winter/drift|winter/town/cf_w_m_g_kerb|kerb/|break/|rail/railbank|town/[^/]+/rubble'


class Top:
    """height of the ground with the snow on it"""
    def __init__(self, C, T):
        self.C = C; self.T = T[np.abs(np.cross(T[:, 1, :2] - T[:, 0, :2], T[:, 2, :2] - T[:, 0, :2])) > .5] if len(T) else T; self.H = {}
        if len(self.T):
            lo, hi = np.floor(self.T[:, :, :2].min(1) / 64).astype(int), np.floor(self.T[:, :, :2].max(1) / 64).astype(int)
            for i, (a, b) in enumerate(zip(lo, hi)):
                if (b - a).max() > 40: continue
                for u in range(a[0], b[0] + 1):
                    for v in range(a[1], b[1] + 1): self.H.setdefault((u, v), []).append(i)

    def at(self, x, y):
        g = self.C.surf(x, y); k = self.H.get((int(x // 64), int(y // 64)))
        if not k: return g
        t = self.T[k]; a, b, c = t[:, 0], t[:, 1], t[:, 2]; d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1]); u = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / d; v = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / d
        ok = (u >= 0) & (v >= 0) & (u + v <= 1)
        if not ok.any(): return g
        z = (u * a[:, 2] + v * b[:, 2] + (1 - u - v) * c[:, 2])[ok]; z = z[(z > g) & (z < g + 30)]; return float(max(g, z.max())) if len(z) else g


class Lay:
    def __init__(self, C):
        self.C = C; self.J = json.load(open(DIR + '/litter.json'))['models']; self.r = C.rng('litter'); self.top = Top(C, snow_tris()); self.E = ents(); self.done = []; self.n = Counter(); self.refused = Counter(); self.used = Counter(); d = C.d
        P = np.array([e[3][:2] for e in self.E if len(e[3]) == 3] or [(1e9, 1e9)], float); self.PZ = np.array([e[3][2] for e in self.E if len(e[3]) == 3] or [0.0]); self.P = P; self.big = np.array([26.0 if e[0].startswith('prop') else 58.0 if re.match(r'item|weapon|trigger|func|info_t|point_w|prop_d', e[0]) or e[1] else 6.0 for e in self.E if len(e[3]) == 3] or [0.0])
        self.tank = [[tuple(map(float, q[:2])) for q in t['line']] for t in d['tank_routes']]; self.flags = [tuple(f['at']) for f in d['flags']]; self.poly = {b['id']: C.core.poly_of(b) for b in d['buildings']}; self.fine = [tuple(f['at']) for f in d['racks']]
        self.why = {}; self.T3 = np.array([p[[q[0], q[i], q[i + 1]]] for k, p, F, _ in meshes(r'town/|cover/|wall/|front/|farm/|yard/|shop|gate/|canopy/|landmarks/|detail/|railcars/|green/') for q in F for i in range(1, len(q) - 1)]).reshape(-1, 3, 3); self.lo, self.hi = self.T3.min(1), self.T3.max(1)

    def lane(self, x, y): return min(S.near_line((x, y), l) if hasattr(S, 'near_line') else seg(x, y, l) for l in self.tank)

    def fit(self, m, x, y, yaw, wall, scale=1.0, flat=2.4):
        """(z, pitch, roll) of a scene lying on the ground there, or None. Its frame: x along yaw, y to the left"""
        q = self.J[m]; (x0, y0, _), (x1, y1, _) = q['min'], q['max']; x0, x1, y0, y1 = (v * scale for v in (x0, x1, max(y0, 1.0) if wall else y0, y1)); a = math.radians(yaw); c, s = math.cos(a), math.sin(a); A, Z = [], []
        for u in np.linspace(x0 * .85, x1 * .85, 5):
            for v in np.linspace(y0 + (y1 - y0) * .08, y0 + (y1 - y0) * .92, 4): A.append((u, v, 1.0)); Z.append(self.top.at(x + u * c - v * s, y + u * s + v * c))
        A, Z = np.array(A), np.array(Z); w = np.linalg.lstsq(A, Z, rcond=None)[0]; e = Z - A @ w
        if np.abs(e).max() > flat or math.hypot(w[0], w[1]) > .36: return None
        return float(w[2] + min(0, np.percentile(e, 30))) , -math.degrees(math.atan(w[0])), math.degrees(math.atan(w[1]))

    def box(self, m, x, y, yaw, wall, scale=1.0, k=.92):
        q = self.J[m]; (x0, y0, _), (x1, y1, _) = q['min'], q['max']; a = math.radians(yaw); c, s = math.cos(a), math.sin(a); y0 = 3.0 if wall else y0; return S.ccw([(x + (u * c - v * s) * scale, y + (u * s + v * c) * scale) for u, v in ((x0 * k, y0), (x1 * k, y0), (x1 * k, y1 * k), (x0 * k, y1 * k))])

    def clear(self, rule, m, x, y, yaw, wall=False, own=(), lane=96.0, near=110.0, scale=1.0, same=360.0):
        """None when the scene may lie there, else why not"""
        C = self.C; b = self.box(m, x, y, yaw, wall, scale); c = S.centre(b); z = C.surf(*c)
        if sum(self.n.values()) >= MAX_PROPS: return 'enough'
        for m_, x_, y_ in self.done:
            d = math.hypot(x_ - c[0], y_ - c[1])
            if d < near or d < same and m_ == m: return 'near another'
        if any(math.dist(c, f) < 120 for f in self.flags): return 'flag'
        if self.lane(*c) < lane: return 'tank way'
        for k in C._near(C._khash, S.bounds(b)):
            if S.touch(b, C.keep[k][0]) and not (C.keep[k][1] == 'walk' and self.J[m]['max'][2] < 8.5): return 'reserved'      # flat things may lie where men walk
        if any(S.touch(b, h) for h in C.holes) or not S.inside(*c, C.d['boundary']): return 'hole or edge'
        i, j = int((c[1] - C.R.y0) / C.R.cell), int((c[0] - C.R.x0) / C.R.cell)
        if not (0 <= i < C.R.ny and 0 <= j < C.R.nx) or C.R.water[i, j] > z - 4: return 'water'
        t = C.hits(b, z + 1.5, z + max(8.0, self.J[m]['max'][2]), skip=own)
        if t: return 'in ' + str(t[0]).split(' ')[0]
        w = max(q[1] - q[0] for q in ((min(p[k] for p in b), max(p[k] for p in b)) for k in (0, 1))) / 2; d = np.hypot(self.P[:, 0] - c[0], self.P[:, 1] - c[1]); k = (d < w * .75 + self.big) & (np.abs(self.PZ - z) < 64)
        if k.any(): return 'on a thing'
        return None

    def cut(self, b, z0, z1):
        """does a wall, a post or a thing of the map stand in this outline between these heights?"""
        x0, y0, x1, y1 = S.bounds(b); k = (self.lo[:, 0] < x1) & (self.hi[:, 0] > x0) & (self.lo[:, 1] < y1) & (self.hi[:, 1] > y0) & (self.lo[:, 2] < z1) & (self.hi[:, 2] > z0)
        for t in self.T3[k]:
            i, j = max(((0, 1), (1, 2), (0, 2)), key=lambda e: abs(t[e[0], 0] - t[e[1], 0]) + abs(t[e[0], 1] - t[e[1], 1]))
            if any(S.inside(*(t[i, :2] * (1 - f) + t[j, :2] * f), b) for f in np.linspace(0, 1, 13)): return True
        return False

    def put(self, rule, m, x, y, yaw, wall=False, own=(), scale=1.0, flat=2.4, **kw):
        t = self.clear(rule, m, x, y, yaw, wall, own, scale=scale, **kw); f = None if t else self.fit(m, x, y, yaw, wall, scale, flat)
        if not t and not f: t = 'uneven'
        if not t and self.cut(self.box(m, x, y, yaw, wall, scale, .8 if not wall else .85), f[0] + 7, f[0] + 24): t = 'a wall in it'
        if t: self.refused[t] += 1; self.why.setdefault(rule, Counter())[t] += 1; return False
        c = S.centre(self.box(m, x, y, yaw, wall, scale)); self.C.prop(MD % m, (x, y, f[0]), yaw, scale, 'litter/%s_%s' % (rule, m), '0', tilt=(round(f[1], 2), round(f[2], 2))); self.done.append((m, *c)); self.n[rule] += 1; self.used[m] += 1; return True

    def pick(self, names): lo = min(self.used[n] for n in names); q = [n for n in names if self.used[n] <= lo + 1]; return self.r.choice(q)

    def foot(self, rule, names, h, w, s, mark=None, slide=True, **kw):
        """a scene at the foot of a house wall, at s along it"""
        for x in (s, *(s + v * self.r.choice((-1, 1)) for v in (9, 18, 27, 36, 48))) if slide else (s,):
            if self._foot(rule, names, h, w, x, mark, **kw): return True
        return False

    def _foot(self, rule, names, h, w, s, mark, **kw):
        m = self.pick(names); q = self.J[m]; e = max(-q['min'][0], q['max'][0]) * .92
        if s - e < 4 or s + e > w.L - 4 or any(a - e - 6 < s < b + e + 6 for a, b, lo, hi, *_ in w.doors if lo < 60 + w.level): self.refused['door or corner'] += 1; return False
        o = w.flat(s - e * .7, s + e * .7, w.g(s) + 1, w.g(s) + 7, 5.0)
        if o is None: self.refused['no even wall'] += 1; return False
        x, y = w.sd.at(s, o + .3); yaw = math.degrees(math.atan2(-w.sd.u[1], -w.sd.u[0]))
        if not self.put(rule, m, x, y, yaw, True, h.own, **kw): return False
        if mark: self.G.cell(mark, w.sd.at(s, o + 14), yaw)
        return True

    def round(self, rule, names, at, r0, r1, n, tries=14, mark=None, yaw=None, **kw):
        """n scenes round a place"""
        k = 0
        for _ in range(tries * n):
            if k >= n: break
            a, d = self.r.uniform(0, 2 * math.pi), self.r.uniform(r0, r1); m = self.pick(names); p = (at[0] + d * math.cos(a), at[1] + d * math.sin(a)); y = self.r.uniform(0, 360) if yaw is None else yaw + self.r.uniform(-25, 25)
            if self.put(rule, m, *p, y, **kw):
                k += 1
                if mark: self.G.cell(mark, p, y)
        return k

    def side(self, rule, names, c, n=1, gap=16.0, mark=None, **kw):
        """beside a piece of cover: along its sides, a hand's breadth off"""
        a = math.radians(c.get('yaw') or 0); L, W = c['size'][0] / 2, c['size'][1] / 2; k = 0; o = []
        for sx, sy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            for t in (-.7, -.3, 0, .3, .7): o += [(sx, sy, t, 0), (sx, sy, t, 14), (sx, sy, t, 30)]
        self.r.shuffle(o)
        for sx, sy, t, more in o:
            if k >= n: break
            m = self.pick(names); e = max(self.J[m]['max'][1], -self.J[m]['min'][1], 10); u, v = (sx * (L + gap + more + e) + t * L * (sx == 0), sy * (W + gap + more + e) + t * W * (sy == 0)); p = (c['at'][0] + u * math.cos(a) - v * math.sin(a), c['at'][1] + u * math.sin(a) + v * math.cos(a)); y = math.degrees(a) + (90 if sx else 0) + self.r.uniform(-14, 14)
            if self.put(rule, m, *p, y, **kw):
                k += 1
                if mark: self.G.cell(mark, p, y)
        return k


def seg(x, y, l):
    b = 1e9
    for (x0, y0), (x1, y1) in zip(l, l[1:]): dx, dy = x1 - x0, y1 - y0; t = max(0, min(1, ((x - x0) * dx + (y - y0) * dy) / max(1e-9, dx * dx + dy * dy))); b = min(b, math.hypot(x - x0 - t * dx, y - y0 - t * dy))
    return b


# ---------------------------------------------------------------- marks on the ground
class Ground:
    """cells of the ground sheet cut out of the terrain's own faces; written in one go, none where snow has thickness"""
    def __init__(self, C):
        import ground_dress as GD, make_litter as ML
        self.C = C; self.K = GD.Marks(C); self.T = ML.GROUND; self.uv = ML.cell_uv; self.key = MT % 'ground'; self.n = Counter(); self.q = []; self.lost = Counter()

    def cell(self, name, at, yaw=0.0, k=1.0, force=False): self.q.append((name, (float(at[0]), float(at[1])), yaw, k, force))

    def run(self, name, line, over=.0, k=1.0, keep=None, flip=False):
        """a print or a path along a line, cell after cell"""
        L = S.cum(line)[-1]; w = self.T[name][4] * k; s = w / 2; step = w * (1 - over)
        while s < L - w / 2 + 1:
            p, a, b = S.at_s(line, s), S.at_s(line, max(0, s - w / 2)), S.at_s(line, min(L, s + w / 2)); y = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
            if keep is None or keep(*p): self.bend(name, a, p, b, k)
            s += step

    def bend(self, name, a, m, b, k):
        """one cell bent over two stretches, so a curved print stays whole"""
        self.q.append((name, (a, m, b), None, k, False))

    def write(self, off, clear):
        for name, at, yaw, k, force in self.q:
            x, y, w, h, uw, uh = self.T[name]; u0, v0, u1, v1 = self.uv(self.T, name); c = at if yaw is not None else at[1]
            e = max(uw, uh) * k * .4 if yaw is not None else uh * k * .5
            if off and not force and (off(list(c), 30) or any(off([c[0] + e * math.cos(a), c[1] + e * math.sin(a)], 14) for a in np.arange(0, 6.28, .785))) or clear(c, max(uw, uh) * k / 2 if yaw is not None else uh * k / 2): self.lost[name] += 1; continue
            if yaw is not None: self.K.quad(self.key, S.rect(c, (uw * k, uh * k), yaw), [(u0, v1), (u1, v1), (u1, v0), (u0, v0)])
            else:
                A, B = S.offsets(list(at), uh * k / 2); um = (u0 + u1) / 2
                self.K.quad(self.key, [B[0], B[1], A[1], A[0]], [(u0, v1), (um, v1), (um, v0), (u0, v0)]); self.K.quad(self.key, [B[1], B[2], A[2], A[1]], [(um, v1), (u1, v1), (u1, v0), (um, v0)])
            self.n[name] += 1
        import ground_mesh as M
        G = {}
        for (kind, i, j), (v, f, uv) in self.K.out.items():            # tiles of 2,048 u
            g = G.setdefault((i // 2, j // 2), ([], [], [])); k0 = len(g[0]); g[0].extend((x, y, z + .06) for x, y, z in v); g[1].extend([[a + k0 for a in q] for q in f]); g[2].extend(uv)
        for (i, j), (v, f, uv) in sorted(G.items()):
            if f: M.write(self.C, v, f, [self.key] * len(f), uv, None, 'litter/ground_%d,%d' % (i, j), layer='deco')
        return len(G), sum(len(q) - 2 for g in G.values() for q in g[1])


# ---------------------------------------------------------------- marks on walls
LIGHT = {'shelter_r', 'shelter_l', 'food', 'shop', 'stay', 'love', 'child', 'checked', 'salt_a', 'salt_b'}; WHOLE = LIGHT - {'salt_a', 'salt_b'} | {'noshot', 'club', 'bill_a', 'bill_b', 'bill_c', 'bill_d', 'bill_e', 'smoke', 'gate', 'ruin', 'mines', 'staff', 'ammo', 'hydrant', 'snowfall'}      # white shows only on brick; words are never cut by the plinth

DARK = {'smoke', 'ruin', 'noshot', 'mines', 'staff', 'gate', 'club'}      # dark and red paint shows only on plaster and pale stone
PAPER = r'shops?/|coldfront/shops|notice|poster|papers|cf_ad|sign|stencil|bills|adverts'          # what already hangs or is painted on walls


class Walls:
    def __init__(self, C, lay):
        import make_litter as ML
        self.C = C; self.lay = lay; self.T = ML.WALL; self.uv = ML.cell_uv; self.key = MT % 'wall'; self.out = {}; self.n = Counter(); self.have = []; self.lost = Counter(); self.front = {}; self.old = np.array([p[[q[0], q[i], q[i + 1]]] for k, p, F, M in meshes(r'(?!litter/|ground|terrain|vista|kerb|winter)') for q, m in zip(F, M) if re.search(PAPER, k + ' ' + m) for i in range(1, len(q) - 1)]).reshape(-1, 3, 3); self.olo, self.ohi = self.old.min(1), self.old.max(1); self.cellar = [S.centre(q) for q, t in C.keep if str(t).startswith('stair cellar')]
        self.T3 = lay.T3; self.lo, self.hi = lay.lo[:, :2], lay.hi[:, :2]

    def covered(self, key, o, u, n, L, s0, s1, z0, z1, off=7.0):
        """stairs, posts, galleries or cover within two steps in front of a wall: words are not written behind them. z in the world"""
        if key not in self.front:
            c = np.array([(o[0] + u[0] * a + n[0] * b, o[1] + u[1] * a + n[1] * b) for a in (0, L) for b in (0, 64)]); T = self.T3[((self.lo < c.max(0) + 1) & (self.hi > c.min(0) - 1)).all(1)]; d = (T[:, :, 0] - o[0]) * n[0] + (T[:, :, 1] - o[1]) * n[1]; e = (T[:, :, 0] - o[0]) * u[0] + (T[:, :, 1] - o[1]) * u[1]; k = (d.max(1) > off) & (d.min(1) < 64) & (e.max(1) > 0) & (e.min(1) < L); z = T[k][:, :, 2]; self.front[key] = np.stack([e[k].min(1), e[k].max(1), z.min(1), z.max(1)], 1)
        q = self.front[key]; return bool(((q[:, 0] < s1) & (q[:, 1] > s0) & (q[:, 2] < z1) & (q[:, 3] > z0 + 1)).any())

    def quad(self, p, name, crop=(0, 0, 1, 1), flip=False):
        """p = lower left, lower right, upper right, upper left as seen from the street; crop = the shares of the cell that are used (left, top, right, bottom)"""
        u0, v0, u1, v1 = self.uv(self.T, name); u0, u1, v0, v1 = u0 + (u1 - u0) * crop[0], u0 + (u1 - u0) * crop[2], v0 + (v1 - v0) * crop[1], v0 + (v1 - v0) * crop[3]; (u0, u1) = (u1, u0) if flip else (u0, u1)
        g = self.out.setdefault((int(p[0][0] // 2048), int(p[0][1] // 2048)), ([], [], [])); k = len(g[0]); g[0].extend(p); g[1].append([k, k + 1, k + 2, k + 3]); g[2].append([(u0, v1), (u1, v1), (u1, v0), (u0, v0)]); self.n[name] += 1

    def papered(self, p):
        """does a notice, a sign or painted text of another part already hang where these four corners lie?"""
        p = np.array(p, float); a, b = p.min(0) - (2.5, 2.5, .5), p.max(0) + (2.5, 2.5, .5); return bool(((self.olo < b) & (self.ohi > a)).all(1).any())

    def arrow(self, name, m, u):
        """the shelter arrows point to the nearest way down into a cellar"""
        if not name.startswith('shelter_') or not self.cellar: return name
        c = min(self.cellar, key=lambda q: math.dist(q, m)); return 'shelter_r' if (c[0] - m[0]) * u[0] + (c[1] - m[1]) * u[1] > 0 else 'shelter_l'

    def on(self, h, w, name, s, z, k=1.0, tol=1.2, but=(), lift=.35, flip=False, crop=(0, 0, 1, 1), keep=None, base=False):
        """a mark on a house wall, middle s, lower edge z over the house's base. keep = the field that has to be even and free when it is smaller than the picture (soft edges)"""
        if name in ('shelter_r', 'shelter_l'): a, b = w.sd.at(s, 0), w.sd.at(s + 10, 0); name = self.arrow(name, a, (b[0] - a[0], b[1] - a[1]))
        uw, uh = self.T[name][4] * k * (crop[2] - crop[0]), self.T[name][5] * k * (crop[3] - crop[1])
        if keep is None and z < w.plinth <= z + 3: z = w.plinth + .6                          # not with its lowest edge on the plinth
        s0, s1, z0, z1 = s - uw / 2, s + uw / 2, z, z + uh
        if keep and (z1 > w.eave - 3 or any(s0 < b + 3 and s1 > a - 3 and z0 < hi and z1 > lo - 7 for a, b, lo, hi, *_ in w.windows + w.doors + w.shops)): self.lost['an opening'] += 1; return False
        if s0 < 2 or s1 > w.L - 2 or w.party: self.lost['corner'] += 1; return False
        if any(q[0] == id(w) and s0 < q[2] and s1 > q[1] and z0 < q[4] and z1 > q[3] for q in self.have): self.lost['on another'] += 1; return False
        g = min(w.g(s0, 3), w.g(s1, 3), w.g(s, 3))
        if not base and z0 < g + 2: self.lost['ground'] += 1; return False
        if name in LIGHT and name not in ('salt_a', 'salt_b'):
            q = w.M[max(0, int(s0 // 2)):int(s1 // 2) + 1, max(0, int((z0 + 40) // 2)):int((z1 + 40) // 2) + 1]
            if not q.size or (q == 3).mean() < .8: self.lost['too pale'] += 1; return False
        if name in WHOLE and (z0 < w.plinth + 1 or self.C.hits(w.strip(s0, s1, 5.5, 30), h.z + z0 + 2, h.z + z1 - 2, skip=h.own) or self.C.hits(w.strip(s0, s1, 7.5, 30), h.z + z0 + 2, h.z + z1 - 2)): self.lost['hidden'] += 1; return False
        c = w.sd.at(s, 6)
        if name in WHOLE and np.any((np.hypot(self.lay.P[:, 0] - c[0], self.lay.P[:, 1] - c[1]) < uw * .5 + 8) & (self.lay.PZ > h.z + z0 - 14) & (self.lay.PZ < h.z + z1 + 14)): self.lost['a thing'] += 1; return False
        if name in WHOLE:
            q = w.M[max(0, int(s0 // 2)):int(s1 // 2) + 1, max(0, int((z0 + 40) // 2)):int((z1 + 40) // 2) + 1]; a, b = w.sd.at(0, 0), w.sd.at(w.L, 0)
            if (q == 6).any() or name in DARK and (q == 3).mean() > .2 or self.covered(id(w), a, ((b[0] - a[0]) / w.L, (b[1] - a[1]) / w.L), w.sd.n, w.L, s0, s1, h.z + z0, h.z + z1): self.lost['hidden'] += 1; return False
        if name.startswith('water') and (w.M[max(0, int(s0 // 2)):int(s1 // 2) + 1, max(0, int((z0 + 40) // 2)):int((z1 + 40) // 2) + 1] == 6).mean() > .12: self.lost['trim'] += 1; return False
        if self.papered([(*w.sd.at(s0, 1), h.z + z0), (*w.sd.at(s1, 1), h.z + z0), (*w.sd.at(s1, 1), h.z + z1), (*w.sd.at(s0, 1), h.z + z1)]): self.lost['on a notice'] += 1; return False
        pl = w.plinth; cut = [z0, pl, z1] if keep is None and z0 + 3 < pl < z1 - 3 else [z0, z1]; O = []      # over the plinth and on it: two depths
        for a, b in zip(cut, cut[1:]):
            f = keep or (s0, s1, a + (1.5 if a == pl else 0), b - (3.5 if b == pl and len(cut) > 2 else 0)); d = w.flat(*f, tol)
            if d is None: self.lost['uneven'] += 1; return False
            if not w.free(*f, but=but): self.lost['taken'] += 1; return False
            t = self.C.hits(w.strip(s0, s1, d + 1.5, d + 3.5), h.z + a + 1, h.z + b - 1, skip=h.own)
            if t: self.lost['behind ' + str(t[0]).split(' ')[0]] += 1; return False
            q = w.depth(*f); x = float(np.percentile(q, 97))
            if x - np.median(q) > 1.2 or (w.depth(s0, s1, max(a, w.level + 1), b) < x - 3.0).mean() > .04: self.lost['would stand off'] += 1; return False
            O.append((a, b, x + lift))
        if len(O) == 2: O = [(z0, pl - 2.2, O[0][2]), (pl - 2.2, z1, O[1][2])]                 # the drawn top of the plinth lies up to two units under the measured one
        elif keep is None and z0 + 3 < pl and pl - 2.2 < z1 and O[0][2] > 1.5: O = [(z0, pl - 2.2, O[0][2])]                 # ends with the plinth
        for a, b, x in O: k0, k1 = (z1 - b) / (z1 - z0), (z1 - a) / (z1 - z0); self.quad([w.sd.P(s0, x, a), w.sd.P(s1, x, a), w.sd.P(s1, x, b), w.sd.P(s0, x, b)], name, (crop[0], crop[1] + (crop[3] - crop[1]) * k0, crop[2], crop[1] + (crop[3] - crop[1]) * k1), flip)
        self.n[name] -= len(O) - 1; self.have.append((id(w), s0, s1, z0, z1)); return True

    def seek(self, h, w, name, z, k=1.0, near=None, reach=1e9, n=60, **kw):
        """the same, anywhere along the wall (nearest to `near`, else by chance); z = one height or several over the street"""
        e = self.T[name][4] * k / 2 + 3; S_ = [q for q in np.arange(e, w.L - e, 7.0) if near is None or abs(q - near) < reach]; self.lay.r.shuffle(S_) if near is None else S_.sort(key=lambda q: abs(q - near))
        return any(self.on(h, w, name, s, w.level + y, k, **kw) for s in S_[:n] for y in (z if isinstance(z, (list, tuple)) else (z,)))

    def face(self, F, name, s, z, k=1.0, lift=.4, flip=False):
        """a mark on a plain wall face of the map: F = (origin, along, out, length, foot at both ends, height)"""
        o, u, n, L, H, top = F; name = self.arrow(name, (o[0] + u[0] * s, o[1] + u[1] * s), u); uw, uh = self.T[name][4] * k, self.T[name][5] * k
        if s - uw / 2 < 2 or s + uw / 2 > L - 2 or z + uh > H - 1 or any(q[0] == id(F) and s - uw / 2 < q[2] and s + uw / 2 > q[1] and z < q[4] and z + uh > q[3] for q in self.have): return False
        P = lambda a, b: (o[0] + u[0] * a + n[0] * lift, o[1] + u[1] * a + n[1] * lift, o[2] + b); m = P(s, z)
        g = [self.lay.top.at(o[0] + u[0] * a + n[0] * 3, o[1] + u[1] * a + n[1] * 3) for a in (s - uw / 2, s, s + uw / 2)]
        if m[2] < max(g) - 1.5 or m[2] > max(g) + 130: self.lost['foot'] += 1; return False
        q = [(o[0] + u[0] * a + n[0] * d, o[1] + u[1] * a + n[1] * d) for a, d in ((s - uw / 2, 2.5), (s + uw / 2, 2.5), (s + uw / 2, 26 if name in WHOLE else 6), (s - uw / 2, 26 if name in WHOLE else 6))]; t = self.C.hits(S.ccw(q), m[2] + 1, m[2] + uh - 1)
        if t or not S.inside(m[0] + n[0] * 20, m[1] + n[1] * 20, self.C.d['boundary']): self.lost['behind'] += 1; return False
        if np.any((np.hypot(self.lay.P[:, 0] - m[0] - n[0] * 14, self.lay.P[:, 1] - m[1] - n[1] * 14) < uw * .4) & (np.abs(self.lay.PZ - m[2] - uh / 2) < 40)): self.lost['a thing'] += 1; return False
        if self.papered([P(s - uw / 2, z), P(s + uw / 2, z), P(s + uw / 2, z + uh), P(s - uw / 2, z + uh)]): self.lost['on a notice'] += 1; return False
        if self.covered(id(F), o, u, n, L, s - uw / 2, s + uw / 2, m[2], m[2] + uh, 1.0): self.lost['hidden'] += 1; return False
        a, b = s - uw / 2, s + uw / 2; self.quad([P(a, z), P(b, z), P(b, z + uh), P(a, z + uh)], name, flip=flip); self.have.append((id(F), a, b, z, z + uh)); return True

    def write(self):
        import ground_mesh as M
        for (i, j), (v, f, uv) in sorted(self.out.items()): M.write(self.C, v, f, [self.key] * len(f), uv, None, 'litter/wall_%d,%d' % (i, j), layer='deco')
        return len(self.out)


# ---------------------------------------------------------------- the rules
def houses(C):
    """the closed and open houses town_front.py dressed"""
    F = getattr(C, 'front', None); return list(getattr(F, 'H', []) or [])


def outward(w): return w.sd.n


def scenes(C, A):
    d = C.d; r = A.r; H = houses(C); bid = {b['id']: b for b in d['buildings']}; cover = d['cover']; note = lambda c: '%s %s' % (c.get('kind') or '', c.get('note') or ''); N = lambda pat: [c for c in cover if re.search(pat, note(c))]
    order = list(H); r.shuffle(order); ruin = {i for q in d['war']['quarters'] for i in q['ruins']}; hot = [(p[0], p[1]) for p in d['war']['axis']]
    # houses, wall by wall
    for h in order:
        for w in h.W:
            if w.party or w.L < 90: continue
            t = [(q['s'], q['rule'], q.get('piece')) for q in h.done if q['wall'] == w.w]
            for s, k, _ in t:
                if k == 'coal' and A.n['coal'] < 12: A.foot('coal', ['coal_a'], h, w, s + r.uniform(-6, 6), mark='coal', near=60, same=60)
                if k in ('bench',) and A.n['bench'] < 14: p = w.sd.at(s + r.uniform(-14, 14), 46); A.put('bench', A.pick(['bench_a', 'bench_a', 'bottles_b']), *p, math.degrees(math.atan2(w.sd.u[1], w.sd.u[0])), own=h.own, near=60, same=60) and A.G.cell('trod_a', p, r.uniform(0, 360))
                if k in ('splinter', 'boarded') and A.n['glass'] < 26: A.foot('glass', ['glass_a', 'glass_a', 'bricks_b'] if k == 'splinter' else ['glass_a'], h, w, s, near=90, same=200)
            low = [q for q in w.doors if q[2] < 30]
            if low and not w.front and h.homey and A.n['ash'] < 16: a, b = low[0][:2]; any(A.foot('ash', ['ash_a'], h, w, s, mark='ash', same=300) for s in (b + 46, a - 46)) or any(A.put('ash', 'ash_b', *w.sd.at(s, o), math.degrees(math.atan2(w.sd.u[1], w.sd.u[0])), near=60, same=300) for s in (b + 60, a - 60, b + 110, a - 110) for o in (52, 80))
            if (w.shops or h.kind not in ('home', 'shed')) and w.front and A.n['shop'] < 16:
                for s in r.sample([a - 48 for a, *_ in low] + [b + 48 for _, b, *_ in low] + [40, w.L - 40], 2): A.foot('shop', ['cartons_a', 'bottles_a', 'news_wall_b'], h, w, s, near=150)
            n = outward(w)
            if n[0] < -.45 and A.n['news'] < 44:                                            # looks west: into the wind
                for s in r.sample([w.L * q for q in (.12, .3, .5, .7, .88)], 3):
                    if A.foot('news', ['news_wall_a', 'news_wall_c', 'news_wall_b', 'news_wall_a'], h, w, s, near=170, same=340): break
        if h.id in ('N1', 'fork_w', 'M1'):
            for w in h.W: [A.foot('drink', ['bottles_a'], h, w, w.L * q, near=100, same=200) for q in (.25, .7)]
    for h in order:                                                                          # boards and boxes behind the houses
        for w in h.W:
            if A.n['yard'] >= 40 or w.front or w.party or w.L < 110: continue
            A.foot('yard', ['cartons_a', 'bottles_a', 'straw_b'] if h.kind == 'shed' else ['cartons_a', 'bottles_a'], h, w, w.L * r.uniform(.2, .8), near=170, same=420)
            p = w.sd.at(w.L * r.uniform(.15, .85), r.uniform(40, 80)); A.put('yard', A.pick(['crate_a', 'crate_b', 'crate_c', 'tyre_a'] + ['ash_b'] * h.homey), *p, r.uniform(0, 360), near=170, same=420)
    # burnt and hit houses
    for i in sorted(ruin | {'E2', 'S2b', 'B1', 'O3'}):
        if i not in bid: continue
        p = S.ccw(C.core.poly_of(bid[i])); n = 0; big = 4 if i in ruin else 2
        for k in range(len(p)):
            sd = Side(p[k - 1], p[k])
            for s in ([sd.L * .22, sd.L * .5, sd.L * .78] if sd.L > 180 else [sd.L * .5]):
                if n >= big: break
                out = r.uniform(30, 62); m = A.pick(['bricks_a', 'bricks_c', 'tiles_b', 'tiles_c'] if i in ruin else ['tiles_b', 'glass_b']); q = sd.at(s + r.uniform(-20, 20), out)
                if A.put('roof', m, *q, r.uniform(0, 360), near=130, same=300, flat=3.2): n += 1; A.G.cell('brick', q, r.uniform(0, 360))
    for h in order:                                                                          # tiles that slid off a hit roof lie at the foot of its wall
        if h.id not in ('E2', 'S2b', 'B1', 'O3', 'E1', 'O1', 'O2', 'W2'): continue
        for w in h.W:
            if not w.party and w.L > 90 and r.random() < .8: A.foot('roof', ['tiles_a', 'bricks_b', 'tiles_a'], h, w, w.L * r.uniform(.15, .85), mark='brick', near=80, same=200)
    # benches, shelters, telephone boxes, notice boards: people wait there
    for c in N('shelter|telephone|notice board|slogan board|bench'): A.side('bench', ['bench_a', 'rations_b', 'bench_a'], c, 1, 4, 'trod_b', near=60, same=60) if A.n['bench'] < 26 else None
    # farm
    for c in N('straw|hay|dung|trough|beet clamp|tractor'): A.side('farm', ['straw_a'], c, 2 if 'straw' in note(c) or 'hay' in note(c) else 1, 2, 'chaff', near=70, same=70)
    for i in ('A_barn', 'A_stable', 'A_house'):
        if i in bid:
            for q in bid[i].get('doors') or []: A.round('farm', ['straw_a'], q[:2], 40, 90, 1, mark='chaff', near=60, same=60)
    # salt
    for c in N('salt sacks|cement sacks|ballast bags|grit box'): A.side('salt', ['salt_b', 'salt_a'] if 'grit' not in note(c) else ['salt_b'], c, 1, 2, 'salt', near=70, same=70)
    for q in d['railcars']:
        if 'salt' in (q.get('note') or '') or q['id'].startswith(('tub', 'D_sid')): A.side('salt', ['salt_a', 'salt_b'], q, 1, 4, 'salt', near=70, same=70)
    # wood
    for c in N('firewood|log stack|timber|post stack|woodpile'): A.side('saw', ['saw_a'], c, 1, 3, 'chaff' if 0 else None, near=70, same=70) if A.n['saw'] < 12 else None
    for c in N('coal|cinders'): A.side('coal', ['coal_b'], c, 1, 2, 'coal', near=70, same=70)
    if 'D_coal' in bid: A.side('coal', ['coal_b'], dict(at=bid['D_coal']['at'], size=bid['D_coal']['size'], yaw=bid['D_coal'].get('yaw')), 2, 2, 'coal', near=70, same=70) if 'at' in bid['D_coal'] else None
    # flight: along the roads to the market and the crossing, on their edges
    for c in N('suitcases|queued|emigrants|removal van|handcart|broken cart|field lorry|service bus'): A.side('flight', ['suitcase_a', 'suitcase_b', 'clothes_a', 'sheets_a'], c, 2 if re.search('coach|bus|van', note(c)) else 1, 8, near=90, same=420)
    for rd in d['roads']:
        if rd['id'] not in ('ring', 'mill_lane', 'chapel_lane', 'border_road', 'west_road', 'east_road', 'bridge_street', 'yard_street'): continue
        l = [tuple(map(float, q[:2])) for q in rd['line']]; L = S.cum(l)[-1]; s = r.uniform(120, 300); hw = rd.get('w', 200) / 2 if isinstance(rd.get('w', 200), (int, float)) else 100
        while s < min(L, 2600):
            p = S.at_s(l, s); q = S.at_s(l, min(L, s + 10)); e = math.dist(p, q) or 1; u = ((q[0] - p[0]) / e, (q[1] - p[1]) / e); ok = False
            for sg in r.sample((-1, 1), 2):
                for o in (hw + 16, hw + 40, hw - 14):
                    if ok: continue
                    near_market = math.hypot(*p) < 1900; m = A.pick(['suitcase_a', 'clothes_a', 'suitcase_b', 'sheets_a', 'sheets_b'] if near_market and rd['id'] != 'bridge_street' else ['sheets_a', 'sheets_b', 'crate_b', 'tyre_a']); ok = A.put('flight' if m.startswith(('suit', 'cloth')) else 'street', m, p[0] - u[1] * o * sg, p[1] + u[0] * o * sg, math.degrees(math.atan2(u[1], u[0])) + r.uniform(-40, 40), near=200, same=640)
            s += r.uniform(300, 470)
    # market
    for c in N('stall|flower cart|memorial|^cart |milk float'): A.side('market', ['crate_c', 'sheets_b', 'cartons_b', 'crate_c', 'clothes_a'], c, 2, 5, near=90, same=300)
    for _ in range(3): A.round('market', ['sheets_b', 'crate_c', 'sheets_a', 'bottles_b'], (0, 0), 300, 700, 2, near=200, same=500)
    # positions
    for c in N('sandbag|splinter wall|sleeper wall|hedgehog pile|crates and tarpaulin|observation bunker'): A.side('gun', ['packing_a', 'cases_a', 'rations_a', 'bags_a', 'packing_c', 'rations_b', 'cable_a', 'cases_a'], c, 2 if 'sandbag' in note(c) or 'splinter' in note(c) else 1, 6, near=64, same=420)
    for q in d['aa']: A.round('gun', ['packing_b', 'cases_b', 'packing_b', 'rations_a', 'cans_a', 'cable_a'], q['at'], 150, 330, 6, near=90, same=200)
    for q in d['racks']: A.round('gun', ['packing_a', 'packing_c', 'cable_a', 'rations_b'], q['at'], 70, 170, 1, near=90, same=300)
    for q in d['flags']: A.round('gun', ['packing_a', 'cases_a', 'rations_a', 'bags_a', 'rations_b', 'cable_a', 'packing_c'], q['at'], 150, q['r'] + 40, 5, near=110, same=300)
    for c in N('burnt-out tank|burnt army lorry|army lorry'): A.side('gun', ['cases_b', 'tyre_a', 'packing_b'] if 'tank' in note(c) else ['tyre_a', 'cans_a', 'rations_b'], c, 2, 14, 'burst', near=80, same=200)
    # bases
    for q in d['tank_parks'] + d['repair']: A.round('base', ['cans_a', 'packing_b', 'cases_b', 'tyre_a', 'rations_a', 'cans_a'], q['at'], 170, 340, 4, mark='oil_a', near=100, same=300, lane=80)
    for c in N('fuel drums|oil drums|field lorry|^crates |track parts|tank tracks|wheel sets|pallets|pipe stack|wire coils|signal wire|track'): A.side('base', ['cans_a', 'tyre_a', 'crate_b', 'cable_a'] if 'wire' not in note(c) else ['cable_a'], c, 1, 6,  'oil_b' if re.search('oil|fuel|lorry', note(c)) else None, near=64, same=300)


class Side:
    """an edge of a counter-clockwise outline, outside on its right"""
    def __init__(self, a, b): self.a, self.b = a, b; self.L = max(1e-6, math.dist(a, b)); self.u = ((b[0] - a[0]) / self.L, (b[1] - a[1]) / self.L); self.n = (self.u[1], -self.u[0])
    def at(self, s, d): return self.a[0] + self.u[0] * s + self.n[0] * d, self.a[1] + self.u[1] * s + self.n[1] * d


def ground_marks(C, A, G):
    d = C.d; r = A.r; H = houses(C); road = lambda x, y: C.gl.at(C.gl.road, x, y) if hasattr(C.gl, 'road') else 0
    for h in H:
        for w in h.W:
            if w.party: continue
            yaw = math.degrees(math.atan2(w.sd.u[1], w.sd.u[0]))
            for a, b, lo, hi, *_ in w.doors:
                if lo - w.level > 40: continue
                m = (a + b) / 2; p = w.sd.at(m, 40); G.cell('trod_a' if not w.front else 'trod_b', p, yaw + r.choice((0, 180)) + r.uniform(-8, 8), .85)
                if w.front and r.random() < .45: q = w.sd.at(m, 14); e = w.sd.at(m, 150 + r.uniform(0, 60)); G.run('swept', [q, e], over=.28, keep=lambda x, y: road(x, y) < .4)
                elif r.random() < .5: G.cell('grit', w.sd.at(m, 34), r.uniform(0, 360))
                elif not w.front: e = w.sd.at(m + r.uniform(-90, 90), 260); G.run(r.choice(('paws', 'paws', 'pram')), [w.sd.at(m + 12, 24), w.sd.at(m + 20, 120), e], keep=lambda x, y: road(x, y) < .4 and C.hit(x, y, C.surf(x, y) + 4, C.surf(x, y) + 30, 14) is None)
            if not w.front and w.L > 150 and r.random() < .16: G.cell('yellow', w.sd.at(r.choice((14, w.L - 14)), 14), r.uniform(0, 360))
            if r.random() < .10: G.cell('birds', w.sd.at(w.L * r.random(), 60), r.uniform(0, 360), 1.15)
            for q in h.done:                                                               # rain pipes run out on the pavement: ice
                if q['wall'] == w.w and q['rule'] in ('shoe', 'pipe') and r.random() < .30: G.cell(r.choice(('ice_b', 'ice_leaf')), w.sd.at(q['s'], 34), yaw + 90 + r.uniform(-30, 30), r.uniform(.5, .75))
    for q in d['trees']: a = r.uniform(0, 6.28); G.cell('ice_leaf', (q['at'][0] + 120 * math.cos(a), q['at'][1] + 120 * math.sin(a)), r.uniform(0, 360), r.uniform(.9, 1.3))
    for q in d['war']['axis']:
        for _ in range(5): a, e = r.uniform(0, 6.28), r.uniform(60, 420); G.cell('burst', (q[0] + e * math.cos(a), q[1] + e * math.sin(a)), r.uniform(0, 360), r.uniform(.6, 1.15))
    for f in d['flags']:
        for _ in range(4): a, e = r.uniform(0, 6.28), r.uniform(170, f['r'] + 120); G.cell('burst', (f['at'][0] + e * math.cos(a), f['at'][1] + e * math.sin(a)), r.uniform(0, 360), r.uniform(.5, 1.0))
    for k, q in enumerate(d['tank_parks']):                                                 # bays of the tank parks: hatched line before and behind, number, distance
        y = q['yaw']; a = math.radians(y); f = lambda u, v: (q['at'][0] + u * math.cos(a) - v * math.sin(a), q['at'][1] + u * math.sin(a) + v * math.cos(a))
        for v in (-150, 150): [G.cell('hazard', f(u, v), y, force=True) for u in (-144, 0, 144)]
        G.cell('no%d' % (k + 1), f(-190, 110), y - 90, 1.3, force=True); G.cell('arrow', f(245, 0), y - 90, 1.2, force=True); G.cell('keep', f(0, -176), y, force=True); [G.cell('oil_a', f(r.uniform(-90, 90), r.uniform(-60, 60)), r.uniform(0, 360), r.uniform(.8, 1.3), force=True) for _ in range(3)]
    for q in d['repair']: [G.cell(r.choice(('oil_a', 'oil_b')), (q['at'][0] + r.uniform(-110, 110), q['at'][1] + r.uniform(-110, 110)), r.uniform(0, 360), r.uniform(.8, 1.3), force=True) for _ in range(3)]


def wall_marks(C, A, W):
    d = C.d; r = A.r; H = houses(C); ruin = {i for q in d['war']['quarters'] for i in q['ruins']} | {'S2b', 'E2'}; num = Counter(); bills = ['bill_a', 'bill_b', 'bill_c', 'bill_d', 'bill_e']; k = 0; axis = [tuple(q) for q in d['war']['axis']]; flags = [tuple(f['at']) for f in d['flags']]
    lane = [n for n in range(1, 25)]; r.shuffle(lane)
    say = [('stay', 'west', 3), ('noshot', 'any', 3), ('club', 'any', 3), ('love', 'any', 3), ('child', 'any', 4)]; left = {n: c for n, _, c in say}; sten = {'shelter_r': 3, 'shelter_l': 3, 'smoke': 3, 'gate': 5, 'ruin': 6, 'mines': 6, 'staff': 3, 'ammo': 3, 'food': 4, 'shop': 2, 'checked': 12, 'hydrant': 7, 'snowfall': 4}
    for h in H:
        burnt = h.id in ('E2', 'S2b', 'B1', 'O3'); near_war = min(math.dist(h.at, q) for q in axis) < 700 or min(math.dist(h.at, q) for q in flags) < 650
        for w in sorted(h.W, key=lambda w: (w is not h.main, not w.front)):
            if w.party: continue
            east = w.sd.at(w.L / 2, 0)[0] > 0
            if w is h.main and not burnt and not any(q['rule'] == 'number' for q in h.done):                                                 # the number by the door, right of it
                low = [q for q in w.doors if q[2] < 40 + w.level]
                if low:
                    a, b = low[0][:2]; n = lane[k % 24]; k += 1
                    any(W.on(h, w, 'nr%d' % n, s, low[0][3] - 14 + z, but=('door',), tol=1.5) for z in (0, -14, 14) for s in (b + 17, a - 17, b + 24, a - 24))
            if burnt or near_war:                           # soot above windows a fire came out of
                for a, b, lo, hi, _, pane, *_ in w.windows:
                    if pane in ('winbroken', 'winboard') and r.random() < (.95 if burnt else .3): n = r.choice(('soot_a', 'soot_b')); kx = (b - a + 26) / W.T[n][4]; f = (a + 2, b - 2, hi + 10, hi + 26); top = min([w.eave - 4] + [q[2] - 8 for q in w.windows + w.doors + w.shops if q[2] > hi and q[0] < b + 16 and q[1] > a - 16]); kx = min(1.0, kx, (top - hi - 2) / W.T[n][5]); kx > .4 and W.on(h, w, n, (a + b) / 2, hi + 1.5, kx, tol=9.0, keep=f, but=('window',), lift=.5, flip=r.random() < .5)
            if near_war and r.random() < .7:
                for _ in range(2 if w.L < 200 else 4):
                    n = r.choice(('hits_a', 'hits_b', 'hits_c', 'splin')); q = r.uniform(.6, 1.0); W.seek(h, w, n, [r.uniform(14, 60), r.uniform(60, 160)], q, n=12, flip=r.random() < .5, tol=2.8)
            for q in h.done:
                if q['wall'] != w.w: continue
                if q['rule'] in ('sign', 'lamp', 'bracket', 'box', 'anchor', 'aerial', 'plate') and r.random() < .7: z = q['z'] - 6; n = r.choice(('rust_a', 'rust_b')); W.on(h, w, n, q['s'], z - W.T[n][5] * .8, .8, but=(q['rule'],))
            if w.gutter and r.random() < .55: n = r.choice(('water_a', 'water_b')); q = r.uniform(.7, 1.0); W.seek(h, w, n, w.gutter[3] - 5 - W.T[n][5] * q - w.level, q, tol=2.8, n=30)
            if w.front or w is h.main:
                if r.random() < .55:                                                        # bills: two or three side by side at a man's height, where many pass
                    r.shuffle(bills); b0 = bills[:r.choice((1, 2, 3))]; z = r.uniform(46, 56)
                    if W.seek(h, w, b0[0], z): s = (W.have[-1][1] + W.have[-1][2]) / 2; [W.on(h, w, n, s + (i + 1) * 27, w.level + z + r.uniform(-3, 3)) or W.on(h, w, n, s - (i + 1) * 27, w.level + z + r.uniform(-3, 3)) for i, n in enumerate(b0[1:])]
            else:
                for n, side, _ in say:
                    if left[n] and r.random() < .18 and (side == 'any' or not east):
                        z = w.level + (26 if n == 'child' else r.uniform(34, 50))
                        if W.seek(h, w, n, z - w.level, tol=1.6): left[n] -= 1; break
            one = 0
            for n in r.sample(['checked', 'mines', 'ruin', 'shelter_r', 'shelter_l', 'staff', 'food', 'gate', 'hydrant', 'smoke', 'ammo', 'snowfall'], 12):
                if not sten[n] or one: continue
                ok = {'checked': (near_war or burnt) and bool(w.doors), 'mines': near_war and w.front, 'ruin': burnt, 'gate': h.kind == 'shed' or any(b - a > 80 for a, b, *_ in w.doors), 'smoke': h.kind in ('garage', 'smith', 'shed'), 'ammo': h.kind == 'shed', 'hydrant': w.front, 'snowfall': w.front}.get(n, w.front)
                if not ok or r.random() > .30: continue
                dr = [q for q in w.doors if q[2] < 60 + w.level]; at = (dr[0][0] + dr[0][1]) / 2 if n in ('checked', 'mines', 'gate', 'staff') and dr else None
                if W.seek(h, w, n, (52, 66), near=at, reach=130 if at else 1e9, tol=1.6): sten[n] -= 1; one = 1
            # the foot: salt, moss, dirt
            for n, p in (('salt_a', .22), ('salt_b', .22), ('moss_a', .25), ('moss_b', .2), ('grime', .3)):
                if r.random() > p: continue
                hw = W.T[n][4] / 2; S_ = [q for q in np.arange(hw + 3, w.L - hw - 3, 9.0)]; r.shuffle(S_)
                for s in S_[:24]:
                    g = [w.g(q, 3) for q in np.linspace(s - hw, s + hw, 5)]
                    if max(g) - min(g) < 7 and W.on(h, w, n, s, min(g) - 1.0, tol=2.6, base=True): break


FACES = r'wall/|town/(N3|N4|N5|NE1|NE2|NEb|SE1|S2c|S3a|S3b|S3c|O3b|O3e|O3f|O4e|O5|O6|O7|sh_l_w3l_3_76|sh_l_s_1_78)\b'


def plain(C):
    """[(key, face)]: upright rectangles of garden walls, border walls, panel walls and ruins that are large enough to write on"""
    out = []; banks = {w['id'] for w in C.d['walls'] if 'bank' in (w.get('note') or '')}             # field banks: earth and dead grass hang over their stones (walls_extra.turf)
    for k, p, F, M in meshes(FACES):
        if k.split('/')[1] in banks: continue
        for q, m in zip(F, M):
            if len(q) != 4 or 'tools/' in m or re.search('glass|snow|iron|wood|plank|wire', m): continue
            v = p[q]; n = np.cross(v[1] - v[0], v[2] - v[0]); a = np.linalg.norm(n)
            if a < 3000 or abs(n[2]) > .02 * a: continue
            n = n / a; u = np.array((-n[1], n[0], 0.0)); s = v @ u; i = v[:, 2].argsort(); lo, hi = v[i[:2]], v[i[2:]]
            if abs(lo[0, 2] - lo[1, 2]) > 6 or abs(hi[0, 2] - hi[1, 2]) > 6: continue
            sl, sh = sorted(lo @ u), sorted(hi @ u)
            if abs(sl[0] - sh[0]) > 2 or abs(sl[1] - sh[1]) > 2 or sl[1] - sl[0] < 60: continue
            z0, z1 = lo[:, 2].max(), hi[:, 2].min(); o = v[0] + u * (max(sl[0], sh[0]) - s[0]); out.append((k, m, (np.array((o[0], o[1], z0)), u, n, float(min(sl[1], sh[1]) - max(sl[0], sh[0])), float(z1 - z0), float(z1))))
    return out


def plain_marks(C, A, W):
    r = A.r; L = plain(C); r.shuffle(L); axis = [tuple(q) for q in C.d['war']['axis']]; left = dict(stay=2, noshot=2, club=3, love=2, child=2, smoke=1, ruin=7, mines=4, checked=4, food=2, staff=2, shelter_r=2, shelter_l=2); C.note('litter: %d plain wall faces to write on' % len(L))
    for k, mt, F in L:
        dark = 'brick' in mt and 'brick_w' not in mt
        o, u, n, l, H, top = F; m = o + u * l / 2; g = A.top.at(m[0] + n[0] * 4, m[1] + n[1] * 4) - o[2]; f = max(0.0, g); ruin = k.startswith('town/'); war = min(math.dist(m[:2], q) for q in axis) < 800; S0 = lambda name, kk=1.0: r.uniform(W.T[name][4] * kk / 2 + 3, max(W.T[name][4] * kk / 2 + 3.1, l - W.T[name][4] * kk / 2 - 3))
        for _ in range(1 + int(l > 240) + 2 * war):
            if r.random() < (.75 if war or ruin else .12): x = r.choice(('hits_a', 'hits_b', 'hits_c', 'splin')); q = r.uniform(.6, 1.0); W.face(F, x, S0(x, q), f + r.uniform(8, 70), q, flip=r.random() < .5)
        for x in r.sample(list(left), len(left)):
            if left[x] <= 0 or r.random() > (.30 if not ruin else .3) or (x in ('ruin', 'checked')) != ruin and x != 'mines' or x in LIGHT and not dark or x in DARK and dark: continue
            if any(W.face(F, x, S0(x), f + (r.uniform(24, 34) if x == 'child' else r.uniform(36, 52))) for _ in range(4)): left[x] -= 1; break
        for x, q in (('moss_a', .22), ('moss_b', .18), ('salt_a', .10), ('grime', .12)):
            if r.random() < q and not ruin and (dark or x != 'salt_a'): W.face(F, x, S0(x), f)
        if not ruin and r.random() < .34:
            s = S0('bill_a'); [W.face(F, x, s + 27 * i, f + r.uniform(44, 54)) for i, x in enumerate(r.sample(['bill_a', 'bill_b', 'bill_c', 'bill_d', 'bill_e'], 3))]


def build(C):
    place(C); import solids; solids.settle(C)                       # the last pass before breaks.py: what a man must expect to bump into becomes solid, whoever put it there


def place(C):
    if not (os.path.exists(DIR + '/litter.json') and getattr(C, 'own', True)): C.note('litter: no addon in %s, nothing placed' % DIR); return
    sys.path[:0] = [p for p in [os.path.dirname(os.path.dirname(os.path.abspath(__file__)))] if p not in sys.path]
    for k in ('ground', 'wall'): X.vmesh.TEX_SIZE[MT % k] = (2048, 2048)
    A = Lay(C); G = A.G = Ground(C); W = Walls(C, A); scenes(C, A); ground_marks(C, A, G); wall_marks(C, A, W); plain_marks(C, A, W)
    import winter
    from scipy.spatial import cKDTree
    t = cKDTree(np.vstack(winter.BODY)) if winter.BODY else None; off = (lambda p, d: t.query(p)[0] < d) if t is not None else None; keep = [e for e in A.E if len(e[3]) == 3 and (re.match(r'item|weapon|trigger|prop_dyn|func', e[0]) and abs(e[3][2] - C.surf(*e[3][:2])) < 50)]; K = cKDTree(np.array([e[3][:2] for e in keep])) if keep else None
    def clear(c, r):
        if not S.inside(*c, C.d['boundary']) or any(math.dist(c, f) < 70 + r * .5 for f in A.flags): return True
        if K is not None and K.query(c)[0] < r + 14: return True
        i, j = int((c[1] - C.R.y0) / C.R.cell), int((c[0] - C.R.x0) / C.R.cell); return not (0 <= i < C.R.ny and 0 <= j < C.R.nx) or C.R.water[i, j] > C.surf(*c) - 4 or C.hit(c[0], c[1], C.surf(*c) + 2, C.surf(*c) + 20, 4, kinds=('world',)) is not None
    ng, tris = G.write(off, clear); nw = W.write()
    C.note('litter: %d scenes (%s); %d of %d kinds; refused %s' % (sum(A.n.values()), ', '.join('%s %d' % q for q in sorted(A.n.items())), len(A.used), len(A.J), dict(A.refused.most_common(8))))
    C.note('litter: %d marks on the ground in %d meshes, %d triangles (%s); left out in snow or on something %d' % (sum(G.n.values()), ng, tris, ', '.join('%s %d' % q for q in sorted(G.n.items())), sum(G.lost.values())))
    C.note('litter: %d marks on walls in %d meshes (%s); no place for %s' % (sum(W.n.values()), nw, ', '.join('%s %d' % q for q in sorted(W.n.items())), dict(W.lost.most_common(8))))
    if sum(A.n.values()) > 450 or ng + nw > 120: C.note('litter: RED over budget, %d props, %d meshes' % (sum(A.n.values()), ng + nw))
