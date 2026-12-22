"""data/layout_blockout.json -> what the script and its tests read (docs/SCRIPT_PLAN.md section 12).

  python tools/export_layout.py [--in data/layout_blockout.json] [--dir out/real] [--quiet]

Writes layout.json (the script's LAYOUT), grids.json (the tanks' ground) and world.json (boxes for the mock engine). Reads the layout only.
Then it checks what section 12.2 asks for; exit code 1 when a check fails. Rasters come from tools/layout_core.py (8 u cells), so clear
widths are good to about 4 u.

Derived here, because the layout file does not say it:
- roads.nodes / edges / loops: from the tank roads and tank routes, joined where they cross or end beside each other;
- aid: the free place nearest to 130 u from each flag;
- aa[].kind and yaw, orbit (when the file has none), lobby_z, park_z, sky_z, pools, models (the script's own stand-ins).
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

MARGIN, NEED, HULL = 400, 77, 16
SIDE = {'west': 'w', 'east': 'e', 'w': 'w', 'e': 'e', '': '', None: ''}
POOLS = dict(boom=16, tracer=24, muzzle=8, shell=24, rocket=12, missile=4, pickup=6, mine=20, smoke=6)      # must equal CONFIG.POOL and the map
q4 = lambda v: round(float(v) * 4) / 4


class Export:
    def __init__(self, src):
        self.L = C.Layout(src); self.R = C.Raster(self.L); self.d = self.L.d; b = self.L.boundary
        self.bounds = [float(b[:, 0].min()), float(b[:, 1].min()), float(b[:, 0].max()), float(b[:, 1].max())]
        tb = self.R.tank_block; c = self.R.cell
        self.dist = np.where(tb, -(ndi.distance_transform_edt(tb) - 0.5), ndi.distance_transform_edt(~tb) - 0.5) * c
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

    # ---- grids
    def grids(self):
        x0, y0, x1, y1 = self.bounds; gx0, gy0 = math.floor((x0 - MARGIN) / 64) * 64, math.floor((y0 - MARGIN) / 64) * 64
        w, h = math.ceil((x1 + MARGIN - gx0) / 64) * 64, math.ceil((y1 + MARGIN - gy0) / 64) * 64
        X, Y = np.meshgrid(gx0 + np.arange(w // 32 + 1) * 32.0, gy0 + np.arange(h // 32 + 1) * 32.0); sh = X.shape
        c = np.clip(np.round(self.smp(self.dist, X.ravel(), Y.ravel())), -64, 191).astype(int) + 64
        c[((X < x0) | (X > x1) | (Y < y0) | (Y > y1)).ravel()] = 0
        X2, Y2 = X[::2, ::2], Y[::2, ::2]; qx, qy = np.clip(X2, x0, x1).ravel(), np.clip(Y2, y0, y1).ravel(); hz = self.smp(self.hgt, qx, qy); R = self.R
        sp = R.at(R.surf, qx, qy); wet = R.at(R.water, qx, qy) > hz; blocked = R.at(R.tank_block, qx, qy); foot = R.at(R.foot_block, qx, qy)
        s = np.where(sp >= 350, 2, np.where(sp > C.FIELD, 1, 0)); s = np.where(wet & ~blocked, 4, s); s = np.where(wet & blocked & ~foot, 5, s)
        for b in self.d['bases'].values(): s = np.where((s == 0) & C.inside(qx, qy, np.array(b['poly'], float)), 3, s)
        u = np.clip(np.round((hz + 4096) * 4), 0, 65535).astype('<u2'); B = lambda a: base64.b64encode(a.tobytes()).decode()
        return dict(clear=dict(cell=32, x0=gx0, y0=gy0, nx=sh[1], ny=sh[0], enc='u8', data=B(c.astype(np.uint8))),
                    height=dict(cell=64, x0=gx0, y0=gy0, nx=X2.shape[1], ny=X2.shape[0], enc='u16', base=-4096, step=0.25, data=B(u)),
                    surf=dict(cell=64, x0=gx0, y0=gy0, nx=X2.shape[1], ny=X2.shape[0], enc='c1', data=''.join(map(str, s))))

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

    # ---- can a man stand here? his box against every box, a little grown
    def stands(self, x, y, z, pad=0.0):
        for b in self.boxes:
            if b['z1'] <= z + 18 or b['z0'] >= z + 72: continue
            a = math.radians(b['yaw']); c, s = math.cos(a), math.sin(a); dx, dy = x - b['at'][0], y - b['at'][1]; e = HULL * (abs(c) + abs(s)) + pad
            if abs(dx * c + dy * s) < b['size'][0] / 2 + e and abs(-dx * s + dy * c) < b['size'][1] / 2 + e: return b['tag']
        return ''

    def layout(self):
        d = self.d; P = self.P; F = d['flags']; ids = {f['id']: f['id'].lower() for f in F}; shell = d.get('shell') or {}; box = shell.get('box'); mid = [(self.bounds[0] + self.bounds[2]) / 2, (self.bounds[1] + self.bounds[3]) / 2]
        lob = d['bases']['west'].get('lobby') or []; lobby_z = float(lob[0][2]) if lob else -900.0; low = float(shell.get('bottom', lobby_z - 200)); o = d.get('orbit') or {}
        flags = [dict(id=ids[f['id']], letter=f['id'], name=f.get('name', f['id']), pos=P(*f['at']), r=float(f.get('r', 350)), pole=P(*f['at']), **({'poly': f['poly']} if 'poly' in f else {}),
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
        aa = [dict(id=a['id'], at=P(*a['at']), yaw=a.get('yaw', round(math.degrees(math.atan2(mid[1] - a['at'][1], mid[0] - a['at'][0])))), kind=a.get('kind', ('zu23', 'rh202')[i % 2]), arc=a.get('arc', [-180, 180])) for i, a in enumerate(d['aa'])]
        return dict(version=1, map=dict(bounds=self.bounds, poly=[list(map(float, p)) for p in self.L.boundary], lobby_z=lobby_z, park_z=low + 20, sky_z=float(shell.get('top', 6000)), **({'shell': box} if box else {})), datum=self.L.datum,
                    flags=flags, mirror={a.lower(): b.lower() for a, b in d.get('mirror', {}).items()}, links=[[a.lower(), b.lower()] for a, b in self.L.links], bases=bases, tanks=tanks,
                    bays=[dict(id=b['id'], at=P(*b['at']), r=float(b.get('bay_r', 140)), side=SIDE[b['side']] if 'side' in b else side(b['id'])) for b in d['repair']],
                    racks=[dict(id=r['id'], at=P(*r['at']), yaw=r.get('yaw', 0), kind=r.get('kind', 'AT').lower(), side=SIDE[r.get('side', '')], flag=ids.get(r['id'].split('_')[-1], '')) for r in d['racks']],
                    aa=aa, orbit=dict(c=o.get('c', [0, 0]), r=o.get('r', 3200), h=o.get('h', 3200), lap=o.get('lap', 60), dir=o.get('dir', 1)), crash=[P(*c['at']) for c in d.get('crash', [])],
                    lamps=[dict(id=l['id'].replace('lamp_', ''), at=l['at'], z=l['z']) for l in d.get('lamps', [])], aid=aid, roads=roads, roofs=roofs, models={}, pools=POOLS, skins={}, precache=[])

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
        for t in ('racks', 'aa'):
            for r in L[t]:
                if self.stands(*r['at'][:3], -10): self.notes.append('%s stands in or on a %s' % (r['id'], self.stands(*r['at'][:3], -10)))
        return bad


def export(src, out=None):
    X = Export(src); L = X.layout(); G = X.grids(); X.check(L)
    if out:
        os.makedirs(out, exist_ok=True)
        for n, o in (('layout.json', L), ('grids.json', G), ('world.json', dict(boxes=X.boxes))):
            with open(os.path.join(out, n), 'w', encoding='utf8', newline='\n') as f: json.dump(o, f, separators=(',', ':'))
    return X, L, G


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--in', dest='src', default=os.path.join(ROOT, 'data', 'layout_blockout.json')); ap.add_argument('--dir', default=os.path.join(ROOT, 'out', 'real')); ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args(); X, L, G = export(a.src, a.dir)
    if not a.quiet: print('wrote %s: %d flags, %d boxes, %d road nodes, %d edges, grids %d KB' % (a.dir, len(L['flags']), len(X.boxes), len(L['roads']['nodes']), len(L['roads']['edges']), sum(len(g['data']) for g in G.values()) // 1024))
    for n in X.notes: print('note: ' + n)
    for b in X.bad: print('BAD  ' + b)
    print('%d problems' % len(X.bad) if X.bad else 'every check of section 12.2 passed'); sys.exit(1 if X.bad else 0)
