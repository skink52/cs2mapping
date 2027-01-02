"""data/layout_blockout.json -> what the script and its tests read (docs/SCRIPT_PLAN.md section 12).

  python tools/export_layout.py [--in data/layout_blockout.json] [--dir out/real] [--own gunships,aa,launchers,tanks] [--quiet]

Writes layout.json (the script's LAYOUT), grids.json (the tanks' ground) and world.json (boxes for the mock engine). Reads the layout only.
Then it checks what section 12.2 asks for; exit code 1 when a check fails. Rasters come from tools/layout_core.py (8 u cells), so clear
widths are good to about 4 u.

Derived here, because the layout file does not say it:
- roads.nodes / edges / loops: from the tank roads and tank routes, joined where they cross or end beside each other;
- aid: the free place nearest to 130 u from each flag;
- aa[].kind (west of the middle rh202, east zu23, as tools/gen/play.py places them) and yaw, orbit (when the file has none), lobby_z, park_z, sky_z, pools;
- models: where guns, muzzles, seats, fire, smoke and flares are, out of models/*/parts.json; the gunships' hit boxes out of the built collision hulls. --own names the
  machines whose real models the map uses: only then the script gets their skins, body groups and model paths (make_addon.py finds out from the map);
- wrecks: for every crash place and eight ways of falling, where the three pieces lie clear of houses, walls and each other.
Houses with state "ruin" (layout change 1) are their standing wall pieces; the tanks' grid keeps the whole footprint closed.
Left out of world.json: everything below ground (drains, vault), stairs, upper floors, windows (they are closed). Fences are solid there.

AI-generated (Claude) for skink52. "Simulated": nothing here was seen in CS2.
"""
import argparse, base64, json, math, os, sys
import numpy as np
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import layout_core as C
import own_addon

MARGIN, NEED, HULL = 400, 77, 16
SIDE = {'west': 'w', 'east': 'e', 'w': 'w', 'e': 'e', '': '', None: ''}
POOLS = dict(boom=16, tracer=24, muzzle=8, shell=24, rocket=12, missile=4, pickup=6, mine=20, smoke=6, torch=4)      # must equal CONFIG.POOL and the map
q4 = lambda v: round(float(v) * 4) / 4
WRECK = (('tail', -330, 60, 40), ('wing', 120, 290, 100), ('engine', 260, -200, -30))      # piece, forward, left, yaw as wished: CONFIG.GUNSHIP.CRASH.WRECK
OWN = ('gunships', 'aa', 'launchers', 'tanks')


# ---------------------------------------------------------------- the machines, from models/*/parts.json
def rot(ang, p):
    """a point turned by a QAngle [pitch, yaw, roll]"""
    a, b, c = [math.radians(v) for v in ang]; x, y, z = p; y, z = y * math.cos(c) - z * math.sin(c), y * math.sin(c) + z * math.cos(c)
    x, z = x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a); return [x * math.cos(b) - y * math.sin(b), x * math.sin(b) + y * math.cos(b), z]


def hull_points(s, i, root):
    p = '%s/models/cf/gunship/cf_gunship_%s/body_hull%d.smd' % (root, s, i)
    if not os.path.exists(p): return None
    q = np.array([[float(v) for v in l.split()[1:4]] for l in open(p, encoding='utf8').read().split('triangles\n')[1].splitlines() if len(l.split()) >= 8]); return np.column_stack([-q[:, 1], q[:, 0], q[:, 2]])


def hit_boxes(root):
    """{w: boxes, e: boxes} for CONFIG.GUNSHIP.HIT.BOX, or None without the built hulls. A box has the length and the side area of the shape it stands for. The two aircraft
    are not equally large; so that both sides are as easy to hit, both get the mean of the two sizes, each about its own middle"""
    from scipy.spatial import ConvexHull
    out = {}
    for s in 'we':
        H = [hull_points(s, i, root) for i in range(12)]              # order of models/gunships: four pieces of the fuselage, two wings, tailplane, fin, four engines
        if any(h is None for h in H): return None
        V = [ConvexHull(h) for h in H]; area = lambda i, *ax: ConvexHull(np.unique(H[i][:, ax].round(3), axis=0)).volume; box = {}
        w = np.array([v.volume for v in V[:4]]); F = np.vstack(H[:4]); x0, x1 = F[:, 0].min(), F[:, 0].max(); mid = lambda k: float(sum(w[i] * (H[i][:, k].min() + H[i][:, k].max()) / 2 for i in range(4)) / w.sum())
        # the fuselage tapers: as high and as wide on average as its outline over its whole length
        box['body'] = ([(x1 - x0) / 2, sum(area(i, 0, 1) for i in range(4)) / (x1 - x0) / 2, sum(area(i, 0, 2) for i in range(4)) / (x1 - x0) / 2], [(x0 + x1) / 2, 0.0, mid(2)])
        def flat(I, a, b, c):                                         # a = along the span, b = across it, c = its thickness
            P = np.vstack([H[i] for i in I]); L = P[:, a].max() - P[:, a].min(); A = sum(area(i, a, b) for i in I); h = [0, 0, 0]; m = [0, 0, 0]
            h[a] = L / 2; h[b] = A / L / 2; h[c] = max(6.0, sum(V[i].volume for i in I) / A / 2); m[a] = (P[:, a].max() + P[:, a].min()) / 2; m[b] = float(np.mean([P[V_, b].mean() for V_ in [slice(None)]])); m[c] = (P[:, c].max() + P[:, c].min()) / 2
            return h, m
        box['wing'] = flat((4, 5), 1, 0, 2); box['tail'] = flat((6,), 1, 0, 2); box['fin'] = flat((7,), 2, 0, 1); out[s] = box
    for k in out['w']:
        h = [(a + b) / 2 for a, b in zip(out['w'][k][0], out['e'][k][0])]
        for s in 'we': out[s][k] = dict(key=k, h=[round(float(v), 1) for v in h], c=[round(float(v), 1) for v in out[s][k][1]])
    return {s: [out[s][k] for k in ('body', 'wing', 'tail', 'fin')] for s in 'we'}


