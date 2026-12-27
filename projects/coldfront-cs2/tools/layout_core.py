"""Layout loader, rasters, sight rays (GPU), foot and tank graphs shared by layout_eval.py and layout_draw.py. Format: layout_schema.md.

  import layout_core as C
  L = C.Layout('x.json'); R = C.Raster(L); S = C.Sight(R); W = C.Walk(R); T = C.Tank(R)
  S.matrix(P, Q)            bool [len(P), len(Q)]: free line between points (x, y, z); S.pairs(P, Q) the same pair by pair
  W.field(nodes)            (distance u, predecessor) from those nodes;  W.path(pred, node), W.pull(path) -> (xyz, length u)
  T.field(at, yaw)          tank times from a park over (x, y, 16 headings)

Everything is a grey-box model of the JSON: Simulated, never seen in CS2. Written by Claude (AI); not hand-written.
"""
import json, math, os, sys
import numpy as np
from scipy import ndimage as ndi
from scipy.sparse import csr_matrix, coo_matrix
from scipy.sparse.csgraph import dijkstra

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)
from runslots import wait_slot
wait_slot()                      # shared PC: one at a time, idle priority, two threads
for _p in (os.path.join(HERE, '..', '..', '..', 'create'), 'C:/source1/cs2mapping/create'): sys.path.append(os.path.abspath(_p))
import movement as MV

CELL = 8.0                       # sight / tank-block raster
FC = 16.0                        # foot cell
TC = 32.0                        # tank cell
STEP, JUMP, DROP = MV.STEP, MV.JUMP_HEIGHT, 200.0
FOOT_R = 12.0                    # clearance asked of a cell centre: a 32 u gap passes, 24 u does not
EYE, CHEST = 64.0, 40.0
HULL = (300.0, 146.0, 105.0)
CIRCLES = [(o, 0.0, 73.0) for o in (-77, -38.5, 0, 38.5, 77)] + [(a, b, 24.0) for a in (-126, 126) for b in (-49, 49)]   # g3 section 1
TANK_STEP, TANK_SLOPE, TANK_HEAD, TANK_FORD = 34.0, 30.0, 135.0, 44.0
TANK_TURN, TANK_REV = 45.0, 150.0
SURF = {'asphalt': 400.0, 'slab': 400.0, 'cobble': 300.0, 'dirt': 300.0, 'rail': 240.0, 'gravel': 300.0, 'path': 240.0}
FIELD = 240.0
MOVES = [(1, 0), (2, 1), (1, 1), (1, 2), (0, 1), (-1, 2), (-1, 1), (-2, 1), (-1, 0), (-2, -1), (-1, -1), (-1, -2), (0, -1), (1, -2), (1, -1), (2, -1)]
HEAD = np.array([math.atan2(b, a) for a, b in MOVES]) % (2 * math.pi)


# ------------------------------------------------------------------ geometry helpers
def rot_box(at, size, yaw=0.0):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); l, w = size[0] / 2.0, size[1] / 2.0
    return np.array([(at[0] + c * a - s * b, at[1] + s * a + c * b) for a, b in ((-l, -w), (l, -w), (l, w), (-l, w))])


def poly_of(o):
    """footprint of an item: poly | box | at + size [+ yaw] | at + r"""
    if 'poly' in o: return np.array(o['poly'], float)
    if 'box' in o:
        x0, y0, x1, y1 = o['box']; return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float)
    if 'size' in o: return rot_box(o['at'], o['size'], o.get('yaw', 0))
    if 'r' in o:
        a = np.arange(16) * math.pi / 8; return np.stack([o['at'][0] + o['r'] * np.cos(a), o['at'][1] + o['r'] * np.sin(a)], 1)
    raise ValueError('no footprint (poly, box, at + size or at + r): %r' % (o.get('id') or o))


def area(p):
    x, y = p[:, 0], p[:, 1]; return 0.5 * float(np.sum(x * np.roll(y, -1) - y * np.roll(x, -1)))


def centroid(p):
    a = area(p)
    if abs(a) < 1e-6: return p.mean(0)
    x, y = p[:, 0], p[:, 1]; x1, y1 = np.roll(x, -1), np.roll(y, -1); c = x * y1 - x1 * y
    return np.array([((x + x1) * c).sum(), ((y + y1) * c).sum()]) / (6 * a)


def inside(X, Y, p):
    r = np.zeros(np.broadcast(X, Y).shape, bool)
    for (x0, y0), (x1, y1) in zip(p, np.roll(p, -1, 0)):
        if y0 == y1: continue
        r ^= ((y0 > Y) != (y1 > Y)) & (X < (x1 - x0) * (Y - y0) / (y1 - y0) + x0)
    return r


def line_dist(X, Y, line, closed=False):
    """distance to a polyline, arc length of the nearest point, and |cos| + |sin| of that segment (keeps thin raster lines gap-free)"""
    P = np.asarray(line, float)[:, :2]
    if closed: P = np.vstack([P, P[:1]])
    shp = np.broadcast(X, Y).shape; D = np.full(shp, 1e9); S = np.zeros(shp); K = np.ones(shp); s0 = 0.0
    for a, b in zip(P[:-1], P[1:]):
        v = b - a; n = float(np.hypot(*v))
        if n < 1e-6: continue
        t = np.clip(((X - a[0]) * v[0] + (Y - a[1]) * v[1]) / (n * n), 0, 1)
        d = np.hypot(X - a[0] - t * v[0], Y - a[1] - t * v[1]); m = d < D
        D = np.where(m, d, D); S = np.where(m, s0 + t * n, S); K = np.where(m, (abs(v[0]) + abs(v[1])) / n, K); s0 += n
    return D, S, K


def arc_at(line, p):
    """(arc length, distance) of the point of a polyline nearest to p"""
    d, s, _ = line_dist(np.array([p[0]], float), np.array([p[1]], float), line); return float(s[0]), float(d[0])


def resample(line, step):
    P = np.asarray(line, float)[:, :2]; s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    if s[-1] < 1e-6: return P[:1], np.array([0.0])
    q = np.linspace(0, s[-1], max(2, int(round(s[-1] / step)) + 1))
    return np.stack([np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])], 1), q


def obb(p):
    """(centre, half length, half width, axis unit) of the smallest box round a footprint; axis = the long side"""
    best = None
    for a, b in zip(p, np.roll(p, -1, 0)):
        v = b - a; n = np.hypot(*v)
        if n < 1e-6: continue
        v = v / n; w = np.array([-v[1], v[0]]); u = p @ v; q = p @ w; A = np.ptp(u) * np.ptp(q)
        if best is None or A < best[0] - 1e-6:
            c = v * (u.max() + u.min()) / 2 + w * (q.max() + q.min()) / 2; h = (np.ptp(u) / 2, np.ptp(q) / 2)
            best = (A, c, h[0], h[1], v) if h[0] >= h[1] else (A, c, h[1], h[0], w)
    return best[1:]


RUIN_T = 20.0


def is_ruin(b): return b.get('state') == 'ruin' and isinstance(b.get('ruin'), dict)


def roof_kind(b, p): return b.get('roof', 'gable' if len(p) == 4 else 'flat')


def roof_ridge(b, p): return float(b.get('ridge', 0)) or 0.9 * obb(p)[2]


