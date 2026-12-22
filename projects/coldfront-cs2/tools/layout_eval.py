"""Measures a mg_coldfront layout JSON (layout_schema.md) against docs/DECISIONS.md. Simulated: a grey-box model, nothing seen in CS2.

  python tools/layout_eval.py x.json [more.json ...] [--out DIR] [--quiet] [--fine] [--no-npz]

Writes x.eval.json (checks, tables, places to look at) and x.eval.npz (fields for layout_draw.py) beside the layout or in --out.
Exit 0 = every hard check passes, 1 = some fail, 2 = the layout cannot be measured. Several files: a comparison table is printed too.
Each check has a source: D = DECISIONS.md, R = the phase 1 research, T = this tool's own guess, a yardstick to compare layouts with.
Only D checks are hard. A layout may override limits with "targets": {"check id": value} (write the reason in "notes").
Written by Claude (AI); not hand-written.
"""
import argparse, heapq, json, math, os, sys, time
import numpy as np
from scipy import ndimage as ndi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout_core as C
from layout_core import EYE, CHEST

SPEED = 225.0                    # M4A4 out; 215 (AK) and 250 (knife) are reported too
TANK_EYE = 95.0                  # roof gun / commander over the ground
AA_UP = 60.0                     # trunnion over the ground
CONTACT = 4000.0                 # u: longer first sights are listed, not counted as a contact (r6: an AK hits 70 % at 3,000)
REACH = 160.0                    # u: 'cover in reach' of a man on foot (half a 320 street)
ORBIT_N, AA_N = 60, 120
LIMITS = {                       # (source, limit(s), text)
    'play_area': ('D', (12000, 10000), 'play area at most 12,000 x 10,000 u (aim 10,000 x 8,000)'),
    'play_area_aim': ('R', (10000, 8000), 'play area at the aim of 10,000 x 8,000 u'),
    'flag_count': ('D', 5, 'five flags'),
    'flag_radius': ('D', (300, 420), 'flag radius 300-420 u'),
    'flag_centre': ('D', 3000, 'flags within 3,000 u of the centre'),
    'flag_links': ('D', (2200, 2900), 'linked flags 2,200-2,900 u apart'),
    'base_first_flag': ('D', (2700, 3400), 'base to its first flag about 3,000 u, straight'),
    'time_fair': ('D', 0.7, 'walking times of the two sides within 0.7 s, flag by flag'),
    'open_crossing': ('D', 350, 'open crossings on foot routes at most 350 u'),
    'long_sight': ('D', 0.10, 'lines over 2,000 u rare: share of 10-degree views in which a man over 2,000 u away shows'),
    'spawn_seen': ('D', 0, 'no line into a spawn from ground outside the base, windows, enemy base or tank guns'),
    'orbit_cover': ('D', 0.45, 'cover from the orbit over at least 45 % of every flag circle, mean of the lap'),
    'orbit_spec': ('D', (3200, 3200, 60), 'orbit radius 3,200, height 3,200, 60 s'),
    'aa_count': ('D', 2, 'two neutral AA guns, one on each half'),
    'aa_distance': ('D', (1500, 3000), 'AA guns 1,500-3,000 u off centre'),
    'aa_lap': ('D', 0.95, 'each AA gun reaches at least 95 % of the lap (range 8,500, elevation 8-85 deg, free line)'),
    'aa_sky': ('D', 0, 'open sky above 25 deg all round each AA gun'),
    'racks': ('D', 0, 'a launcher rack within 700 u of every flag and base'),
    'tank_park': ('D', 0, 'each side has a tank park the hull can leave'),
    'tank_straight': ('D', 260, 'tank lanes at least 260 u clear'),
    'tank_corner': ('D', 0, 'corners: 440 u clear within 400 u of a 90-degree turn, 520 when sharper, 320 for about 60'),
    'tank_sweep': ('D', 0, 'the 300 x 146 hull sweeps every lane without touching'),
    'tank_bridge': ('D', 440, 'tank bridges at least 440 u clear'),
    'tank_slope': ('D', 30, 'tank lanes at most 30 deg (use 20)'),
    'tank_under_tank': ('D', 0, 'no tank lane under another'),
    'tank_heights': ('D', 0, 'no blocker 24-44 u high within 200 u of tank ground'),
    'tank_drop': ('D', 0, 'no drop over 24 u beside a tank lane without a 44 u parapet'),
    'foot_only': ('D', 0.35, 'tanks cover at most 35 % of an infantry-only route'),
    'flag_tank_none': ('D', 0, 'no tank enters the circle of a flag marked tank: none'),
    'budget_items': ('D', 1.0, 'estimated counts within the stop budgets'),
    'budget_tris': ('D', (4.5, 5.0, 2.5), 'estimated worst view under 4.5 M ground, 5.0 M gunship wide, 2.5 M zoomed'),
    'tank_fair': ('T', 2.0, 'tank times of the two sides within 2 s, flag by flag'),
    'tank_flag_view': ('R', 0.5, 'at most 50 % of a flag circle visible from tank ground within 2,500 u (tank: favoured exempt)'),
    'tank_loop': ('R', 1, 'a tank loop; no dead-end lanes'),
    'routes': ('R', 3, 'three separate foot routes between linked flags, each under 1.5 x the shortest'),
    'base_exits': ('R', 2, 'two ways out of each base over 90 deg apart'),
    'base_enemy_flag': ('R', 7500, 'base at least 7,500 u from the flag nearest the enemy'),
    'first_contact': ('R', (15, 28), 'first sight of the enemy within 4,000 u, 18-25 s after the start (15-28 passes)'),
    'pairs_2500': ('R', 0.05, 'under 5 % of all pairs of standing places see each other over 2,500 u'),
    'long_sight_1500': ('T', 0.25, 'share of views with a man over 1,500 u'),
    'long_sight_3000': ('T', 0.02, 'share of views with a man over 3,000 u'),
    'window_view': ('T', 3500, 'longest line from an upper window'),
    'territory': ('T', 0.8, 'safe ground of the two sides in balance (1 = equal)'),
    'unused': ('T', 0.12, 'share of the walkable ground over 400 u from any route, flag or base'),
    'vis': ('T', 0.25, 'share of buildings and props possibly visible from an average place'),
    'far_from_cover': ('T', 0.10, 'share of walkable ground over 160 u from any cover'),
}
# guessed cost per item: (LOD0 triangles, dressing props, scene objects, world meshes, fragments); buildings add 9 tris per u of wall
COST = {'building': (4000, 14, .6, 5, 10), 'ruin': (3500, 9, .3, 3, 6), 'pier': (500, 0, 0, 1, 1), 'canopy': (1500, 4, .3, 1, 2), 'walls': (900, 2, 0, 1, 2), 'fences': (1500, 3, 0, 0, 3), 'hedges': (4000, 6, 0, 0, 6), 'railcars': (9000, 3, 1, 0, 1),
        'cover': (1200, 1, 0, 0, 1), 'props': (2500, 1, .3, 0, 1), 'landmarks': (15000, 10, 2, 6, 6), 'bridge': (8000, 10, 1, 4, 6), 'bollards': (1500, 4, 0, 0, 1), 'tree': (5000, 1, 0, 0, 1)}
STOP = {'static_props': 6500, 'scene_objects': 1200, 'world_meshes': 4000, 'fragments': 12000}
AIM = {'static_props': 5000, 'scene_objects': 800, 'world_meshes': 2500, 'fragments': 8000}
BASE_TRIS = (0.45e6, 0.6e6)      # terrain and roads in view; 3D sky (ground views only)


def r1(v, n=1): return None if v is None or not np.isfinite(v) else round(float(v), n)


def P2(p): return [int(round(float(p[0]))), int(round(float(p[1])))]


def brief(v):
    """a check value in 16 letters: smallest .. largest of a table"""
    if isinstance(v, dict):
        n = [x for x in v.values() if isinstance(x, (int, float))]; return '%s..%s' % (min(n), max(n)) if n else '-' if not v else '%d entries' % len(v)
    return json.dumps(v).replace(' ', '')[:16]


def lod(d): return np.select([d < 900, d < 1800, d < 3500], [1.0, 0.45, 0.18], 0.07)