def tube(kind, s): return ('cf_at_' if kind == 'at' else 'cf_aa_msl_') + s


def models(own=(), root=own_addon.OUT):
    """LAYOUT.models: places always, looks (skins, body groups, model paths) only for the machines in own"""
    T, G, A = [own_addon.parts(k) for k in ('tanks', 'gunships', 'aa')]; r1 = lambda p: [round(float(v), 1) for v in p]; M = {}; box = hit_boxes(root)
    for s in 'we':
        t, g, a = T['cf_tank_' + s], G['cf_gunship_' + s], A['cf_aa_' + s]; q = t['points']; p = g['parts']; e = g['points']; f = a['points']
        M['tank_' + s] = dict(seats=dict(mg=r1(q['mg_seat'])), mg=r1(q['mg']), muzzle=r1(q['muzzle']), exits=len(q['exits']), exhaust=r1(q['exhaust'][0]), **(dict(skins=t['parts']['hull']['skins'], paints=[{k: p_[k] for k in ('id', 'skins', 'tracks')} for p_ in t.get('paints', [])]) if 'tanks' in own else {}))
        gun = [[u + v for u, v in zip(p[k]['pivot'], rot(p[k]['rest_angles'], p[k]['muzzle']))] for k in ('gun_25', 'gun_40', 'gun_105')]
        near = p['gunner_station']['muzzles_from_eye']; near = [r1(near[k]) for k in ('g25', 'g40', 'g105')]      # where the gunner sees his muzzles; guns = where the ground sees them
        M['gunship_' + s] = dict(eye=r1(e['gunner_eye']), guns=[r1(v) for v in gun], near=near, fire=r1(e['engine_fire']), fire2=r1(e['engine_fire_2']), smoke=r1(e['smoke']), flares=[r1(v) for v in e['flares']],
                                 **(dict(hit=box[s]) if box else {}), **(dict(skins=len(p['body']['skins']), wing='wing_l', prop='state', station=True) if 'gunships' in own else {}))
        M['aa_' + s] = dict(trunnion=r1(f['trunnion']), muzzle=[f['muzzle'][0]], muzzles=[r1(v) for v in f['muzzles']], seat=r1(f['seat']), sight=r1(f['sight_eye']))
    try: B = own_addon.parts('bikes')                                 # the motorbikes, once models/bikes/parts.json is there; the script has its own numbers for what is missing
    except Exception: B = {}
    for s in 'we':
        q = B.get('cf_bike_' + s)
        if q: M['bike_' + s] = dict({k: q[k] for k in ('wheelbase', 'wheel_radius', 'hub_front', 'hub_rear', 'steer_pivot', 'pose_shift', 'seat_driver', 'seat_passenger', 'smoke', 'stand_lean') if k in q}, **(dict(steer_dir=q['steer_axis']['dir']) if 'steer_axis' in q else {}),
                                    **(dict(exhaust=q['exhaust']['tip']) if 'exhaust' in q else {}), **(dict(burnt=q['skins']['burnt']) if 'burnt' in q.get('skins', {}) else {}))
    f = own_addon.ROOT + '/models/bikes/rider/ride_clips.json'         # the riding poses: which body a uniform has, which bodies each side's carrier knows
    if B and os.path.exists(f): r = json.load(open(f, encoding='utf8')); M['bike_ride'] = dict(body=r['body'], rides=r['rides'])
    if 'launchers' in own:                                            # what a tube looks like on its rack (with its places there), on the ground and in the air, by kind and make
        M['tubes'] = {k + s: dict(rack=A[tube(k, s)]['parts']['racked']['model'], ground=A[tube(k, s)]['parts']['tube']['model'], round=A[tube(k, s)]['parts']['rocket' if k == 'at' else 'missile']['model'],
                                  slots=[r1(q['origin']) + r1(q['angles']) for q in A['cf_rack']['points']['slots'][tube(k, s)][:3]]) for k in ('at', 'aa') for s in 'we'}
    return M


def corners(at, yaw, b, k=1.0):
    a = math.radians(yaw); c, s = math.cos(a), math.sin(a); return np.array([[at[0] + k * (x * c - y * s), at[1] + k * (x * s + y * c)] for x, y in ((b[0][0], b[0][1]), (b[1][0], b[0][1]), (b[1][0], b[1][1]), (b[0][0], b[1][1]))])


def apart(p, q):
    """do two rectangles (four corners each) keep clear of each other?"""
    for r in (p, q):
        for i in (0, 1):
            n = r[i + 1] - r[i]; n = np.array([-n[1], n[0]]); a, b = p @ n, q @ n
            if a.max() < b.min() or b.max() < a.min(): return True
    return False


class Ground(C.Raster):
    """C.Raster, which also keeps apart what is SOLID to a tank (houses, walls, cover, trees, parapets, low headroom, the rim) from what it may fall into or slide down
    (holes, trenches, banks, quays, deep water): tank_solid is the first alone, tank_block both, as the roads, the wrecks and the checks want it"""
    def _tank_ground(self):
        dk = self.deck_tank & ~np.isnan(self.deck); head = np.where(np.isnan(self.deck) | dk, self.slo, np.minimum(self.slo, self.deck - self.dthick))
        self.tank_solid = (self.tank_block & ~dk) | (dk & ~self.deck_foot) | (~dk & (head < 1e8) & (head - self.ground < C.TANK_HEAD)) | ~self.inb
        super()._tank_ground()