def roof_rise(b, p, X, Y):
    """height of the roof over the eave at X, Y (0 for flat / none); gable and hip on 4-corner footprints, else a flat 0.6 x ridge"""
    kind = roof_kind(b, p)
    if kind in ('flat', 'none'): return np.zeros(np.broadcast(X, Y).shape)
    rg = roof_ridge(b, p)
    if len(p) != 4: return np.full(np.broadcast(X, Y).shape, 0.6 * rg)
    c, hl, hw, ax = obb(p); z = 1 - np.abs(-(X - c[0]) * ax[1] + (Y - c[1]) * ax[0]) / hw
    if kind == 'hip': z = np.minimum(z, (hl - np.abs((X - c[0]) * ax[0] + (Y - c[1]) * ax[1])) / hw)
    return rg * np.clip(z, 0, 1)


# ------------------------------------------------------------------ layout
SOLID = {   # defaults per list: h, thickness, see-through, foot / tank may pass, world mesh (blocks vis)
    'walls': dict(h=112, t=16, see=False, foot=False, tank=False, world=True),
    'fences': dict(h=112, t=8, see=True, foot=False, tank=False, world=False),
    'hedges': dict(h=110, t=40, see=False, foot=False, tank=False, world=False),
    'railcars': dict(size=[560, 120], h=150, see=False, foot=False, tank=False, world=False),
    'cover': dict(h=56, see=False, foot=False, tank=False, world=False),
    'props': dict(h=48, see=False, foot=False, tank=False, world=False),
    'landmarks': dict(h=600, see=False, foot=False, tank=False, world=True),
}
LISTS = ('buildings', 'walls', 'fences', 'hedges', 'embankments', 'railcars', 'cover', 'props', 'landmarks', 'roads', 'water', 'bridges', 'passages', 'canopies', 'trees',
         'woods', 'bollards', 'blocked', 'flags', 'tank_parks', 'repair', 'tank_routes', 'river_parts', 'aa', 'racks', 'foot_routes', 'links', 'story')
OTHER = ('name', 'war', 'boundary', 'datum', 'terrain', 'bases', 'orbit', 'targets', 'mirror', 'notes', 'version', 'author', 'max_z',
         'shell', 'edge', 'border', 'grounds', 'lamps', 'crash', 'portals', 'rooms', 'nav', 'light', 'vault', 'vista', 'uniforms', 'sky_ways', 'outer_stairs', 'breaches')      # read by layout_extra.py, the draw tool, the generator and the script


class Layout:
    def __init__(self, src):
        self.path = src if isinstance(src, (str, os.PathLike)) else None
        if self.path:
            with open(src, encoding='utf8') as f: d = json.load(f)
        else: d = json.loads(json.dumps(src))
        self.unknown = sorted(set(d) - set(LISTS) - set(OTHER))
        self.d = d; self.name = d.get('name') or (os.path.splitext(os.path.basename(str(src)))[0] if self.path else 'layout')
        self.boundary = np.array(d['boundary'], float); self.datum = float(d.get('datum', 0))
        for k in LISTS: d.setdefault(k, [])
        for k, dv in SOLID.items(): d[k] = [dict(dv, **o) for o in d[k]]
        for k in LISTS[:-3]:
            for i, o in enumerate(d[k]):
                if isinstance(o, dict): o.setdefault('id', '%s%d' % (k.rstrip('s'), i))
        for b in d['bridges']: b.setdefault('w', b.get('width', 440)); 'deck_z' in b and b.setdefault('z', b['deck_z'])      # contract of layout change 1: width, deck_z
        self.flags = d['flags']; self.bases = d.get('bases', {})
        o = d.get('orbit') or {}
        self.orbit = dict(c=o.get('c', [0, 0]), r=float(o.get('r', 3200)), h=float(o.get('h', 3200)), lap=float(o.get('lap', 60)))
        self.links = [tuple(l) for l in d['links']] or [(a['id'], b['id']) for i, a in enumerate(self.flags) for b in self.flags[i + 1:]
                                                        if math.dist(a['at'], b['at']) < 3300]

    def __getitem__(self, k): return self.d[k]

    def problems(self):
        """mistakes in the JSON itself that would make the numbers wrong"""
        e = ['unknown top-level key %r (ignored)' % k for k in self.unknown]; ids = [f['id'] for f in self.flags]
        if len(set(ids)) != len(ids): e.append('flag ids repeat')
        for s in ('west', 'east'):
            if s not in self.bases: e.append('no base %r' % s)
            elif not self.bases[s].get('spawns'): e.append('base %s has no spawns' % s)
        for a, b in self.links:
            if a not in ids or b not in ids: e.append('link %s-%s names an unknown flag' % (a, b))
        for k in ('buildings', 'cover', 'railcars', 'props', 'landmarks'):
            for o in self.d[k]:
                if 'line' in o: continue
                try: poly_of(o)
                except (ValueError, KeyError) as x: e.append('%s %s: %s' % (k, o.get('id'), x))
        for b in self.d['buildings']:
            if b.get('enter') and not b.get('doors'): e.append('building %s: enter without doors' % b['id'])
            for o in b.get('doors') or []:
                p = poly_of(b); _, dist = arc_at(np.vstack([p, p[:1]]), o)
                if dist > 24: e.append('building %s: door at %s is %.0f u from the wall' % (b['id'], o[:2], dist))
        return e

    def orbit_points(self, n):
        a = np.arange(n) * 2 * math.pi / n; o = self.orbit
        return np.stack([o['c'][0] + o['r'] * np.cos(a), o['c'][1] + o['r'] * np.sin(a), np.full(n, self.datum + o['h'])], 1)