class Eval:
    def __init__(self, src, fine=False):
        self.t0 = time.time(); self.L = L = C.Layout(src); self.fine = fine; self.checks = []; self.m = {}; self.warn = L.problems(); self.times = {}
        if any('no base' in w or 'no spawns' in w or 'unknown flag' in w for w in self.warn): raise ValueError('; '.join(self.warn))
        self.R = C.Raster(L); self.lap('raster'); self.S = C.Sight(self.R); self.W = C.Walk(self.R); self.lap('walk graph'); self.T = C.Tank(self.R); self.lap('tank graph')
        if self.W.broken_ends: self.warn.append('passages whose end reaches no walkable ground: %s' % self.W.broken_ends)
        if self.R.overlaps: self.warn.append('%d pairs of buildings overlap: %s' % (len(self.R.overlaps), ', '.join('%s + %s' % o for o in self.R.overlaps[:8])))
        self.fid = [f['id'] for f in L.flags]; self.F = {f['id']: f for f in L.flags}; self.sides = ('west', 'east'); self.arr = {}
        for s in ('foot', 'sight', 'spawn', 'orbit', 'tanks', 'cover', 'vis', 'area'): getattr(self, s)(); self.lap(s)
        import layout_extra as X
        LIMITS.update({k: v for k, v in X.LIMITS.items() if k not in LIMITS}); (X.run(self) if self.L.d.get('buildings') and self.L.d.get('aa') else None); self.lap('extra')      # these checks need a whole map, not a test box
        self.table()

    def lap(self, k): self.times[k] = round(time.time() - self.t0 - sum(self.times.values()), 2)

    def check(self, cid, ok, value, note='', where=None):
        src, lim, text = LIMITS[cid]; lim = self.L.d.get('targets', {}).get(cid, lim)
        self.checks.append(dict(id=cid, ok=bool(ok), hard=src in 'DV', source=src, value=value, limit=lim, text=text, note=note, where=(where or [])[:12]))

    def lim(self, cid): return self.L.d.get('targets', {}).get(cid, LIMITS[cid][1])

    # ---------------------------------------------------------------- helpers
    def in_flag(self, f, X, Y):
        if 'poly' in f: return C.inside(X, Y, np.array(f['poly'], float))
        return np.hypot(X - f['at'][0], Y - f['at'][1]) <= f.get('r', 350)

    def base_poly(self, s):
        b = self.L.bases[s]
        if 'poly' in b: return np.array(b['poly'], float)
        p = np.array(b['spawns'], float)[:, :2]; return C.poly_of(dict(at=p.mean(0), r=float(np.hypot(*(p - p.mean(0)).T).max()) + 300))

    def base_at(self, s): b = self.L.bases[s]; return np.array(b.get('at') or np.mean(np.array(b['spawns'], float)[:, :2], 0), float)

    def grid_nodes(self, pitch, mask=None):
        """one walk node per pitch x pitch square (the one nearest its middle), layers 0 and 1"""
        W = self.W; ok = (W.layer < 2) & np.isfinite(self.tmin) & (mask if mask is not None else True); n = np.flatnonzero(ok); P = W.P[n]; o = self.L.boundary.mean(0)
        c = np.floor((P[:, :2] - o) / pitch).astype(int); d = np.hypot(*(P[:, :2] - o - (c + .5) * pitch).T); key = (c[:, 1] + 1000) * 100000 + (c[:, 0] + 1000) * 10 + W.layer[n]
        i = np.lexsort((d, key)); _, j = np.unique(key[i], return_index=True); return n[i[j]]

    # ---------------------------------------------------------------- foot times, routes, first contact
    def foot(self):
        L, W, m = self.L, self.W, self.m; lo, hi = L.boundary.min(0), L.boundary.max(0); w, h = hi - lo; a = self.lim('play_area'); b = self.lim('play_area_aim')
        self.check('play_area', w <= a[0] and h <= a[1], [int(w), int(h)]); self.check('play_area_aim', w <= b[0] and h <= b[1], [int(w), int(h)])
        self.check('flag_count', len(L.flags) == self.lim('flag_count'), len(L.flags)); q = self.lim('flag_radius')
        rad = {i: f.get('r') or int(math.sqrt(abs(C.area(np.array(f['poly'], float))) / math.pi)) for i, f in self.F.items()}
        self.check('flag_radius', all(q[0] <= v <= q[1] for v in rad.values()), rad); dc = {i: int(math.dist(f['at'], L.orbit['c'])) for i, f in self.F.items()}
        self.check('flag_centre', max(dc.values(), default=0) <= self.lim('flag_centre'), dc)
        dl = {'%s-%s' % l: int(math.dist(self.F[l[0]]['at'], self.F[l[1]]['at'])) for l in L.links}; q = self.lim('flag_links'); bad = [k for k, v in dl.items() if not q[0] <= v <= q[1]]
        self.check('flag_links', not bad, dl, 'outside: ' + ', '.join(bad) if bad else ''); self.fields = {}; self.tmin = np.full(W.n, np.inf)
        for s in self.sides:
            sp = [W.near(p) for p in L.bases[s]['spawns']]; lost = [P2(p) for p, i in zip(L.bases[s]['spawns'], sp) if i < 0]
            if lost: self.warn.append('%s spawns on no walkable ground: %s' % (s, lost))
            sp = [i for i in sp if i >= 0]
            if not sp: raise ValueError('no %s spawn stands on walkable ground' % s)
            self.fields[s] = W.field(sp); self.tmin = np.minimum(self.tmin, self.fields[s][0])
        self.fnode = {}
        for i, f in self.F.items():
            n = W.near(f['at'], 200)
            if n < 0: self.warn.append('flag %s: no walkable ground within 200 u of its centre' % i); continue
            self.fnode[i] = n; self.fields[i] = W.field([n])
        self.paths, times = {}, {}
        for a in self.sides + tuple(self.fid):
            for b in self.fid:
                if a == b or b not in self.fnode or a not in self.fields: continue
                d, p = self.fields[a]
                if not np.isfinite(d[self.fnode[b]]): self.warn.append('no way on foot from %s to flag %s' % (a, b)); times[a, b] = np.inf; continue
                if a in self.sides or (a, b) in L.links or (b, a) in L.links: xy, u = W.pull(W.path(p, self.fnode[b])); self.paths[a, b] = xy
                else: u = d[self.fnode[b]]
                times[a, b] = u / SPEED
        self.t = times; self.m['foot_s'] = {'speed': SPEED, **{'%s>%s' % k: r1(v) for k, v in times.items()}}
        self.m['foot_first_flag_s'] = {}; first = {}
        for s in self.sides:
            o = sorted((v, k[1]) for k, v in times.items() if k[0] == s); first[s] = o[0][1] if o else None
            if o: u = o[0][0] * SPEED; self.m['foot_first_flag_s'][s] = {'flag': o[0][1], 'at_215': r1(u / 215), 'at_225': r1(u / 225), 'at_250': r1(u / 250)}
        self.first = first; v = {s: int(math.dist(self.base_at(s), self.F[first[s]]['at'])) for s in self.sides if first[s]}; q = self.lim('base_first_flag')
        self.check('base_first_flag', len(v) == 2 and all(q[0] <= x <= q[1] for x in v.values()), v)
        v = {s: int(math.dist(self.base_at(s), self.F[first[o]]['at'])) for s, o in (self.sides, self.sides[::-1]) if first[o]}
        self.check('base_enemy_flag', all(x >= self.lim('base_enemy_flag') for x in v.values()), v)
        mir = dict(L.d.get('mirror') or {}); mir.update({b: a for a, b in list(mir.items())})
        if not mir:                             # pair flags by rank of time from each side
            rk = [[k for _, k in sorted((times.get((s, f), 1e9), f) for f in self.fid)] for s in self.sides]; mir = dict(zip(*rk))
        self.mirror = mir; df = {'%s/%s' % (f, mir.get(f, f)): r1(times.get(('west', f), np.inf) - times.get(('east', mir.get(f, f)), np.inf), 2) for f in self.fid}
        bad = {k: v for k, v in df.items() if v is None or abs(v) > self.lim('time_fair')}
        self.check('time_fair', not bad, df, 'seconds, west to the first flag minus east to the second' + ('; over: ' + ', '.join(bad) if bad else ''))
        self._contacts(); self._routes()

    def _contacts(self):
        W = self.W; n = self.nodes = self.grid_nodes(128 if self.fine else 160); P = self.pts = W.P[n]; E, Ch = P + (0, 0, EYE), P + (0, 0, CHEST + 14); V = self.S.matrix(E, Ch); V |= V.T; np.fill_diagonal(V, False); self.V = V
        self.D = np.hypot(P[:, None, 0] - P[None, :, 0], P[:, None, 1] - P[None, :, 1]).astype(np.float32)
        tw, te = (self.fields[s][0][n] / SPEED for s in self.sides); self.tw, self.te = tw, te; m = self.m
        with np.errstate(invalid='ignore'):
            f = np.isfinite(tw) & np.isfinite(te); saf = np.where(f, (te - tw) / np.maximum(te + tw, 1e-6), np.where(np.isfinite(tw), 1, -1)); A, B = int((saf > .35).sum()), int((saf < -.35).sum()); ba = 1 - abs(A - B) / max(A, B, 1)
        m['territory'] = {'west_safe': round(A / len(n), 3), 'east_safe': round(B / len(n), 3), 'balance': round(ba, 3), 'closer_west': round(float((tw < te).mean()), 3), 'closer_east': round(float((te < tw).mean()), 3),
                          'front_line': [P2(p) for p in P[np.abs(tw - te) < .6][:40]]}
        self.check('territory', ba >= self.lim('territory'), round(ba, 3))
        # earliest sight pairs: both sides run from their spawns; a place seen passes 'spotted' on to every place reached through it
        par = {}
        for s in self.sides:
            pred = self.fields[s][1]; own = np.full(W.n, -1); own[n] = np.arange(len(n)); out = np.full(len(n), -1); d = self.fields[s][0]
            key = {}                              # nearest sample node on the way back to the spawn, by 160 u square
            sq = np.floor(W.P[:, :2] / 160).astype(int); hk = sq[:, 0] * 100003 + sq[:, 1]
            for i in range(len(n)): key[hk[n[i]]] = i
            for i in np.flatnonzero(np.isfinite(d[n])):
                k = pred[n[i]]
                while k >= 0:
                    j = key.get(hk[k], -1)
                    if j >= 0 and j != i and d[n[j]] < d[n[i]]: out[i] = j; break
                    k = pred[k]
            par[s] = out
        i, j = np.nonzero(V & np.isfinite(tw)[:, None] & np.isfinite(te)[None]); t = np.maximum(tw[i], te[j]); keep = np.argsort(t, kind='stable'); i, j, t = i[keep], j[keep], t[keep]
        def order(tt): return np.argsort(np.where(np.isfinite(tt), tt, 1e9), kind='stable')
        m['first_sight_any_range_s'] = r1(t[0], 2) if len(t) else None; q = self.D[i, j] <= CONTACT; i, j, t = i[q], j[q], t[q]
        spot = [np.zeros(len(n), bool), np.zeros(len(n), bool)]; od = [order(tw), order(te)]; pr = [par['west'], par['east']]; con = []; k = 0
        def spread(a):
            s, p = spot[a], pr[a]
            for x in od[a]:
                if not s[x] and p[x] >= 0 and s[p[x]]: s[x] = True
        while k < len(t) and len(con) < 60:
            z = np.flatnonzero(~(spot[0][i[k:k + 200000]] & spot[1][j[k:k + 200000]]))
            if not len(z): k += 200000; continue
            k += int(z[0]); a, b = int(i[k]), int(j[k]); con.append(dict(t_s=r1(t[k], 2), west=P2(P[a]), east=P2(P[b]), dist=int(self.D[a, b]), west_s=r1(tw[a]), east_s=r1(te[b])))
            near = (self.D[a] < 400) & (np.abs(tw - tw[a]) < 2); spot[0] |= near; spot[0][a] = True; spot[1] |= (self.D[b] < 400) & (np.abs(te - te[b]) < 2); spot[1][b] = True; spread(0); spread(1)
        self.contacts = con; m['first_contacts'] = con[:20]; v = con[0]['t_s'] if con else None; q = self.lim('first_contact')
        self.check('first_contact', v is not None and q[0] <= v <= q[1], v, 'at %s u' % con[0]['dist'] if con else 'the sides never see each other', con[:1])
        self.arr.update(pts=P, tw=tw, te=te, spotted_w=spot[0], spotted_e=spot[1])

    def _routes(self):
        W = self.W; out = {}; self.alt = {}; K = 1.5; jobs = [(a, b) for a, b in self.L.links] + [(s, self.first[s]) for s in self.sides if self.first[s]]
        for a, b in jobs:
            if a not in self.fields or b not in self.fields or a == b: continue
            da, db = self.fields[a][0], self.fields[b][0]; tgt = self.fnode[b]; best = da[tgt]
            if not np.isfinite(best): out['%s-%s' % (a, b)] = {'count': 0}; continue
            nodes = np.flatnonzero(da + db <= K * best + 64); inv = np.full(W.n, -1); inv[nodes] = np.arange(len(nodes)); G = W.G[nodes][:, nodes]; P = W.P[nodes, :2]
            starts = inv[[self.fnode[a]]] if a in self.fnode else inv[np.flatnonzero((da == 0) & (da + db <= K * best + 64))]; starts = starts[starts >= 0]; free = np.ones(len(nodes), bool); got = []; pa = P[starts].mean(0); pb = W.P[tgt, :2]
            while len(got) < 6:
                H = G.copy(); H.data[~free[H.indices]] = np.inf; H.data[np.repeat(~free, np.diff(H.indptr))] = np.inf
                d, p, _ = C.dijkstra(H, directed=True, indices=starts, return_predecessors=True, min_only=True, limit=K * best + 1); e = int(inv[tgt])
                if not np.isfinite(d[e]): break
                q = P[W.path(p, e)]; got.append((float(d[e]) / SPEED, q)); s = q[::4]; s = s[(np.hypot(*(s - pa).T) > 500) & (np.hypot(*(s - pb).T) > 500)]
                if not len(s): s = q[len(q) // 2][None]
                from scipy.spatial import cKDTree
                free &= cKDTree(s).query(P, distance_upper_bound=175)[0] > 170
            self.alt[a, b] = [q for _, q in got]; out['%s-%s' % (a, b)] = {'count': len(got), 'seconds': [r1(t) for t, _ in got]}
        self.m['routes'] = out; lk = {'%s-%s' % l: out.get('%s-%s' % l, {}).get('count', 0) for l in self.L.links}
        self.check('routes', lk and min(lk.values()) >= self.lim('routes'), lk, 'separate = 170 u apart outside 500 u of the ends'); ex = {}
        for s in self.sides:                  # directions in which walkers leave a 1,200 u ring round the base
            b = self.base_at(s); d = self.fields[s][0]; k = np.flatnonzero(np.isfinite(d) & (np.abs(np.hypot(*(W.P[:, :2] - b).T) - 1200) < 24)); th = np.degrees(np.arctan2(W.P[k, 1] - b[1], W.P[k, 0] - b[0])) % 360
            straight = d[k] < 1200 * 1.35; h = np.zeros(72, bool); h[(th[straight] / 5).astype(int) % 72] = True; ga = np.flatnonzero(h) * 5
            wide = max((min(abs(x - y), 360 - abs(x - y)) for x in ga for y in ga), default=0); lab, c = ndi.label(np.r_[h, h]); c = max(1, len(set(lab[:72][h])) - (1 if h[0] and h[-1] and not h.all() else 0)) if h.any() else 0
            ex[s] = {'spread_deg': int(wide), 'openings': int(c)}
        self.m['base_exits'] = ex; self.check('base_exits', all(v['spread_deg'] >= 90 for v in ex.values()), ex, 'ring at 1,200 u, reached with under 35 % detour')

    # ---------------------------------------------------------------- sight lines
    def sight(self):
        P, V, D, m = self.pts, self.V, self.D, self.m; n = len(P); L = self.L; res = {'points': n, 'pitch': 128 if self.fine else 160}; ang = np.arctan2(P[None, :, 1] - P[:, None, 1], P[None, :, 0] - P[:, None, 0]); sec = ((np.degrees(ang) % 360) / 10).astype(np.int64) % 36
        far = np.zeros((n, 36), np.float32); i, j = np.nonzero(V); np.maximum.at(far, (i, sec[i, j]), D[i, j]); self.far = far; tot = n * (n - 1)
        for x in (1500, 2000, 2500, 3000):
            k = V & (D > x); res['over_%d' % x] = {'view_share': round(float((far > x).mean()), 4), 'pair_share': round(float(k.sum() / tot), 4), 'share_of_seen': round(float(k.sum() / max(1, V.sum())), 4), 'points_with_one': round(float(k.any(1).mean()), 3)}
        res['median_view_u'] = int(np.median(far[far > 0])) if (far > 0).any() else 0; res['view_histogram'] = {'edges': list(range(0, 6001, 500)), 'share': [round(float(v), 4) for v in np.histogram(np.minimum(far, 5999), np.arange(0, 6001, 500))[0] / far.size]}
        k = np.flatnonzero((V & (D > 1500)).ravel()); k = k[np.argsort(-D.ravel()[k], kind='stable')][:60000]; top = []
        for q in k:
            a, b = divmod(int(q), n)
            if all(min(math.dist(P[a, :2], x) + math.dist(P[b, :2], y), math.dist(P[b, :2], x) + math.dist(P[a, :2], y)) > 900 for x, y, _ in top): top.append((P[a, :2], P[b, :2], float(D[a, b])))
            if len(top) >= 12: break
        res['longest'] = [dict(a=P2(a), b=P2(b), u=int(u)) for a, b, u in top]; self.longest = top
        v = res['over_2000']['view_share']; self.check('long_sight', v <= self.lim('long_sight'), v, 'the word in DECISIONS is "rare"; the 10 % is this tool\'s', res['longest'][:6])
        for x in (1500, 3000): v = res['over_%d' % x]['view_share']; self.check('long_sight_%d' % x, v <= self.lim('long_sight_%d' % x), v)
        v = res['over_2500']['pair_share']; self.check('pairs_2500', v <= self.lim('pairs_2500'), v)
        fl = {}; self.arr['long_share'] = (far > 2000).mean(1); self.arr['long_max'] = far.max(1)
        for i, f in self.F.items():
            q = self.in_flag(f, P[:, 0], P[:, 1])
            if not q.any(): continue
            out = ~q; k = V[np.ix_(out, q)]; d = D[np.ix_(out, q)]; fl[i] = {'seen_from_over_1500': round(float((k & (d > 1500)).any(1).mean()), 3), 'seen_from_over_2000': round(float((k & (d > 2000)).any(1).mean()), 3),
                     'views_over_2000': round(float((far[q] > 2000).mean()), 3), 'longest': int((d * k).max()) if k.any() else 0}
        res['flags'] = fl; w = np.array([x[:3] for x in self.R.windows]).reshape(-1, 3); wt = {'windows': len(w)}
        if len(w):
            k = self.S.matrix(w, P + (0, 0, CHEST + 14)); d = np.hypot(w[:, None, 0] - P[None, :, 0], w[:, None, 1] - P[None, :, 1]); mx = (k * d).max(1); o = np.argsort(-mx)
            wt.update({'over_%d' % x: round(float((mx > x).mean()), 3) for x in (1500, 2000, 3000)}, longest=int(mx.max()), mean_seen_share=round(float(k.mean()), 4), worst=[]); seen = set()
            for i in o:
                b = L['buildings'][self.R.windows[i][3]]['id']
                if b not in seen: seen.add(b); q = int((k[i] * d[i]).argmax()); wt['worst'].append(dict(building=b, at=P2(w[i]), sees=P2(P[q]), u=int(mx[i])))
                if len(seen) >= 8: break
            self.check('window_view', mx.max() <= self.lim('window_view'), int(mx.max()), '', wt['worst'][:4])
        res['upper_windows'] = wt; m['sight'] = res

    # ---------------------------------------------------------------- spawns
    def spawn(self):
        L, P, m = self.L, self.pts, self.m; tg = self.T; self.tank = {}; reach = np.zeros(max(tg.n, 1), bool)
        for i, q in enumerate(L['tank_parks']):
            f = tg.field(q['at'], q.get('yaw', 0))
            if f is None: self.warn.append('tank park %s: the hull does not fit there' % q.get('id', i)); continue
            self.tank.setdefault(q.get('side', 'neutral'), []).append(f + (q,)); reach |= np.isfinite(f[0])
        self.reach = reach; g = tg.grid(np.where(reach, 0, np.inf)) if tg.n else np.full((tg.ny, tg.nx), np.inf); self.rg = np.isfinite(g); j, i = np.nonzero(self.rg); k = (i % 4 == 1) & (j % 4 == 1); j, i = j[k], i[k]
        x, y = tg.xs[i], tg.ys[j]; self.tpts = np.stack([x, y, self.R.at(self.R.tz, x, y)], 1); res = {}; bad = []; polys = {s: self.base_poly(s) for s in self.sides}; tot = 0
        win = np.array([w[:3] for w in self.R.windows]).reshape(-1, 3)
        for s in self.sides:
            sp = np.array(L.bases[s]['spawns'], float)[:, :2]; z = self.R.height(sp[:, 0], sp[:, 1]); Q = np.vstack([np.c_[sp, z + CHEST], np.c_[sp, z + EYE]]); o = self.sides[1 - self.sides.index(s)]; r = {}
            own = lambda A: C.inside(A[:, 0], A[:, 1], polys[s]) if len(A) else np.zeros(0, bool); en = C.inside(P[:, 0], P[:, 1], polys[o])
            for name, A in (('ground', P[~own(P) & ~en] + (0, 0, EYE)), ('enemy_base', P[en] + (0, 0, EYE)), ('windows', win[~own(win)]), ('tank_guns', self.tpts[~own(self.tpts)] + (0, 0, TANK_EYE)),
                            ('aa_guns', np.array([[*a['at'], float(self.R.height(*a['at'])) + AA_UP] for a in L['aa']]).reshape(-1, 3))):
                k = self.S.matrix(A, Q); k = k[:, :len(sp)] | k[:, len(sp):]; d = np.hypot(A[:, None, 0] - sp[None, :, 0], A[:, None, 1] - sp[None, :, 1]) if len(A) else np.zeros((0, len(sp))); a = k.any(1); r[name] = {'places': int(a.sum()), 'spawns_seen': int(k.any(0).sum()), 'longest': int((k * d).max()) if k.any() else 0}
                if name != 'aa_guns': tot += int(a.sum())
                if k.any(): h = np.argsort(-k.sum(1) * 1e5 - (k * d).max(1))[:3]; r[name]['worst'] = [P2(A[q]) for q in h if a[q]]; bad += [dict(side=s, by=name, at=P2(A[q]), spawns=int(k[q].sum())) for q in h if a[q]]
            q = own(P); r['base_ground_seen_from_enemy_base'] = round(float(self.V[np.ix_(en, q)].any(0).mean()), 3) if q.any() and en.any() else 0.0; r['base_ground_seen_from_over_1500'] = round(float((self.V[:, q] & (self.D[:, q] > 1500)).any(0).mean()), 3) if q.any() else 0.0
            res[s] = r
        m['spawn_exposure'] = res; self.check('spawn_seen', tot <= self.lim('spawn_seen'), tot, 'places outside the base polygon with a line to a spawn point (feet + 40 or + 64)', sorted(bad, key=lambda b: -b['spawns'])[:8])

    # ---------------------------------------------------------------- gunship and AA
    def orbit(self):
        L, R, W = self.L, self.R, self.W; O = L.orbit_points(ORBIT_N); res = {}; self.flag_pts = {}
        for i, f in self.F.items():
            ok = self.in_flag(f, W.P[:, 0], W.P[:, 1]) & np.isfinite(self.tmin); n = np.flatnonzero(ok); c = ((W.P[n, 0] - R.x0) // 16 + (W.P[n, 1] - R.y0) // 16).astype(int); n = n[c % 2 == 0]; self.flag_pts[i] = n
            if not len(n): res[i] = {'cover': 0.0, 'roof': 0.0}; continue
            p = W.P[n]; up = W.layer[n] < 2; k = self.S.matrix(O, p + (0, 0, CHEST)) | self.S.matrix(O, p + (0, 0, EYE)); k[:, ~up] = False
            sh = R.at(R.shi, p[:, 0], p[:, 1]); sl = R.at(R.slo, p[:, 0], p[:, 1]); roof = ((sl < 1e8) & (sl >= p[:, 2] + 70) & (sh > p[:, 2] + 70)) | ~up; lap = 1 - k.mean(1); res[i] = {'cover': round(float(1 - k.mean()), 3), 'roof': round(float(roof.mean()), 3), 'worst_moment': round(float(lap.min()), 3), 'best_moment': round(float(lap.max()), 3), 'always_open': round(float(k.all(0).mean()), 3)}
        self.m['orbit_cover'] = res; low = [i for i, v in res.items() if v['cover'] < self.lim('orbit_cover')]; self.check('orbit_cover', not low, {i: v['cover'] for i, v in res.items()}, 'under: ' + ', '.join(low) if low else '')
        o = L.orbit; self.check('orbit_spec', (o['r'], o['h'], o['lap']) == tuple(self.lim('orbit_spec')), [o['r'], o['h'], o['lap']])
        A = L.orbit_points(AA_N); aa = {}; az = np.arange(72) * math.pi / 36
        for g in L['aa']:
            e = np.array([*g['at'], float(R.height(*g['at'])) + g.get('up', AA_UP)]); d = A - e; h = np.hypot(d[:, 0], d[:, 1]); sl = np.linalg.norm(d, axis=1); el = np.degrees(np.arctan2(d[:, 2], h)); inr = sl <= 8500; ela = (el >= 8) & (el <= 85); los = self.S.matrix(e[None], A)[0]
            far = 5000.0; q = e + np.stack([np.cos(az) * far, np.sin(az) * far, np.full(72, math.tan(math.radians(25)) * far)], 1); sky = self.S.matrix(e[None], q)[0]
            aa[g['id']] = {'at': P2(g['at']), 'off_centre': int(math.dist(g['at'], o['c'])), 'lap_share': round(float((inr & ela & los).mean()), 3), 'in_range': round(float(inr.mean()), 3), 'elevation_ok': round(float(ela.mean()), 3), 'free_line': round(float(los.mean()), 3),
                           'elevation_deg': [r1(el.min()), r1(el.max())], 'slant': [int(sl.min()), int(sl.max())], 'sky_blocked_deg': int((~sky).sum() * 5), 'blocked_at_azimuth': [int(a) for a in np.degrees(az[~sky])][:12]}
        self.m['aa'] = aa; ax = self.base_at('east') - self.base_at('west'); mid = (self.base_at('east') + self.base_at('west')) / 2; side = [float((np.array(g['at'], float) - mid) @ ax) for g in L['aa']]
        n = self.lim('aa_count'); self.check('aa_count', len(aa) == n and (min(side, default=1) < 0 < max(side, default=-1)), len(aa), 'halves by the base-to-base axis'); q = self.lim('aa_distance'); v = {k: a['off_centre'] for k, a in aa.items()}; self.check('aa_distance', bool(v) and all(q[0] <= x <= q[1] for x in v.values()), v)
        v = {k: a['lap_share'] for k, a in aa.items()}; self.check('aa_lap', bool(v) and min(v.values()) >= self.lim('aa_lap'), v); v = {k: a['sky_blocked_deg'] for k, a in aa.items()}; self.check('aa_sky', bool(v) and max(v.values()) <= self.lim('aa_sky'), v, 'degrees of the horizon blocked at 25 deg')
        miss = [i for i, f in self.F.items() if not any(math.dist(k['at'], f['at']) <= 700 for k in L['racks'])] + [s for s in self.sides if not any(math.dist(k['at'], self.base_at(s)) <= 1200 for k in L['racks'])]
        self.check('racks', not miss, len(L['racks']), 'none near: ' + ', '.join(miss) if miss else '')

    # ---------------------------------------------------------------- tanks
    def tanks(self):
        L, R, T, m = self.L, self.R, self.T, self.m; ok = all(s in self.tank for s in self.sides); self.check('tank_park', ok, {s: len(self.tank.get(s, [])) for s in self.sides}, '' if ok else 'the other tank checks mean little until both parks work'); tt = {}
        for s in self.sides:
            for f in self.tank.get(s, []):
                t = T.grid(f[0])
                for i, g in self.F.items():
                    a = self.in_flag(g, T.xs[None], T.ys[:, None]); v = float(t[a].min()) if a.any() else np.inf; k = '%s>%s' % (s, i)
                    if k not in tt or v < tt[k][0]: d = np.where(np.isfinite(t), np.hypot(T.xs[None] - g['at'][0], T.ys[:, None] - g['at'][1]), 1e9); tt[k] = (v, int(d.min()))
        m['tank_s'] = {k: {'to_circle_s': r1(v), 'closest_u': d} for k, (v, d) in tt.items()}
        if ok:
            df = {}; g = lambda s, f: tt.get('%s>%s' % (s, f), (np.inf, 0))[0]
            for f in self.fid:
                a, b = g('west', f), g('east', self.mirror.get(f, f)); df['%s/%s' % (f, self.mirror.get(f, f))] = 0.0 if a == b == np.inf else r1(a - b, 1)
            self.check('tank_fair', all(v is not None and abs(v) <= self.lim('tank_fair') for v in df.values()), df, 'seconds, west minus east; turning counted on the spot, no acceleration')
        else: self.check('tank_fair', False, None, 'no tank times without a working park on each side')
        none = [i for i, f in self.F.items() if f.get('tank') == 'none' and any(np.isfinite(tt.get('%s>%s' % (s, i), (np.inf,))[0]) for s in self.sides)]; self.check('flag_tank_none', not none, none)
        self._lanes(); sw = T.swept(self.reach) if T.n else np.zeros((T.ny, T.nx), bool); self.swept = sw; m['tank_ground_share'] = round(float(sw.sum() * C.TC ** 2 / max(1.0, abs(C.area(L.boundary)))), 3); io = {}
        for r in L['foot_routes']:
            if not r.get('infantry_only'): continue
            q, s = C.resample(r['line'], 32); i = np.clip(((q[:, 0] - R.x0) / 32).astype(int), 0, T.nx - 1); j = np.clip(((q[:, 1] - R.y0) / 32).astype(int), 0, T.ny - 1); c = sw[j, i]; lab, n = ndi.label(c); run = max((int((lab == k).sum()) * 32 for k in range(1, n + 1)), default=0); io[r['id']] = {'covered': round(float(c.mean()), 3), 'longest_run_u': run}
        m['infantry_only'] = io; bad = [k for k, v in io.items() if v['covered'] > self.lim('foot_only')]; self.check('foot_only', not bad, {k: v['covered'] for k, v in io.items()}, 'tanks drive along: ' + ', '.join(bad) if bad else '')
        fv = {}; te = self.tpts + (0, 0, TANK_EYE)
        for i, n in self.flag_pts.items():
            if not len(n) or not len(te): fv[i] = {'visible': 0.0}; continue
            c = np.array(self.F[i]['at'], float); d = np.hypot(*(te[:, :2] - c).T); A = te[d < 2500]; n = n[::max(1, len(n) // 400)]
            if not len(A): fv[i] = {'visible': 0.0}; continue
            p = self.W.P[n] + (0, 0, CHEST + 14); k = self.S.matrix(A, p) & (self.W.layer[n] < 2)[None]; b = int(k.sum(1).argmax()); fv[i] = {'visible': round(float(k.any(0).mean()), 3), 'best_single_place': P2(A[b]), 'from_there': round(float(k[b].mean()), 3)}
        m['flag_from_tank_ground'] = fv; bad = [i for i, v in fv.items() if v['visible'] > self.lim('tank_flag_view') and self.F[i].get('tank') != 'favoured']; self.check('tank_flag_view', not bad, {i: v['visible'] for i, v in fv.items()}, 'over: ' + ', '.join(bad) if bad else '')

    def _lanes(self):
        L, R, T = self.L, self.R, self.T; lanes = [dict(id=r['id'], line=r['line'], loop=r.get('loop')) for r in L['tank_routes']] + [dict(id=r['id'], line=r['line'], road=True) for r in L['roads'] if r.get('tank')]; self.lanes = lanes; out = {}; nar, cor, sweep, slo, drop = [], [], [], [], []; free = ~R.tank_block
        D8 = np.arange(0, 640, 4.0)
        for ln in lanes:
            line = [p[:2] for p in ln['line']]
            if ln.get('loop'):                        # start a loop in the middle of its longest side, so its first corner is measured too
                line = line[:-1] if math.dist(line[0], line[-1]) < 1 else line; k = max(range(len(line)), key=lambda q: math.dist(line[q], line[(q + 1) % len(line)])); o = line[k + 1:] + line[:k + 1]
                a = [(o[-1][q] + o[0][q]) / 2 for q in (0, 1)]; line = [a] + o + [a]
            p, s = C.resample(line, 32)
            if len(p) < 3: continue
            ker = np.ones(11) / 11; pad = np.pad(p, ((5, 5), (0, 0)), mode='edge')
            if ln.get('loop'): pad = np.vstack([p[-6:-1], p, p[1:6]])
            sm = np.stack([np.convolve(pad[:, a], ker, 'valid') for a in (0, 1)], 1); g = np.gradient(sm, axis=0); yaw = np.arctan2(g[:, 1], g[:, 0]); loc = np.gradient(p, axis=0); loc /= np.maximum(np.hypot(*loc.T), 1e-6)[:, None]; nrm = np.stack([-loc[:, 1], loc[:, 0]], 1); W2 = []
            for sg in (1, -1):
                X, Y = (p[:, a:a + 1] + sg * nrm[:, a:a + 1] * D8[None] for a in (0, 1)); b = ~R.at(free, X, Y); W2.append(np.where(b.any(1), D8[b.argmax(1)], D8[-1]))
            w = W2[0] + W2[1]; mg = T.margin(sm[:, 0], sm[:, 1], yaw); edge = np.ones(len(p), bool)
            if ln.get('road') : edge = (s > 160) & (s < s[-1] - 160)      # a road's ends join other roads; the hull starts past the join
            dz = R.at(R.tz, p[:, 0], p[:, 1]); sl = np.degrees(np.arctan(np.abs(dz[2:] - dz[:-2]) / 64)); e = {'length': int(s[-1]), 'narrowest': int(w[edge].min()) if edge.any() else None, 'hull_margin': r1(mg[edge].min()) if edge.any() else None, 'steepest_deg': r1(sl.max())}
            i = np.flatnonzero(edge & (w < self.lim('tank_straight'))); nar += [dict(lane=ln['id'], at=P2(p[q]), clear=int(w[q])) for q in i[::4]]; i = np.flatnonzero(edge & (mg < -4)); sweep += [dict(lane=ln['id'], at=P2(sm[q]), overlap=int(-mg[q])) for q in i[::4]]
            i = np.flatnonzero(sl > self.lim('tank_slope')); slo += [dict(lane=ln['id'], at=P2(p[q + 1]), deg=r1(sl[q])) for q in i[::4]]
            # turns: heading change over 300 u
            a = np.arctan2(loc[:, 1], loc[:, 0]); k = 5; n = len(p); turn = np.zeros(n)
            for q in range(1, n - 1): u = a[max(0, q - k)]; v = a[min(n - 1, q + k)]; turn[q] = abs(math.degrees((v - u + math.pi) % (2 * math.pi) - math.pi))
            q = 0; e['turns'] = []
            while q < n:
                if turn[q] < 35: q += 1; continue
                z = q
                while z < n and turn[z] >= 35: z += 1
                t = float(turn[q:z].max()); mid = (q + z) // 2; need = 520 if t > 105 else 440 if t > 68 else 320; h = (np.abs(s - s[mid]) <= 400) & edge; got = int(w[h].min()) if h.any() else 0; e['turns'].append(dict(at=P2(p[mid]), deg=int(t), need=need, clear=got))
                if got < need - 8: cor.append(dict(lane=ln['id'], at=P2(p[mid]), deg=int(t), need=need, clear=got))
                q = z
            for sg, wd in ((1, W2[0]), (-1, W2[1])):      # what stopped the sideways look: a drop?
                x, y = p[:, 0] + sg * nrm[:, 0] * (wd + 8), p[:, 1] + sg * nrm[:, 1] * (wd + 8); x2, y2 = p[:, 0] + sg * nrm[:, 0] * (wd + 24), p[:, 1] + sg * nrm[:, 1] * (wd + 24); par = R.at(np.maximum(R.lo, np.where(R.shi > -1e8, R.shi, -1e9)), x, y) - dz; rail = [~np.isnan(R.at(R.deck, u, v)) & ~R.at(R.deck_foot, u, v).astype(bool) for u, v in ((p[:, 0] + sg * nrm[:, 0] * (wd + k), p[:, 1] + sg * nrm[:, 1] * (wd + k)) for k in range(0, 41, 4))]; par = np.where(np.any(rail, 0), 60, par); dn = dz - np.minimum(R.at(R.ground, x, y), R.at(R.ground, x2, y2)); wl = R.at(R.lo, x2, y2) - dz
                on = ~np.isnan(R.at(R.deck, p[:, 0], p[:, 1])); i = np.flatnonzero((wd < 280) & R.at(R.edge | ~np.isnan(R.deck), x, y) & (dn > 24) & (par < 40) & (wl < 40)); drop += [dict(lane=ln['id'], at=P2((x[q], y[q])), drop=int(dn[q])) for q in i[::6]]
            v = np.maximum(R.at(R.surf, p[:, 0], p[:, 1]), C.FIELD); e['drive_s'] = r1(float((32 / v).sum()) + sum(t['deg'] for t in e['turns']) / C.TANK_TURN); out[ln['id']] = e
        self.m['tank_lanes'] = out; self.check('tank_straight', bool(lanes) and not nar, min((v['narrowest'] for v in out.values() if v['narrowest'] is not None), default=None), 'clear width across the lane, to 8 u', nar); self.check('tank_corner', not cor, len(cor), 'narrowest clear width within 400 u of the turn; also covers "corner to gate 400"', cor)
        self.check('tank_sweep', not sweep, len(sweep), 'hull on the lane with corners rounded over 350 u', sweep); self.check('tank_slope', not slo, max((v['steepest_deg'] for v in out.values()), default=0), '', slo); self.check('tank_drop', not drop, len(drop), '', drop)
        br = {b['id']: int(b.get('w', 440) - 24) for b in L['bridges'] if b.get('tank')}; one = {b['id'] for b in L['bridges'] if b.get('oneway')}; self.check('tank_bridge', all(v >= (260 if k in one else self.lim('tank_bridge') - 24) for k, v in br.items()), br, 'inside the parapets; w 440 passes; one-way bridges need 260 (%s)' % ', '.join(sorted(one))); cr = []
        dk = ~np.isnan(R.deck) & R.deck_tank
        for ln in lanes:
            p, _ = C.resample(ln['line'], 32); i = np.flatnonzero(R.at(dk, p[:, 0], p[:, 1]))
            for b in L['bridges']:
                if not b.get('tank'): continue
                a = np.array(b['line'], float); d, _, _ = C.line_dist(p[:, 0], p[:, 1], a); q = np.flatnonzero(d < b.get('w', 440) / 2 - 30); v = a[-1][:2] - a[0][:2]; v = v / np.hypot(*v)
                if len(q) > 2: u = p[q[-1]] - p[q[0]]; u = u / max(1e-6, np.hypot(*u)); cr += [dict(lane=ln['id'], bridge=b['id'], at=P2(p[q[0]]))] if abs(u @ v) < .6 else []
        self.check('tank_under_tank', not cr, len(cr), '', cr)
        near = ndi.distance_transform_edt(~self.rg) * C.TC <= 200 + 73; bad = []
        for it in R.items:
            o = it['o']; h = it.get('h', 0)
            if it['kind'] in ('walls', 'fences', 'hedges', 'cover', 'props', 'railcars') and 24 < h < 44 and o.get('solid') is not False:
                q = it['poly'] if 'poly' in it else C.resample(it['line'], 64)[0]; i = np.clip(((q[:, 0] - R.x0) / 32).astype(int), 0, T.nx - 1); j = np.clip(((q[:, 1] - R.y0) / 32).astype(int), 0, T.ny - 1)
                if near[j, i].any(): bad.append(dict(item=o.get('id'), h=h, at=P2(q[0])))
        self.check('tank_heights', not bad, len(bad), '', bad)
        loops = [r['id'] for r in L['tank_routes'] if r.get('loop')]; ends = []; E = [(r['id'], np.array(p[:2], float)) for r in L['roads'] if r.get('tank') for p in (r['line'][0], r['line'][-1])]
        for i, p in E:
            oth = [C.line_dist(p[:1], p[1:2], r['line'])[0][0] for r in L['roads'] + L['bridges'] if r.get('tank') and r['id'] != i] + [math.dist(p, q['at']) - 300 for q in L['tank_parks'] + L['repair']]
            r = next(r for r in L['roads'] if r['id'] == i); closed = math.dist(r['line'][0][:2], r['line'][-1][:2]) < 100
            if not closed and min(oth, default=1e9) > 320: ends.append(dict(road=i, at=P2(p)))
        self.check('tank_loop', bool(loops) and not ends, len(loops), '%d dead-end tank roads' % len(ends) if ends else '', ends)

    # ---------------------------------------------------------------- cover on the routes
    def cover(self):
        R, W, L = self.R, self.W, self.L; k = 13; top = np.maximum(R.lo, np.where((R.shi > R.ground) & (R.slo < R.ground + 60), R.shi, -1e9)); hi = (ndi.maximum_filter(np.where(R.lo - R.ground > 14, top, R.ground), size=3) - R.ground >= 44) | ((R.slo - R.ground < 160) & (R.shi > R.ground + 60))
        relief = ndi.maximum_filter(R.ground, size=k) - R.ground >= 44; cov = hi | relief; self.dcov = d = ndi.distance_transform_edt(~cov) * R.cell; self.Rcov = cov; far = lambda x, y: R.at(d, x, y)
        n = np.flatnonzero((W.layer < 2) & np.isfinite(self.tmin)); v = far(W.P[n, 0], W.P[n, 1]); res = {'mean_u': int(v.mean()), 'share_over_160': round(float((v > REACH).mean()), 4), 'share_over_300': round(float((v > 300).mean()), 4), 'worst': []}; o = np.argsort(-v, kind='stable'); got = []
        for i in o[:200000:7]:
            p = W.P[n[i], :2]
            if v[i] < REACH: break
            if all(math.dist(p, q) > 900 for q in got): got.append(p); res['worst'].append(dict(at=P2(p), cover_u=int(v[i])))
            if len(got) >= 8: break
        rows = []; runs = {}
        lines = {'%s>%s' % a: p[:, :2] for a, p in self.paths.items()}; lines.update({r['id']: np.array(r['line'], float)[:, :2] for r in L['foot_routes']})
        for name, ln in lines.items():
            p, s = C.resample(ln, 16); x = far(p[:, 0], p[:, 1]) > REACH; und = R.at((R.slo < 1e8), p[:, 0], p[:, 1]); x &= ~und; lab, c = ndi.label(x); best = 0
            for q in range(1, c + 1):
                z = np.flatnonzero(lab == q); u = s[z[-1]] - s[z[0]] + 2 * REACH; best = max(best, u)
                if u > self.lim('open_crossing') + 16: rows.append(dict(route=name, a=P2(p[z[0]]), b=P2(p[z[-1]]), u=int(u)))
            runs[name] = int(best)
        rows.sort(key=lambda r: -r['u']); uniq = []
        for r in rows:
            if all(math.dist(r['a'], q['a']) > 300 and math.dist(r['a'], q['b']) > 300 for q in uniq): uniq.append(r)
        res['crossings'] = {'per_route': runs, 'over_limit': uniq[:20]}; self.m['cover'] = res; self.crossings = uniq
        self.check('open_crossing', not rows, max(runs.values(), default=0), '%d places; cover = 44+ u high (or a 44 u bank) within 160 u of the path, so runs under 336 u read 0' % len(uniq), uniq); self.check('far_from_cover', res['share_over_160'] <= self.lim('far_from_cover'), res['share_over_160'], '', res['worst'][:5])

    # ---------------------------------------------------------------- vis proxy and budget
    def vis(self):
        R, L = self.R, self.L; pts, own, tris, cnt = [], [], [], dict(static_props=0.0, scene_objects=0.0, world_meshes=0.0, fragments=0.0); kinds = {}
        for it in R.items:
            k = it['kind']; o = it['o']; c = COST.get(k, COST['props']); h = it.get('h', 100); kinds[k] = kinds.get(k, 0) + 1; mul = 1.0
            if k == 'building': p = it['poly']; per = float(np.hypot(*(p - np.roll(p, 1, 0)).T).sum()); t = c[0] + 9 * per; mul = 1.6 if o.get('enter') else 1.0; q = [(*(v * .97 + C.centroid(p) * .03), it['z'] + f * h) for v in p for f in (.5, 1.02)] + [(*C.centroid(p), it['top'] + 4)]
            elif k == 'ruin': p = it['poly']; t = c[0] + 9 * sum(float(np.hypot(*np.diff(np.array(w['line'], float), axis=0).T).sum()) for w in o['ruin']['walls']); q = [(*v, it['z'] + w['h'] + 4) for w in o['ruin']['walls'] for v in w['line']] + [(*C.centroid(p), it['z'] + 40)]
            elif 'line' in it: ln = C.resample(it['line'], 400)[0]; mul = max(1.0, len(ln) - 1.0); t = c[0] * mul; q = [(*v, it['z'] + h + 4) for v in ln]; q = [(a, b, float(R.height(a, b)) + h + 4) for a, b, _ in q] if k != 'bridge' else q
            elif k == 'bollards': t = c[0]; q = [(*it['pts'][len(it['pts']) // 2], it['z'] + h)]
            else: p = C.centroid(it['poly']); t = float(o.get('tris', c[0])); q = [(*p, it['z'] + h * f) for f in (.5, 1.02)]
            i = len(tris); tris.append(t + 1500 * c[1] * mul); pts += q; own += [i] * len(q); cnt['static_props'] += c[1] * mul; cnt['scene_objects'] += c[2] * mul; cnt['world_meshes'] += c[3] * mul; cnt['fragments'] += c[4] * mul
        roadu = sum(float(np.hypot(*np.diff(np.array(r['line'], float)[:, :2], axis=0).T).sum()) for r in L['roads']); cnt['static_props'] += roadu / 60; cnt['fragments'] += roadu / 40; cnt['world_meshes'] += roadu / 500 + 150; A = abs(C.area(L.boundary)) / 1e6; m = {'items': kinds, 'per_million_u2': {k: r1(v / A, 1) for k, v in dict(cnt, buildings=kinds.get('building', 0)).items()}, 'estimate': {k: int(v) for k, v in cnt.items()}, 'aim': AIM, 'stop': STOP}
        rat = {k: round(cnt[k] / STOP[k], 2) for k in STOP}; self.check('budget_items', max(rat.values()) <= self.lim('budget_items'), rat, 'share of the stop budget; dressing per item is a guess (COST)'); m['total_lod0_mtris'] = r1(sum(tris) / 1e6, 2)
        if tris:
            pts, own, tris = np.array(pts), np.array(own), np.array(tris); n = self.grid_nodes(360 if not self.fine else 256); E = self.W.P[n] + (0, 0, EYE); vs = C.Sight(R, world=True); K = vs.matrix(E, pts) | vs.matrix(E + (0, 0, 40), pts); self.S.rays += vs.rays
            I = np.zeros((len(E), len(tris)), bool); np.logical_or.at(I.T, own, K.T); cen = np.array([pts[own == i].mean(0) for i in range(len(tris))]); dx = cen[None, :, :2] - E[:, None, :2]; dist = np.hypot(dx[..., 0], dx[..., 1]); I |= dist < 250; sh = I.mean(1); az = np.degrees(np.arctan2(dx[..., 1], dx[..., 0])); T = tris[None] * lod(dist) * I; best = np.zeros(len(E)); avg = np.zeros(len(E))
            for y in range(0, 360, 45): v = (T * (np.abs((az - y + 180) % 360 - 180) < 53)).sum(1); best = np.maximum(best, v); avg += v / 8
            avg, best = (avg + sum(BASE_TRIS)) / 1e6, (best + sum(BASE_TRIS)) / 1e6; O = L.orbit_points(8); gun = {}
            for fov, name in ((90, 'wide'), (40, 'zoom40'), (20, 'zoom20')):
                th = .75 * math.tan(math.radians(fov / 2)) * 16 / 9; tv = .75 * math.tan(math.radians(fov / 2)); w = []
                for e in O:
                    for aim in [np.array([*L.orbit['c'], L.datum])] + [np.array([*f['at'], L.datum]) for f in L.flags]:
                        f = (aim - e) / np.linalg.norm(aim - e); r = np.cross(f, (0, 0, 1)); r /= np.linalg.norm(r); u = np.cross(r, f); v = cen - e; z = v @ f; q = (np.abs(v @ r) < z * th + 150) & (np.abs(v @ u) < z * tv + 150); w.append((tris[q] * lod(np.linalg.norm(v[q], axis=1) * math.tan(math.radians(fov / 2)))).sum() / 1e6 + BASE_TRIS[0] / 1e6 + (BASE_TRIS[1] / 1e6 if math.degrees(math.asin(-f[2])) - math.degrees(math.atan(tv)) < 8 else 0))      # LOD follows size on screen; the 3D sky counts as soon as it is in the frame
                gun[name] = {'mean': r1(np.mean(w), 2), 'worst': r1(np.max(w), 2)}
            CL = np.zeros(len(E)); CT = np.zeros(len(E)); rg = np.random.default_rng(4)
            for i in range(len(E)):      # what a whole vis cluster of about 460 u sees: the union over places in its open space
                q = E[i] + rg.uniform(-1, 1, (24, 3)) * (230, 230, 0) + np.c_[np.zeros((24, 2)), rg.uniform(-50, 236, 24)]; q = q[(self.R.at(self.R.lo, q[:, 0], q[:, 1]) < q[:, 2])]; q = q[self.S.pairs(np.repeat(E[i:i + 1], len(q), 0), q)] if len(q) else q
                k = vs.matrix(q, pts).any(0) if len(q) else K[i]; J = I[i].copy(); np.logical_or.at(J, own, k); CL[i] = J.mean(); v = tris * lod(dist[i]) * J; CT[i] = max(v[np.abs((az[i] - y + 180) % 360 - 180) < 53].sum() for y in range(0, 360, 45))
            CT = (CT + sum(BASE_TRIS)) / 1e6; o = np.argsort(-CT); wor, seen = [], []
            for i in o:
                if all(math.dist(E[i, :2], q) > 700 for q in seen): seen.append(E[i, :2]); wor.append(dict(at=P2(E[i]), share=round(float(sh[i]), 3), mtris=r1(best[i], 2), cluster_share=round(float(CL[i]), 3), cluster_mtris=r1(CT[i], 2)))
                if len(wor) >= 8: break
            m.update(cluster_share={'mean': round(float(CL.mean()), 3), 'worst': round(float(CL.max()), 3)}, cluster_mtris={'mean': r1(CT.mean(), 2), 'worst': r1(CT.max(), 2)}, allowance_mtris=sum(BASE_TRIS) / 1e6, mean_share=round(float(sh.mean()), 4), worst_share=round(float(sh.max()), 4), worst_places=wor, ground_mtris={'mean': r1(avg.mean(), 2), 'worst': r1(best.max(), 2)}, gunship_mtris=gun); self.arr.update(vis_pts=E, vis_share=sh, vis_tris=best); self.check('vis', sh.mean() <= self.lim('vis'), m['mean_share'], 'world mesh hides, props never; CS2\'s own vis is coarser, so its share will be higher', wor[:5])
            q = self.lim('budget_tris'); v = [m['cluster_mtris']['worst'], gun['wide']['worst'], gun['zoom40']['worst']]; self.check('budget_tris', all(a <= b for a, b in zip(v, q)), v, 'M triangles; guessed cost per item and LOD steps, use it to compare layouts only', wor[:3])
        self.m['budget'] = m

    # ---------------------------------------------------------------- space nobody uses
    def area(self):
        W, R, L = self.W, self.R, self.L; from_ = []
        for p in list(self.paths.values()) + [q for v in self.alt.values() for q in v[:3]] + [np.array(r['line'], float) for r in L['foot_routes']] + [np.array(l['line'], float) for l in self.lanes]: from_.append(C.resample(p, 64)[0])
        from scipy.spatial import cKDTree
        n = np.flatnonzero((W.layer == 0) & np.isfinite(self.tmin)); P = W.P[n, :2]; d = cKDTree(np.vstack(from_)).query(P)[0] if from_ else np.full(len(n), 1e9); use = d <= 400
        for f in L.flags: use |= self.in_flag(f, P[:, 0], P[:, 1])
        for s in self.sides: use |= C.inside(P[:, 0], P[:, 1], self.base_poly(s))
        G = np.zeros((W.ny, W.nx), bool); i = ((P[:, 0] - R.x0) / 16).astype(int); j = ((P[:, 1] - R.y0) / 16).astype(int); G[j[~use], i[~use]] = True; lab, c = ndi.label(ndi.binary_opening(G, iterations=3)); sz = ndi.sum(G, lab, range(1, c + 1)) if c else np.zeros(0); blobs = []
        for k in np.argsort(-sz)[:8]:
            if sz[k] * 256 < 90000: break
            y, x = ndi.center_of_mass(lab == k + 1); blobs.append(dict(at=P2((R.x0 + x * 16, R.y0 + y * 16)), size_u=int(math.sqrt(sz[k]) * 16)))
        play = W.R.inb.sum() / 4; share = round(float((~use).mean()), 4); lost = np.zeros((W.ny, W.nx), bool); ok = W.ids[0] >= 0; lost[ok] = ~np.isfinite(self.tmin[W.ids[0][ok]])
        self.m['space'] = {'unused_share': share, 'unused_blobs': blobs, 'walkable_share_of_play': round(float(len(n) / max(1, play)), 3), 'unreachable_share': round(float(lost.sum() / max(1, play)), 4)}; self.check('unused', share <= self.lim('unused'), share, '', blobs[:6])

    # ---------------------------------------------------------------- west against east
    def table(self):
        m, P = self.m, self.pts; rows = []; ax = self.base_at('east') - self.base_at('west'); mid = (self.base_at('east') + self.base_at('west')) / 2; half = {'west': (P[:, :2] - mid) @ ax < 0, 'east': (P[:, :2] - mid) @ ax > 0}; u = ax / np.hypot(*ax)
        def row(name, f, tol, unit=''):
            v = [f(s) for s in self.sides]
            if any(x is None or not np.isfinite(x) for x in v): rows.append(dict(what=name, west=r1(v[0]), east=r1(v[1]), diff=None, ok=v[0] == v[1])); return
            d = v[0] - v[1]; rows.append(dict(what=name, west=round(float(v[0]), 3), east=round(float(v[1]), 3), diff=round(float(d), 3), tolerance=tol, ok=bool(abs(d) <= tol), unit=unit))
        for k in range(len(self.fid)): row('walk to its flag %d' % (k + 1), lambda s: sorted([v for (a, b), v in self.t.items() if a == s] + [np.inf] * len(self.fid))[k], .7, 's')
        ts = m['tank_s']
        for k in range(len(self.fid)): row('tank to its flag %d' % (k + 1), lambda s: sorted([v['to_circle_s'] if v['to_circle_s'] is not None else np.inf for a, v in ts.items() if a.startswith(s)] + [np.inf] * len(self.fid))[k], 2, 's')
        row('closer ground, share', lambda s: m['territory']['closer_' + s], .06); row('safe ground, share', lambda s: m['territory'][s + '_safe'], .06)
        row('views over 2,000 u on its half', lambda s: float((self.far[half[s]] > 2000).mean()) if half[s].any() else 0, .03); row('ground over 160 u from cover, its half', lambda s: float((self.R.at(self.dcov, P[half[s], 0], P[half[s], 1]) > REACH).mean()) if half[s].any() else 0, .05)
        w = np.array([x[:2] for x in self.R.windows]).reshape(-1, 2); sg = {'west': -1, 'east': 1}; hs = lambda q, s: (np.asarray(q, float)[:2] - mid) @ u * sg[s] > 0
        row('upper windows on its half', lambda s: float(sum(hs(q, s) for q in w)), max(6, .2 * len(w))); row('launcher racks on its half', lambda s: float(sum(hs(k['at'], s) for k in self.L['racks'])), 1); row('enterable buildings on its half', lambda s: float(sum(hs(C.centroid(C.poly_of(b)), s) for b in self.L['buildings'] if b.get('enter'))), 2)
        row('repair places on its half', lambda s: float(sum(hs(k['at'], s) for k in self.L['repair'])), 0); row('nearest AA gun from its base', lambda s: min((math.dist(self.base_at(s), a['at']) for a in self.L['aa']), default=np.nan), 400, 'u'); row('height of its base over the datum', lambda s: float(self.R.height(*self.base_at(s))) - self.L.datum, 100, 'u')
        row('places that see its spawns', lambda s: float(sum(v['places'] for k, v in m['spawn_exposure'][s].items() if isinstance(v, dict))), max(2, .1 * sum(v['places'] for q in self.sides for v in m['spawn_exposure'][q].values() if isinstance(v, dict)))); row('longest open crossing from its base', lambda s: float(max([v for k, v in m['cover']['crossings']['per_route'].items() if k.startswith(s + '>')] or [0])), 100, 'u'); self.m['asymmetry'] = rows

    def result(self):
        c = sorted(self.checks, key=lambda x: (x['ok'], not x['hard'])); h = [x for x in c if x['hard']]
        return dict(layout=self.L.name, level='simulated', score={'hard_passed': sum(x['ok'] for x in h), 'hard': len(h), 'advice_passed': sum(x['ok'] for x in c) - sum(x['ok'] for x in h), 'advice': len(c) - len(h), 'uneven_rows': sum(not r['ok'] for r in self.m['asymmetry'])},
                    warnings=self.warn, checks=c, **self.m, run={'seconds': round(time.time() - self.t0, 1), 'parts': self.times, 'rays_m': round(self.S.rays / 1e6, 1), 'gpu': bool(self.S.ctx)})

    def fields_npz(self):
        T = self.T; a = dict(self.arr); a.update(rg=self.rg, swept=self.swept, dcov=self.dcov[::4, ::4], org=np.array([self.R.x0, self.R.y0])); a.update({'path_%s_%s' % k: p for k, p in self.paths.items()}); return a


def evaluate(src, fine=False):
    """-> (result dict, Eval)"""
    e = Eval(src, fine); return e.result(), e


def show(r):
    s = r['score']; print('\n%s: hard %d / %d, advice %d / %d, uneven rows %d   (%.0f s, %s M rays, %s; simulated)' % (r['layout'], s['hard_passed'], s['hard'], s['advice_passed'], s['advice'], s['uneven_rows'], r['run']['seconds'], r['run']['rays_m'], 'GPU' if r['run']['gpu'] else 'CPU'))
    for w in r['warnings']: print('  ! ' + w)
    for c in r['checks']:
        v = json.dumps(c['value']); print('  %s %s %-16s %s%s' % ('ok  ' if c['ok'] else 'FAIL' if c['hard'] else 'low ', c['source'], c['id'], v if len(v) < 110 else v[:107] + '...', '  | ' + c['note'] if c['note'] and not c['ok'] else ''))
        if not c['ok'] and c['where']: print('         ' + '; '.join(json.dumps(w).replace('"', '') for w in c['where'][:4])[:230])
    bad = [a for a in r['asymmetry'] if not a['ok']]
    if bad: print('  uneven: ' + '; '.join('%s %s / %s' % (a['what'], a['west'], a['east']) for a in bad))


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.split('\n')[0]); a.add_argument('files', nargs='+'); a.add_argument('--out'); a.add_argument('--quiet', action='store_true'); a.add_argument('--fine', action='store_true', help='128 u sample grid instead of 160'); a.add_argument('--no-npz', action='store_true'); o = a.parse_args(argv); rc = 0; allr = []
    for f in o.files:
        try: r, e = evaluate(f, o.fine)
        except (ValueError, KeyError, OSError) as x: print('%s: cannot be measured: %s: %s' % (f, type(x).__name__, x)); rc = 2; continue
        base = os.path.join(o.out or os.path.dirname(os.path.abspath(f)), os.path.splitext(os.path.basename(f))[0]); allr.append(r)
        with open(base + '.eval.json', 'w', encoding='utf8') as h: json.dump(r, h, indent=1, default=lambda v: v.item() if hasattr(v, 'item') else v.tolist() if hasattr(v, 'tolist') else str(v))
        if not o.no_npz: np.savez_compressed(base + '.eval.npz', **e.fields_npz())
        if not o.quiet: show(r)
        rc = max(rc, 0 if r['score']['hard_passed'] == r['score']['hard'] else 1)
    if len(allr) > 1:
        ids = list(LIMITS); print('\n%-18s' % 'check' + ''.join('%22s' % r['layout'][:21] for r in allr))
        for i in ids:
            c = [next((x for x in r['checks'] if x['id'] == i), None) for r in allr]
            if any(c): print('%-18s' % i + ''.join('%22s' % ('-' if x is None else ('ok ' if x['ok'] else 'FAIL ' if x['hard'] else 'low ') + brief(x['value'])) for x in c))
    return rc


if __name__ == '__main__':
    from runslots import wait_slot
    wait_slot()
    sys.exit(main())