class Export:
    def __init__(self, src, own=(), far=None):
        self.far = json.load(open(far, encoding='utf8')) if far else []; self.own = tuple(own); self.L = C.Layout(src); self.breach = self.holes(); self.R = Ground(self.L); self.d = self.L.d; b = self.L.boundary
        self.bounds = [float(b[:, 0].min()), float(b[:, 1].min()), float(b[:, 0].max()), float(b[:, 1].max())]
        tb = self.R.tank_block; c = self.R.cell
        edt = lambda q: np.where(q, -(ndi.distance_transform_edt(q) - 0.5), ndi.distance_transform_edt(~q) - 0.5) * c
        self.dist = edt(tb); self.sdist = edt(self.R.tank_solid)                      # to the nearest thing a tank keeps off, and to the nearest solid one
        self.top = self.R.height(self.R.X, self.R.Y); self.boxes = []; self.bad = []; self.notes = []
        self.world()

    # ---- samples
    def smp(self, A, x, y):
        R = self.R; j = (np.asarray(y, float) - R.y0) / R.cell - 0.5; i = (np.asarray(x, float) - R.x0) / R.cell - 0.5
        return ndi.map_coordinates(A, [np.atleast_1d(j), np.atleast_1d(i)], order=1, mode='nearest')

    def clear(self, x, y): return float(self.smp(self.dist, x, y)[0])

    def P(self, x, y): return [float(x), float(y), q4(self.smp(self.hgt, x, y)[0])]

    # ---- the solid world as boxes: at, size, yaw, z0, z1
    def box(self, at, size, yaw, z0, z1, tag): self.boxes.append(dict(at=[round(float(at[0]), 1), round(float(at[1]), 1)], size=[round(float(size[0]), 1), round(float(size[1]), 1)], yaw=round(float(yaw), 2), z0=round(float(z0), 1), z1=round(float(z1), 1), tag=tag))

    def wallbox(self, a, b, t, z0, z1, tag, off=0.0):
        v = np.subtract(b, a); n = float(np.hypot(*v))
        if n < 2: return
        m = np.add(a, b) / 2 + np.array([-v[1], v[0]]) / n * off; self.box(m, (n, t), math.degrees(math.atan2(v[1], v[0])), z0, z1, tag)

    def cut(self, line, gaps):
        """the pieces of a polyline that gaps [x, y, width] leave, as (a, b)"""
        P = np.asarray(line, float)[:, :2]; s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; G = [(C.arc_at(P, g)[0], g[2] / 2.0) for g in gaps]
        for k in range(len(P) - 1):
            if s[k + 1] - s[k] < 1e-6: continue
            e = [(s[k], s[k + 1])]
            for g, h in G: e = [w for a, b in e for w in ((a, min(b, g - h)), (max(a, g + h), b)) if w[1] - w[0] > 1]
            for a, b in e: at = lambda q: P[k] + (P[k + 1] - P[k]) * (q - s[k]) / (s[k + 1] - s[k]); yield at(a), at(b)

    def fill(self, p, z0, z1, tag):
        """a footprint: one box for a rectangle, else rows of 32 u"""
        if len(p) == 4:
            c, hl, hw, ax = C.obb(p)
            if abs(abs(C.area(p)) - 4 * hl * hw) < 0.03 * abs(C.area(p)): self.box(c, (2 * hl, 2 * hw), math.degrees(math.atan2(ax[1], ax[0])), z0, z1, tag); return
        x0, y0 = p.min(0); x1, y1 = p.max(0)
        for y in np.arange(y0, y1, 32.0):
            xs = np.arange(x0 + 4, x1, 8.0); I = C.inside(xs, np.full(len(xs), min(y + 16, (y + y1) / 2)), p); E = np.flatnonzero(np.diff(np.r_[0, I.astype(int), 0]))
            for a, b in zip(E[::2], E[1::2]): self.box(((xs[a] + xs[b - 1]) / 2, y + min(32, y1 - y) / 2), ((b - a) * 8, min(32, y1 - y)), 0, z0, z1, tag)

    def world(self):
        R = self.R; g = lambda x, y: float(R.at(R.ground, x, y))
        for it in R.items:
            o, k, z = it['o'], it['kind'], it['z']; p = it.get('poly')
            if k == 'building':
                top = z + it['h']
                if not o.get('enter'): self.fill(p, z - 80, top, 'house'); continue
                ring = np.vstack([p, p[:1]]); s = 8.0 if C.area(p) > 0 else -8.0
                for a, b in self.cut(ring, [[d[0], d[1], (d[2] if len(d) > 2 else 56)] for d in o.get('doors') or []]): self.wallbox(a, b, 16, z - 80, top, 'wall', s)
                if o.get('roof') != 'none': self.fill(p, z + float(o.get('ceil', 120)), max(top, z + float(o.get('ceil', 120)) + 12), 'roof')
            elif k == 'ruin':                     # the wall pieces that still stand; its rubble is part of the ground, men walk through
                for w in o['ruin'].get('walls', []):
                    q = np.array(w['line'], float)
                    for a, b in zip(q[:-1], q[1:]): self.wallbox(a, b, float(w.get('t', 20)), z - 40, z + float(w['h']), 'ruin')
            elif k == 'canopy': self.fill(p, z, it['top'], 'roof')
            elif k == 'bridge':
                ph = float(o.get('parapet', 44))
                if ph > 0:
                    P, q = C.resample(it['line'], 64); zz = np.interp(q, np.linspace(0, q[-1], len(it['zz'])), it['zz'])
                    for i in range(len(P) - 1):
                        for sd in (1, -1): self.wallbox(P[i], P[i + 1], 12, min(zz[i], zz[i + 1]) - 40, max(zz[i], zz[i + 1]) + ph, 'parapet', sd * (it['hw'] - 6))
            elif k == 'bollards':
                for q in it['pts']: self.box(q, (16, 16), 0, g(*q) - 40, g(*q) + 48, 'bollard')
            elif k == 'tree': self.box(it['at'], (24, 24), 0, z - 40, z + it['h'] * 0.5, 'trunk')
            elif o.get('solid') is False or o.get('foot'): continue
            elif 'line' in it:
                for a, b in self.cut(it['line'], o.get('gaps') or []):
                    n = max(1, int(np.hypot(*(b - a)) / 200))      # it follows the ground
                    for i in range(n): u, v = a + (b - a) * i / n, a + (b - a) * (i + 1) / n; h = [g(*u), g(*v), g(*((u + v) / 2))]; self.wallbox(u, v, max(8.0, float(o['t'])), min(h) - 60, max(h) + it['h'], k.rstrip('s'))
            else: self.fill(p, z - 60, z + it['h'], k.rstrip('s'))
        for o in self.d['blocked']: p = C.poly_of(o); c = C.centroid(p); self.fill(p, g(*c) - 80, g(*c) + 48, 'blocked')
        b = self.L.boundary; s = -50.0 if C.area(b) > 0 else 50.0
        for a, c in zip(b, np.roll(b, -1, 0)): v = (c - a) / max(1e-6, np.hypot(*(c - a))) * 100; self.wallbox(a - v, c + v, 100, -300, 1400, 'edge', s)
        self.wet = R.water > self.top + 1
        # what men walk on; under a floating deck that is no bridge the ground counts
        self.hgt = self.top.astype(np.float32)

    def holes(self):
        """wall sections that break (tools/gen/breaks.py): the tanks' ground has the hole, the script puts the section into it while it stands. Same order as breaks.places"""
        out = []
        for w in self.L.d['walls']:
            for x, y, wide in [g[:3] for g in w.get('breach') or ()]:
                ln = [q[:2] for q in w['line']]; a, b = min(zip(ln, ln[1:]), key=lambda q: math.dist(q[0], (x, y)) + math.dist(q[1], (x, y)) - math.dist(*q)); out.append([x, y, round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), 2), wide, w['t'], w['h']])
                w['gaps'] = list(w.get('gaps') or []) + [[x, y, wide + 24]]      # the grid is 32 u coarse: with the true width a hull that fits would touch both ends
        return out

    # ---- grids
    def grids(self):
        x0, y0, x1, y1 = self.bounds; gx0, gy0 = math.floor((x0 - MARGIN) / 64) * 64, math.floor((y0 - MARGIN) / 64) * 64
        w, h = math.ceil((x1 + MARGIN - gx0) / 64) * 64, math.ceil((y1 + MARGIN - gy0) / 64) * 64
        X, Y = np.meshgrid(gx0 + np.arange(w // 32 + 1) * 32.0, gy0 + np.arange(h // 32 + 1) * 32.0); sh = X.shape
        c = np.clip(np.round(self.smp(self.sdist, X.ravel(), Y.ravel())), -64, 191).astype(int) + 64      # solid things only: a drop does not stop the hull (docs/SCRIPT_TANK.md "Holes and drops")
        c[((X < x0) | (X > x1) | (Y < y0) | (Y > y1)).ravel()] = 0
        X2, Y2 = X[::2, ::2], Y[::2, ::2]; qx, qy = np.clip(X2, x0, x1).ravel(), np.clip(Y2, y0, y1).ravel(); hz = self.smp(self.hgt, qx, qy); R = self.R
        sp = R.at(R.surf, qx, qy); wet = R.at(R.water, qx, qy) > hz; blocked = R.at(R.tank_block, qx, qy); solid = R.at(R.tank_solid, qx, qy); foot = R.at(R.foot_block, qx, qy)
        s = np.where(sp >= 350, 2, np.where(sp > C.FIELD, 1, 0)); s = np.where(wet & ~blocked, 4, s); s = np.where(wet & blocked & ~foot, np.where(solid, 5, 6), s)      # 6 = too deep to ford with dry feet: it wades, slowly
        for b in self.d['bases'].values(): s = np.where((s == 0) & C.inside(qx, qy, np.array(b['poly'], float)), 3, s)
        u = np.clip(np.round((hz + 4096) * 4), 0, 65535).astype('<u2'); B = lambda a: base64.b64encode(a.tobytes()).decode()
        return dict(clear=dict(cell=32, x0=gx0, y0=gy0, nx=sh[1], ny=sh[0], enc='u8', data=B(c.astype(np.uint8))),
                    height=dict(cell=64, x0=gx0, y0=gy0, nx=X2.shape[1], ny=X2.shape[0], enc='u16', base=-4096, step=0.25, data=B(u)),
                    surf=dict(cell=64, x0=gx0, y0=gy0, nx=X2.shape[1], ny=X2.shape[0], enc='c1', data=''.join(map(str, s))),
                    fine=self.fine(gx0, gy0, X2.shape[1], X2.shape[0], u.astype(float).reshape(X2.shape) / 4 - 4096))

    def fine(self, gx0, gy0, nx, ny, K):
        """the true ground at drops: for the 64 u cells at one, 5 x 5 heights 16 u apart in place of the four corners (K). 30 bytes a cell: u16 number of the cell, u16 lowest
        height, u8 step (both 1/4 u), 25 x u8. Where the next cell has none the edge stays the straight line between the corners: no step between the two"""
        x0, y0, x1, y1 = self.bounds; X, Y = np.meshgrid(gx0 + np.arange((nx - 1) * 4 + 1) * 16.0, gy0 + np.arange((ny - 1) * 4 + 1) * 16.0)
        H = self.smp(self.hgt, np.clip(X, x0, x1).ravel(), np.clip(Y, y0, y1).ravel()).reshape(X.shape); S = self.smp(self.sdist, X.ravel(), Y.ravel()).reshape(X.shape); H[::4, ::4] = K
        jj, ii = np.meshgrid(np.arange(X.shape[0]) / 4, np.arange(X.shape[1]) / 4, indexing='ij'); L = ndi.map_coordinates(K, [jj, ii], order=1, mode='nearest'); steep = np.zeros(X.shape, bool)
        for ax in (0, 1):
            a = [slice(None)] * 2; b = list(a); a[ax], b[ax] = slice(None, -4), slice(4, None); d = np.abs(H[tuple(b)] - H[tuple(a)]) > C.TANK_STEP      # over 64 u, along either axis: kerbs and small steps stay on the coarse lattice
            for k in range(5): b = [slice(None)] * 2; b[ax] = slice(k, k + d.shape[ax]); steep[tuple(b)] |= d
        cell = lambda A: np.max([A[j:j + (ny - 1) * 4, i:i + (nx - 1) * 4].reshape(ny - 1, 4, nx - 1, 4).max((1, 3)) for j in (0, 1) for i in (0, 1)], axis=0)
        P = np.zeros((ny + 1, nx + 1), bool); P[1:-1, 1:-1] = ndi.binary_dilation(cell((steep & (S > -12)).astype(int)) > 0, np.ones((3, 3))) & (cell(np.abs(H - L)) > 2.5) & (cell(S) > 0); out = []
        for j, i in zip(*np.nonzero(P[1:, 1:])):
            q = H[j * 4:j * 4 + 5, i * 4:i * 4 + 5].copy(); l = L[j * 4:j * 4 + 5, i * 4:i * 4 + 5]
            if not P[j, i + 1]: q[0] = l[0]
            if not P[j + 2, i + 1]: q[4] = l[4]
            if not P[j + 1, i]: q[:, 0] = l[:, 0]
            if not P[j + 1, i + 2]: q[:, 4] = l[:, 4]
            lo = math.floor(q.min() * 4); st = max(1, math.ceil((q.max() * 4 - lo) / 255)); out.append(np.array([j * nx + i, lo + 4096 * 4], '<u2').tobytes() + bytes([st]) + np.clip(np.round((q * 4 - lo) / st), 0, 255).astype(np.uint8).tobytes())
        return dict(cell=16, n=len(out), enc='u8', data=base64.b64encode(b''.join(out)).decode())

    # ---- the tank roads as nodes and edges
    def roads(self):
        lines = []
        for r in [o for o in self.d['roads'] if o.get('tank')] + self.d['tank_routes']:
            P = np.array(r['line'], float)[:, :2]
            if r.get('loop'): P = np.vstack([P, P[:1]])
            if not any(max(C.line_dist(P[:, 0], P[:, 1], q)[0]) < 60 for q, _ in lines): lines.append((P, r))
        keys = [set() for _ in lines]; N, E = [], []
        def node(p):
            for i, q in enumerate(N):
                if math.dist(p, q) < 110: return i
            N.append([float(p[0]), float(p[1])]); return len(N) - 1
        link = []
        for i, (P, _) in enumerate(lines):
            keys[i] |= {0.0, float(np.hypot(*np.diff(P, axis=0).T).sum())}
            for j, (Q, _) in enumerate(lines):
                if i == j: continue
                for e in (P[0], P[-1]):                       # an end beside another road joins it
                    s, d = C.arc_at(Q, e)
                    if d < 260: keys[j].add(s); link.append((tuple(e), j, s))
                for a, b in zip(P[:-1], P[1:]):               # and roads cross
                    for c, f in zip(Q[:-1], Q[1:]):
                        r, t = b - a, f - c; x = r[0] * t[1] - r[1] * t[0]
                        if abs(x) < 1e-6: continue
                        u = ((c[0] - a[0]) * t[1] - (c[1] - a[1]) * t[0]) / x; v = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / x
                        if 0 <= u <= 1 and 0 <= v <= 1: keys[i].add(C.arc_at(P, a + r * u)[0])
        def pt(P, s): L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; return np.array([np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])])
        def edge(a, b, w, k):
            if a != b and not any({a, b} == {x[0], x[1]} for x in E): E.append([a, b, w, k])
        for (P, r), K in zip(lines, keys):
            S = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; ks = sorted(K); sp = float(r.get('tank_speed', C.SURF.get(r.get('surface', 'dirt'), 300))); last = None; w = float(r.get('w', 340))
            for s in self.bends(P, S, ks):
                n = node(pt(P, s))
                if last is not None: edge(last, n, w, 2 if sp >= 350 else 1)
                last = n
        for e, j, s in link: edge(node(e), node(pt(lines[j][0], s)), 340.0, 1)
        for o in self.d['tank_parks'] + self.d['repair']:      # pads and bays hang on the nearest node
            if o in self.d['repair']: n = node(self.free(o['at'], o.get('bay_r', 140)))
            else: n = node(o['at'])
            m = min((k for k in range(len(N)) if k != n), key=lambda k: math.dist(N[k], N[n]) + 900 * (self.along(N[k], N[n]) < 60)); edge(n, m, 340.0, 1)
        for i, q in enumerate(N): N[i] = self.free(q, 120)
        self.nodes, self.edges = N, E
        ring = [r for r in self.d['tank_routes'] if r.get('loop')]; loops = []
        for r in ring:
            P = np.array(r['line'], float); L = []
            for p in P:
                k = min(range(len(N)), key=lambda k: math.dist(N[k], p))
                if math.dist(N[k], p) < 130 and k not in L: L.append(k)
            loops.append(L)
        return dict(nodes=[self.P(*q) for q in N], edges=E, loops=loops)

    def bends(self, P, S, ks):
        """arc lengths that keep the road's shape: its key points, and between them the corners a straight line would miss by over 40 u"""
        def rec(a, b):
            m = [s for s in S if a + 120 < s < b - 120]
            if not m: return []
            A, B = [np.array([np.interp(s, S, P[:, 0]), np.interp(s, S, P[:, 1])]) for s in (a, b)]; Q = np.array([[np.interp(s, S, P[:, 0]), np.interp(s, S, P[:, 1])] for s in m]); d = C.line_dist(Q[:, 0], Q[:, 1], [A, B])[0]; k = int(np.argmax(d))
            if d[k] < 40 and np.hypot(*(B - A)) < 900: return []
            if d[k] < 40: k = int(np.argmin(np.abs(np.array(m) - (a + b) / 2)))
            return rec(a, m[k]) + [m[k]] + rec(m[k], b)
        out = [ks[0]]
        for a, b in zip(ks[:-1], ks[1:]): out += rec(a, b) + [b]
        return out

    def along(self, a, b):
        n = max(2, int(math.dist(a, b) / 32)); t = np.linspace(0, 1, n + 1); return float(self.smp(self.dist, a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t).min())

    def free(self, q, r):
        """q, or the nearest place within r where a tank stands with some room"""
        if self.clear(*q) >= NEED + 8: return [float(q[0]), float(q[1])]
        best, bd = [float(q[0]), float(q[1])], 1e9
        for x in np.arange(-r, r + 1, 16):
            for y in np.arange(-r, r + 1, 16):
                d = math.hypot(x, y)
                if d < bd and d <= r and self.clear(q[0] + x, q[1] + y) >= NEED + 8: best, bd = [float(q[0] + x), float(q[1] + y)], d
        return best

    def bikes(self, tanks, bases):
        """two parking places a side for the motorbikes: free ground in the own base near the tank park, off the tanks' way out, off the deploy points, bike beside bike"""
        out = []
        for s in 'we':
            T = [t for t in tanks if t['side'] == s]; B = bases[s]; poly = np.array(B['zone']['poly'], float)
            if not T: continue
            def inside(x, y): p, q = poly, np.roll(poly, 1, 0); return bool(np.sum(((p[:, 1] > y) != (q[:, 1] > y)) & (x < (q[:, 0] - p[:, 0]) * (y - p[:, 1]) / np.where(q[:, 1] == p[:, 1], 1e-9, q[:, 1] - p[:, 1]) + p[:, 0])) % 2)
            def good(x, y):
                if not inside(x, y) or self.clear(x, y) < 34: return False
                z = [float(self.smp(self.hgt, x + a, y + b)[0]) for a in (-40, 0, 40) for b in (-40, 0, 40)]
                if max(z) - min(z) > 8 or any(math.hypot(x - q[0], y - q[1]) < 110 for q in B['spawns']): return False
                for t in T:                                                    # not on the pad, and not in the 160 u wide lane 500 u ahead of it
                    c, n = math.cos(math.radians(t['yaw'])), math.sin(math.radians(t['yaw'])); dx, dy = x - t['at'][0], y - t['at'][1]; u, w = dx * c + dy * n, dy * c - dx * n
                    if -230 < u < 500 and abs(w) < 130: return False
                return True
            yaw = T[0]['yaw']; c, n = math.cos(math.radians(yaw + 90)), math.sin(math.radians(yaw + 90)); m = [sum(t['at'][i] for t in T) / len(T) for i in (0, 1)]; best = None
            for x in np.arange(poly[:, 0].min(), poly[:, 0].max(), 24):
                for y in np.arange(poly[:, 1].min(), poly[:, 1].max(), 24):
                    d = math.hypot(x - m[0], y - m[1]) - min(60.0, max(self.clear(x, y), 0)) * 0.5
                    if (best is None or d < best[0]) and good(x, y) and good(x + c * 70, y + n * 70): best = (d, x, y)
            if best is None: self.notes.append('no free ground for the motorbikes of side ' + s); continue
            for k in (0, 1): out.append(dict(id='%s%d' % (s, k + 1), side=s, at=self.P(best[1] + c * 70 * k, best[2] + n * 70 * k), yaw=yaw))
        return out

    # ---- can a man stand here? his box against every box, a little grown
    def stands(self, x, y, z, pad=0.0):
        for b in self.boxes:
            if b['z1'] <= z + 18 or b['z0'] >= z + 72: continue
            a = math.radians(b['yaw']); c, s = math.cos(a), math.sin(a); dx, dy = x - b['at'][0], y - b['at'][1]; e = HULL * (abs(c) + abs(s)) + pad
            if abs(dx * c + dy * s) < b['size'][0] / 2 + e and abs(-dx * s + dy * c) < b['size'][1] / 2 + e: return b['tag']
        return ''

    # ---- where the pieces of a gunship come to lie
    def wrecks(self, at):
        """[8 ways of falling (yaw 0, 45 ..)] of [tail, wing, engine] = [x, y, z, pitch, yaw, roll, scale], or 0 where a piece finds no place.
        The crash places lie beyond the play line and the pieces are not solid, so they stay out there. Ground: as the generator built it (--far), else the design's"""
        G = own_addon.parts('gunships'); B = {}
        for k, *_ in WRECK: b = np.array([G['cf_gunship_' + s]['parts']['wreck_' + k]['bounds'] for s in 'we']); B[k] = [b[:, 0].min(0), b[:, 1].max(0)]      # one place for both sides' piece
        x0, y0 = at[:2]; near = []; edge = self.L.boundary; memo = {}; far = next((g for g in self.far if math.dist(g['at'], (x0, y0)) < 1), None)
        if far:
            n = far['n']; Z, U = np.array(far['z'], float).reshape(n, n), np.array(far['busy'], bool).reshape(n, n); at_ = lambda X, Y: [(Y - far['y0']) / far['step'], (X - far['x0']) / far['step']]
            ground = lambda X, Y: ndi.map_coordinates(Z, at_(X, Y), order=1, mode='nearest')
            def taken(X, Y, q, z, top): j, i = [np.round(v).astype(int) for v in at_(X, Y)]; return min(i.min(), j.min()) < 0 or max(i.max(), j.max()) >= n or U[j, i].any()
        else:
            for b in self.boxes:
                q = corners(b['at'], b['yaw'], [[-b['size'][0] / 2, -b['size'][1] / 2], [b['size'][0] / 2, b['size'][1] / 2]])
                if np.hypot(q[:, 0] - x0, q[:, 1] - y0).min() < 900 or C.inside(np.array([x0]), np.array([y0]), q)[0]: near.append((q, b['z0'], b['z1']))
            ground = lambda X, Y: self.smp(self.hgt, X, Y)
            def taken(X, Y, q, z, top): return any(hi > z.min() + 12 and lo < z.max() + top and not apart(p, q) for p, lo, hi in near)
        def fits(k, x, y, yaw, sc):
            key = (k, round(x), round(y), round(yaw) % 360, sc)
            if key in memo: return memo[key]
            b = B[k]; q = corners((x, y), yaw, b, sc); memo[key] = None; a = math.radians(yaw); c, s = math.cos(a), math.sin(a)
            m = [max(3, int((b[1][i] - b[0][i]) * sc / 40) + 2) for i in (0, 1)]; u = np.array([[f, l, 1.0] for f in np.linspace(b[0][0], b[1][0], m[0]) * sc for l in np.linspace(b[0][1], b[1][1], m[1]) * sc]); X, Y = x + u[:, 0] * c - u[:, 1] * s, y + u[:, 0] * s + u[:, 1] * c
            if C.inside(X, Y, edge).any() or self.R.at(self.wet, X, Y).any(): return None
            z = ground(X, Y); (sf, sl, z0), *_ = np.linalg.lstsq(u, z, rcond=None); gap = float((u @ (sf, sl, z0) - z).max())      # gap = how high its lowest side hangs over a dip
            if max(abs(sf), abs(sl)) > 0.35 or gap > 30 or taken(X, Y, q, z, b[1][2] * sc): return None
            memo[key] = (q, [round(x), round(y), q4(z0 - gap * 0.6), round(-math.degrees(math.atan(sf)), 1), round((yaw + 180) % 360 - 180), round(math.degrees(math.atan(sl)), 1), sc], gap); return memo[key]
        out = []
        for h in range(8):
            a = math.radians(45 * h); row, done = [], []
            for k, f, l, yaw in WRECK:
                px, py = x0 + f * math.cos(a) - l * math.sin(a), y0 + f * math.sin(a) + l * math.cos(a); T = []
                for i in range(-8, 9):
                    for j in range(-8, 9):
                        x, y = x0 + 50 * i, y0 + 50 * j
                        if i * i + j * j <= 64:
                            for t in (0, 30, -30, 60, -60, 90): T += [(math.dist((x, y), (px, py)) + abs(t) + 500 * (1 - sc), x, y, 45 * h + yaw + t, sc) for sc in (1.0, 0.85, 0.67)]
                best = None
                for c, x, y, w, sc in sorted(T):
                    if best and c >= best[0]: break
                    g = fits(k, x, y, w, sc)
                    if not g or any(not apart(g[0], q) for q in done): continue
                    c += g[2] * 4                                     # rather flat ground than a dip
                    if not best or c < best[0]: best = (c, g)
                if best: done.append(best[1][0])
                row.append(best[1][1] if best else 0)
            out.append(row)
        return out

    def layout(self):
        d = self.d; P = self.P; F = d['flags']; ids = {f['id']: f['id'].lower() for f in F}; shell = d.get('shell') or {}; box = shell.get('box'); mid = [(self.bounds[0] + self.bounds[2]) / 2, (self.bounds[1] + self.bounds[3]) / 2]
        lob = d['bases']['west'].get('lobby') or []; lobby_z = float(lob[0][2]) if lob else -900.0; low = float(shell.get('bottom', lobby_z - 200)); o = d.get('orbit') or {}
        flags = [dict(id=ids[f['id']], letter=f['id'], name=f.get('name', f['id']), pos=P(*f['at']), r=float(f.get('r', 350)), pole=P(*f.get('pole', f['at'])[:2]) if len(f.get('pole', ())) < 3 else [float(v) for v in f['pole']], **({'poly': f['poly']} if 'poly' in f else {}),
                      spawns=[P(*s['at']) + [s.get('yaw', 0), SIDE[s.get('side', '')], int(s.get('group', 0))] for s in f.get('spawns', [])]) for f in F]
        bases = {}
        for k, b in d['bases'].items():
            kz = b.get('kill_zone') or {}; poly = kz.get('poly') or b['poly']; ya = b.get('spawn_yaws') or [b.get('spawn_yaw', 0)] * len(b['spawns']); q = np.array(poly, float)
            bases[SIDE[k]] = dict(at=P(*b['at']), spawns=[P(*s[:2]) + [ya[i]] for i, s in enumerate(b['spawns'])], poly=b['poly'], sanct=dict(pos=P(*b['at']), r=float(max(np.hypot(*(q - np.array(b['at'], float)).T)))),
                                  zone=dict(poly=poly, gaps=kz.get('gaps', [])), lobby=[[float(s[0]), float(s[1]), float(s[2]) + 1, float(s[3]) if len(s) > 3 else 0.0] for s in b.get('lobby', [])])
        n = {'w': 0, 'e': 0}; tanks = []
        for t in d['tank_parks']: s = SIDE[t['side']]; n[s] += 1; tanks.append(dict(id=s + str(n[s]), side=s, at=P(*t['at']), yaw=t.get('yaw', 0), safe=t.get('safe')))
        side = lambda x: 'w' if x.endswith('_w') and x.startswith('repair') else 'e' if x.endswith('_e') and x.startswith('repair') else ''
        roads = self.roads(); aid = {}
        for f in flags:
            best = None
            for r in range(130, int(f['r']) - 40, 20):
                for a in range(0, 360, 15):
                    x, y = f['pos'][0] + r * math.cos(math.radians(a)), f['pos'][1] + r * math.sin(math.radians(a)); p = P(x, y)
                    if abs(p[2] - f['pos'][2]) < 60 and not self.stands(x, y, p[2], 24): best = [round(x), round(y), p[2]]; break
                if best: break
            if best: aid[f['id']] = best
        roofs = []
        for it in self.R.items:
            if it['kind'] in ('building', 'canopy') and it['o'].get('roof') != 'none': p = it['poly']; c, hl, hw, ax = C.obb(p); e = min(hl, hw) if hl < 1.6 * hw else None; roofs.append([round(float(v)) for v in ([c[0] - e, c[1] - e, c[0] + e, c[1] + e] if e else [*p.min(0), *p.max(0)])] + [round(float(it['top']))])
        aa = [dict(id=a['id'], at=P(*a['at']), yaw=a.get('yaw', round(math.degrees(math.atan2(mid[1] - a['at'][1], mid[0] - a['at'][0])))), kind=a.get('kind', 'rh202' if a['at'][0] < 0 else 'zu23'), arc=a.get('arc', [-180, 180])) for a in d['aa']]
        return dict(version=1, map=dict(bounds=self.bounds, poly=[list(map(float, p)) for p in self.L.boundary], lobby_z=lobby_z, park_z=low + 20, sky_z=float(shell.get('top', 6000)), **({'shell': box} if box else {})), datum=self.L.datum,
                    flags=flags, mirror={a.lower(): b.lower() for a, b in d.get('mirror', {}).items()}, links=[[a.lower(), b.lower()] for a, b in self.L.links], bases=bases, tanks=tanks, bikes=self.bikes(tanks, bases),
                    bays=[dict(id=b['id'], at=P(*b['at']), r=float(b.get('bay_r', 140)), side=SIDE[b['side']] if 'side' in b else side(b['id'])) for b in d['repair']],
                    racks=[dict(id=r['id'], at=P(*(own_addon.rack_at(r, d) if 'launchers' in self.own else r['at'])), yaw=r.get('yaw', 0), kind=r.get('kind', 'AT').lower(), side=SIDE[r.get('side', '')], flag=ids.get(r['id'].split('_')[-1], '')) for r in d['racks']],
                    aa=aa, orbit=dict(c=o.get('c', [0, 0]), r=o.get('r', 3200), h=o.get('h', 3200), lap=o.get('lap', 60), dir=o.get('dir', 1)), crash=[P(*c['at']) for c in d.get('crash', [])], wrecks=[self.wrecks(c['at']) for c in d.get('crash', [])],
                    lamps=[dict(id=l['id'].replace('lamp_', ''), at=l['at'], z=l['z']) for l in d.get('lamps', [])], aid=aid, roads=roads, roofs=roofs, models=models(self.own), pools=POOLS, breach=[self.P(q[0], q[1]) + q[2:] for q in self.breach], skins={}, precache=[])

    # ---- section 12.2
    def check(self, L):
        bad = self.bad; men = [(f['id'] + ' spawn', s) for f in L['flags'] for s in f['spawns']] + [('base ' + k, s) for k, b in L['bases'].items() for s in b['spawns']]
        for n, s in men:
            t = self.stands(*s[:3])
            if t: bad.append('%s at %d %d stands in a %s' % (n, s[0], s[1], t))
        for i, (n, s) in enumerate(men):
            for m, q in men[i + 1:]:
                if len(s) > 4 and len(q) > 4 and s[4] and q[4] and s[4] != q[4]: continue      # a flag has one owner: the two sides never come here together
                if abs(s[0] - q[0]) < 33 and abs(s[1] - q[1]) < 33: bad.append('%s and %s at %d %d are on each other' % (n, m, s[0], s[1]))
        for n, q in [('park ' + t['id'], t['at']) for t in L['tanks']] + [('node %d' % i, q) for i, q in enumerate(L['roads']['nodes'])]:
            if self.clear(q[0], q[1]) < NEED: bad.append('%s at %d %d has %d u of room, not %d' % (n, q[0], q[1], self.clear(q[0], q[1]), NEED))
        N = len(L['roads']['nodes']); g = {i: set() for i in range(N)}
        for a, b, *_ in L['roads']['edges']: g[a].add(b); g[b].add(a)
        seen, Q = {0}, [0]
        while Q:
            for w in g[Q.pop()]:
                if w not in seen: seen.add(w); Q.append(w)
        if len(seen) < N: bad.append('road nodes not joined to the rest: %s' % sorted(set(range(N)) - seen))
        for f in L['flags']:
            if f['id'] not in L['aid']: bad.append('no free place for the medkit of %s' % f['id'])
        for k, b in L['bases'].items():
            if len(b['spawns']) < 32 or len(b['lobby']) < 32: bad.append('base %s: %d spawns, %d lobby places, 32 of each wanted' % (k, len(b['spawns']), len(b['lobby'])))
        for it in self.R.items:                       # the tanks' grid does not know a trunk that comes up through a deck: men are pushed into it
            if it['kind'] == 'tree' and self.clear(*it['at']) > 14: self.notes.append('tree %s stands in a bridge deck' % (it['o'].get('id') or [round(q) for q in it['at']]))
        for f in L['flags']:
            if self.stands(*f['pos'][:3], -10): self.notes.append('the pole of flag %s stands in a %s' % (f['id'], self.stands(*f['pos'][:3], -10)))
        for c, W in zip(L['crash'], L['wrecks']):
            gone = sum(not p for w in W for p in w); small = sum(bool(p) and p[6] < 1 for w in W for p in w)
            if gone or small: self.notes.append('crash place %d %d: of 24 wreck pieces %d find no room, %d are drawn smaller' % (c[0], c[1], gone, small))
        if L['orbit']['dir'] != 1 and 'gunships' in self.own: bad.append('the gunships have their guns on the left: the orbit must turn left (dir 1)')
        if 'hit' not in L['models']['gunship_w']: self.notes.append('no built hulls in %s: the script takes the hit boxes of its config' % own_addon.OUT)
        for t in ('racks', 'aa'):
            for r in L[t]:
                if self.stands(*r['at'][:3], -10): self.notes.append('%s stands in or on a %s' % (r['id'], self.stands(*r['at'][:3], -10)))
        return bad