# ------------------------------------------------------------------ rasters
class Raster:
    """8 u cells. ground = walk surface of the lowest level, lo = solid top from below, slo..shi = one floating slab (roof, deck, canopy);
    v* = the same with world mesh only (what blocks vis). Solids standing on the ground follow it cell by cell."""

    def __init__(self, L, cell=CELL):
        self.L = L; self.cell = cell; b = L.boundary; q = 64.0; sh_ = (L.d.get('shell') or {}).get('box')
        self.x0, self.y0 = np.floor(((b.min(0) - 192) if sh_ is None else np.array(sh_[:2])) / q) * q; x1, y1 = np.ceil(((b.max(0) + 192) if sh_ is None else np.array(sh_[2:])) / q) * q
        self.nx, self.ny = int(round((x1 - self.x0) / cell)), int(round((y1 - self.y0) / cell))
        self.xs = self.x0 + (np.arange(self.nx) + 0.5) * cell; self.ys = self.y0 + (np.arange(self.ny) + 0.5) * cell
        self.X, self.Y = np.meshgrid(self.xs, self.ys); self.inb = inside(self.X, self.Y, b)
        sh = (self.ny, self.nx); d = L.d
        self.items = []                      # what the vis proxy counts and layout_draw builds
        self.surf = np.zeros(sh, np.float32); self.road = np.zeros(sh, bool)
        self._terrain(d.get('terrain', {})); self._embankments(); self._water(); self._roads(); self._pads(); self.sheet = self.z.copy(); self._river_ground(); self._rubble()      # sheet = the ground without steps, weir and rubble
        self.ground = self.z
        self.foot_block = np.zeros(sh, bool); self.tank_block = np.zeros(sh, bool); self.bld = np.full(sh, -1, np.int32)
        self.lo = self.ground.copy(); self.slo = np.full(sh, 1e9, np.float32); self.shi = np.full(sh, -1e9, np.float32)
        self.deck = np.full(sh, np.nan, np.float32); self.deck_tank = np.zeros(sh, bool); self.deck_foot = np.zeros(sh, bool)
        self._buildings(); self._river_solid(); self._canopies(True); self._bridges(); self._solids(True)
        self.vlo, self.vslo, self.vshi = self.lo.copy(), self.slo.copy(), self.shi.copy()
        self._solids(False); self._canopies(False); self._trees(); self._tank_ground()

    def win(self, p, pad=0.0):
        """slices and coordinates of the cells round a footprint"""
        a = (np.min(p, 0)[:2] - pad - (self.x0, self.y0)) / self.cell; b = (np.max(p, 0)[:2] + pad - (self.x0, self.y0)) / self.cell
        i0, j0 = max(0, int(a[0])), max(0, int(a[1])); i1, j1 = min(self.nx, int(max(b[0], -2)) + 2), min(self.ny, int(max(b[1], -2)) + 2)
        s = (slice(j0, max(j0, j1)), slice(i0, max(i0, i1))); return s, self.X[s], self.Y[s]

    def at(self, A, x, y):
        i = np.clip(((np.asarray(x) - self.x0) / self.cell).astype(int), 0, self.nx - 1); j = np.clip(((np.asarray(y) - self.y0) / self.cell).astype(int), 0, self.ny - 1)
        return A[j, i]

    def _terrain(self, t):
        z = np.full((self.ny, self.nx), float(t.get('base', 0)), np.float32)
        P = np.array(t.get('points') or [], float)
        if len(P) >= 3:
            from scipy.interpolate import RBFInterpolator
            k = 8; gx, gy = self.xs[::k], self.ys[::k]; G = np.stack(np.meshgrid(gx, gy), -1).reshape(-1, 2)
            v = RBFInterpolator(P[:, :2] / 1000, P[:, 2], kernel='thin_plate_spline', smoothing=float(t.get('smooth', 0)), neighbors=min(len(P), 40))(G / 1000)
            m = 0.1 * np.ptp(P[:, 2]) + 1; v = np.clip(v, P[:, 2].min() - m, P[:, 2].max() + m).reshape(len(gy), len(gx))
            jj, ii = np.meshgrid(np.arange(self.ny) / k, np.arange(self.nx) / k, indexing='ij')
            z = ndi.map_coordinates(v, [jj, ii], order=1, mode='nearest').astype(np.float32)
        self.z = z

        def prof(u, top): return 0.5 + 0.5 * np.cos(np.pi * np.clip((u - top) / max(1e-6, 1 - top), 0, 1))
        for h in t.get('hills', []):
            rx, ry = h.get('rx', h.get('r')), h.get('ry', h.get('r')); a = math.radians(h.get('yaw', 0)); m = max(rx, ry)
            s, X, Y = self.win(np.array([h['at']], float), m); dx, dy = X - h['at'][0], Y - h['at'][1]
            u = np.hypot((dx * math.cos(a) + dy * math.sin(a)) / rx, (-dx * math.sin(a) + dy * math.cos(a)) / ry)
            self.z[s] += h['h'] * prof(u, h.get('top', 0))
        for k, sg in (('ridges', 1), ('cuts', -1)):
            for h in t.get(k, []):
                w = h['w'] / 2.0; s, X, Y = self.win(np.array(h['line'], float), w); D, _, _ = line_dist(X, Y, h['line'])
                self.z[s] += sg * abs(h.get('h', h.get('depth', 0))) * prof(D / w, h.get('top', 0) / h['w'])
        for h in t.get('plateaus', []): self._pad(poly_of(h), float(h['z']), float(h.get('blend', 256)))

    def _pad(self, p, z, blend, grow=0.0):
        s, X, Y = self.win(p, blend + grow); I = inside(X, Y, p); D = np.where(I, 0, np.maximum(0, line_dist(X, Y, p, True)[0] - grow))
        t = np.clip(D / max(blend, 1e-6), 0, 1); t = t * t * (3 - 2 * t); self.z[s] = z * (1 - t) + self.z[s] * t

    def _embankments(self):
        for e in self.L['embankments']:
            c, sl, h = e.get('crest', 160) / 2.0, e.get('slope', 1.5), e['h']; s, X, Y = self.win(np.array(e['line'], float), c + max([sl * h] + [float(g.get('run', 260)) for g in e.get('crossings', [])])); D, S, _ = line_dist(X, Y, e['line'])
            p = np.clip(h - np.maximum(0, D - c) / sl, 0, h)
            for g in e.get('gaps', []): a, _ = arc_at(e['line'], g); p = np.where(np.abs(S - a) <= g[2] / 2.0, 0, p)
            for g in e.get('crossings', []):      # a road climbs over the bank: line, w (level width), run (ramp each side), side (fall-off beside the road)
                run, sd = float(g.get('run', 260)), float(g.get('side', 170)); s2, X2, Y2 = self.win(np.vstack([np.array(g['line'], float)[:, :2]]), g['w'] / 2.0 + sd); D2 = np.full(self.z.shape, 1e9, np.float32); D2[s2] = line_dist(X2, Y2, g['line'])[0]
                lat = np.clip(1 - np.maximum(0, D2[s] - g['w'] / 2.0) / sd, 0, 1); p = np.maximum(p, h * np.clip(1 - np.maximum(0, D - c) / run, 0, 1) * lat)
            self.z[s] += p

    def _water(self):
        self.water = np.full((self.ny, self.nx), -1e9, np.float32); self.wfoot = np.ones((self.ny, self.nx), bool)
        for w in self.L['water']:
            dep, bs = float(w.get('depth', 60)), float(w.get('bank_slope', 0.6)); ref = np.array(w['line'], float)[:, :2] if 'line' in w else poly_of(w); half = w.get('w', 0) / 2.0
            s, X, Y = self.win(ref, half + 800)
            D = np.maximum(0, line_dist(X, Y, ref)[0] - half) if 'line' in w else np.where(inside(X, Y, ref), 0, line_dist(X, Y, ref, True)[0])
            for a, b in [(ref[0], ref[1])] * ('start' in w.get('flat', [])) + [(ref[-1], ref[-2])] * ('end' in w.get('flat', [])): D = np.where((X - a[0]) * (b[0] - a[0]) + (Y - a[1]) * (b[1] - a[1]) < 0, 1e6, D)      # cut square at a weir
            dd = np.full(X.shape, dep)
            for f in w.get('fords', []): k = np.clip(1 - (np.hypot(X - f[0], Y - f[1]) - f[2] / 2) / 96, 0, 1); dd = dd * (1 - k) + f[3] * k
            self.z[s] = np.where(D <= 0, w['z'] - dd, np.minimum(self.z[s], w['z'] - dd + bs * D)); m = (self.z[s] < w['z']) & (D < 200)
            self.water[s] = np.where(m, np.maximum(self.water[s], w['z']), self.water[s])
            if w.get('foot') is False: self.wfoot[s] &= ~(D <= 0)

    def _roads(self):
        for r in self.L['roads']:
            w = r.get('w', 300) / 2.0; ln = np.array(r['line'], float)[:, :2]; s, X, Y = self.win(ln, w + 160); D, S, _ = line_dist(X, Y, ln)
            if r.get('level', bool(r.get('tank'))):
                P, q = resample(ln, 32); zz = self.at(self.z, P[:, 0], P[:, 1]).astype(float)
                wet = self.at(self.water, P[:, 0], P[:, 1]) > zz; k = int(r.get('smooth', 400) / 32) | 1
                if len(zz) > k and not wet.any(): zz = np.convolve(np.pad(zz, k // 2, mode='edge'), np.ones(k) / k, 'valid')
                t = np.clip((D - w) / 160, 0, 1); t = t * t * (3 - 2 * t); near = self.z[s] <= self.water[s]
                self.z[s] = np.where(near, self.z[s], np.interp(S, q, zz) * (1 - t) + self.z[s] * t)
            m = D <= w; k = r.get('surface', 'asphalt'); self.road[s] |= m
            self.surf[s] = np.where(m, np.maximum(self.surf[s], float(r.get('tank_speed', SURF.get(k, FIELD)))), self.surf[s])

    def _pads(self):
        self.bz = []
        for b in self.L['buildings']:
            p = poly_of(b); q = np.vstack([p, centroid(p)[None]]); z = float(b['z']) if 'z' in b else float(np.median(self.at(self.z, q[:, 0], q[:, 1])))
            self.bz.append(z)
            if b.get('enter') or is_ruin(b): self._pad(p, z, 96 if b.get('enter') else 48, 24 if b.get('enter') else 0)

    def _rubble(self):
        """floor of a ruin: every rubble polygon lifts the ground to its height over the ruin's floor (steps of 16 u are walked, see layout_schema.md)"""
        self.rubble = np.zeros(self.z.shape, bool)
        for i, b in enumerate(self.L['buildings']):
            if not is_ruin(b): continue
            for r in b['ruin'].get('rubble', []): p = poly_of(r); s, X, Y = self.win(p); m = inside(X, Y, p); self.z[s] = np.where(m, np.maximum(self.z[s], self.bz[i] + float(r['h'])), self.z[s]); self.rubble[s] |= m

    def _river_ground(self):
        """steps are cut into the quay, a weir crest stands in the bed; quay faces come from the steep bank of the water item"""
        for r in self.L['river_parts']:
            if r['kind'] not in ('steps', 'weir') or 'line' not in r: continue
            w = float(r.get('w', 72 if r['kind'] == 'steps' else 48)) / 2; ln = np.array(r['line'], float); s, X, Y = self.win(ln, w + 16); D, S, _ = line_dist(X, Y, ln); a, c = ln[1] - ln[0], ln[-1] - ln[-2]; n = float(np.hypot(*np.diff(ln, axis=0).T).sum())
            m = (D <= w) & ((X - ln[0][0]) * a[0] + (Y - ln[0][1]) * a[1] >= -8) & ((X - ln[-1][0]) * c[0] + (Y - ln[-1][1]) * c[1] <= 8)
            if r['kind'] == 'steps': self.z[s] = np.where(m, np.minimum(self.z[s], r['z0'] + (r['z1'] - r['z0']) * np.clip(S / n, 0, 1)), self.z[s])
            else:
                for g in r.get('gaps', []): k, _ = arc_at(r['line'], g); m &= np.abs(S - k) > g[2] / 2.0
                self.z[s] = np.where(m, np.maximum(self.z[s], r['z1']), self.z[s])

    def _river_solid(self):
        for r in self.L['river_parts']:
            if r['kind'] != 'pier' or 'poly' not in r: continue
            p = np.array(r['poly'], float); s, X, Y = self.win(p); m = inside(X, Y, p); self.lo[s] = np.where(m, np.maximum(self.lo[s], r['z1']), self.lo[s]); self.foot_block[s] |= m; self.tank_block[s] |= m
            self.items.append(dict(kind='pier', o=r, poly=p, z=float(r['z0']), h=float(r['z1'] - r['z0'])))

    def _ruin(self, i, b, p, z, s, I):
        """standing wall pieces {line, h[, t]} over the floor; the footprint is closed to hulls (vehicle clip), open to men"""
        ws = b['ruin']['walls']; h = max([float(w['h']) for w in ws] + [16.0]); self.items.append(dict(kind='ruin', o=b, poly=p, z=z, h=h, top=z + h)); self.tank_block[s] |= I
        for w in ws:
            t = float(w.get('t', RUIN_T)) / 2; ln = np.array(w['line'], float); s2, X, Y = self.win(ln, t + 16); D, S, K = line_dist(X, Y, ln); m = D <= np.maximum(t, 0.5 * self.cell * K + 0.01); self.lo[s2] = np.where(m, np.maximum(self.lo[s2], z + float(w['h'])), self.lo[s2]); self.tank_block[s2] |= m
            self.foot_block[s2] |= m & (z + float(w['h']) - self.ground[s2] > STEP)

    def _slab(self, s, m, a, b):
        self.slo[s] = np.where(m, np.minimum(self.slo[s], a), self.slo[s]); self.shi[s] = np.where(m, np.maximum(self.shi[s], b), self.shi[s])

    def _buildings(self):
        self.overlaps = []
        self.windows = []                    # upper-floor eye points: x, y, z, building index
        for i, b in enumerate(self.L['buildings']):
            p = poly_of(b); z = self.bz[i]; h = float(b.get('h', 260)); s, X, Y = self.win(p, 8); I = inside(X, Y, p); top = z + h + roof_rise(b, p, X, Y)
            if is_ruin(b): self._ruin(i, b, p, z, s, I); continue
            self.items.append(dict(kind='building', o=b, poly=p, z=z, h=h, top=float(top[I].max()) if I.any() else z + h))
            for j in np.unique(self.bld[s][I & (self.bld[s] >= 0)]):
                if (self.bld[s][I] == j).sum() * self.cell ** 2 > 2500: self.overlaps.append((self.L['buildings'][int(j)]['id'], b['id']))
            self.bld[s] = np.where(I, i, self.bld[s]); D, S, _ = line_dist(X, Y, p, True); roofed = b.get('roof') != 'none'; self.tank_block[s] |= I
            if not b.get('enter'):
                self.lo[s] = np.where(I, np.maximum(self.lo[s], top), self.lo[s]); self.foot_block[s] |= I
            else:
                wall = I & (D <= 12); ring = np.vstack([p, p[:1]]); per = float(np.hypot(*np.diff(ring, axis=0).T).sum()); solid = wall.copy()
                if roofed: self._slab(s, I & ~wall, np.minimum(z + float(b.get('ceil', 120)), top - 8), top)
                w = b.get('windows') or []
                if w == 'auto': Q, _ = resample(ring, 176); w = [[x, y, 48] for x, y in (Q[:-1] + Q[1:]) / 2]
                self.foot_block[s] |= wall
                for sill, dflt, default_w, L_ in ((44, 92, 48, w), (0, 104, 56, b.get('doors') or [])):
                    for o in L_:
                        a, _ = arc_at(ring, o); q = wall & (np.abs((S - a + per / 2) % per - per / 2) <= (o[2] if len(o) > 2 else default_w) / 2.0); solid &= ~q
                        self.lo[s] = np.where(q, z + sill, self.lo[s]); self._slab(s, q, np.minimum(z + (o[3] if len(o) > 3 else dflt), top - 1), top)
                        if sill == 0: self.foot_block[s] &= ~q
                self.lo[s] = np.where(solid, np.maximum(self.lo[s], top), self.lo[s])
            if b.get('upper'):               # windows on the upper floor of every side, 14 u outside the wall
                ez = z + float(b.get('upper_z', 144)) + EYE; ccw = 1 if area(p) > 0 else -1
                for a, c in zip(p, np.roll(p, -1, 0)):
                    n = np.hypot(*(c - a)); m = max(1, int(n / 192))
                    if n < 96: continue
                    out = np.array([c[1] - a[1], a[0] - c[0]]) / n * ccw
                    for t in (np.arange(m) + 0.5) / m: q = a + (c - a) * t + out * 14; self.windows.append((q[0], q[1], ez, i))
        shut = [(i, q) for i, b in enumerate(self.L['buildings']) for q in b.get('upper_shut', [])]      # closed shutters: nobody looks out there, the generator makes no hole
        self.windows = [w for w in self.windows if self.at(self.lo, w[0], w[1]) < w[2] and not any(w[3] == i and np.hypot(w[0] - q[0], w[1] - q[1]) < 40 for i, q in shut)]      # a wall of the next house in front of it: no window

    def _canopies(self, world):
        for c in self.L['canopies']:
            if bool(c.get('world', True)) != world: continue
            p = poly_of(c); s, X, Y = self.win(p); q = centroid(p); z = float(c['z']) if 'z' in c else float(self.at(self.ground, *q)) + c.get('clear', 130)
            self._slab(s, inside(X, Y, p), z, z + c.get('t', 12)); self.items.append(dict(kind='canopy', o=c, poly=p, z=z, top=z + c.get('t', 12), h=c.get('t', 12)))

    def _bridges(self):
        self.dthick = np.zeros(self.z.shape, np.float32)
        for b in self.L['bridges']:
            ln = np.array(b['line'], float)[:, :2]; hw = b.get('w', 440) / 2.0; P, q = resample(ln, 32); e = self.at(self.ground, *ln[[0, -1]].T).astype(float); z = b.get('z')
            zz = e if z is None else (np.array(z, float) if isinstance(z, list) else np.array([z, z], float))
            s, X, Y = self.win(ln, hw + 16); D, S, _ = line_dist(X, Y, ln); a, c = ln[1] - ln[0], ln[-1] - ln[-2]
            I = (D <= hw) & ((X - ln[0][0]) * a[0] + (Y - ln[0][1]) * a[1] >= 0) & ((X - ln[-1][0]) * c[0] + (Y - ln[-1][1]) * c[1] <= 0)
            dz = np.interp(S, np.linspace(0, q[-1], len(zz)), zz); ph = float(b.get('parapet', 44)); par = I & (D > hw - 12)
            self._slab(s, I, dz - b.get('thick', 24), dz + np.where(par & (ph > 0), ph, 0))
            self.dthick[s] = np.where(I, b.get('thick', 24), self.dthick[s]); self.deck[s] = np.where(I, dz, self.deck[s]); self.deck_foot[s] = np.where(I, ~(par & (ph > STEP)), self.deck_foot[s])
            self.deck_tank[s] = np.where(I, bool(b.get('tank')), self.deck_tank[s])
            self.items.append(dict(kind='bridge', o=b, line=ln, hw=hw, zz=zz, z=float(np.mean(zz)), h=30.0))
        self.lowdeck = ~np.isnan(self.deck) & (self.deck - self.dthick - self.ground < MV.PASS_STAND); self.foot_block |= self.lowdeck

    def _solids(self, world):
        for k in SOLID:
            for o in self.L[k]:
                if bool(o.get('world')) != world: continue
                h = float(o['h'])
                if 'line' in o:
                    t = o['t'] / 2.0; ln = np.array(o['line'], float); s, X, Y = self.win(ln, t + 16); D, S, K = line_dist(X, Y, ln); m = D <= np.maximum(t, 0.5 * self.cell * K + 0.01)
                    for g in o.get('gaps', []): a, _ = arc_at(o['line'], g); m &= np.abs(S - a) > g[2] / 2.0
                    it = dict(kind=k, o=o, line=ln[:, :2])
                else:
                    try: p = poly_of(o)
                    except (ValueError, KeyError): continue
                    s, X, Y = self.win(p); m = inside(X, Y, p); it = dict(kind=k, o=o, poly=p); c = centroid(p)
                    if not m.any() and m.size: m = (np.abs(X - c[0]) <= self.cell / 2) & (np.abs(Y - c[1]) <= self.cell / 2)
                gz = self.ground[s]; self.items.append(dict(it, z=float(o['z']) if 'z' in o else float(np.median(gz[m])) if m.any() else 0.0, h=h))
                if not m.any() or o.get('solid') is False: continue
                hh = h
                if o.get('shape') == 'cone' and 'poly' in it: r = np.hypot(*(it['poly'] - c).T).max(); hh = h * np.clip(1 - np.hypot(X - c[0], Y - c[1]) / r, 0, 1)
                if not o.get('see'): self.lo[s] = np.where(m, np.maximum(self.lo[s], gz + hh), self.lo[s])
                if h > STEP and not o.get('foot'): self.foot_block[s] |= m
                if h > TANK_STEP and not o.get('tank'): self.tank_block[s] |= m
        if world: return
        for o in self.L['bollards']:
            P, _ = resample(o['line'], o.get('gap', 120))
            for q in P: s, X, Y = self.win(q[None], 8); self.tank_block[s] |= np.hypot(X - q[0], Y - q[1]) <= 8
            self.items.append(dict(kind='bollards', o=o, pts=P, z=float(self.at(self.ground, *P.mean(0))), h=48.0))
        for o in self.L['blocked']: s, X, Y = self.win(poly_of(o)); m = inside(X, Y, poly_of(o)); self.foot_block[s] |= m; self.tank_block[s] |= m

    def _tree(self, o, q, h, r, trunk, foot, z0=0.4):
        z = float(self.at(self.ground, *q)); s, X, Y = self.win(np.array([q], float), r); D = np.hypot(X - q[0], Y - q[1])
        self._slab(s, D <= r, z + z0 * h, z + h); m = D <= trunk; self.lo[s] = np.where(m, np.maximum(self.lo[s], z + 0.5 * h), self.lo[s])
        if not foot: self.foot_block[s] |= m
        self.tank_block[s] |= m; self.items.append(dict(kind='tree', o=o, poly=poly_of(dict(at=q, r=r)), z=z, h=h, at=(float(q[0]), float(q[1])), r=r))

    def _trees(self):
        for t in self.L['trees']: self._tree(t, t['at'], float(t.get('h', 420)), float(t.get('r', 130)), 12, False)
        for w in self.L['woods']:                 # trees on a jittered grid: trunks stop lines gradually, the canopy gives cover from above
            p = poly_of(w); sp = float(w.get('space', 220)); rng = np.random.default_rng(7); a, b = p.min(0), p.max(0); h = float(w.get('h', 480)); u = float(w.get('under', 0))
            G = np.stack(np.meshgrid(np.arange(a[0] + sp / 2, b[0], sp), np.arange(a[1] + sp / 2, b[1], sp)), -1).reshape(-1, 2); G = G + rng.uniform(-0.35, 0.35, G.shape) * sp
            s, X, Y = self.win(p); I = inside(X, Y, p)
            if u: self.lo[s] = np.where(I & (np.sin(X / 37.0) * np.sin(Y / 41.0) > 0.35), self.ground[s] + u, self.lo[s])   # patchy undergrowth, walkable
            if w.get('tank') is not True: self.tank_block[s] |= I
            if w.get('foot') is False: self.foot_block[s] |= I
            for q in G[inside(G[:, 0], G[:, 1], p)]: self._tree(w, q, h, 0.55 * sp, 14, False)

    def _tank_ground(self):
        dk = self.deck_tank & ~np.isnan(self.deck); self.tz = np.where(dk, self.deck, self.ground).astype(np.float32); tb = self.tank_block & ~dk
        tb |= dk & ~self.deck_foot                                                        # parapets
        head = np.where(np.isnan(self.deck) | dk, self.slo, np.minimum(self.slo, self.deck - self.dthick)); tb |= ~dk & (head < 1e8) & (head - self.ground < TANK_HEAD)
        self.edge = np.zeros_like(tb)
        for ax in (0, 1):
            j = np.abs(np.diff(self.tz, axis=ax)) > TANK_STEP; a = [slice(None)] * 2; b = [slice(None)] * 2; a[ax], b[ax] = slice(1, None), slice(None, -1)
            self.edge[tuple(a)] |= j; self.edge[tuple(b)] |= j
        g = [ndi.uniform_filter1d(np.gradient(self.tz, self.cell, axis=ax), 9, axis=ax) for ax in (0, 1)]; self.slope = np.degrees(np.arctan(np.hypot(*g)))
        wet = self.water - self.tz; tb |= self.edge | (self.slope > TANK_SLOPE + 2) | (~dk & (wet > TANK_FORD)) | ~self.inb
        self.tank_block = tb; self.tclear = ndi.distance_transform_edt(~tb) * self.cell - self.cell / 2

    def height(self, x, y):
        """top walk surface: the deck where there is one, else the ground"""
        g = self.at(self.ground, x, y); d = self.at(self.deck, x, y); return np.where(np.isnan(d), g, np.fmax(g, d))


# ------------------------------------------------------------------ sight
GLSL = '''#version 430
layout(local_size_x=128) in;
layout(std430,binding=0) readonly buffer A{vec4 P[];}; layout(std430,binding=1) readonly buffer B{vec4 Q[];}; layout(std430,binding=2) writeonly buffer C{uint o[];};
layout(binding=0) uniform sampler2D tex;
uniform int off,cnt,M; uniform vec2 org; uniform float cell; uniform ivec2 dim; uniform float skip;
bool clear_(vec3 a,vec3 b){
  vec2 p=(a.xy-org)/cell,q=(b.xy-org)/cell,d=q-p; float len=length(b-a); float t0=0.,t1=1.;
  for(int k=0;k<2;k++){
    if(abs(d[k])<1e-9){ if(p[k]<0.||p[k]>=float(dim[k])) return true; }
    else { float u=-p[k]/d[k],v=(float(dim[k])-p[k])/d[k]; t0=max(t0,min(u,v)); t1=min(t1,max(u,v)); } }
  if(t0>=t1) return true;
  vec2 s=p+d*(t0+1e-7); ivec2 c=clamp(ivec2(floor(s)),ivec2(0),dim-1); ivec2 st=ivec2(d.x>=0.?1:-1,d.y>=0.?1:-1);
  vec2 inv=vec2(abs(d.x)<1e-9?1e30:1./d.x,abs(d.y)<1e-9?1e30:1./d.y);
  vec2 tm=vec2(abs(d.x)<1e-9?1e30:(float(c.x+(st.x>0?1:0))-p.x)*inv.x,abs(d.y)<1e-9?1e30:(float(c.y+(st.y>0?1:0))-p.y)*inv.y); vec2 td=abs(inv);
  float t=t0,sk=skip/max(len,1.);
  for(int i=0;i<8192;i++){
    float n=min(min(tm.x,tm.y),t1);
    if(n>sk&&t<1.-sk){
      float z0=mix(a.z,b.z,max(t,sk)),z1=mix(a.z,b.z,min(n,1.-sk)),l=min(z0,z1),h=max(z0,z1); vec4 f=texelFetch(tex,c,0);
      if(l<f.x-.01||(h>f.y&&l<f.z)) return false; }
    if(n>=t1) return true;
    if(tm.x<tm.y){c.x+=st.x;tm.x+=td.x;}else{c.y+=st.y;tm.y+=td.y;} t=n;
    if(c.x<0||c.y<0||c.x>=dim.x||c.y>=dim.y) return true; }
  return true; }
void main(){ int g=int(gl_GlobalInvocationID.x); if(g>=cnt) return; int n=g+off; int i=M>0?n/M:n,j=M>0?n%M:n; o[g]=clear_(P[i].xyz,Q[j].xyz)?1u:0u; }'''
_CTX = [None, False]


def gl():
    """one shared OpenGL 4.3 context, or None"""
    if not _CTX[1]:
        _CTX[1] = True
        if os.environ.get('NO_GPU'): return None                     # another program has the graphics card: sight rays run on the processor (numba)
        try:
            import moderngl
            _CTX[0] = moderngl.create_standalone_context(require=430)
        except Exception as e: print('layout_core: no OpenGL 4.3 (%s): sight rays run on the CPU, slowly' % e, file=sys.stderr)
    return _CTX[0]


class Sight:
    """free lines over the raster, cell by cell; world=True tests world mesh only (vis). Outside the raster nothing blocks."""

    def __init__(self, R, world=False, cpu=False):
        self.R = R; self.F = np.stack([R.vlo, R.vslo, R.vshi] if world else [R.lo, R.slo, R.shi], -1).astype('f4'); self.ctx = None if cpu else gl(); self.rays = 0
        if self.ctx:
            c = self.ctx; self.prog = c.compute_shader(GLSL); self.tex = c.texture((R.nx, R.ny), 3, self.F.tobytes(), dtype='f4'); self.tex.filter = (9728, 9728)
            self.prog['org'] = (float(R.x0), float(R.y0)); self.prog['cell'] = R.cell; self.prog['dim'] = (R.nx, R.ny); self.prog['skip'] = 6.0

    def _run(self, P, Q, M, n):
        self.rays += n
        if not self.ctx: return self._cpu(P, Q, M, n)
        c = self.ctx; CH = 1 << 20; out = np.empty(n, bool)
        a, b = (c.buffer(np.c_[A, np.zeros(len(A))].astype('f4').tobytes()) for A in (P, Q)); o = c.buffer(reserve=min(CH, n) * 4)
        a.bind_to_storage_buffer(0); b.bind_to_storage_buffer(1); o.bind_to_storage_buffer(2); self.tex.use(0); self.prog['M'] = M
        for s in range(0, n, CH):
            k = min(CH, n - s); self.prog['off'] = s; self.prog['cnt'] = k; self.prog.run((k + 127) // 128); c.memory_barrier(); out[s:s + k] = np.frombuffer(o.read(k * 4), 'u4') > 0
        for x in (a, b, o): x.release()
        return out

    def _cpu(self, P, Q, M, n):
        """the same cell walk as the GPU's, on a few threads; without numba samples every 4 u"""
        try: import sight_cpu
        except ImportError: sight_cpu = None
        if sight_cpu: return sight_cpu.run(self.F, float(self.R.x0), float(self.R.y0), float(self.R.cell), np.ascontiguousarray(P, float), np.ascontiguousarray(Q, float), M, n)
        R = self.R; out = np.ones(n, bool)
        for s in range(0, n, 20000):
            i = np.arange(s, min(n, s + 20000)); a = P[i // M] if M else P[i]; b = Q[i % M] if M else Q[i]; d = b - a; ln = np.linalg.norm(d, axis=1)[:, None]; k = int(np.ceil(ln.max() / 4)) + 1
            ok = np.ones(len(i), bool)
            for t0 in range(0, k, 64):
                w = (np.arange(t0, min(k, t0 + 64)) * 4.0)[None]; t = w / np.maximum(ln, 1); x, y, z = (a[:, m:m + 1] + d[:, m:m + 1] * t for m in range(3))
                ii, jj = np.floor((x - R.x0) / R.cell).astype(int), np.floor((y - R.y0) / R.cell).astype(int)
                use = (ii >= 0) & (jj >= 0) & (ii < R.nx) & (jj < R.ny) & (w >= 6) & (w <= ln - 6); f = self.F[np.clip(jj, 0, R.ny - 1), np.clip(ii, 0, R.nx - 1)]
                ok &= ~(use & ((z < f[..., 0] - .01) | ((z > f[..., 1]) & (z < f[..., 2])))).any(1)
            out[i] = ok
        return out

    def matrix(self, P, Q):
        P, Q = np.asarray(P, float).reshape(-1, 3), np.asarray(Q, float).reshape(-1, 3)
        if not len(P) or not len(Q): return np.zeros((len(P), len(Q)), bool)
        return self._run(P, Q, len(Q), len(P) * len(Q)).reshape(len(P), len(Q))

    def pairs(self, P, Q):
        P, Q = np.asarray(P, float).reshape(-1, 3), np.asarray(Q, float).reshape(-1, 3); return self._run(P, Q, 0, len(P)) if len(P) else np.zeros(0, bool)


# ------------------------------------------------------------------ foot
def shift(A, dx, dy, fill):
    """A sampled at (x + dx, y + dy)"""
    B = np.full(A.shape, fill, A.dtype); ny, nx = A.shape
    B[max(0, -dy):ny - max(0, dy), max(0, -dx):nx - max(0, dx)] = A[max(0, dy):ny - max(0, -dy), max(0, dx):nx - max(0, -dx)]; return B


class Walk:
    """16 u cells, 16 directions; layers: 0 ground and floors, 1 bridge decks, 2 passages (cellars, culverts, tunnels)"""

    def __init__(self, R):
        self.R = R; k = int(FC / R.cell); self.ny, self.nx = R.ny // k, R.nx // k; L = R.L; g = R.ground
        JJ, II = np.meshgrid(np.arange(self.ny), np.arange(self.nx), indexing='ij')

        def blk(A): return A.reshape(self.ny, k, self.nx, k).transpose(0, 2, 1, 3).reshape(self.ny, self.nx, k * k)

        def coarse(ok8, z8, cl):               # a cell's node stands on its roomiest free 8 u quarter
            c = blk(np.where(ok8, cl, -1)); j = c.argmax(-1); pick = lambda A: np.take_along_axis(A, j[..., None], -1)[..., 0]
            return pick(c) > 0, pick(blk(z8)).astype(np.float32), R.x0 + (II * k + j % k + .5) * R.cell, R.y0 + (JJ * k + j // k + .5) * R.cell

        def clear(b): return ndi.distance_transform_edt(~b) * R.cell - R.cell / 2
        half = 3; c = R.cell * half; st = np.zeros(g.shape, bool)                  # slopes nobody stands on: steep on both sides of the cell, so ledges don't count
        for ax in (0, 1): f = (np.roll(g, -half, ax) - g) / c; b = (g - np.roll(g, half, ax)) / c; st |= (np.abs(f) > 1.0) & (np.abs(b) > 1.0) & (f * b > 0)
        self.steep = st & (R.lo - g < 1); cl = clear(R.foot_block | ~R.inb | self.steep); wet = R.water - g
        lay = [coarse((cl >= FOOT_R) & R.wfoot & ((R.slo - g >= MV.PASS_STAND) | (R.shi <= g + STEP)), g, cl), None, None]
        self.wade = np.where(wet > 54, 1 / 0.55, np.where(wet > 18, 1 / 0.75, 1.0))[k // 2::k, k // 2::k]
        if L['bridges']: d = ~np.isnan(R.deck) & R.deck_foot & R.inb & ~(R.foot_block & ~R.lowdeck & (R.lo > R.deck)); cl1 = clear(~d); lay[1] = coarse(d & (cl1 >= 4), np.nan_to_num(R.deck), cl1)
        ends = []
        if L['passages']:
            ok = np.zeros((self.ny, self.nx), bool); z = np.zeros((self.ny, self.nx), np.float32); X = R.x0 + (II + .5) * FC; Y = R.y0 + (JJ + .5) * FC
            for p in L['passages']:
                ln = np.array(p['line'], float)[:, :2]; D, S, K = line_dist(X, Y, ln); m = D <= np.maximum(p.get('w', 96) / 2.0 - FOOT_R, 0.5 * FC * K + .01); a = np.r_[0, np.cumsum(np.hypot(*np.diff(ln, axis=0).T))]
                pz = p.get('z'); e = R.at(g, ln[[0, -1], 0], ln[[0, -1], 1]).astype(float); zz = np.interp(a, [0, a[-1]], e) if pz is None else np.array(pz if isinstance(pz, list) else [pz] * len(ln), float)
                ok |= m; z = np.where(m, np.interp(S, a, zz), z); ends += [ln[i] for i in p.get('ends', [0, -1])]
            lay[2] = (ok, z, X, Y)
        self.ids = []; n = 0; P = []; layer = []
        for l, q in enumerate(lay):
            i = np.full((self.ny, self.nx), -1, np.int64)
            if q is not None: m = q[0]; c = int(m.sum()); i[m] = np.arange(n, n + c); n += c; P.append(np.stack([q[2][m], q[3][m], q[1][m]], 1)); layer.append(np.full(c, l))
            self.ids.append(i)
        self.n, self.P, self.layer, self.lay = n, np.vstack(P), np.concatenate(layer), lay; self._graph(ends)

    def _graph(self, ends):
        I, J, C = [], [], []

        def add(a, b, c): I.append(a); J.append(b); C.append(c)
        for l in range(3):
            if self.lay[l] is None: continue
            idl = self.ids[l]; z = self.lay[l][1]; wd = self.wade if l == 0 else np.ones_like(self.wade); N = {}
            for dx, dy in MOVES:
                if max(abs(dx), abs(dy)) > 1: continue
                t = shift(idl, dx, dy, -1); up = shift(z, dx, dy, 0) - z; ok = (idl >= 0) & (t >= 0); walk = ok & (up <= STEP) & (up >= -DROP); d = math.hypot(dx, dy) * FC
                if dx and dy: walk &= (shift(idl, dx, 0, -1) >= 0) & (shift(idl, 0, dy, -1) >= 0)
                N[dx, dy] = walk; cost = d * 0.5 * (wd + shift(wd, dx, dy, 1.0)); add(idl[walk], t[walk], cost[walk])
                if not (dx and dy) and l == 0: j = ok & (up > STEP) & (up <= JUMP); add(idl[j], t[j], cost[j] + 60)      # a jump costs about 0.3 s
            for dx, dy in MOVES:
                if max(abs(dx), abs(dy)) < 2: continue
                sx, sy = int(math.copysign(1, dx)), int(math.copysign(1, dy)); a = (sx, 0) if abs(dx) == 2 else (0, sy); b = (sx, sy)
                t = shift(idl, dx, dy, -1); m = N[a] & N[b] & shift(N[b], *a, False) & shift(N[a], *b, False) & (t >= 0)
                add(idl[m], t[m], (math.sqrt(5) * FC * 0.5 * (wd + shift(wd, dx, dy, 1.0)))[m])
        if self.lay[1] is not None:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    a = self.ids[0]; b = shift(self.ids[1], dx, dy, -1); up = shift(self.lay[1][1], dx, dy, 0) - self.lay[0][1]; m = (a >= 0) & (b >= 0) & (np.abs(up) <= STEP)
                    c = np.full(int(m.sum()), max(8.0, math.hypot(dx, dy) * FC)); add(a[m], b[m], c); add(b[m], a[m], c)
        self.broken_ends = []
        if ends:
            from scipy.spatial import cKDTree
            a, b = np.flatnonzero(self.layer == 2), np.flatnonzero(self.layer < 2); A, B = cKDTree(self.P[a, :2]), cKDTree(self.P[b, :2])
            for e in ends:
                i, j = a[A.query(e)[1]], b[B.query(e)[1]]; d = np.hypot(*(self.P[i, :2] - self.P[j, :2]))
                if d > 160: self.broken_ends.append([float(v) for v in e]); continue
                c = np.array([max(8.0, d) + 0.6 * abs(self.P[i, 2] - self.P[j, 2])]); i, j = np.array([i]), np.array([j]); add(i, j, c); add(j, i, c)
        self.G = coo_matrix((np.concatenate(C).astype(float), (np.concatenate(I), np.concatenate(J))), shape=(self.n, self.n)).tocsr()

    def near(self, xy, r=96.0):
        """nearest walk node (ground or deck) to a point, or -1"""
        d = np.where(self.layer < 2, np.hypot(self.P[:, 0] - xy[0], self.P[:, 1] - xy[1]) - 0.01 * self.layer, 1e9); i = int(d.argmin()); return i if d[i] <= r else -1

    def field(self, nodes, limit=np.inf):
        d, p, _ = dijkstra(self.G, directed=True, indices=np.asarray(nodes), return_predecessors=True, min_only=True, limit=limit); return d, p

    @staticmethod
    def path(pred, i):
        out = [int(i)]
        while pred[out[-1]] >= 0: out.append(int(pred[out[-1]]))
        return out[::-1]

    def _free(self, a, b):
        if self.layer[a] or self.layer[b]: return False
        p, q = self.P[a], self.P[b]; n = max(2, int(math.dist(p[:2], q[:2]) / 6) + 1); t = np.linspace(0, 1, n); x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
        i, j = ((x - self.R.x0) / FC).astype(int), ((y - self.R.y0) / FC).astype(int)
        if (self.ids[0][j, i] < 0).any() or (self.wade[j, i] > 1).any(): return False
        z = np.diff(self.lay[0][1][j, i]); return bool((z <= STEP).all() and (z >= -DROP).all())

    def pull(self, path):
        """string-pulled path: takes the 16-direction bias (up to 2.7 %) out of a length. -> (xyz points, length u)"""
        i, out, n = 0, [path[0]], 0.0
        while i < len(path) - 1:
            j, st = i + 1, 1
            while j + st < len(path) and self._free(path[i], path[j + st]): j += st; st *= 2
            while st > 1:
                st //= 2
                if j + st < len(path) and self._free(path[i], path[j + st]): j += st
            a, b = path[i], path[j]; n += math.dist(self.P[a, :2], self.P[b, :2]) if j > i + 1 else float(self.G[a, b]); out.append(b); i = j
        return self.P[out], n


# ------------------------------------------------------------------ tank
class Tank:
    """300 x 146 hull over (32 u cell, 16 headings); g3's nine circles against the distance to the nearest blocked cell"""

    def __init__(self, R):
        self.R = R; k = int(TC / R.cell); self.ny, self.nx = R.ny // k, R.nx // k; self.xs = R.x0 + (np.arange(self.nx) + .5) * TC; self.ys = R.y0 + (np.arange(self.ny) + .5) * TC
        X, Y = np.meshgrid(self.xs, self.ys); self.c = ndi.map_coordinates(R.tclear, self._ij(X, Y), order=1, mode='nearest'); jj, ii = np.nonzero(self.c >= 73)
        self.idx = np.full((16, self.ny, self.nx), -1, np.int64); xs, ys = self.xs[ii], self.ys[jj]; F = [self.free(xs, ys, HEAD[h]) for h in range(8)]; n = 0
        for h in range(16): m = F[h % 8]; self.idx[h, jj[m], ii[m]] = np.arange(n, n + m.sum()); n += int(m.sum())
        self.n = n; self.nh, self.nj, self.ni = np.nonzero(self.idx >= 0); I, J, C = [], [], []; v = self.v = np.maximum(R.surf[k // 2::k, k // 2::k], FIELD)
        for h in range(16):
            dx, dy = MOVES[h]; j, i = np.nonzero(self.idx[h] >= 0); a = self.idx[h, j, i]; b = np.full(len(i), -1, np.int64)
            q = (i + dx >= 0) & (i + dx < self.nx) & (j + dy >= 0) & (j + dy < self.ny); b[q] = self.idx[h, j[q] + dy, i[q] + dx]
            q = b >= 0; q[q] = self.free(self.xs[i[q]] + dx * TC / 2, self.ys[j[q]] + dy * TC / 2, HEAD[h]); d = math.hypot(dx, dy) * TC
            I += [a[q], b[q]]; J += [b[q], a[q]]; C += [d / v[j[q], i[q]], np.full(int(q.sum()), d / TANK_REV)]
            h2 = (h + 1) % 16; da = (HEAD[h2] - HEAD[h]) % (2 * math.pi); b = self.idx[h2, j, i]; q = b >= 0; q[q] = self.free(self.xs[i[q]], self.ys[j[q]], HEAD[h] + da / 2)
            c = np.full(int(q.sum()), math.degrees(da) / TANK_TURN); I += [a[q], b[q]]; J += [b[q], a[q]]; C += [c, c]
        self.G = coo_matrix((np.concatenate(C), (np.concatenate(I), np.concatenate(J))), shape=(n, n)).tocsr() if n else csr_matrix((1, 1))

    def _ij(self, x, y): return [(np.asarray(y) - self.R.y0) / self.R.cell - .5, (np.asarray(x) - self.R.x0) / self.R.cell - .5]

    def margin(self, x, y, yaw):
        """smallest clearance of the hull at a pose (u); below 0 = it touches (to about 4 u)"""
        x, y = np.asarray(x, float), np.asarray(y, float); c, s = np.cos(yaw), np.sin(yaw); m = np.full(x.shape, 1e9)
        for a, b, r in CIRCLES: m = np.minimum(m, ndi.map_coordinates(self.R.tclear, self._ij(x + c * a - s * b, y + s * a + c * b), order=1, mode='nearest') - r)
        return m

    def free(self, x, y, yaw): return self.margin(x, y, yaw) >= 0

    def field(self, at, yaw=0.0, r=96.0):
        """(seconds from a park to every pose, predecessors, start); None when no pose near the park is free"""
        if not self.n: return None
        d = np.hypot(self.xs[self.ni] - at[0], self.ys[self.nj] - at[1]); da = np.abs((HEAD[self.nh] - math.radians(yaw) + math.pi) % (2 * math.pi) - math.pi)
        k = np.where(d <= r, 40 * da + d, 1e9); i = int(k.argmin())
        if k[i] >= 1e9: return None
        t, p = dijkstra(self.G, directed=True, indices=i, return_predecessors=True); return t, p, i

    def grid(self, t):
        g = np.full((self.ny, self.nx), np.inf); np.minimum.at(g, (self.nj, self.ni), t); return g

    def swept(self, reach):
        """32 u cells some reachable hull pose covers"""
        out = np.zeros((self.ny, self.nx), bool); u = np.arange(-160, 161, 32.0); U, V = np.meshgrid(u, u)
        for h in range(8):
            A = np.zeros((self.ny, self.nx), bool); m = reach & (self.nh % 8 == h); A[self.nj[m], self.ni[m]] = True
            c, s = math.cos(HEAD[h]), math.sin(HEAD[h]); out |= ndi.binary_dilation(A, (np.abs(c * U + s * V) <= 158) & (np.abs(-s * U + c * V) <= 77))
        return out