def export(src, out=None, own=(), far=None):
    X = Export(src, own, far); L = X.layout(); G = X.grids(); X.check(L)
    if out:
        os.makedirs(out, exist_ok=True)
        for n, o in (('layout.json', L), ('grids.json', G), ('world.json', dict(boxes=X.boxes))):
            with open(os.path.join(out, n), 'w', encoding='utf8', newline='\n') as f: json.dump(o, f, separators=(',', ':'))
    return X, L, G


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--in', dest='src', default=os.path.join(ROOT, 'data', 'layout_blockout.json')); ap.add_argument('--dir', default=os.path.join(ROOT, 'out', 'real')); ap.add_argument('--quiet', action='store_true'); ap.add_argument('--own', default='', help='machines the map shows with our models: ' + ','.join(OWN))
    ap.add_argument('--far', help='crash_ground.json of the generated map: the wreck pieces lie on that ground')
    a = ap.parse_args(); own = [k for k in a.own.split(',') if k]
    if set(own) - set(OWN): ap.error('--own takes ' + ', '.join(OWN))
    X, L, G = export(a.src, a.dir, own, a.far)
    if not a.quiet: print('wrote %s: %d flags, %d boxes, %d road nodes, %d edges, grids %d KB' % (a.dir, len(L['flags']), len(X.boxes), len(L['roads']['nodes']), len(L['roads']['edges']), sum(len(g['data']) for g in G.values()) // 1024))
    for n in X.notes: print('note: ' + n)
    for b in X.bad: print('BAD  ' + b)
    print('%d problems' % len(X.bad) if X.bad else 'every check of section 12.2 passed'); sys.exit(1 if X.bad else 0)
